"""Interface for any component that supplies LeetCode data to the backend.

Services depend on this Protocol, not on a concrete implementation.
"""

from collections.abc import Iterable
from datetime import datetime
from typing import Protocol

from app.integrations.leetcode.types import NormalizedQuestion, NormalizedSubmission


class LeetCodeSource(Protocol):
    """Protocol implemented by LeetCode data providers."""

    def fetch_questions(self) -> Iterable[NormalizedQuestion]:
        """Return normalized question catalogue entries."""
        ...

    def fetch_submissions(self, since: datetime | None = None) -> Iterable[NormalizedSubmission]:
        """Return normalized submissions (optionally filtered to those after `since`)."""
        ...
