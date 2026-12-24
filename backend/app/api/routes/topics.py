"""Topic catalogue endpoint (feeds the searchable topic pickers)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.errors import DATABASE_UNAVAILABLE
from app.database.session import get_db
from app.schemas.recommendation import TopicListItem, TopicsQuery
from app.services import topic_service

router = APIRouter(prefix="/topics", tags=["topics"], responses=DATABASE_UNAVAILABLE)


@router.get("", response_model=list[TopicListItem], summary="List topics")
def list_topics(
    db: Annotated[Session, Depends(get_db)], query: Annotated[TopicsQuery, Query()]
) -> list[TopicListItem]:
    """Every LeetCode topic with its ID and question count, ordered by name.

    Not paginated (about 175 rows). Use `search` to filter by name; no match returns `[]`.
    """
    return [TopicListItem.model_validate(row) for row in topic_service.list_topics(db, query.search)]
