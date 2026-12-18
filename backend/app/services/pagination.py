"""Reusable database-side pagination."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.interfaces import ORMOption

from app.schemas.common import PaginationParams

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class PageResult(Generic[T]):
    items: Sequence[T]
    total: int
    page: int
    limit: int

    @property
    def total_pages(self) -> int:
        return (self.total + self.limit - 1) // self.limit


def paginate(
    db: Session,
    stmt: Select[tuple[T]],
    params: PaginationParams,
    *,
    order_by: Sequence[ColumnElement[Any]],
    options: Sequence[ORMOption] = (),
) -> PageResult[T]:
    """Count all rows matching `stmt`, then load only the requested page.

    `stmt` must already be filtered and must yield one row per entity. `order_by` must end
    in a unique column, otherwise rows could repeat or go missing between pages.
    """
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.options(*options)
        .order_by(*order_by)
        .limit(params.limit)
        .offset((params.page - 1) * params.limit)
    ).all()
    return PageResult(items=items, total=total, page=params.page, limit=params.limit)
