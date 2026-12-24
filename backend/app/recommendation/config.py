"""Every tunable number of the recommendation engine, in one place.

Change a default here, or pass a different `RecommendationConfig` to the service functions
(the tests do this) - nothing else in the engine hardcodes these values.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RecommendationConfig:
    # --- Batch sizes -------------------------------------------------------------------
    home_batch_size: int = 5  # "Choose your topics" and "Top recommended"
    weakness_batch_size: int = 10

    # --- Repeat avoidance --------------------------------------------------------------
    # A question recommended in one of the last N batches *of the same mode* is skipped.
    # If that leaves too few questions, N is lowered one step at a time (down to 0).
    repeat_window_batches: int = 3

    # --- Difficulty mix ----------------------------------------------------------------
    # Targets, not quotas: when a difficulty runs out, another one fills the slot.
    home_difficulty_targets: dict[str, int] = field(
        default_factory=lambda: {"Easy": 2, "Medium": 3}
    )
    weakness_difficulty_targets: dict[str, int] = field(
        default_factory=lambda: {"Easy": 4, "Medium": 6}
    )
    # Used instead once Hard is unlocked. Hard is allowed, never forced.
    weakness_difficulty_targets_with_hard: dict[str, int] = field(
        default_factory=lambda: {"Easy": 3, "Medium": 5, "Hard": 2}
    )
    # Hard unlocks when at least this share of the previous Weakness batch is solved
    # (6 of 10 with the defaults). Rounded up: a 9-question batch needs 0.6 * 9 = 5.4 -> 6.
    hard_unlock_ratio: float = 0.6

    # --- Weak-topic priorities ---------------------------------------------------------
    # Relative share of the 10 Weakness slots. High 3 : Medium 2 : Low 1 means two High
    # topics and one Medium topic get 4 + 4 + 2.
    priority_weights: dict[str, int] = field(
        default_factory=lambda: {"high": 3, "medium": 2, "low": 1}
    )

    # --- Topic assessment (Top recommended) --------------------------------------------
    # Fewer attempted questions than this = "insufficient exposure": we do not judge it.
    min_attempted_to_assess: int = 3
    # Demonstrated difficulty: success rate below this...
    difficulty_success_rate_below: float = 0.7
    # ...or several unsolved attempts combined with many submissions per question.
    difficulty_min_unsolved: int = 2
    difficulty_submissions_per_question: float = 3.0
    # Strong: enough exposure, a high success rate and few retries.
    strong_min_attempted: int = 5
    strong_success_rate_at_least: float = 0.85
    # A topic not practised for this many days counts as "not practised recently".
    stale_after_days: int = 60
    # How many of the 5 Top slots may go to low-exposure "exploration" topics, when
    # enough topics with real practice signals exist.
    top_exploration_slots: int = 1
    # Exploration topics need at least this many eligible questions (skips niche tags).
    exploration_min_candidates: int = 30


DEFAULT_CONFIG = RecommendationConfig()
