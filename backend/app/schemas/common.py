"""Schemas shared by several resources: pagination, sorting, filter types and errors."""

from enum import StrEnum
from typing import Annotated, Generic, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from pydantic_core import PydanticCustomError

T = TypeVar("T")

MAX_PAGE_SIZE = 100
# Keeps `(page - 1) * limit` inside PostgreSQL's INTEGER range.
MAX_PAGE = 1_000_000
# Largest value of the INTEGER primary keys; bigger IDs are rejected with 422.
MAX_DB_ID = 2_147_483_647


class Difficulty(StrEnum):
    EASY = "Easy"
    MEDIUM = "Medium"
    HARD = "Hard"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


def _reject_nul(value: str) -> str:
    """PostgreSQL text cannot contain NUL, so report it as invalid input, not a 500."""
    if "\x00" in value:
        raise PydanticCustomError("invalid_characters", "String must not contain NUL characters")
    return value


# A trimmed, non-empty text filter.
FilterText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
    AfterValidator(_reject_nul),
]


class PaginationParams(BaseModel):
    """Query parameters accepted by every paginated endpoint.

    Endpoint-specific query models inherit from this. Unknown parameters are rejected so
    that a misspelled filter gives a 422 instead of silently returning unfiltered data.
    """

    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, le=MAX_PAGE, description="Page number, starting at 1.")
    limit: int = Field(
        default=20, ge=1, le=MAX_PAGE_SIZE, description=f"Items per page (max {MAX_PAGE_SIZE})."
    )


class Page(BaseModel, Generic[T]):
    """One page of results plus the metadata needed to render a pager."""

    model_config = ConfigDict(from_attributes=True)

    items: list[T]
    page: int = Field(description="Current page number.")
    limit: int = Field(description="Requested page size.")
    total: int = Field(description="Records matching the filters, across all pages.")
    total_pages: int = Field(description="Number of pages; 0 when nothing matches.")


class ErrorResponse(BaseModel):
    """Body of 404 and 503 responses. (422 uses FastAPI's standard validation format.)"""

    detail: str
