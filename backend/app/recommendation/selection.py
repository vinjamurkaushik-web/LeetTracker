"""Choosing questions from an already-filtered candidate pool.

The database has already removed everything that may never be recommended (solved,
attempted-but-unsolved, paid-only, wrong difficulty, wrong topic). This module decides
*which* of the remaining questions to show, in three steps:

1. Topic allocation: how many slots each topic gets (`allocate_by_weight`).
2. Filling the slots topic by topic, keeping the difficulty mix close to a target and
   preferring never-recommended questions (`_fill`).
3. Repeat avoidance: questions from the last N batches are skipped; if that leaves the batch
   short, N is lowered one step at a time (`select_questions`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    question_id: int
    number: int  # LeetCode problem number, used as a stable tie-breaker
    difficulty: str
    # The topics of interest this question belongs to (a subset of the requested topics).
    topic_ids: frozenset[int]
    # Batches of this mode since it was last recommended: 1 = the latest batch.
    # None = never recommended in this mode.
    recommended_age: int | None = None


@dataclass(frozen=True)
class Pick:
    candidate: Candidate
    topic_id: int  # the topic whose slot it filled


@dataclass(frozen=True)
class Selection:
    picks: list[Pick]
    repeat_window_used: int
    repeat_relaxed: bool


def allocate_by_weight(weights: Sequence[tuple[int, int]], total: int) -> dict[int, int]:
    """Split `total` slots between topics in proportion to their weights.

    `weights` is an ordered list of (topic_id, weight); earlier topics win ties. Uses the
    largest-remainder method, then makes sure every topic gets at least one slot when there
    are enough slots. Example: weights 3, 3, 2 and 10 slots -> 4, 4, 2.
    """
    if not weights or total <= 0:
        return {}
    weight_sum = sum(weight for _, weight in weights)
    exact = [(topic_id, total * weight / weight_sum) for topic_id, weight in weights]
    quotas = {topic_id: int(share) for topic_id, share in exact}
    leftover = total - sum(quotas.values())
    # Stable sort keeps the input order for equal remainders.
    by_remainder = sorted(exact, key=lambda item: item[1] - int(item[1]), reverse=True)
    for topic_id, _ in by_remainder[:leftover]:
        quotas[topic_id] += 1

    # Every topic represented when possible: take a slot from the biggest quota.
    for topic_id, _ in weights[:total]:
        if quotas[topic_id] == 0:
            donor = max(quotas, key=lambda key: quotas[key])
            quotas[donor] -= 1
            quotas[topic_id] = 1
    return quotas


def _rank(candidate: Candidate) -> tuple[int, int, int, int, int]:
    """Smaller is better: never recommended first, then the longest ago, then questions that
    match more of the requested topics, then the lowest problem number."""
    never = candidate.recommended_age is None
    return (
        0 if never else 1,
        0 if never else -candidate.recommended_age,  # type: ignore[operator]
        -len(candidate.topic_ids),
        candidate.number,
        candidate.question_id,
    )


def _fill(
    pool: Sequence[Candidate],
    topic_order: Sequence[int],
    quotas: dict[int, int],
    total: int,
    difficulty_targets: dict[str, int],
) -> list[Pick]:
    by_topic: dict[int, list[Candidate]] = {topic_id: [] for topic_id in topic_order}
    for candidate in sorted(pool, key=_rank):
        for topic_id in candidate.topic_ids:
            if topic_id in by_topic:
                by_topic[topic_id].append(candidate)

    taken: set[int] = set()  # question ids: a multi-topic question is used at most once
    picks: list[Pick] = []
    remaining_quota = dict(quotas)
    remaining_difficulty = dict(difficulty_targets)
    exhausted: set[int] = set()

    def best_for(topic_id: int) -> Candidate | None:
        options = [c for c in by_topic[topic_id] if c.question_id not in taken]
        if not options:
            return None
        # Freshness beats the difficulty mix: stay within the best repeat tier available.
        best_tier = _rank(options[0])[0]
        options = [c for c in options if _rank(c)[0] == best_tier]
        # Prefer the difficulty that is furthest from its target.
        wanted = sorted(
            (d for d, left in remaining_difficulty.items() if left > 0),
            key=lambda d: -remaining_difficulty[d],
        )
        for difficulty in wanted:
            for option in options:
                if option.difficulty == difficulty:
                    return option
        return options[0]  # targets met or unavailable: any allowed difficulty

    def take(candidate: Candidate, topic_id: int) -> None:
        taken.add(candidate.question_id)
        picks.append(Pick(candidate, topic_id))
        if remaining_difficulty.get(candidate.difficulty, 0) > 0:
            remaining_difficulty[candidate.difficulty] -= 1

    # Round 1: one question per topic per pass, while the topic still has quota.
    # Round 2 (redistribution): topics that ran short leave free slots; the other topics,
    # in priority order, take them.
    for use_quota in (True, False):
        while len(picks) < total:
            progress = False
            for topic_id in topic_order:
                if len(picks) >= total:
                    break
                if topic_id in exhausted or (use_quota and remaining_quota.get(topic_id, 0) <= 0):
                    continue
                candidate = best_for(topic_id)
                if candidate is None:
                    exhausted.add(topic_id)
                    continue
                take(candidate, topic_id)
                remaining_quota[topic_id] = remaining_quota.get(topic_id, 0) - 1
                progress = True
            if not progress:
                break
    return picks


def select_questions(
    candidates: Sequence[Candidate],
    *,
    topic_order: Sequence[int],
    quotas: dict[int, int],
    total: int,
    difficulty_targets: dict[str, int],
    repeat_window: int,
) -> Selection:
    """Pick up to `total` questions, relaxing repeat avoidance only when it is needed."""
    best: Selection | None = None
    for window in range(repeat_window, -1, -1):
        # Recommended within the last `window` batches -> skipped at this step.
        pool = [
            c for c in candidates if c.recommended_age is None or c.recommended_age > window
        ]
        picks = _fill(pool, topic_order, quotas, total, difficulty_targets)
        if best is None or len(picks) > len(best.picks):
            best = Selection(picks, window, window < repeat_window)
        if len(picks) >= total:
            break
    assert best is not None
    return best
