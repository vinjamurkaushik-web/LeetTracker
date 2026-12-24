"""Read queries for the question catalogue."""

from __future__ import annotations

from typing import Any

from sqlalchemy import ColumnElement, and_, case, func, or_, select
from sqlalchemy.orm import Session, contains_eager, joinedload, selectinload

from app.models.question import Question
from app.models.topic import Topic
from app.models.user_progress import UserProgress
from app.schemas.common import Difficulty, SortOrder
from app.schemas.question import AttemptStatus, QuestionQuery, QuestionSortField
from app.services.pagination import PageResult, paginate


def question_has_topic(topic: str) -> ColumnElement[bool]:
    """EXISTS condition matching a topic name or slug, ignoring case.

    EXISTS (rather than a join) never duplicates a question that has several topics.
    """
    wanted = topic.lower()
    return Question.topics.any(or_(Topic.slug == wanted, func.lower(Topic.name) == wanted))


def attempt_status_condition(status: AttemptStatus) -> ColumnElement[bool]:
    """Condition on the outer-joined UserProgress row (NULL when never attempted).

    Shared with the recommendation service so both use the same definitions.
    """
    attempted = func.coalesce(UserProgress.attempts_count, 0) > 0
    solved = func.coalesce(UserProgress.is_solved, False).is_(True)
    if status is AttemptStatus.SOLVED:
        return solved
    if status is AttemptStatus.ATTEMPTED_UNSOLVED:
        return and_(attempted, ~solved)
    return ~attempted


def _sort_columns(sort_by: QuestionSortField) -> list[Any]:
    # frontend_id is text; length first gives numeric order ("2" before "10") without a
    # cast that would fail on a non-numeric ID.
    by_number = [func.length(Question.frontend_id), Question.frontend_id]
    if sort_by is QuestionSortField.TITLE:
        return [func.lower(Question.title)]
    if sort_by is QuestionSortField.DIFFICULTY:
        rank = case(
            {level.value: position for position, level in enumerate(Difficulty)},
            value=Question.difficulty,
            else_=len(Difficulty),
        )
        return [rank, *by_number]
    return by_number


def list_questions(db: Session, query: QuestionQuery) -> PageResult[Question]:
    """Return one page of questions with topics and progress loaded."""
    # Outer join: most questions have no UserProgress row and count as unsolved.
    stmt = select(Question).outerjoin(Question.progress)
    if query.difficulty is not None:
        stmt = stmt.where(Question.difficulty == query.difficulty.value)
    if query.topic is not None:
        stmt = stmt.where(question_has_topic(query.topic))
    if query.is_solved is not None:
        stmt = stmt.where(func.coalesce(UserProgress.is_solved, False).is_(query.is_solved))
    if query.attempt_status is not None:
        stmt = stmt.where(attempt_status_condition(query.attempt_status))
    if query.search is not None:
        stmt = stmt.where(Question.title.icontains(query.search, autoescape=True))

    columns = [*_sort_columns(query.sort_by), Question.id]
    descending = query.order is SortOrder.DESC
    return paginate(
        db,
        stmt,
        query,
        order_by=[c.desc() if descending else c.asc() for c in columns],
        options=[contains_eager(Question.progress), selectinload(Question.topics)],
    )


def get_question(db: Session, question_id: int) -> Question | None:
    """Return one question with topics and progress loaded, or None."""
    return db.scalar(
        select(Question)
        .where(Question.id == question_id)
        .options(joinedload(Question.progress), selectinload(Question.topics))
    )


def question_exists(db: Session, question_id: int) -> bool:
    return db.scalar(select(Question.id).where(Question.id == question_id)) is not None
