"""Synchronisation services.

- `run_full_import`: the Phase 2 CLI import (catalogue + history through Chrome CDP).
- `sync_submissions`: Phase 6 manual sync. Submissions retrieved by the extension are
  inserted if new and never modified if they already exist; progress is then
  recalculated, all in one transaction.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.integrations.leetcode.normalizer import normalize_submission
from app.integrations.leetcode.source import LeetCodeSource
from app.integrations.leetcode.types import NormalizedSubmission
from app.models.question import Question
from app.models.submission import Submission
from app.models.user_progress import UserProgress
from app.services.import_service import (
    QuestionImportStats,
    SubmissionImportStats,
    import_questions,
    import_submissions,
)
from app.services.progress_service import (
    ProgressSummary,
    get_progress_summary,
    recalculate_user_progress,
)

# Key of the PostgreSQL advisory lock that makes overlapping syncs run one after another.
SYNC_LOCK_KEY = 0x4C54_5359  # "LTSY"
MAX_REPORTED_UNMAPPED = 20
_INSERT_CHUNK = 1000


@dataclass(slots=True)
class FullImportReport:
    """Combined result of running a LeetCode catalogue + submission import."""

    question_stats: QuestionImportStats | None
    submission_stats: SubmissionImportStats | None
    progress_rows_synced: int
    summary: ProgressSummary


def run_full_import(
    db: Session,
    source: LeetCodeSource,
    *,
    import_catalogue: bool = True,
    import_submission_history: bool = True,
) -> FullImportReport:
    """Fetch data from `source`, import it idempotently, and recalculate `UserProgress`."""
    question_stats: QuestionImportStats | None = None
    submission_stats: SubmissionImportStats | None = None

    if import_catalogue:
        questions = source.fetch_questions()
        question_stats = import_questions(db, questions)

    if import_submission_history:
        submissions = source.fetch_submissions()
        submission_stats = import_submissions(db, submissions)

    progress_rows_synced = recalculate_user_progress(db)
    summary = get_progress_summary(db)

    return FullImportReport(
        question_stats=question_stats,
        submission_stats=submission_stats,
        progress_rows_synced=progress_rows_synced,
        summary=summary,
    )


# --- Phase 6: manual sync from the extension ----------------------------------------------


class InvalidSubmissionError(ValueError):
    """A submission could not be normalised (malformed data); nothing was imported."""


@dataclass(slots=True)
class SyncReport:
    mode: str
    total_retrieved: int = 0
    new_submissions: int = 0
    duplicates_skipped: int = 0
    unmapped_submissions: int = 0
    unmapped_slugs: list[str] = field(default_factory=list)
    newly_solved: list[Question] = field(default_factory=list)
    total_submissions: int = 0
    solved_questions: int = 0

    @property
    def newly_solved_questions(self) -> int:
        return len(self.newly_solved)

    @property
    def status(self) -> str:
        return "warning" if self.unmapped_submissions else "success"

    @property
    def message(self) -> str:
        if self.new_submissions == 0:
            text_ = "Already up to date: no new submissions."
        else:
            plural = "" if self.new_submissions == 1 else "s"
            text_ = f"Imported {self.new_submissions} new submission{plural}."
            if self.newly_solved:
                text_ += f" {self.newly_solved_questions} newly solved."
        if self.unmapped_submissions:
            text_ += (
                f" {self.unmapped_submissions} belong to problems not in the local catalogue; "
                "they are kept and will count after the next catalogue import."
            )
        return text_


@dataclass(frozen=True, slots=True)
class SyncState:
    total_submissions: int
    solved_questions: int
    latest_submission_at: Any
    latest_leetcode_submission_id: int | None


def _solved_question_ids(db: Session) -> set[int]:
    return set(db.scalars(select(UserProgress.question_id).where(UserProgress.is_solved.is_(True))))


def _normalize_all(raw_submissions: Iterable[dict[str, Any]]) -> list[NormalizedSubmission]:
    """Normalise with the existing LeetCode normalizer; the first copy of an ID wins."""
    by_id: dict[int, NormalizedSubmission] = {}
    for raw in raw_submissions:
        try:
            submission = normalize_submission(raw)
        except (KeyError, TypeError, ValueError) as error:
            raise InvalidSubmissionError(f"Invalid submission data: {error}") from error
        by_id.setdefault(submission.leetcode_submission_id, submission)
    return list(by_id.values())


def sync_submissions(
    db: Session, raw_submissions: Sequence[dict[str, Any]], *, mode: str
) -> SyncReport:
    """Insert new submissions, keep existing ones untouched, recalculate progress.

    Everything happens in one transaction: if any step fails, nothing is stored.
    - Duplicates are prevented by the unique index on `leetcode_submission_id`
      (`ON CONFLICT DO NOTHING`), not only by checks in Python.
    - A transaction-level advisory lock serialises overlapping syncs, so their progress
      recalculations cannot interleave.
    - Submissions whose problem is not in the catalogue are kept with `question_id = NULL`
      (the Phase 2 rule) and reported; `reconcile_unmapped_submissions` links them later.
    """
    submissions = _normalize_all(raw_submissions)
    report = SyncReport(mode=mode, total_retrieved=len(submissions))
    try:
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": SYNC_LOCK_KEY})
        solved_before = _solved_question_ids(db)

        slugs = {s.question_title_slug for s in submissions}
        slug_to_qid: dict[str, int] = (
            dict(db.execute(select(Question.title_slug, Question.id).where(Question.title_slug.in_(slugs))).all())
            if slugs
            else {}
        )
        rows = [
            {
                "leetcode_submission_id": s.leetcode_submission_id,
                "question_id": slug_to_qid.get(s.question_title_slug),
                "question_title": s.question_title,
                "question_title_slug": s.question_title_slug,
                "status": s.status,
                "status_display": s.status_display,
                "lang": s.lang,
                "lang_name": s.lang_name,
                "submitted_at": s.submitted_at,
                "runtime": s.runtime,
                "memory": s.memory,
                "url": s.url,
            }
            for s in submissions
        ]
        inserted: list[tuple[int, int | None, str]] = []
        for start in range(0, len(rows), _INSERT_CHUNK):
            stmt = (
                pg_insert(Submission)
                .values(rows[start : start + _INSERT_CHUNK])
                .on_conflict_do_nothing(index_elements=[Submission.leetcode_submission_id])
                .returning(Submission.leetcode_submission_id, Submission.question_id, Submission.question_title_slug)
            )
            inserted += [tuple(row) for row in db.execute(stmt).all()]

        report.new_submissions = len(inserted)
        report.duplicates_skipped = report.total_retrieved - report.new_submissions
        unmapped = sorted({slug for _, question_id, slug in inserted if question_id is None})
        report.unmapped_submissions = sum(1 for _, question_id, _ in inserted if question_id is None)
        report.unmapped_slugs = unmapped[:MAX_REPORTED_UNMAPPED]

        # The single existing progress rule; its commit also commits the inserts above.
        recalculate_user_progress(db)
    except Exception:
        db.rollback()
        raise

    newly_solved_ids = _solved_question_ids(db) - solved_before
    if newly_solved_ids:
        report.newly_solved = list(
            db.scalars(select(Question).where(Question.id.in_(newly_solved_ids)).order_by(Question.id))
        )
    state = get_sync_state(db)
    report.total_submissions = state.total_submissions
    report.solved_questions = state.solved_questions
    return report


def get_sync_state(db: Session) -> SyncState:
    """Totals and the newest stored submission (the incremental sync cut-off)."""
    total = db.scalar(select(func.count()).select_from(Submission)) or 0
    solved = db.scalar(
        select(func.count()).select_from(UserProgress).where(UserProgress.is_solved.is_(True))
    ) or 0
    latest = db.execute(
        select(Submission.submitted_at, Submission.leetcode_submission_id)
        .order_by(Submission.submitted_at.desc(), Submission.leetcode_submission_id.desc())
        .limit(1)
    ).first()
    return SyncState(
        total_submissions=total,
        solved_questions=solved,
        latest_submission_at=latest[0] if latest else None,
        latest_leetcode_submission_id=latest[1] if latest else None,
    )
