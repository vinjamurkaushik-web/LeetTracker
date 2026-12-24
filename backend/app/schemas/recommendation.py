"""Request and response schemas for topics, weak-topic preferences and recommendations."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.recommendation import Priority, RecommendationMode
from app.schemas.common import MAX_DB_ID, FilterText, PaginationParams
from app.schemas.question import QuestionListItem

TopicId = Annotated[int, Field(ge=1, le=MAX_DB_ID)]
MAX_PREFERENCES = 50


def _no_duplicates(values: list[int]) -> list[int]:
    if len(set(values)) != len(values):
        raise ValueError("Each topic may appear only once")
    return values


# --- Topics -------------------------------------------------------------------------------


class TopicRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Topic ID, used by the preference and recommendation endpoints.")
    name: str
    slug: str


class TopicListItem(TopicRef):
    question_count: int = Field(description="Questions in the catalogue with this topic.")


class TopicsQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search: FilterText | None = Field(
        default=None, description="Case-insensitive text contained in the topic name."
    )


# --- Preferences --------------------------------------------------------------------------


class TopicPreferenceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic_id: TopicId
    priority: Priority = Field(description="`high`, `medium` or `low`.")


class TopicPreferencesUpdate(BaseModel):
    """The complete list of weak topics; topics left out are removed."""

    model_config = ConfigDict(extra="forbid")

    topics: list[TopicPreferenceIn] = Field(max_length=MAX_PREFERENCES)

    @field_validator("topics")
    @classmethod
    def _unique_topics(cls, topics: list[TopicPreferenceIn]) -> list[TopicPreferenceIn]:
        _no_duplicates([item.topic_id for item in topics])
        return topics


class TopicPreference(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    topic: TopicRef
    priority: Priority
    created_at: datetime
    updated_at: datetime


# --- Recommendations ----------------------------------------------------------------------


class TopicRecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic_ids: list[TopicId] = Field(
        min_length=1, max_length=2, description="One or two topic IDs from `GET /api/topics`."
    )

    @field_validator("topic_ids")
    @classmethod
    def _unique_ids(cls, topic_ids: list[int]) -> list[int]:
        return _no_duplicates(topic_ids)


class RecommendedQuestion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int = Field(description="1-based order within the batch.")
    reason: str | None = Field(description="Why this question was chosen, from real data.")
    topic: TopicRef | None = Field(description="The topic whose slot the question filled.")
    question: QuestionListItem = Field(
        description="Question with its *current* solved/attempted status."
    )


class BatchTopic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    topic: TopicRef
    priority: Priority | None = Field(description="Weakness mode only: priority at the time.")


class RecommendationBatchSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Batch ID.")
    mode: RecommendationMode
    created_at: datetime
    requested_count: int
    returned_count: int = Field(description="May be lower than requested; see `notes`.")
    solved_count: int = Field(description="Questions of this batch solved since, per the DB.")
    hard_eligible: bool = Field(description="Whether Hard questions were allowed.")
    repeat_relaxed: bool = Field(
        description="True when recently recommended questions had to be allowed again."
    )
    notes: list[str] = Field(description="Plain-language explanations for the batch.")
    topics: list[BatchTopic]


class RecommendationBatch(RecommendationBatchSummary):
    items: list[RecommendedQuestion]


class RecommendationHistoryQuery(PaginationParams):
    mode: RecommendationMode | None = Field(default=None, description="Only this mode.")


class LatestBatchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: RecommendationMode = Field(description="`topic`, `top` or `weakness`.")


class WeaknessProgress(BaseModel):
    """Difficulty progression state for the Weaknesses page."""

    hard_eligible: bool = Field(description="Whether the next Weakness batch may include Hard.")
    required_solved: int | None = Field(
        description="Solved questions from the previous batch needed to unlock Hard."
    )
    previous_batch: RecommendationBatchSummary | None = Field(
        description="The latest Weakness batch, or null if none was generated yet."
    )
    message: str = Field(description="Explanation suitable for display.")
