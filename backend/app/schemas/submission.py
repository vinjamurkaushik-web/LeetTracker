"""Query parameters and response schemas for submission history."""

from datetime import date, datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.common import MAX_DB_ID, FilterText, PaginationParams, SortOrder
from app.schemas.question import QuestionSummary


class SubmissionQuery(PaginationParams):
    """Filters, sorting and pagination for `GET /api/submissions`."""

    status: FilterText | None = Field(
        default=None,
        description=(
            "LeetCode status text, case-insensitive: `Accepted`, `Wrong Answer`, "
            "`Runtime Error`, `Time Limit Exceeded`, ... Unknown values return an empty page."
        ),
    )
    language: FilterText | None = Field(
        default=None,
        description=(
            "Language code or name, case-insensitive exact match (`cpp` or `C++`, which must "
            "be URL-encoded as `C%2B%2B`). `python` and `python3` are different languages."
        ),
    )
    question_id: int | None = Field(
        default=None, ge=1, le=MAX_DB_ID, description="Internal question ID."
    )
    question_slug: FilterText | None = Field(
        default=None,
        description="Question slug, e.g. `two-sum`. Also finds unmapped submissions.",
    )
    date_from: date | None = Field(
        default=None, description="First day to include (`YYYY-MM-DD`, UTC)."
    )
    date_to: date | None = Field(
        default=None, description="Last day to include, whole day (`YYYY-MM-DD`, UTC)."
    )
    order: SortOrder = Field(
        default=SortOrder.DESC, description="By submission time; `desc` is newest first."
    )

    @model_validator(mode="after")
    def _check_date_range(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise PydanticCustomError(
                "invalid_date_range", "date_from must not be later than date_to"
            )
        return self


class SubmissionListItem(BaseModel):
    """One submission attempt.

    Title and slug are stored on the submission itself, so they are present even when the
    question is missing from the catalogue (`question_id` is null).
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    leetcode_submission_id: int
    question_id: int | None = Field(description="Null for an unmapped submission.")
    question_title: str
    question_title_slug: str
    status: int = Field(description="LeetCode's numeric status code (10 = Accepted).")
    status_display: str
    lang: str
    lang_name: str
    submitted_at: datetime
    runtime: str | None = Field(description="As reported by LeetCode, e.g. `35 ms` or `N/A`.")
    memory: str | None = Field(description="As reported by LeetCode, e.g. `21.7 MB` or `N/A`.")
    url: str


class SubmissionDetail(SubmissionListItem):
    question: QuestionSummary | None = Field(description="Null for an unmapped submission.")
