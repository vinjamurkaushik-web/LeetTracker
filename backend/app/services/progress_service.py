"""Service for calculating and querying question-level `UserProgress` and statistics."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import case, delete, func, select
from sqlalchemy.orm import Session, contains_eager

from app.models.question import Question
from app.models.question_topic import QuestionTopic
from app.models.submission import Submission
from app.models.topic import Topic
from app.models.user_progress import UserProgress
from app.schemas.common import Difficulty
from app.schemas.progress import ProgressQuery
from app.services.pagination import PageResult, paginate
from app.services.question_service import question_has_topic

ACCEPTED_STATUS_DISPLAY = "Accepted"


@dataclass(frozen=True, slots=True)
class ProgressSummary:
    """Aggregated tracking metrics calculated from database records."""

    total_catalogue_questions: int
    total_submissions: int
    total_accepted_attempts: int
    unique_questions_solved: int
    unique_questions_unsolved: int
    questions_attempted: int
    unmapped_submissions_count: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ProgressCounts:
    """Distinct-question counts for one group; the remaining figures are derived."""

    total_questions: int
    attempted: int
    solved: int

    @property
    def attempted_unsolved(self) -> int:
        return self.attempted - self.solved

    @property
    def unattempted(self) -> int:
        return self.total_questions - self.attempted

    @property
    def solved_percentage(self) -> float:
        if self.total_questions == 0:
            return 0.0
        return round(100 * self.solved / self.total_questions, 2)


@dataclass(frozen=True, slots=True, kw_only=True)
class DifficultyCounts(ProgressCounts):
    difficulty: Difficulty


@dataclass(frozen=True, slots=True, kw_only=True)
class TopicCounts(ProgressCounts):
    name: str
    slug: str


def recalculate_user_progress(db: Session) -> int:
    """Recompute `user_progress` rows from all mapped `submissions`.

    Guarantees exactly one `UserProgress` row per attempted question, where
    `is_solved` is True if at least one submission has `status_display == "Accepted"`.
    Repeated Accepted attempts increment `accepted_count` and `attempts_count`
    without duplicating progress records or inflating unique solved counts.
    """
    is_accepted = Submission.status_display == ACCEPTED_STATUS_DISPLAY

    agg_stmt = (
        select(
            Submission.question_id.label("question_id"),
            func.count(Submission.id).label("attempts_count"),
            func.sum(case((is_accepted, 1), else_=0)).label("accepted_count"),
            func.min(Submission.submitted_at).label("first_submission_at"),
            func.max(Submission.submitted_at).label("last_submission_at"),
            func.min(case((is_accepted, Submission.submitted_at), else_=None)).label(
                "first_accepted_at"
            ),
            func.max(case((is_accepted, Submission.submitted_at), else_=None)).label(
                "last_accepted_at"
            ),
        )
        .where(Submission.question_id.is_not(None))
        .group_by(Submission.question_id)
    )
    agg_rows = db.execute(agg_stmt).all()

    existing_by_qid: dict[int, UserProgress] = {
        row.question_id: row for row in db.scalars(select(UserProgress)).all()
    }
    seen_qids: set[int] = set()

    for agg in agg_rows:
        qid = int(agg.question_id)
        seen_qids.add(qid)
        attempts_count = int(agg.attempts_count or 0)
        accepted_count = int(agg.accepted_count or 0)
        is_solved = accepted_count > 0

        existing = existing_by_qid.get(qid)
        if existing is None:
            db.add(
                UserProgress(
                    question_id=qid,
                    is_solved=is_solved,
                    attempts_count=attempts_count,
                    accepted_count=accepted_count,
                    first_submission_at=agg.first_submission_at,
                    last_submission_at=agg.last_submission_at,
                    first_accepted_at=agg.first_accepted_at,
                    last_accepted_at=agg.last_accepted_at,
                )
            )
        else:
            changed = (
                existing.is_solved != is_solved
                or existing.attempts_count != attempts_count
                or existing.accepted_count != accepted_count
                or existing.first_submission_at != agg.first_submission_at
                or existing.last_submission_at != agg.last_submission_at
                or existing.first_accepted_at != agg.first_accepted_at
                or existing.last_accepted_at != agg.last_accepted_at
            )
            if changed:
                existing.is_solved = is_solved
                existing.attempts_count = attempts_count
                existing.accepted_count = accepted_count
                existing.first_submission_at = agg.first_submission_at
                existing.last_submission_at = agg.last_submission_at
                existing.first_accepted_at = agg.first_accepted_at
                existing.last_accepted_at = agg.last_accepted_at

    stale_qids = set(existing_by_qid.keys()) - seen_qids
    if stale_qids:
        db.execute(delete(UserProgress).where(UserProgress.question_id.in_(stale_qids)))

    db.commit()
    return len(seen_qids)


def get_progress_summary(db: Session) -> ProgressSummary:
    """Compute catalogue, submission, and unique solved/unsolved counts from the database."""
    total_catalogue_questions = int(db.scalar(select(func.count(Question.id))) or 0)
    total_submissions = int(db.scalar(select(func.count(Submission.id))) or 0)
    total_accepted_attempts = int(
        db.scalar(
            select(func.count(Submission.id)).where(
                Submission.status_display == ACCEPTED_STATUS_DISPLAY
            )
        )
        or 0
    )
    questions_attempted = int(
        db.scalar(select(func.count(UserProgress.id)).where(UserProgress.attempts_count > 0))
        or 0
    )
    unique_questions_solved = int(
        db.scalar(select(func.count(UserProgress.id)).where(UserProgress.is_solved.is_(True)))
        or 0
    )
    unique_questions_unsolved = max(0, total_catalogue_questions - unique_questions_solved)
    unmapped_submissions_count = int(
        db.scalar(select(func.count(Submission.id)).where(Submission.question_id.is_(None))) or 0
    )

    return ProgressSummary(
        total_catalogue_questions=total_catalogue_questions,
        total_submissions=total_submissions,
        total_accepted_attempts=total_accepted_attempts,
        unique_questions_solved=unique_questions_solved,
        unique_questions_unsolved=unique_questions_unsolved,
        questions_attempted=questions_attempted,
        unmapped_submissions_count=unmapped_submissions_count,
    )


def list_progress(db: Session, query: ProgressQuery) -> PageResult[UserProgress]:
    """Return one page of attempted questions, most recent submission first."""
    stmt = select(UserProgress).join(UserProgress.question)
    if query.is_solved is not None:
        stmt = stmt.where(UserProgress.is_solved.is_(query.is_solved))
    if query.difficulty is not None:
        stmt = stmt.where(Question.difficulty == query.difficulty.value)
    if query.topic is not None:
        stmt = stmt.where(question_has_topic(query.topic))
    return paginate(
        db,
        stmt,
        query,
        order_by=[UserProgress.last_submission_at.desc().nulls_last(), UserProgress.id.desc()],
        options=[contains_eager(UserProgress.question).selectinload(Question.topics)],
    )


# Each question has at most one UserProgress row, and at most one link to a given topic
# (both enforced by unique constraints), so counting joined rows counts distinct questions.
_ATTEMPTED = func.count(UserProgress.id).filter(UserProgress.attempts_count > 0)
_SOLVED = func.count(UserProgress.id).filter(UserProgress.is_solved.is_(True))


def get_difficulty_progress(db: Session) -> list[DifficultyCounts]:
    """Return counts for Easy, Medium and Hard, in that order, including empty groups."""
    rows = db.execute(
        select(Question.difficulty, func.count(Question.id), _ATTEMPTED, _SOLVED)
        .outerjoin(Question.progress)
        .group_by(Question.difficulty)
    ).all()
    counts = {difficulty: (total, att, solved) for difficulty, total, att, solved in rows}
    result = []
    for level in Difficulty:
        total, attempted, solved = counts.get(level.value, (0, 0, 0))
        result.append(
            DifficultyCounts(
                difficulty=level, total_questions=total, attempted=attempted, solved=solved
            )
        )
    return result


def get_topic_progress(db: Session) -> list[TopicCounts]:
    """Return counts for every topic, ordered by name."""
    rows = db.execute(
        select(Topic.name, Topic.slug, func.count(QuestionTopic.id), _ATTEMPTED, _SOLVED)
        .outerjoin(QuestionTopic, QuestionTopic.topic_id == Topic.id)
        .outerjoin(UserProgress, UserProgress.question_id == QuestionTopic.question_id)
        .group_by(Topic.id)
        .order_by(Topic.name, Topic.id)
    ).all()
    return [
        TopicCounts(
            name=name, slug=slug, total_questions=total, attempted=attempted, solved=solved
        )
        for name, slug, total, attempted, solved in rows
    ]
