"""Read queries for submission history."""

from __future__ import annotations

from datetime import datetime, time, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.question import Question
from app.models.submission import Submission
from app.schemas.common import SortOrder
from app.schemas.submission import SubmissionQuery
from app.services.pagination import PageResult, paginate


def list_submissions(db: Session, query: SubmissionQuery) -> PageResult[Submission]:
    """Return one page of submissions ordered by submission time.

    No join to `questions` is needed: title and slug are stored on the submission, which
    also keeps unmapped submissions in the results.
    """
    stmt = select(Submission)
    if query.status is not None:
        stmt = stmt.where(func.lower(Submission.status_display) == query.status.lower())
    if query.language is not None:
        language = query.language.lower()
        stmt = stmt.where(
            or_(
                func.lower(Submission.lang) == language,
                func.lower(Submission.lang_name) == language,
            )
        )
    if query.question_id is not None:
        stmt = stmt.where(Submission.question_id == query.question_id)
    if query.question_slug is not None:
        stmt = stmt.where(Submission.question_title_slug == query.question_slug.lower())
    if query.date_from is not None:
        start = datetime.combine(query.date_from, time.min, tzinfo=timezone.utc)
        stmt = stmt.where(Submission.submitted_at >= start)
    if query.date_to is not None:
        end = datetime.combine(query.date_to, time.max, tzinfo=timezone.utc)
        stmt = stmt.where(Submission.submitted_at <= end)

    columns = (Submission.submitted_at, Submission.id)
    descending = query.order is SortOrder.DESC
    return paginate(
        db, stmt, query, order_by=[c.desc() if descending else c.asc() for c in columns]
    )


def get_submission(db: Session, submission_id: int) -> Submission | None:
    """Return one submission with its question and topics loaded, or None."""
    return db.scalar(
        select(Submission)
        .where(Submission.id == submission_id)
        .options(joinedload(Submission.question).selectinload(Question.topics))
    )
