"""Topic ORM model representing LeetCode problem topic tags."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.question import Question
    from app.models.question_topic import QuestionTopic


class Topic(Base):
    """LeetCode topic tag (e.g. Array, Dynamic Programming)."""

    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    slug: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    question_topics: Mapped[list["QuestionTopic"]] = relationship(
        back_populates="topic",
        cascade="all, delete-orphan",
    )
    questions: Mapped[list["Question"]] = relationship(
        secondary="question_topics",
        back_populates="topics",
        viewonly=True,
    )
