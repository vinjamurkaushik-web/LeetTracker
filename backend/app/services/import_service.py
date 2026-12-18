"""Idempotent import services for LeetCode questions, topics, and submissions."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.integrations.leetcode.types import NormalizedQuestion, NormalizedSubmission
from app.models.question import Question
from app.models.question_topic import QuestionTopic
from app.models.submission import Submission
from app.models.topic import Topic


@dataclass(slots=True)
class QuestionImportStats:
    """Counts summarizing an idempotent question catalogue import."""

    fetched: int = 0
    questions_inserted: int = 0
    questions_updated: int = 0
    questions_unchanged: int = 0
    topics_inserted: int = 0
    topics_updated: int = 0
    question_topics_inserted: int = 0
    question_topics_removed: int = 0
    submissions_reconciled: int = 0


@dataclass(frozen=True, slots=True)
class UnmappedSubmissionRecord:
    """Details of a submission whose question slug could not be mapped to `questions`."""

    leetcode_submission_id: int
    question_title: str
    question_title_slug: str
    status_display: str


@dataclass(slots=True)
class SubmissionImportStats:
    """Counts summarizing an idempotent submission history import."""

    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    unmapped_count: int = 0
    unmapped_submissions: list[UnmappedSubmissionRecord] = field(default_factory=list)


def _chunked(items: list[int], size: int = 1000) -> Iterable[list[int]]:
    for idx in range(0, len(items), size):
        yield items[idx : idx + size]


def reconcile_unmapped_submissions(db: Session) -> int:
    """Link previously unmapped submissions (`question_id IS NULL`) to newly imported questions."""
    unmapped = db.scalars(select(Submission).where(Submission.question_id.is_(None))).all()
    if not unmapped:
        return 0

    slug_to_qid = dict(db.execute(select(Question.title_slug, Question.id)).all())
    reconciled = 0
    for sub in unmapped:
        qid = slug_to_qid.get(sub.question_title_slug)
        if qid is not None:
            sub.question_id = qid
            reconciled += 1
    return reconciled


def import_questions(db: Session, questions: Iterable[NormalizedQuestion]) -> QuestionImportStats:
    """Upsert questions, topics, and question-topic associations without duplicating records."""
    deduped_by_id: dict[int, NormalizedQuestion] = {}
    for nq in questions:
        deduped_by_id[nq.leetcode_id] = nq
    unique_questions = list(deduped_by_id.values())

    stats = QuestionImportStats(fetched=len(unique_questions))
    if not unique_questions:
        return stats

    # 1. Upsert all unique topics first.
    topic_name_by_slug: dict[str, str] = {}
    for nq in unique_questions:
        for t in nq.topics:
            topic_name_by_slug[t.slug] = t.name

    existing_topics: dict[str, Topic] = {
        topic.slug: topic for topic in db.scalars(select(Topic)).all()
    }
    for slug, name in topic_name_by_slug.items():
        existing_topic = existing_topics.get(slug)
        if existing_topic is None:
            topic = Topic(name=name, slug=slug)
            db.add(topic)
            existing_topics[slug] = topic
            stats.topics_inserted += 1
        elif existing_topic.name != name:
            existing_topic.name = name
            stats.topics_updated += 1

    db.flush()

    # 2. Upsert questions by leetcode_id (with title_slug fallback).
    existing_questions = db.scalars(select(Question)).all()
    by_leetcode_id: dict[int, Question] = {q.leetcode_id: q for q in existing_questions}
    by_slug: dict[str, Question] = {q.title_slug: q for q in existing_questions}

    processed_question_objs: list[tuple[Question, NormalizedQuestion]] = []
    for nq in unique_questions:
        existing_q = by_leetcode_id.get(nq.leetcode_id) or by_slug.get(nq.title_slug)
        if existing_q is None:
            q = Question(
                leetcode_id=nq.leetcode_id,
                frontend_id=nq.frontend_id,
                title=nq.title,
                title_slug=nq.title_slug,
                difficulty=nq.difficulty,
                url=nq.url,
                is_paid_only=nq.is_paid_only,
            )
            db.add(q)
            by_leetcode_id[nq.leetcode_id] = q
            by_slug[nq.title_slug] = q
            stats.questions_inserted += 1
            processed_question_objs.append((q, nq))
        else:
            changed = (
                existing_q.leetcode_id != nq.leetcode_id
                or existing_q.frontend_id != nq.frontend_id
                or existing_q.title != nq.title
                or existing_q.title_slug != nq.title_slug
                or existing_q.difficulty != nq.difficulty
                or existing_q.url != nq.url
                or existing_q.is_paid_only != nq.is_paid_only
            )
            if changed:
                existing_q.leetcode_id = nq.leetcode_id
                existing_q.frontend_id = nq.frontend_id
                existing_q.title = nq.title
                existing_q.title_slug = nq.title_slug
                existing_q.difficulty = nq.difficulty
                existing_q.url = nq.url
                existing_q.is_paid_only = nq.is_paid_only
                stats.questions_updated += 1
            else:
                stats.questions_unchanged += 1
            processed_question_objs.append((existing_q, nq))

    db.flush()

    # 3. Sync question_topics links for imported questions.
    target_question_ids = [q.id for q, _ in processed_question_objs]
    existing_links_by_qid: dict[int, set[int]] = {qid: set() for qid in target_question_ids}
    for chunk in _chunked(target_question_ids):
        rows = db.execute(
            select(QuestionTopic.question_id, QuestionTopic.topic_id).where(
                QuestionTopic.question_id.in_(chunk)
            )
        ).all()
        for qid, tid in rows:
            existing_links_by_qid.setdefault(qid, set()).add(tid)

    for q, nq in processed_question_objs:
        desired_topic_ids = {existing_topics[t.slug].id for t in nq.topics}
        current_topic_ids = existing_links_by_qid.get(q.id, set())

        to_add = desired_topic_ids - current_topic_ids
        to_remove = current_topic_ids - desired_topic_ids

        for tid in to_add:
            db.add(QuestionTopic(question_id=q.id, topic_id=tid))
            stats.question_topics_inserted += 1

        if to_remove:
            db.execute(
                delete(QuestionTopic).where(
                    QuestionTopic.question_id == q.id,
                    QuestionTopic.topic_id.in_(to_remove),
                )
            )
            stats.question_topics_removed += len(to_remove)

    stats.submissions_reconciled = reconcile_unmapped_submissions(db)
    db.commit()
    return stats


def import_submissions(db: Session, submissions: Iterable[NormalizedSubmission]) -> SubmissionImportStats:
    """Idempotently import all personal submissions, preserving unsuccessful and unmapped ones."""
    deduped_by_id: dict[int, NormalizedSubmission] = {}
    for ns in submissions:
        deduped_by_id[ns.leetcode_submission_id] = ns
    unique_subs = list(deduped_by_id.values())

    stats = SubmissionImportStats(fetched=len(unique_subs))
    if not unique_subs:
        return stats

    slug_to_qid: dict[str, int] = dict(db.execute(select(Question.title_slug, Question.id)).all())

    incoming_ids = list(deduped_by_id.keys())
    existing_by_sub_id: dict[int, Submission] = {}
    for chunk in _chunked(incoming_ids):
        rows = db.scalars(
            select(Submission).where(Submission.leetcode_submission_id.in_(chunk))
        ).all()
        for row in rows:
            existing_by_sub_id[row.leetcode_submission_id] = row

    for ns in unique_subs:
        question_id = slug_to_qid.get(ns.question_title_slug)
        if question_id is None:
            stats.unmapped_count += 1
            stats.unmapped_submissions.append(
                UnmappedSubmissionRecord(
                    leetcode_submission_id=ns.leetcode_submission_id,
                    question_title=ns.question_title,
                    question_title_slug=ns.question_title_slug,
                    status_display=ns.status_display,
                )
            )

        existing = existing_by_sub_id.get(ns.leetcode_submission_id)
        if existing is None:
            sub = Submission(
                leetcode_submission_id=ns.leetcode_submission_id,
                question_id=question_id,
                question_title=ns.question_title,
                question_title_slug=ns.question_title_slug,
                status=ns.status,
                status_display=ns.status_display,
                lang=ns.lang,
                lang_name=ns.lang_name,
                submitted_at=ns.submitted_at,
                runtime=ns.runtime,
                memory=ns.memory,
                url=ns.url,
            )
            db.add(sub)
            existing_by_sub_id[ns.leetcode_submission_id] = sub
            stats.inserted += 1
        else:
            changed = (
                existing.question_id != question_id
                or existing.question_title != ns.question_title
                or existing.question_title_slug != ns.question_title_slug
                or existing.status != ns.status
                or existing.status_display != ns.status_display
                or existing.lang != ns.lang
                or existing.lang_name != ns.lang_name
                or existing.submitted_at != ns.submitted_at
                or existing.runtime != ns.runtime
                or existing.memory != ns.memory
                or existing.url != ns.url
            )
            if changed:
                existing.question_id = question_id
                existing.question_title = ns.question_title
                existing.question_title_slug = ns.question_title_slug
                existing.status = ns.status
                existing.status_display = ns.status_display
                existing.lang = ns.lang
                existing.lang_name = ns.lang_name
                existing.submitted_at = ns.submitted_at
                existing.runtime = ns.runtime
                existing.memory = ns.memory
                existing.url = ns.url
                stats.updated += 1
            else:
                stats.unchanged += 1

    db.commit()
    return stats
