"""Question ORM model representing the master LeetCode problem catalogue."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.question_topic import QuestionTopic
    from app.models.submission import Submission
    from app.models.topic import Topic
    from app.models.user_progress import UserProgress


class Question(Base):
    """Master LeetCode question metadata."""

    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    leetcode_id: Mapped[int] = mapped_column(Integer, unique=True, index=True, nullable=False)
    frontend_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    title_slug: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    url: Mapped[str] = mapped_column(String(512), nullable=False)
    is_paid_only: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    question_topics: Mapped[list["QuestionTopic"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
    )
    topics: Mapped[list["Topic"]] = relationship(
        secondary="question_topics",
        back_populates="questions",
        viewonly=True,
        order_by="Topic.name",
    )
    submissions: Mapped[list["Submission"]] = relationship(
        back_populates="question",
    )
    progress: Mapped["UserProgress | None"] = relationship(
        back_populates="question",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @property
    def is_solved(self) -> bool:
        """False when there is no progress row, i.e. the question was never attempted."""
        return self.progress is not None and self.progress.is_solved

    @property
    def is_attempted(self) -> bool:
        """True when at least one submission exists for this question."""
        return self.progress is not None and self.progress.attempts_count > 0
