"""Progress and statistics endpoints (the data behind the dashboard)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.errors import DATABASE_UNAVAILABLE
from app.database.session import get_db
from app.schemas.common import Difficulty, Page
from app.schemas.progress import (
    DifficultyProgress,
    ProgressItem,
    ProgressQuery,
    ProgressSummaryResponse,
    TopicProgress,
)
from app.services import progress_service

router = APIRouter(prefix="/progress", tags=["progress"], responses=DATABASE_UNAVAILABLE)


@router.get("", response_model=Page[ProgressItem], summary="List progress per question")
def list_progress(
    db: Annotated[Session, Depends(get_db)], query: Annotated[ProgressQuery, Query()]
) -> Page[ProgressItem]:
    """Progress of every *attempted* question, most recently submitted first.

    Never-attempted questions have no progress and are not listed here; use
    `GET /api/questions?is_solved=false` for everything that is still unsolved.
    """
    return Page[ProgressItem].model_validate(progress_service.list_progress(db, query))


@router.get("/summary", response_model=ProgressSummaryResponse, summary="Overall statistics")
def get_summary(db: Annotated[Session, Depends(get_db)]) -> ProgressSummaryResponse:
    """Totals for the whole catalogue and submission history, calculated on each request.

    A question solved several times counts once in `solved_questions`, while every Accepted
    attempt counts in `accepted_submissions`.
    """
    summary = progress_service.get_progress_summary(db)
    solved = {row.difficulty: row.solved for row in progress_service.get_difficulty_progress(db)}
    return ProgressSummaryResponse(
        total_questions=summary.total_catalogue_questions,
        attempted_questions=summary.questions_attempted,
        solved_questions=summary.unique_questions_solved,
        attempted_unsolved_questions=summary.questions_attempted - summary.unique_questions_solved,
        unattempted_questions=summary.total_catalogue_questions - summary.questions_attempted,
        total_submissions=summary.total_submissions,
        accepted_submissions=summary.total_accepted_attempts,
        unmapped_submissions=summary.unmapped_submissions_count,
        solved_easy=solved[Difficulty.EASY],
        solved_medium=solved[Difficulty.MEDIUM],
        solved_hard=solved[Difficulty.HARD],
    )


@router.get("/topics", response_model=list[TopicProgress], summary="Statistics per topic")
def get_topic_progress(db: Annotated[Session, Depends(get_db)]) -> list[TopicProgress]:
    """Every topic, ordered by name. Not paginated (about 175 small rows).

    A question counts once in each of its topics, so topic totals overlap and must not be
    added together.
    """
    return [TopicProgress.model_validate(row) for row in progress_service.get_topic_progress(db)]


@router.get(
    "/difficulty", response_model=list[DifficultyProgress], summary="Statistics per difficulty"
)
def get_difficulty_progress(db: Annotated[Session, Depends(get_db)]) -> list[DifficultyProgress]:
    """Always exactly three rows, in the order Easy, Medium, Hard."""
    return [
        DifficultyProgress.model_validate(row)
        for row in progress_service.get_difficulty_progress(db)
    ]
