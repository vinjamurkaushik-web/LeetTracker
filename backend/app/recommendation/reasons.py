"""Plain-language explanations. Every sentence is built from real numbers in the database."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from app.recommendation.analysis import RankedTopic, TopCategory, TopicAssessment, TopicStats
from app.recommendation.config import RecommendationConfig
from app.recommendation.selection import Pick


def _date(value: datetime) -> str:
    return f"{value.day} {value:%b %Y}"


def _questions(count: int) -> str:
    return f"{count} question{'' if count == 1 else 's'}"


def _repeat_suffix(pick: Pick) -> str:
    if pick.candidate.recommended_age is None:
        return ""
    return " Recommended in an earlier batch and still unattempted."


def topic_mode_reason(pick: Pick, names: dict[int, str], selected: Sequence[int]) -> str:
    matched = [names[topic_id] for topic_id in selected if topic_id in pick.candidate.topic_ids]
    text = f"Covers both {matched[0]} and {matched[1]}." if len(matched) > 1 else f"Matches {matched[0]}."
    return text + _repeat_suffix(pick)


def top_mode_reason(pick: Pick, topic: RankedTopic, config: RecommendationConfig) -> str:
    stats = topic.stats
    name = stats.name
    if topic.category is TopCategory.DIFFICULTY:
        if stats.success_rate >= config.difficulty_success_rate_below:
            # Classified by repeated struggle rather than by a low success rate.
            text = (
                f"You needed {stats.submissions_per_question:.1f} submissions per question in "
                f"{name}, and {_questions(stats.attempted_unsolved)} there are still unsolved."
            )
        else:
            text = (
                f"You have a low success rate in {name}: {stats.solved} of "
                f"{stats.attempted} attempted questions solved."
            )
    elif topic.category is TopCategory.PRACTICE:
        if stats.attempted_unsolved:
            text = (
                f"You have {_questions(stats.attempted_unsolved)} attempted but not solved in "
                f"{name} ({stats.solved} of {stats.attempted} solved)."
            )
        else:
            text = (
                f"More {name} practice is useful: {stats.solved} of {stats.attempted} "
                "attempted questions solved."
            )
        if topic.stale and stats.last_practised:
            text += f" Last practised {_date(stats.last_practised)}."
    elif topic.category is TopCategory.STALE:
        assert stats.last_practised is not None
        text = f"You have not practised {name} since {_date(stats.last_practised)}."
    else:
        so_far = "none so far" if stats.attempted == 0 else f"{stats.attempted} so far"
        text = (
            f"You have attempted very few questions in {name} ({so_far}). "
            "Exploration pick: not enough practice yet to judge this topic."
        )
    return text + _repeat_suffix(pick)


def weakness_mode_reason(
    pick: Pick, name: str, priority: str, stats: TopicStats | None, assessment: TopicAssessment | None
) -> str:
    """Manual priority first; the automatic analysis is only added as supporting context."""
    text = f"{priority.capitalize()} priority weak topic: {name}."
    if stats is None or stats.attempted == 0:
        text += f" You have not attempted any {name} questions yet."
    elif assessment is TopicAssessment.DEMONSTRATED_DIFFICULTY:
        text += f" Your history agrees: {stats.solved} of {stats.attempted} attempted solved."
    elif assessment is TopicAssessment.INSUFFICIENT_EXPOSURE:
        text += f" Only {_questions(stats.attempted)} attempted in this topic so far."
    if pick.candidate.difficulty == "Hard":
        text += " Hard is unlocked by your previous Weakness batch."
    return text + _repeat_suffix(pick)


def relaxed_note(configured_window: int, used_window: int) -> str:
    if used_window == 0:
        return (
            "Not enough new questions were left, so some questions from your most recent "
            "batches are shown again (none of them is solved or attempted)."
        )
    return (
        f"Questions from your last {configured_window} batches were avoided at first; to fill "
        f"this batch only the last {used_window} could be avoided."
    )
