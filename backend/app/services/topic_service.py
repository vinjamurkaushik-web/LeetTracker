"""Read queries for the topic catalogue (used by the topic pickers)."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.question_topic import QuestionTopic
from app.models.topic import Topic


@dataclass(frozen=True, slots=True)
class TopicRow:
    id: int
    name: str
    slug: str
    question_count: int


def list_topics(db: Session, search: str | None = None) -> list[TopicRow]:
    """Every topic with its question count, ordered by name (about 175 rows)."""
    count = func.count(QuestionTopic.id)
    stmt = (
        select(Topic.id, Topic.name, Topic.slug, count)
        .outerjoin(QuestionTopic, QuestionTopic.topic_id == Topic.id)
        .group_by(Topic.id)
        .order_by(func.lower(Topic.name), Topic.id)
    )
    if search is not None:
        stmt = stmt.where(Topic.name.icontains(search, autoescape=True))
    return [TopicRow(*row) for row in db.execute(stmt).all()]


def missing_topic_ids(db: Session, topic_ids: Collection[int]) -> list[int]:
    """The IDs in `topic_ids` that do not exist, sorted."""
    found = set(db.scalars(select(Topic.id).where(Topic.id.in_(topic_ids))).all())
    return sorted(set(topic_ids) - found)


def topic_names(db: Session, topic_ids: Collection[int]) -> dict[int, str]:
    rows = db.execute(select(Topic.id, Topic.name).where(Topic.id.in_(topic_ids))).all()
    return {topic_id: name for topic_id, name in rows}


class UnknownTopicsError(Exception):
    """Raised when a request names topic IDs that are not in the database."""

    def __init__(self, topic_ids: list[int]) -> None:
        self.topic_ids = topic_ids
        super().__init__(f"Unknown topic id(s): {', '.join(map(str, topic_ids))}")


def ensure_topics_exist(db: Session, topic_ids: Collection[int]) -> None:
    missing = missing_topic_ids(db, topic_ids)
    if missing:
        raise UnknownTopicsError(missing)
