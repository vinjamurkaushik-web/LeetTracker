"""Unit tests for the pure recommendation logic in `app/recommendation/` (no database)."""

from datetime import datetime, timedelta, timezone

from app.recommendation.analysis import (
    TopCategory,
    TopicAssessment,
    TopicStats,
    classify_topic,
    hard_unlock_threshold,
    rank_topics_for_top,
    top_topic_order,
)
from app.recommendation.config import DEFAULT_CONFIG, RecommendationConfig
from app.recommendation.selection import Candidate, allocate_by_weight, select_questions

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)


def candidate(qid: int, difficulty: str = "Easy", topics=(1,), age: int | None = None) -> Candidate:
    return Candidate(qid, qid, difficulty, frozenset(topics), age)


def select(candidates, *, quotas=None, total=5, targets=None, window=3, order=None):
    quotas = quotas or {1: total}
    return select_questions(
        candidates,
        topic_order=order or list(quotas),
        quotas=quotas,
        total=total,
        difficulty_targets=targets or {"Easy": 2, "Medium": 3},
        repeat_window=window,
    )


# --- Topic allocation ---------------------------------------------------------------------


def test_priority_allocation_matches_the_documented_example() -> None:
    # DP High, Graphs High, Trees Medium -> 4, 4, 2.
    assert allocate_by_weight([(1, 3), (2, 3), (3, 2)], 10) == {1: 4, 2: 4, 3: 2}


def test_high_priority_gets_more_slots_than_low() -> None:
    quotas = allocate_by_weight([(1, 3), (2, 1)], 10)
    assert quotas[1] > quotas[2] and sum(quotas.values()) == 10


def test_every_topic_gets_a_slot_when_possible() -> None:
    weights = [(1, 3), (2, 3), (3, 3), (4, 3), (5, 1), (6, 1)]
    quotas = allocate_by_weight(weights, 10)
    assert sum(quotas.values()) == 10 and all(quotas[topic] >= 1 for topic, _ in weights)


def test_more_topics_than_slots_gives_the_first_topics_one_each() -> None:
    quotas = allocate_by_weight([(topic, 1) for topic in range(1, 13)], 10)
    assert sum(quotas.values()) == 10 and quotas[11] == quotas[12] == 0


# --- Selection ----------------------------------------------------------------------------


def test_multi_topic_question_is_used_once() -> None:
    pool = [candidate(1, topics=(1, 2)), candidate(2, topics=(1,)), candidate(3, topics=(2,))]
    picks = select(pool, quotas={1: 2, 2: 2}, total=4).picks
    ids = [pick.candidate.question_id for pick in picks]
    assert sorted(ids) == [1, 2, 3]


def test_questions_matching_both_topics_come_first() -> None:
    pool = [candidate(1, topics=(1,)), candidate(9, topics=(1, 2))]
    assert select(pool, quotas={1: 1, 2: 0}, total=1).picks[0].candidate.question_id == 9


def test_difficulty_mix_follows_targets_when_available() -> None:
    pool = [candidate(i, "Easy") for i in range(1, 6)] + [
        candidate(i, "Medium") for i in range(6, 11)
    ]
    picks = select(pool).picks
    assert sorted(p.candidate.difficulty for p in picks) == ["Easy"] * 2 + ["Medium"] * 3


def test_difficulty_mix_adapts_when_one_difficulty_is_missing() -> None:
    pool = [candidate(i, "Medium") for i in range(1, 9)]
    picks = select(pool).picks
    assert [p.candidate.difficulty for p in picks] == ["Medium"] * 5


def test_short_topic_slots_are_redistributed() -> None:
    pool = [candidate(1, topics=(1,))] + [candidate(i, topics=(2,)) for i in range(10, 20)]
    picks = select(pool, quotas={1: 3, 2: 2}, total=5).picks
    assert len(picks) == 5
    assert sum(p.topic_id == 1 for p in picks) == 1 and sum(p.topic_id == 2 for p in picks) == 4


def test_never_recommended_questions_are_preferred() -> None:
    pool = [candidate(1, age=5), candidate(2), candidate(3, age=4)]
    picks = select(pool, total=1).picks
    assert picks[0].candidate.question_id == 2


def test_recent_recommendations_are_skipped_without_relaxing() -> None:
    pool = [candidate(i, age=1) for i in range(1, 6)] + [candidate(i) for i in range(6, 11)]
    selection = select(pool)
    assert {p.candidate.question_id for p in selection.picks} == {6, 7, 8, 9, 10}
    assert not selection.repeat_relaxed and selection.repeat_window_used == 3


def test_old_recommendations_become_eligible_without_relaxing() -> None:
    pool = [candidate(i, age=4) for i in range(1, 6)]  # recommended 4 batches ago
    selection = select(pool)
    assert len(selection.picks) == 5 and not selection.repeat_relaxed


