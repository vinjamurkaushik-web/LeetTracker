"""Topic assessment: what the submission history says about each topic.

The key rule: **low exposure is not weakness**. A topic with only one or two attempted
questions is reported as "insufficient exposure" whatever the outcome, because there is
not enough evidence to judge it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from app.recommendation.config import RecommendationConfig


class TopicAssessment(StrEnum):
    INSUFFICIENT_EXPOSURE = "insufficient_exposure"  # too few attempts to judge
    DEMONSTRATED_DIFFICULTY = "demonstrated_difficulty"  # enough attempts, poor outcomes
    STRONG = "strong"  # enough attempts, consistently good outcomes
    UNCLASSIFIED = "unclassified"  # enough attempts, but mixed evidence


@dataclass(frozen=True)
class TopicStats:
    """Practice history of one topic, built from user_progress (one row per question)."""

    topic_id: int
    name: str
    attempted: int = 0  # questions with at least one submission
    solved: int = 0  # of those, questions with an Accepted submission
    submissions: int = 0  # all submissions on those questions
    last_practised: datetime | None = None

    @property
    def attempted_unsolved(self) -> int:
        return self.attempted - self.solved

    @property
    def success_rate(self) -> float:
        return self.solved / self.attempted if self.attempted else 0.0

    @property
    def submissions_per_question(self) -> float:
        return self.submissions / self.attempted if self.attempted else 0.0


def classify_topic(stats: TopicStats, config: RecommendationConfig) -> TopicAssessment:
    if stats.attempted < config.min_attempted_to_assess:
        return TopicAssessment.INSUFFICIENT_EXPOSURE
    low_success = stats.success_rate < config.difficulty_success_rate_below
    # Repeated struggle: several questions still unsolved and many retries per question.
    repeated_struggle = (
        stats.attempted_unsolved >= config.difficulty_min_unsolved
        and stats.submissions_per_question >= config.difficulty_submissions_per_question
    )
    if low_success or repeated_struggle:
        return TopicAssessment.DEMONSTRATED_DIFFICULTY
    if (
        stats.attempted >= config.strong_min_attempted
        and stats.success_rate >= config.strong_success_rate_at_least
        and stats.submissions_per_question < config.difficulty_submissions_per_question
    ):
        return TopicAssessment.STRONG
    return TopicAssessment.UNCLASSIFIED


def is_stale(stats: TopicStats, now: datetime, config: RecommendationConfig) -> bool:
    """Practised before, but not within `stale_after_days`."""
    return stats.last_practised is not None and now - stats.last_practised > timedelta(
        days=config.stale_after_days
    )


def hard_unlock_threshold(returned_count: int, config: RecommendationConfig) -> int:
    """Solved questions needed in the previous Weakness batch (6 for a batch of 10)."""
    return math.ceil(returned_count * config.hard_unlock_ratio - 1e-9)


# --- Top recommended: which topics deserve a slot -----------------------------------------


class TopCategory(StrEnum):
    DIFFICULTY = "difficulty"  # demonstrated difficulty
    PRACTICE = "practice"  # mixed evidence: more practice is useful
    STALE = "stale"  # strong, but not practised recently
    EXPLORATION = "exploration"  # low exposure: explore it, but it is not called weak


@dataclass(frozen=True)
class RankedTopic:
    stats: TopicStats
    assessment: TopicAssessment
    category: TopCategory
    stale: bool


def rank_topics_for_top(
    stats_by_topic: dict[int, TopicStats],
    candidate_counts: dict[int, int],
    now: datetime,
    config: RecommendationConfig,
) -> list[RankedTopic]:
    """Order topics for "Top recommended", most useful first.

    Topics with no eligible question are skipped. Strong topics practised recently are
    skipped. Low-exposure topics are put last, as exploration, and are capped later by
    `top_exploration_slots`.
    """
    groups: dict[TopCategory, list[RankedTopic]] = {category: [] for category in TopCategory}
    for topic_id, stats in stats_by_topic.items():
        if candidate_counts.get(topic_id, 0) == 0:
            continue
        assessment = classify_topic(stats, config)
        stale = is_stale(stats, now, config)
        if assessment is TopicAssessment.DEMONSTRATED_DIFFICULTY:
            category = TopCategory.DIFFICULTY
        elif assessment is TopicAssessment.UNCLASSIFIED:
            category = TopCategory.PRACTICE
        elif assessment is TopicAssessment.STRONG:
            if not stale:
                continue  # strong and recent: no need to push it
            category = TopCategory.STALE
        else:
            if candidate_counts[topic_id] < config.exploration_min_candidates:
                continue
            category = TopCategory.EXPLORATION
        groups[category].append(RankedTopic(stats, assessment, category, stale))

    never = datetime.min.replace(tzinfo=now.tzinfo)

    def last(item: RankedTopic) -> datetime:
        return item.stats.last_practised or never

    # Simple, explainable orderings inside each group (ties broken by name).
    groups[TopCategory.DIFFICULTY].sort(
        key=lambda r: (r.stats.success_rate, -r.stats.submissions_per_question, r.stats.name)
    )
    groups[TopCategory.PRACTICE].sort(
        key=lambda r: (r.stats.success_rate, -r.stats.attempted_unsolved, last(r), r.stats.name)
    )
    groups[TopCategory.STALE].sort(key=lambda r: (last(r), r.stats.name))
    # Exploration: topics with an unsolved attempt first, then the biggest topics.
    groups[TopCategory.EXPLORATION].sort(
        key=lambda r: (
            -r.stats.attempted_unsolved,
            -candidate_counts[r.stats.topic_id],
            r.stats.name,
        )
    )
    return [item for category in TopCategory for item in groups[category]]


def top_topic_order(ranked: list[RankedTopic], size: int, exploration_slots: int) -> list[RankedTopic]:
    """Reserve up to `exploration_slots` of the first `size` places for exploration topics.

    Example with size 5 and 1 slot: four practice-signal topics, one exploration topic, then
    everything else as fallback when a topic runs out of questions.
    """
    signal = [r for r in ranked if r.category is not TopCategory.EXPLORATION]
    explore = [r for r in ranked if r.category is TopCategory.EXPLORATION]
    keep = max(size - exploration_slots, 0)
    head = signal[:keep] + explore[:exploration_slots]
    # Fewer signal topics than `keep`: let exploration fill the gap.
    head += explore[exploration_slots : exploration_slots + size - len(head)]
    rest = [r for r in ranked if r not in head]
    return head + rest
