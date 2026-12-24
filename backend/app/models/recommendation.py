"""Phase 5 ORM models: weak-topic preferences and recommendation history.

- `UserTopicPreference`: a topic the user wants to improve, with a priority.
- `RecommendationBatch`: one "Generate" click, in one of three modes.
- `RecommendationBatchTopic`: the topics a batch was generated for.
- `RecommendationItem`: one recommended question inside a batch.

The application is single-user, so none of these tables has a user column.
"""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.question import Question
    from app.models.topic import Topic


class Priority(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RecommendationMode(StrEnum):
    TOPIC = "topic"  # Home: "Choose your topics"
    TOP = "top"  # Home: "Top recommended questions"
    WEAKNESS = "weakness"  # Weaknesses page


def _in_list(column: str, enum: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(member.value) for member in enum)})"


class UserTopicPreference(Base):
    """A manually chosen weak topic. Deleting it never deletes the topic itself."""

    __tablename__ = "user_topic_preferences"
    __table_args__ = (CheckConstraint(_in_list("priority", Priority), name="priority_valid"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    topic: Mapped["Topic"] = relationship()


class RecommendationBatch(Base):
    """One generated set of recommendations."""

    __tablename__ = "recommendation_batches"
    __table_args__ = (
        CheckConstraint(_in_list("mode", RecommendationMode), name="mode_valid"),
        CheckConstraint("requested_count > 0", name="requested_count_positive"),
        CheckConstraint(
            "returned_count >= 0 AND returned_count <= requested_count",
            name="returned_count_valid",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    mode: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    requested_count: Mapped[int] = mapped_column(Integer, nullable=False)
    returned_count: Mapped[int] = mapped_column(Integer, nullable=False)
    # Whether Hard questions were allowed (only ever true in weakness mode).
    hard_eligible: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    # True when questions from recent batches had to be allowed again to fill the batch.
    repeat_relaxed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    # Plain-language explanations shown with the batch (shortfalls, relaxation, ...).
    notes: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)

    topics: Mapped[list["RecommendationBatchTopic"]] = relationship(
        back_populates="batch", cascade="all, delete-orphan", order_by="RecommendationBatchTopic.id"
    )
    items: Mapped[list["RecommendationItem"]] = relationship(
        back_populates="batch", cascade="all, delete-orphan", order_by="RecommendationItem.position"
    )

    @property
    def solved_count(self) -> int:
        """Items solved since, read live from user_progress (so future syncs count too).

        Load `items -> question -> progress` eagerly before using this on many batches.
        """
        return sum(1 for item in self.items if item.question.is_solved)


class RecommendationBatchTopic(Base):
    """A topic a batch was generated for, with its priority at that time (weakness mode)."""

    __tablename__ = "recommendation_batch_topics"
    __table_args__ = (
        UniqueConstraint(
            "batch_id", "topic_id", name="uq_recommendation_batch_topics_batch_id_topic_id"
        ),
        CheckConstraint(
            f"priority IS NULL OR {_in_list('priority', Priority)}", name="priority_valid"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("recommendation_batches.id", ondelete="CASCADE"), index=True, nullable=False
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True, nullable=False
    )
    priority: Mapped[str | None] = mapped_column(String(16), nullable=True)

    batch: Mapped[RecommendationBatch] = relationship(back_populates="topics")
    topic: Mapped["Topic"] = relationship()


class RecommendationItem(Base):
    """One recommended question. Its solved status is read live from user_progress."""

    __tablename__ = "recommendation_items"
    __table_args__ = (
        UniqueConstraint(
            "batch_id", "question_id", name="uq_recommendation_items_batch_id_question_id"
        ),
        CheckConstraint("position > 0", name="position_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("recommendation_batches.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    # The topic the question was chosen for (NULL if that topic is later deleted).
    topic_id: Mapped[int | None] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    batch: Mapped[RecommendationBatch] = relationship(back_populates="items")
    question: Mapped["Question"] = relationship()
    topic: Mapped["Topic | None"] = relationship()
