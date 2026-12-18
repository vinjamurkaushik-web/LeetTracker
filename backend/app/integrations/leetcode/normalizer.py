"""Normalizers that convert raw LeetCode GraphQL payloads into domain dataclasses."""

from datetime import datetime, timezone
from typing import Any

from app.integrations.leetcode.types import (
    NormalizedQuestion,
    NormalizedSubmission,
    NormalizedTopic,
)

_DIFFICULTY_MAP = {
    "EASY": "Easy",
    "MEDIUM": "Medium",
    "HARD": "Hard",
}


def normalize_difficulty(raw_difficulty: str | None) -> str:
    """Normalize difficulty strings (e.g. 'EASY' or 'Easy') into Title Case."""
    if not raw_difficulty:
        return "Unknown"
    cleaned = raw_difficulty.strip()
    return _DIFFICULTY_MAP.get(cleaned.upper(), cleaned.title())


def normalize_timestamp(raw_timestamp: str | int) -> datetime:
    """Convert a Unix epoch timestamp (seconds) into a UTC-aware datetime."""
    return datetime.fromtimestamp(int(raw_timestamp), tz=timezone.utc)


def normalize_question_url(title_slug: str) -> str:
    """Build a canonical LeetCode problem URL from its title slug."""
    return f"https://leetcode.com/problems/{title_slug}/"


def normalize_submission_url(raw_url: str | None, submission_id: int) -> str:
    """Build a canonical LeetCode submission URL."""
    if raw_url:
        trimmed = raw_url.strip()
        if trimmed.startswith("http://") or trimmed.startswith("https://"):
            return trimmed
        if trimmed.startswith("/"):
            return f"https://leetcode.com{trimmed}"
    return f"https://leetcode.com/submissions/detail/{submission_id}/"


def normalize_question(raw: dict[str, Any]) -> NormalizedQuestion:
    """Normalize a raw question node from `problemsetQuestionListV2` or `questionList`."""
    raw_id = raw.get("id") if raw.get("id") is not None else raw.get("questionId")
    if raw_id is None:
        raise ValueError(f"Question payload missing id/questionId: {raw}")

    title_slug = str(raw["titleSlug"]).strip()
    frontend_id = str(raw.get("questionFrontendId") or raw_id).strip()
    is_paid = bool(raw.get("paidOnly") if "paidOnly" in raw else raw.get("isPaidOnly", False))

    seen_topic_slugs: set[str] = set()
    topics: list[NormalizedTopic] = []
    for tag in raw.get("topicTags") or []:
        slug = str(tag.get("slug") or "").strip()
        name = str(tag.get("name") or slug).strip()
        if slug and slug not in seen_topic_slugs:
            seen_topic_slugs.add(slug)
            topics.append(NormalizedTopic(name=name, slug=slug))

    return NormalizedQuestion(
        leetcode_id=int(raw_id),
        frontend_id=frontend_id,
        title=str(raw["title"]).strip(),
        title_slug=title_slug,
        difficulty=normalize_difficulty(raw.get("difficulty")),
        url=normalize_question_url(title_slug),
        is_paid_only=is_paid,
        topics=tuple(topics),
    )


def normalize_submission(raw: dict[str, Any]) -> NormalizedSubmission:
    """Normalize a raw submission node from LeetCode's `submissionList` query."""
    sub_id = int(raw["id"])
    runtime = raw.get("runtime")
    memory = raw.get("memory")
    lang = str(raw.get("lang") or "").strip()
    lang_name = str(raw.get("langName") or lang).strip()

    return NormalizedSubmission(
        leetcode_submission_id=sub_id,
        question_title=str(raw.get("title") or "").strip(),
        question_title_slug=str(raw["titleSlug"]).strip(),
        status=int(raw["status"]),
        status_display=str(raw["statusDisplay"]).strip(),
        lang=lang,
        lang_name=lang_name,
        submitted_at=normalize_timestamp(raw["timestamp"]),
        runtime=str(runtime).strip() if runtime is not None else None,
        memory=str(memory).strip() if memory is not None else None,
        url=normalize_submission_url(raw.get("url"), sub_id),
    )
