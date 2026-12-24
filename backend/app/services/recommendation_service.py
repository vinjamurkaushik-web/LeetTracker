"""Recommendation service: loads data from PostgreSQL, runs the engine, stores history.

Division of work:
- PostgreSQL filters candidates (never solved, never attempted, free, allowed difficulty,
  requested topics), so the full catalogue is never loaded into memory.
- `app.recommendation` ranks and allocates in plain Python.
- Every generated batch and its questions are saved, which powers repeat avoidance,
  the history endpoints and Hard unlocking.

Solved/attempted status always comes from `user_progress` at request time. Once Phase 6
synchronisation updates that table, every rule here follows automatically.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.question import Question
from app.models.question_topic import QuestionTopic
from app.models.recommendation import (
    RecommendationBatch,
    RecommendationBatchTopic,
    RecommendationItem,
    RecommendationMode,
)
from app.models.topic import Topic
from app.models.user_progress import UserProgress
from app.recommendation import reasons
from app.recommendation.analysis import (
    RankedTopic,
    TopicAssessment,
    TopicStats,
    classify_topic,
    hard_unlock_threshold,
    rank_topics_for_top,
    top_topic_order,
)
from app.recommendation.config import DEFAULT_CONFIG, RecommendationConfig
from app.recommendation.selection import (
    Candidate,
    Pick,
    Selection,
    allocate_by_weight,
    select_questions,
)
from app.schemas.question import AttemptStatus
from app.services import preference_service
from app.schemas.recommendation import RecommendationHistoryQuery
from app.services.pagination import PageResult, paginate
from app.services.question_service import attempt_status_condition
from app.services.topic_service import ensure_topics_exist, topic_names


class NoWeakTopicsError(Exception):
    """Weakness recommendations need at least one saved weak topic."""


# Everything the batch responses need, loaded in a fixed number of queries (no N+1).
_BATCH_LOAD = (
    selectinload(RecommendationBatch.topics).joinedload(RecommendationBatchTopic.topic),
    selectinload(RecommendationBatch.items).options(
        joinedload(RecommendationItem.topic),
        joinedload(RecommendationItem.question).options(
            joinedload(Question.progress), selectinload(Question.topics)
        ),
    ),
)


# --- Database helpers ---------------------------------------------------------------------


def _eligible_conditions(difficulties: Sequence[str]) -> list[ColumnElement[bool]]:
    """Rules that are never relaxed. Needs UserProgress outer-joined to Question.

    Unattempted excludes both solved and attempted-but-unsolved questions. Paid-only
    questions are excluded because they cannot be opened without a subscription.
    """
    return [
        Question.is_paid_only.is_(False),
        Question.difficulty.in_(difficulties),
        attempt_status_condition(AttemptStatus.UNATTEMPTED),
    ]


def _problem_number(frontend_id: str) -> int:
    return int(frontend_id) if frontend_id.isdigit() else 10**9


def _recommendation_ages(db: Session, mode: RecommendationMode) -> dict[int, int]:
    """question_id -> batches of `mode` since it was last recommended (1 = latest batch)."""
    batch_ids = db.scalars(
        select(RecommendationBatch.id)
        .where(RecommendationBatch.mode == mode.value)
        .order_by(RecommendationBatch.id.desc())
    ).all()
    age_of_batch = {batch_id: age for age, batch_id in enumerate(batch_ids, start=1)}
    rows = db.execute(
        select(RecommendationItem.question_id, func.max(RecommendationItem.batch_id))
        .join(RecommendationItem.batch)
        .where(RecommendationBatch.mode == mode.value)
        .group_by(RecommendationItem.question_id)
    ).all()
    return {question_id: age_of_batch[batch_id] for question_id, batch_id in rows}


def _load_candidates(
    db: Session,
    topic_ids: Sequence[int],
    difficulties: Sequence[str],
    ages: dict[int, int],
) -> list[Candidate]:
    """Eligible questions in `topic_ids`. One row per (question, topic), merged here."""
    if not topic_ids:
        return []
    rows = db.execute(
        select(Question.id, Question.frontend_id, Question.difficulty, QuestionTopic.topic_id)
        .join(QuestionTopic, QuestionTopic.question_id == Question.id)
        .outerjoin(UserProgress, UserProgress.question_id == Question.id)
        .where(QuestionTopic.topic_id.in_(topic_ids), *_eligible_conditions(difficulties))
    ).all()
    merged: dict[int, tuple[str, str, set[int]]] = {}
    for question_id, frontend_id, difficulty, topic_id in rows:
        merged.setdefault(question_id, (frontend_id, difficulty, set()))[2].add(topic_id)
    return [
        Candidate(
            question_id=question_id,
            number=_problem_number(frontend_id),
            difficulty=difficulty,
            topic_ids=frozenset(topics),
            recommended_age=ages.get(question_id),
        )
        for question_id, (frontend_id, difficulty, topics) in merged.items()
    ]


def _candidate_counts(db: Session, difficulties: Sequence[str]) -> dict[int, int]:
    """topic_id -> number of eligible questions (one aggregate query)."""
    rows = db.execute(
        select(QuestionTopic.topic_id, func.count())
        .select_from(Question)
        .join(QuestionTopic, QuestionTopic.question_id == Question.id)
        .outerjoin(UserProgress, UserProgress.question_id == Question.id)
        .where(*_eligible_conditions(difficulties))
        .group_by(QuestionTopic.topic_id)
    ).all()
    return dict(rows)


def topic_stats(db: Session, topic_ids: Sequence[int] | None = None) -> dict[int, TopicStats]:
    """Practice history per topic (only topics with at least one attempted question).

    A question with several topics counts once in each of them.
    """
    stmt = (
        select(
            QuestionTopic.topic_id,
            Topic.name,
            func.count(UserProgress.id),
            func.count(UserProgress.id).filter(UserProgress.is_solved.is_(True)),
            func.sum(UserProgress.attempts_count),
            func.max(UserProgress.last_submission_at),
        )
        .join(UserProgress, UserProgress.question_id == QuestionTopic.question_id)
        .join(Topic, Topic.id == QuestionTopic.topic_id)
        .where(UserProgress.attempts_count > 0)
        .group_by(QuestionTopic.topic_id, Topic.name)
    )
    if topic_ids is not None:
        stmt = stmt.where(QuestionTopic.topic_id.in_(topic_ids))
    return {
        row[0]: TopicStats(row[0], row[1], row[2], row[3], int(row[4] or 0), row[5])
        for row in db.execute(stmt).all()
    }


def _save_batch(
    db: Session,
    *,
    mode: RecommendationMode,
    requested: int,
    selection: Selection,
    reason_for: Callable[[Pick], str],
    batch_topics: Sequence[tuple[int, str | None]],
    notes: list[str],
    hard_eligible: bool = False,
) -> RecommendationBatch:
    batch = RecommendationBatch(
        mode=mode.value,
        requested_count=requested,
        returned_count=len(selection.picks),
        hard_eligible=hard_eligible,
        repeat_relaxed=selection.repeat_relaxed,
        notes=notes,
        topics=[
            RecommendationBatchTopic(topic_id=topic_id, priority=priority)
            for topic_id, priority in batch_topics
        ],
        items=[
            RecommendationItem(
                question_id=pick.candidate.question_id,
                topic_id=pick.topic_id,
                position=position,
                reason=reason_for(pick),
            )
            for position, pick in enumerate(selection.picks, start=1)
        ],
    )
    db.add(batch)
    db.commit()
    loaded = get_batch(db, batch.id)
    assert loaded is not None
    return loaded


def _common_notes(selection: Selection, requested: int, config: RecommendationConfig, pool: str) -> list[str]:
    notes = []
    if selection.repeat_relaxed:
        notes.append(reasons.relaxed_note(config.repeat_window_batches, selection.repeat_window_used))
    returned = len(selection.picks)
    if returned < requested:
        if returned == 0:
            notes.append(f"No questions could be recommended: {pool} has no unattempted, free question left.")
        else:
            notes.append(
                f"Only {returned} of {requested} questions could be recommended: {pool} has "
                "no more unattempted, free questions of the allowed difficulties."
            )
    return notes


def _difficulties(targets: dict[str, int]) -> list[str]:
    """The allowed difficulties are exactly those with a target."""
    return list(targets)


# --- Mode 1: Home "Choose your topics" ----------------------------------------------------


def recommend_for_topics(
    db: Session, topic_ids: Sequence[int], config: RecommendationConfig = DEFAULT_CONFIG
) -> RecommendationBatch:
    """5 questions from one or two chosen topics. Raises `UnknownTopicsError`."""
    ensure_topics_exist(db, topic_ids)
    mode, total = RecommendationMode.TOPIC, config.home_batch_size
    targets = config.home_difficulty_targets
    names = topic_names(db, topic_ids)

    candidates = _load_candidates(
        db, topic_ids, _difficulties(targets), _recommendation_ages(db, mode)
    )
    selection = select_questions(
        candidates,
        topic_order=list(topic_ids),
        # Equal split; the first chosen topic gets the odd slot (3 + 2).
        quotas=allocate_by_weight([(topic_id, 1) for topic_id in topic_ids], total),
        total=total,
        difficulty_targets=targets,
        repeat_window=config.repeat_window_batches,
    )
    pool = " and ".join(names[topic_id] for topic_id in topic_ids)
    return _save_batch(
        db,
        mode=mode,
        requested=total,
        selection=selection,
        reason_for=lambda pick: reasons.topic_mode_reason(pick, names, topic_ids),
        batch_topics=[(topic_id, None) for topic_id in topic_ids],
        notes=_common_notes(selection, total, config, pool),
    )


# --- Mode 2: Home "Top recommended" -------------------------------------------------------


def recommend_top(
    db: Session, config: RecommendationConfig = DEFAULT_CONFIG, now: datetime | None = None
) -> RecommendationBatch:
    """5 never-attempted questions across topics, chosen from the practice history."""
    now = now or datetime.now(timezone.utc)
    mode, total = RecommendationMode.TOP, config.home_batch_size
    targets = config.home_difficulty_targets

    counts = _candidate_counts(db, _difficulties(targets))
    practised = topic_stats(db)
    names = topic_names(db, list(counts))
    # Topics never practised get empty stats: "insufficient exposure", never "weak".
    stats = {
        topic_id: practised.get(topic_id) or TopicStats(topic_id, names[topic_id])
        for topic_id in counts
    }
    ranked = rank_topics_for_top(stats, counts, now, config)
    ordered = top_topic_order(ranked, total, config.top_exploration_slots)
    # Load candidates only for the leading topics (plenty of fallbacks, not the catalogue).
    considered = ordered[: total * 3]
    by_topic: dict[int, RankedTopic] = {item.stats.topic_id: item for item in considered}
    topic_order = list(by_topic)

    candidates = _load_candidates(
        db, topic_order, _difficulties(targets), _recommendation_ages(db, mode)
    )
    selection = select_questions(
        candidates,
        topic_order=topic_order,
        quotas={topic_id: 1 for topic_id in topic_order},  # one question per topic
        total=total,
        difficulty_targets=targets,
        repeat_window=config.repeat_window_batches,
    )
    notes = _common_notes(selection, total, config, "the catalogue")
    if not practised:
        notes.insert(
            0,
            "There is no submission history in the database yet, so every pick is an "
            "exploration pick rather than a judgement of your skills.",
        )
    used_topics = list(dict.fromkeys(pick.topic_id for pick in selection.picks))
    return _save_batch(
        db,
        mode=mode,
        requested=total,
        selection=selection,
        reason_for=lambda pick: reasons.top_mode_reason(pick, by_topic[pick.topic_id], config),
        batch_topics=[(topic_id, None) for topic_id in used_topics],
        notes=notes,
    )


# --- Mode 3: Weaknesses -------------------------------------------------------------------


@dataclass(frozen=True)
class WeaknessProgressState:
    hard_eligible: bool
    required_solved: int | None
    previous_batch: RecommendationBatch | None
    message: str


def latest_batch(db: Session, mode: RecommendationMode) -> RecommendationBatch | None:
    """The most recent batch of `mode`, with everything the response needs loaded."""
    return db.scalar(
        select(RecommendationBatch)
        .where(RecommendationBatch.mode == mode.value)
        .order_by(RecommendationBatch.id.desc())
        .limit(1)
        .options(*_BATCH_LOAD)
    )


def get_weakness_progress(
    db: Session, config: RecommendationConfig = DEFAULT_CONFIG
) -> WeaknessProgressState:
    """Hard unlocks only from the *previous Weakness batch*, judged on current progress.

    Home batches and overall solved totals play no part.
    """
    previous = latest_batch(db, RecommendationMode.WEAKNESS)
    ratio = f"{config.hard_unlock_ratio:.0%}"
    if previous is None:
        return WeaknessProgressState(
            False,
            None,
            None,
            f"Easy and Medium only. Hard unlocks once you solve at least {ratio} of a "
            "Weakness batch.",
        )
    required = hard_unlock_threshold(previous.returned_count, config)
    solved = previous.solved_count
    if previous.returned_count > 0 and solved >= required:
        message = (
            f"Hard unlocked: you solved {solved} of {previous.returned_count} questions from "
            "your previous Weakness batch."
        )
        return WeaknessProgressState(True, required, previous, message)
    message = (
        f"Easy and Medium only. Solve {required} of the {previous.returned_count} questions "
        f"in your previous Weakness batch to unlock Hard ({solved} solved so far)."
    )
    return WeaknessProgressState(False, required, previous, message)


def recommend_for_weaknesses(
    db: Session, config: RecommendationConfig = DEFAULT_CONFIG
) -> RecommendationBatch:
    """10 questions from the saved weak topics, shared out by priority."""
    preferences = preference_service.list_preferences(db)  # High, Medium, Low order
    if not preferences:
        raise NoWeakTopicsError("Save at least one weak topic first")
    mode, total = RecommendationMode.WEAKNESS, config.weakness_batch_size

    progress = get_weakness_progress(db, config)
    targets = (
        config.weakness_difficulty_targets_with_hard
        if progress.hard_eligible
        else config.weakness_difficulty_targets
    )

    topic_ids = [pref.topic_id for pref in preferences]
    stats = topic_stats(db, topic_ids)
    assessments = {topic_id: classify_topic(s, config) for topic_id, s in stats.items()}
    priority_of = {pref.topic_id: pref.priority for pref in preferences}
    names = {pref.topic_id: pref.topic.name for pref in preferences}
    # Manual priority decides the order. Within the same priority, the automatic signal
    # only breaks ties (demonstrated difficulty first); it never outranks a priority.
    rank = preference_service.PRIORITY_ORDER

    def order_key(topic_id: int) -> tuple[int, int, str]:
        signal = 0 if assessments.get(topic_id) is TopicAssessment.DEMONSTRATED_DIFFICULTY else 1
        return rank[priority_of[topic_id]], signal, names[topic_id].lower()

    topic_order = sorted(topic_ids, key=order_key)
    quotas = allocate_by_weight(
        [(topic_id, config.priority_weights[priority_of[topic_id]]) for topic_id in topic_order],
        total,
    )

    candidates = _load_candidates(
        db, topic_order, _difficulties(targets), _recommendation_ages(db, mode)
    )
    selection = select_questions(
        candidates,
        topic_order=topic_order,
        quotas=quotas,
        total=total,
        difficulty_targets=targets,
        repeat_window=config.repeat_window_batches,
    )

    notes = [progress.message]
    picked_per_topic: dict[int, int] = {}
    for pick in selection.picks:
        picked_per_topic[pick.topic_id] = picked_per_topic.get(pick.topic_id, 0) + 1
    for topic_id in topic_order:
        got, wanted = picked_per_topic.get(topic_id, 0), quotas.get(topic_id, 0)
        if got < wanted:
            notes.append(
                f"{names[topic_id]} had only {got} eligible question{'s' if got != 1 else ''} "
                f"for its {wanted} slots; the rest went to other topics."
            )
    if len(topic_order) > total:
        notes.append(
            f"You have {len(topic_order)} weak topics but a batch has {total} questions, so "
            "lower-priority topics may not appear in every batch."
        )
    notes += _common_notes(selection, total, config, "your weak topics")

    return _save_batch(
        db,
        mode=mode,
        requested=total,
        selection=selection,
        reason_for=lambda pick: reasons.weakness_mode_reason(
            pick,
            names[pick.topic_id],
            priority_of[pick.topic_id],
            stats.get(pick.topic_id),
            assessments.get(pick.topic_id),
        ),
        batch_topics=[(topic_id, priority_of[topic_id]) for topic_id in topic_order],
        notes=notes,
        hard_eligible=progress.hard_eligible,
    )


# --- History ------------------------------------------------------------------------------


def get_batch(db: Session, batch_id: int) -> RecommendationBatch | None:
    return db.scalar(
        select(RecommendationBatch)
        .where(RecommendationBatch.id == batch_id)
        .options(*_BATCH_LOAD)
        .execution_options(populate_existing=True)
    )


def list_batches(
    db: Session, query: RecommendationHistoryQuery
) -> PageResult[RecommendationBatch]:
    """Newest first, optionally only one mode."""
    stmt = select(RecommendationBatch)
    if query.mode is not None:
        stmt = stmt.where(RecommendationBatch.mode == query.mode.value)
    return paginate(
        db, stmt, query, order_by=[RecommendationBatch.id.desc()], options=_BATCH_LOAD
    )
