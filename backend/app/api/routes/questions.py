"""Question catalogue endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.api.errors import DATABASE_UNAVAILABLE, not_found
from app.database.session import get_db
from app.schemas.common import MAX_DB_ID, Page
from app.schemas.question import (
    QuestionDetail,
    QuestionListItem,
    QuestionQuery,
    QuestionSubmissionsQuery,
)
from app.schemas.submission import SubmissionListItem, SubmissionQuery
from app.services import question_service, submission_service

router = APIRouter(prefix="/questions", tags=["questions"], responses=DATABASE_UNAVAILABLE)

QuestionId = Annotated[
    int, Path(ge=1, le=MAX_DB_ID, description="Internal question ID (`id`, not `frontend_id`).")
]
QUESTION_NOT_FOUND = "Question not found"


@router.get("", response_model=Page[QuestionListItem], summary="List questions")
def list_questions(
    db: Annotated[Session, Depends(get_db)], query: Annotated[QuestionQuery, Query()]
) -> Page[QuestionListItem]:
    """Browse the catalogue. All filters can be combined; they apply before pagination.

    Questions that were never attempted have `is_solved: false`.
    """
    return Page[QuestionListItem].model_validate(question_service.list_questions(db, query))


@router.get(
    "/{question_id}",
    response_model=QuestionDetail,
    summary="Get one question",
    responses=not_found(QUESTION_NOT_FOUND),
)
def get_question(
    db: Annotated[Session, Depends(get_db)], question_id: QuestionId
) -> QuestionDetail:
    """Question metadata, topics and progress. `progress` is null if never attempted."""
    question = question_service.get_question(db, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=QUESTION_NOT_FOUND)
    return QuestionDetail.model_validate(question)


@router.get(
    "/{question_id}/submissions",
    response_model=Page[SubmissionListItem],
    summary="List a question's submissions",
    responses=not_found(QUESTION_NOT_FOUND),
)
def list_question_submissions(
    db: Annotated[Session, Depends(get_db)],
    question_id: QuestionId,
    query: Annotated[QuestionSubmissionsQuery, Query()],
) -> Page[SubmissionListItem]:
    """Every attempt at one question, newest first by default.

    A question without attempts returns an empty page; an unknown question returns 404.
    """
    if not question_service.question_exists(db, question_id):
        raise HTTPException(status_code=404, detail=QUESTION_NOT_FOUND)
    result = submission_service.list_submissions(
        db, SubmissionQuery(question_id=question_id, **query.model_dump())
    )
    return Page[SubmissionListItem].model_validate(result)
