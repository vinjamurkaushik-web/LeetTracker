"""Submission history endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.api.errors import DATABASE_UNAVAILABLE, not_found
from app.database.session import get_db
from app.schemas.common import MAX_DB_ID, Page
from app.schemas.submission import SubmissionDetail, SubmissionListItem, SubmissionQuery
from app.services import submission_service

router = APIRouter(prefix="/submissions", tags=["submissions"], responses=DATABASE_UNAVAILABLE)

SUBMISSION_NOT_FOUND = "Submission not found"


@router.get("", response_model=Page[SubmissionListItem], summary="List submissions")
def list_submissions(
    db: Annotated[Session, Depends(get_db)], query: Annotated[SubmissionQuery, Query()]
) -> Page[SubmissionListItem]:
    """Submission history, newest first by default. All filters can be combined.

    Submissions whose question is missing from the catalogue are included, with
    `question_id: null`. An unknown `question_id` filter returns an empty page.
    """
    return Page[SubmissionListItem].model_validate(submission_service.list_submissions(db, query))


@router.get(
    "/{submission_id}",
    response_model=SubmissionDetail,
    summary="Get one submission",
    responses=not_found(SUBMISSION_NOT_FOUND),
)
def get_submission(
    db: Annotated[Session, Depends(get_db)],
    submission_id: Annotated[
        int,
        Path(
            ge=1,
            le=MAX_DB_ID,
            description="Internal submission ID (`id`, not `leetcode_submission_id`).",
        ),
    ],
) -> SubmissionDetail:
    """One submission with its question. `question` is null for an unmapped submission."""
    submission = submission_service.get_submission(db, submission_id)
    if submission is None:
        raise HTTPException(status_code=404, detail=SUBMISSION_NOT_FOUND)
    return SubmissionDetail.model_validate(submission)
