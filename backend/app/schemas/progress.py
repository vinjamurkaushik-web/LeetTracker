"""Query parameters and response schemas for progress and statistics."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Difficulty, FilterText, PaginationParams
from app.schemas.question import QuestionProgress, QuestionSummary


class ProgressQuery(PaginationParams):
    """Filters and pagination for `GET /api/progress`."""

    is_solved: bool | None = Field(
        default=None, description="`true`: solved. `false`: attempted but not solved."
    )
    difficulty: Difficulty | None = Field(default=None, description="Only this difficulty.")
    topic: FilterText | None = Field(
        default=None,
        description="Topic name or slug, case-insensitive. Unknown topics return an empty page.",
    )


class ProgressItem(QuestionProgress):
    question: QuestionSummary


class ProgressSummaryResponse(BaseModel):
    total_questions: int
    attempted_questions: int
    solved_questions: int = Field(description="Unique questions with an Accepted submission.")
    attempted_unsolved_questions: int
    unattempted_questions: int
    total_submissions: int = Field(description="All submissions, including unmapped ones.")
    accepted_submissions: int = Field(description="Accepted attempts, including repeats.")
    unmapped_submissions: int = Field(
        description=(
            "Submissions whose question is not in the catalogue; "
            "they do not count towards question totals."
        )
    )
    solved_easy: int
    solved_medium: int
    solved_hard: int


class ProgressBreakdown(BaseModel):
    """Counts of distinct questions within one group."""

    model_config = ConfigDict(from_attributes=True)

    total_questions: int
    attempted: int
    solved: int
    attempted_unsolved: int
    unattempted: int
    solved_percentage: float = Field(
        description="Solved / total questions in the group, 0-100, rounded to 2 decimals."
    )


class DifficultyProgress(ProgressBreakdown):
    difficulty: Difficulty


class TopicProgress(ProgressBreakdown):
    name: str
    slug: str
