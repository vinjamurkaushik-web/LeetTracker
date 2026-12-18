"""Orchestration service coordinating LeetCode retrieval, DB import, and progress recalculation."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.integrations.leetcode.source import LeetCodeSource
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
