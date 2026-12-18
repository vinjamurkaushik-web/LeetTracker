"""Submission ORM model storing every individual LeetCode submission attempt."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.question import Question


class Submission(Base):
    """Individual submission attempt (Accepted and non-Accepted alike)."""

    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    leetcode_submission_id: Mapped[int] = mapped_column(
        BigInteger, unique=True, index=True, nullable=False
    )
    question_id: Mapped[int | None] = mapped_column(
        ForeignKey("questions.id", ondelete="SET NULL"), index=True, nullable=True
    )
    question_title: Mapped[str] = mapped_column(String(255), nullable=False)
    question_title_slug: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    status: Mapped[int] = mapped_column(Integer, nullable=False)
    status_display: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    lang: Mapped[str] = mapped_column(String(64), nullable=False)
    lang_name: Mapped[str] = mapped_column(String(64), nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )
    runtime: Mapped[str | None] = mapped_column(String(64), nullable=True)
    memory: Mapped[str | None] = mapped_column(String(64), nullable=True)
    url: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    question: Mapped["Question | None"] = relationship(back_populates="submissions")