def test_repeat_avoidance_relaxes_gradually() -> None:
    # Ages 1 and 2 only: window 3 and 2 give nothing, window 1 allows the age-2 ones.
    pool = [candidate(i, age=2) for i in range(1, 6)] + [candidate(i, age=1) for i in range(6, 11)]
    selection = select(pool)
    assert selection.repeat_relaxed and selection.repeat_window_used == 1
    assert {p.candidate.question_id for p in selection.picks} == {1, 2, 3, 4, 5}


def test_no_relaxation_reported_when_it_would_not_help() -> None:
    selection = select([candidate(1), candidate(2)])
    assert len(selection.picks) == 2 and not selection.repeat_relaxed


def test_empty_pool_returns_nothing() -> None:
    assert select([]).picks == []


# --- Topic assessment ---------------------------------------------------------------------


def stats(attempted=0, solved=0, submissions=None, days_ago=1, topic_id=1, name="T") -> TopicStats:
    last = NOW - timedelta(days=days_ago) if attempted else None
    return TopicStats(topic_id, name, attempted, solved, submissions or attempted, last)


def test_low_exposure_is_not_classified_as_weakness() -> None:
    # Two attempts, none solved: not enough evidence, so not "demonstrated difficulty".
    assert classify_topic(stats(2, 0, 6), DEFAULT_CONFIG) is TopicAssessment.INSUFFICIENT_EXPOSURE
    assert classify_topic(stats(0, 0), DEFAULT_CONFIG) is TopicAssessment.INSUFFICIENT_EXPOSURE


def test_low_success_rate_with_enough_attempts_is_difficulty() -> None:
    assert classify_topic(stats(4, 2), DEFAULT_CONFIG) is TopicAssessment.DEMONSTRATED_DIFFICULTY


def test_repeated_struggle_is_difficulty() -> None:
    # 10 of 12 solved (83%), but 2 unsolved and 3.2 submissions per question.
    result = classify_topic(stats(12, 10, 38), DEFAULT_CONFIG)
    assert result is TopicAssessment.DEMONSTRATED_DIFFICULTY


def test_strong_and_unclassified() -> None:
    assert classify_topic(stats(10, 9, 15), DEFAULT_CONFIG) is TopicAssessment.STRONG
    assert classify_topic(stats(4, 3), DEFAULT_CONFIG) is TopicAssessment.UNCLASSIFIED


def test_thresholds_are_configurable() -> None:
    lenient = RecommendationConfig(min_attempted_to_assess=1)
    assert classify_topic(stats(2, 0), lenient) is TopicAssessment.DEMONSTRATED_DIFFICULTY


def test_hard_unlock_threshold() -> None:
    assert hard_unlock_threshold(10, DEFAULT_CONFIG) == 6
    assert hard_unlock_threshold(9, DEFAULT_CONFIG) == 6
    assert hard_unlock_threshold(5, DEFAULT_CONFIG) == 3


def test_top_ranking_orders_categories_and_caps_exploration() -> None:
    topics = {
        1: stats(4, 1, topic_id=1, name="Struggle"),
        2: stats(10, 10, 12, topic_id=2, name="Comfort"),  # strong and recent: skipped
        3: stats(10, 10, 12, days_ago=200, topic_id=3, name="Rusty"),  # strong but stale
        4: stats(4, 3, topic_id=4, name="Mixed"),
        5: stats(topic_id=5, name="Fresh"),
        6: stats(topic_id=6, name="Fresh2"),
        7: stats(topic_id=7, name="Tiny"),  # too few questions to explore
    }
    counts = {1: 50, 2: 50, 3: 50, 4: 50, 5: 400, 6: 300, 7: 3}
    ranked = rank_topics_for_top(topics, counts, NOW, DEFAULT_CONFIG)
    names = [r.stats.name for r in ranked]
    assert names == ["Struggle", "Mixed", "Rusty", "Fresh", "Fresh2"]
    assert ranked[0].category is TopCategory.DIFFICULTY
    assert ranked[3].category is TopCategory.EXPLORATION

    ordered = top_topic_order(ranked, size=3, exploration_slots=1)
    assert [r.stats.name for r in ordered[:3]] == ["Struggle", "Mixed", "Fresh"]


def test_top_order_lets_exploration_fill_when_history_is_empty() -> None:
    topics = {i: stats(topic_id=i, name=f"T{i}") for i in range(1, 8)}
    ranked = rank_topics_for_top(topics, {i: 100 for i in topics}, NOW, DEFAULT_CONFIG)
    assert len(top_topic_order(ranked, size=5, exploration_slots=1)) == 7
