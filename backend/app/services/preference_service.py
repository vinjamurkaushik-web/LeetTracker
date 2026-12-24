"""Weak-topic preferences: the topics the user wants to improve, stored in PostgreSQL."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import case, delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.recommendation import Priority, UserTopicPreference
from app.models.topic import Topic
from app.services.topic_service import ensure_topics_exist

# High first, then Medium, then Low.
PRIORITY_ORDER = {priority.value: rank for rank, priority in enumerate(Priority)}


def list_preferences(db: Session) -> list[UserTopicPreference]:
    """Saved weak topics, by priority then topic name."""
    rank = case(PRIORITY_ORDER, value=UserTopicPreference.priority, else_=len(PRIORITY_ORDER))
    stmt = (
        select(UserTopicPreference)
        .join(UserTopicPreference.topic)
        .options(joinedload(UserTopicPreference.topic))
        .order_by(rank, func.lower(Topic.name), Topic.id)
    )
    return list(db.scalars(stmt).all())


def replace_preferences(
    db: Session, wanted: Sequence[tuple[int, Priority]]
) -> list[UserTopicPreference]:
    """Make the saved list exactly `wanted` (topic_id, priority) in one transaction.

    Existing rows are updated in place, so `created_at` keeps the date a topic was first
    added. Raises `UnknownTopicsError` (and changes nothing) for unknown topic IDs.
    """
    wanted_by_topic = {topic_id: priority for topic_id, priority in wanted}
    if wanted_by_topic:
        ensure_topics_exist(db, wanted_by_topic)

    existing = {pref.topic_id: pref for pref in db.scalars(select(UserTopicPreference)).all()}
    for topic_id, pref in existing.items():
        if topic_id not in wanted_by_topic:
            db.delete(pref)
        elif pref.priority != wanted_by_topic[topic_id].value:
            pref.priority = wanted_by_topic[topic_id].value
    for topic_id, priority in wanted_by_topic.items():
        if topic_id not in existing:
            db.add(UserTopicPreference(topic_id=topic_id, priority=priority.value))
    db.commit()
    return list_preferences(db)


def delete_preference(db: Session, topic_id: int) -> bool:
    """Remove one weak topic. Returns False if it was not saved. The topic itself stays."""
    result = db.execute(delete(UserTopicPreference).where(UserTopicPreference.topic_id == topic_id))
    db.commit()
    return result.rowcount > 0
