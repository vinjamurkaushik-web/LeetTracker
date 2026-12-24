"""Recommendation endpoints: three generation modes plus history.

Every POST creates and stores a new batch; repeating it gives a fresh batch that avoids
the questions of recent batches of the same mode.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.api.errors import DATABASE_UNAVAILABLE, not_found
from app.database.session import get_db
from app.recommendation.config import DEFAULT_CONFIG
from app.schemas.common import MAX_DB_ID, ErrorResponse, Page
from app.schemas.recommendation import (
    RecommendationBatch,
    RecommendationBatchSummary,
    LatestBatchQuery,
    RecommendationHistoryQuery,
    TopicRecommendationRequest,
    WeaknessProgress,
)
from app.services import recommendation_service
from app.services.topic_service import UnknownTopicsError

router = APIRouter(
    prefix="/recommendations", tags=["recommendations"], responses=DATABASE_UNAVAILABLE
)

_RULES = (
    "Only never-attempted, free questions are recommended: solved and attempted-but-unsolved "
    "questions are always excluded. Questions from the last "
    f"{DEFAULT_CONFIG.repeat_window_batches} batches of the same mode are "
    "avoided; if that leaves too few, the window shrinks and `repeat_relaxed` is true. A "
    "short batch explains itself in `notes`."
)


@router.post(
    "/topic",
    response_model=RecommendationBatch,
    summary="Recommend for chosen topics",
    description=(
        'Up to 5 Easy/Medium questions from one or two topics (Home, "Choose your topics"). '
        f"A question tagged with both topics appears once. {_RULES}"
    ),
    responses=not_found("A topic ID does not exist."),
)
def recommend_for_topics(
    body: TopicRecommendationRequest, db: Annotated[Session, Depends(get_db)]
) -> RecommendationBatch:
    try:
        batch = recommendation_service.recommend_for_topics(db, body.topic_ids)
    except UnknownTopicsError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return RecommendationBatch.model_validate(batch)


@router.post(
    "/top",
    response_model=RecommendationBatch,
    summary="Top recommended questions",
    description=(
        "Up to 5 Easy/Medium questions across different topics, chosen from your history. "
        "Topics with demonstrated difficulty come first, then topics with mixed results, "
        "strong topics not practised recently, and one low-exposure topic as exploration. "
        "Low exposure is never reported as weakness. Each item's `reason` quotes the numbers "
        f"behind it. {_RULES}"
    ),
)
def recommend_top(db: Annotated[Session, Depends(get_db)]) -> RecommendationBatch:
    return RecommendationBatch.model_validate(recommendation_service.recommend_top(db))


@router.post(
    "/weakness",
    response_model=RecommendationBatch,
    summary="Recommend for weak topics",
    description=(
        "Up to 10 questions from the saved weak topics, shared out by priority: High, Medium "
        "and Low topics get slots in the ratio 3 : 2 : 1, every topic gets at least one slot "
        "when possible, and slots a topic cannot fill go to the others. Easy and Medium only "
        f"until at least {DEFAULT_CONFIG.hard_unlock_ratio:.0%} of the previous Weakness batch "
        "is solved; then Hard is also "
        f"allowed. {_RULES}"
    ),
    responses={409: {"model": ErrorResponse, "description": "No weak topics are saved."}},
)
def recommend_for_weaknesses(db: Annotated[Session, Depends(get_db)]) -> RecommendationBatch:
    try:
        batch = recommendation_service.recommend_for_weaknesses(db)
    except recommendation_service.NoWeakTopicsError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return RecommendationBatch.model_validate(batch)


@router.get(
    "/weakness/progress",
    response_model=WeaknessProgress,
    summary="Weakness difficulty progression",
)
def get_weakness_progress(db: Annotated[Session, Depends(get_db)]) -> WeaknessProgress:
    """Whether the next Weakness batch may include Hard, and progress on the previous batch.

    Based only on the latest Weakness batch and current solved status; Home batches do not
    count.
    """
    state = recommendation_service.get_weakness_progress(db)
    return WeaknessProgress(
        hard_eligible=state.hard_eligible,
        required_solved=state.required_solved,
        previous_batch=(
            RecommendationBatchSummary.model_validate(state.previous_batch)
            if state.previous_batch
            else None
        ),
        message=state.message,
    )


@router.get(
    "/history",
    response_model=Page[RecommendationBatchSummary],
    summary="Recommendation history",
)
def list_history(
    db: Annotated[Session, Depends(get_db)],
    query: Annotated[RecommendationHistoryQuery, Query()],
) -> Page[RecommendationBatchSummary]:
    """Generated batches, newest first, with how many of their questions are solved now."""
    return Page[RecommendationBatchSummary].model_validate(
        recommendation_service.list_batches(db, query)
    )


@router.get(
    "/latest",
    response_model=RecommendationBatch | None,
    summary="Latest batch of a mode",
)
def get_latest_batch(
    db: Annotated[Session, Depends(get_db)], query: Annotated[LatestBatchQuery, Query()]
) -> RecommendationBatch | None:
    """The most recent batch of one mode, or `null` if none was generated yet.

    Lets the dashboard show the last recommendations again without generating a new batch.
    """
    batch = recommendation_service.latest_batch(db, query.mode)
    return RecommendationBatch.model_validate(batch) if batch else None


@router.get(
    "/{batch_id}",
    response_model=RecommendationBatch,
    summary="Get one recommendation batch",
    responses=not_found("No batch has this ID."),
)
def get_batch(
    batch_id: Annotated[int, Path(ge=1, le=MAX_DB_ID, description="Batch ID.")],
    db: Annotated[Session, Depends(get_db)],
) -> RecommendationBatch:
    """A stored batch with its questions; solved status is current, not as it was."""
    batch = recommendation_service.get_batch(db, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Recommendation batch not found")
    return RecommendationBatch.model_validate(batch)
