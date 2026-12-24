"""Request and response schemas for LeetCode submission synchronisation.

The extension retrieves submissions from LeetCode inside the user's logged-in tab and
sends the raw `submissionList` nodes here. Field names therefore match LeetCode's GraphQL
response; `app.integrations.leetcode.normalizer` maps them to internal names.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

MAX_SYNC_SUBMISSIONS = 10_000
# Largest PostgreSQL BIGINT (leetcode_submission_id column).
MAX_SUBMISSION_ID = 9_223_372_036_854_775_807

ShortText = Annotated[str, StringConstraints(max_length=64)]


class SyncMode(StrEnum):
    INCREMENTAL = "incremental"  # newest submissions down to the newest one already stored
    FULL = "full"  # the whole history LeetCode returns


class LeetCodeSubmissionIn(BaseModel):
    """One node of LeetCode's `submissionList.submissions`, as returned by GraphQL."""

    model_config = ConfigDict(extra="ignore")

    id: int = Field(ge=1, le=MAX_SUBMISSION_ID, description="LeetCode submission ID.")
    title: Annotated[str, StringConstraints(max_length=255)] = ""
    titleSlug: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255, pattern=r"^[a-z0-9-]+$")
    ]
    status: int = Field(ge=0, le=1000, description="LeetCode status code (10 = Accepted).")
    statusDisplay: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    lang: ShortText = ""
    langName: ShortText = ""
    # Unix seconds; LeetCode sends it as a string. Bounded to 2010-01-01 .. 2100-01-01.
    timestamp: int = Field(ge=1_262_304_000, le=4_102_444_800)
    runtime: ShortText | None = None
    memory: ShortText | None = None
    url: Annotated[str, StringConstraints(max_length=512)] | None = None

    @field_validator("id", "status", "timestamp", mode="before")
    @classmethod
    def _numeric_string(cls, value: object) -> object:
        # LeetCode returns these as strings ("1234567890"); accept digits only.
        if isinstance(value, str):
            if not value.isdigit():
                raise ValueError("must be a whole number")
            return int(value)
        return value


class SyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: SyncMode = Field(description="`incremental` or `full`.")
    complete: bool = Field(
        description="Must be true: the extension only sends a retrieval that reached its end."
    )
    pages_fetched: int = Field(ge=0, le=10_000, description="LeetCode pages read (for the report).")
    submissions: list[LeetCodeSubmissionIn] = Field(max_length=MAX_SYNC_SUBMISSIONS)

    @field_validator("complete")
    @classmethod
    def _must_be_complete(cls, complete: bool) -> bool:
        if not complete:
            raise ValueError("Incomplete retrievals are never imported; run the sync again")
        return complete


class NewlySolvedQuestion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    frontend_id: str
    title: str
    title_slug: str
    difficulty: str


class SyncResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str = Field(description="`success`, or `warning` when some submissions are unmapped.")
    mode: SyncMode
    total_retrieved: int = Field(description="Distinct submissions received from LeetCode.")
    new_submissions: int = Field(description="Inserted now.")
    duplicates_skipped: int = Field(description="Already stored; left unchanged.")
    unmapped_submissions: int = Field(
        description="New submissions whose problem is not in the catalogue (kept, not counted in progress)."
    )
    unmapped_slugs: list[str] = Field(description="Their problem slugs (at most 20).")
    newly_solved_questions: int
    newly_solved: list[NewlySolvedQuestion]
    total_submissions: int
    solved_questions: int
    message: str


class SyncStatus(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_submissions: int
    solved_questions: int
    latest_submission_at: datetime | None = Field(
        description="Newest stored submission; incremental sync reads LeetCode back to here."
    )
    latest_leetcode_submission_id: int | None
