"""Builders for normalized LeetCode records used by several test modules."""

from __future__ import annotations

from datetime import datetime, timezone

from app.integrations.leetcode.types import (
    NormalizedQuestion,
    NormalizedSubmission,
    NormalizedTopic,
)


def make_question(
    leetcode_id: int,
    slug: str,
    title: str,
    difficulty: str = "Easy",
    topics: tuple[tuple[str, str], ...] = (("Array", "array"),),
    *,
    is_paid_only: bool = False,
) -> NormalizedQuestion:
    return NormalizedQuestion(
        leetcode_id=leetcode_id,
        frontend_id=str(leetcode_id),
        title=title,
        title_slug=slug,
        difficulty=difficulty,
        url=f"https://leetcode.com/problems/{slug}/",
        is_paid_only=is_paid_only,
        topics=tuple(NormalizedTopic(name=n, slug=s) for n, s in topics),
    )


def make_submission(
    sub_id: int,
    slug: str,
    title: str,
    status_display: str,
    ts_iso: str,
    *,
    status_code: int | None = None,
    lang: str = "python3",
    lang_name: str = "Python3",
) -> NormalizedSubmission:
    code = status_code if status_code is not None else (10 if status_display == "Accepted" else 11)
    dt = datetime.fromisoformat(ts_iso).astimezone(timezone.utc)
    return NormalizedSubmission(
        leetcode_submission_id=sub_id,
        question_title=title,
        question_title_slug=slug,
        status=code,
        status_display=status_display,
        lang=lang,
        lang_name=lang_name,
        submitted_at=dt,
        runtime="12 ms" if status_display == "Accepted" else "N/A",
        memory="18.2 MB" if status_display == "Accepted" else "N/A",
        url=f"https://leetcode.com/submissions/detail/{sub_id}/",
    )
