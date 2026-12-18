"""Query parameters and response schemas for the question catalogue."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Difficulty, FilterText, PaginationParams, SortOrder


class QuestionSortField(StrEnum):
    FRONTEND_ID = "frontend_id"
    TITLE = "title"
    DIFFICULTY = "difficulty"


class AttemptStatus(StrEnum):
    SOLVED = "solved"
    ATTEMPTED_UNSOLVED = "attempted_unsolved"
    UNATTEMPTED = "unattempted"


class QuestionQuery(PaginationParams):
    """Filters, sorting and pagination for `GET /api/questions`."""

    difficulty: Difficulty | None = Field(default=None, description="Only this difficulty.")
    topic: FilterText | None = Field(
        default=None,
        description=(
            "Topic name or slug, case-insensitive (`Hash Table` or `hash-table`). "
            "An unknown topic returns an empty page."
        ),
    )
    is_solved: bool | None = Field(
        default=None,
        description="`true`: solved. `false`: not solved, including never attempted.",
    )
    attempt_status: AttemptStatus | None = Field(
        default=None,
        description=(
            "`solved`, `attempted_unsolved` (submitted, never Accepted) or `unattempted` "
            "(no submissions). Can be combined with the other filters."
        ),
    )
    search: FilterText | None = Field(
        default=None, description="Case-insensitive text contained in the title."
    )
    sort_by: QuestionSortField = Field(
        default=QuestionSortField.FRONTEND_ID,
        description="`frontend_id` sorts numerically; `difficulty` sorts Easy, Medium, Hard.",
    )
    order: SortOrder = Field(default=SortOrder.ASC, description="Sort direction.")


class QuestionSubmissionsQuery(PaginationParams):
    """Pagination and ordering for `GET /api/questions/{question_id}/submissions`."""

    order: SortOrder = Field(
        default=SortOrder.DESC, description="By submission time; `desc` is newest first."
    )


class TopicTag(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    slug: str


class QuestionSummary(BaseModel):
    """Question identity and metadata, reused wherever a question is embedded."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Internal ID, used in this API's URLs.")
    frontend_id: str = Field(description="Problem number shown on leetcode.com.")
    title: str
    title_slug: str
    difficulty: str
    url: str
    is_paid_only: bool
    topics: list[TopicTag]


class QuestionListItem(QuestionSummary):
    is_solved: bool = Field(description="False when the question was never attempted.")
    is_attempted: bool = Field(description="True when there is at least one submission.")


class QuestionProgress(BaseModel):
    """Aggregated attempts for one question."""

    model_config = ConfigDict(from_attributes=True)

    is_solved: bool
    attempts_count: int
    accepted_count: int
    first_submission_at: datetime | None
    last_submission_at: datetime | None
    first_accepted_at: datetime | None
    last_accepted_at: datetime | None


class QuestionDetail(QuestionListItem):
    progress: QuestionProgress | None = Field(description="Null when never attempted.")
