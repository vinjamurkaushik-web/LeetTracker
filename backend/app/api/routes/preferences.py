"""Weak-topic preference endpoints (the Weaknesses page)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Response, status
from sqlalchemy.orm import Session

from app.api.errors import DATABASE_UNAVAILABLE, not_found
from app.database.session import get_db
from app.schemas.common import MAX_DB_ID
from app.schemas.recommendation import TopicPreference, TopicPreferencesUpdate
from app.services import preference_service
from app.services.topic_service import UnknownTopicsError

router = APIRouter(
    prefix="/preferences/topics", tags=["preferences"], responses=DATABASE_UNAVAILABLE
)


@router.get("", response_model=list[TopicPreference], summary="List weak topics")
def list_topic_preferences(db: Annotated[Session, Depends(get_db)]) -> list[TopicPreference]:
    """The saved weak topics with their priority, High first, then by topic name."""
    return [TopicPreference.model_validate(p) for p in preference_service.list_preferences(db)]


@router.put(
    "",
    response_model=list[TopicPreference],
    summary="Replace weak topics",
    responses=not_found("A topic ID does not exist; nothing was saved."),
)
def replace_topic_preferences(
    body: TopicPreferencesUpdate, db: Annotated[Session, Depends(get_db)]
) -> list[TopicPreference]:
    """Save the complete list of weak topics in one step.

    Topics left out are removed, new ones are added and changed priorities are updated.
    Send `{"topics": []}` to clear the list. Each topic may appear once (otherwise 422).
    """
    try:
        saved = preference_service.replace_preferences(
            db, [(item.topic_id, item.priority) for item in body.topics]
        )
    except UnknownTopicsError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return [TopicPreference.model_validate(p) for p in saved]


@router.delete(
    "/{topic_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Remove a weak topic",
    responses=not_found("The topic is not in the weak-topic list."),
)
def delete_topic_preference(
    topic_id: Annotated[int, Path(ge=1, le=MAX_DB_ID, description="Topic ID.")],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Remove one topic from the weak-topic list. The topic itself is not deleted."""
    if not preference_service.delete_preference(db, topic_id):
        raise HTTPException(status_code=404, detail="Topic preference not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
