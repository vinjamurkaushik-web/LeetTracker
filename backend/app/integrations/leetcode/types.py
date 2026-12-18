"""Normalized domain types produced by LeetCode data sources.

Keeping these dataclasses inside `app/integrations/leetcode/` ensures LeetCode's
raw GraphQL field names never leak into services or SQLAlchemy models.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class NormalizedTopic:
    """Normalized representation of a LeetCode topic tag."""

    name: str
    slug: str


@dataclass(frozen=True, slots=True)
class NormalizedQuestion:
    """Normalized representation of a LeetCode problem catalogue entry."""

    leetcode_id: int
    frontend_id: str
    title: str
    title_slug: str
    difficulty: str
    url: str
    is_paid_only: bool
    topics: tuple[NormalizedTopic, ...]


@dataclass(frozen=True, slots=True)
class NormalizedSubmission:
    """Normalized representation of a single LeetCode submission attempt."""

    leetcode_submission_id: int
    question_title: str
    question_title_slug: str
    status: int
    status_display: str
    lang: str
    lang_name: str
    submitted_at: datetime
    runtime: str | None
    memory: str | None
    url: str
