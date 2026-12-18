"""Phase 2 tests: Alembic migration, models, idempotent imports, and progress calculation.

Tests run against PostgreSQL inside an isolated temporary schema (created before the
test module and dropped afterwards) so the user's real imported data is never touched.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.integrations.leetcode.normalizer import normalize_question, normalize_submission
from app.integrations.leetcode.types import (
    NormalizedQuestion,
    NormalizedSubmission,
)
from app.models import Question, QuestionTopic, Submission, Topic, UserProgress
from app.services.import_service import import_questions, import_submissions
from app.services.progress_service import get_progress_summary, recalculate_user_progress
from app.services.sync_service import run_full_import
from tests.factories import make_question, make_submission

def test_alembic_migration_created_expected_tables_and_constraints(
    pg_test_schema: tuple[str, sessionmaker[Session]],
) -> None:
    schema_name, TestSession = pg_test_schema
    with TestSession() as session:
        inspector = inspect(session.get_bind())
        tables = set(inspector.get_table_names(schema=schema_name))
        assert {
            "questions",
            "topics",
            "question_topics",
            "submissions",
            "user_progress",
            "alembic_version",
        }.issubset(tables)

        sub_indexes = {ix["name"]: ix for ix in inspector.get_indexes("submissions", schema=schema_name)}
        assert sub_indexes["ix_submissions_leetcode_submission_id"]["unique"] is True

        up_indexes = {ix["name"]: ix for ix in inspector.get_indexes("user_progress", schema=schema_name)}
        assert up_indexes["ix_user_progress_question_id"]["unique"] is True

        qt_uqs = {uq["name"] for uq in inspector.get_unique_constraints("question_topics", schema=schema_name)}
        assert "uq_question_topics_question_id_topic_id" in qt_uqs


def test_normalizers_handle_v2_and_legacy_shapes() -> None:
    nq = normalize_question(
        {
            "id": 1,
            "questionFrontendId": "1",
            "title": "Two Sum",
            "titleSlug": "two-sum",
            "difficulty": "EASY",
            "paidOnly": False,
            "topicTags": [
                {"name": "Array", "slug": "array"},
                {"name": "Hash Table", "slug": "hash-table"},
                {"name": "Array", "slug": "array"},
            ],
        }
    )
    assert nq.leetcode_id == 1
    assert nq.difficulty == "Easy"
    assert nq.url == "https://leetcode.com/problems/two-sum/"
    assert [t.slug for t in nq.topics] == ["array", "hash-table"]

    ns = normalize_submission(
        {
            "id": "2216035945",
            "title": "Subarray Sum Equals K",
            "titleSlug": "subarray-sum-equals-k",
            "status": 10,
            "statusDisplay": "Accepted",
            "lang": "python3",
            "langName": "Python3",
            "timestamp": "1797153006",
            "runtime": "35 ms",
            "memory": "21.7 MB",
            "url": "/submissions/detail/2216035945/",
        }
    )
    assert ns.leetcode_submission_id == 2216035945
    assert ns.submitted_at.tzinfo == timezone.utc
    assert ns.url == "https://leetcode.com/submissions/detail/2216035945/"


def test_question_and_topic_import_is_idempotent(db: Session) -> None:
    batch = [
        make_question(1, "two-sum", "Two Sum", "Easy", (("Array", "array"), ("Hash Table", "hash-table"))),
        make_question(2, "add-two-numbers", "Add Two Numbers", "Medium", (("Linked List", "linked-list"), ("Math", "math"))),
    ]

    first = import_questions(db, batch)
    assert first.questions_inserted == 2
    assert first.topics_inserted == 4
    assert first.question_topics_inserted == 4

    second = import_questions(db, batch)
    assert second.questions_inserted == 0
    assert second.questions_updated == 0
    assert second.questions_unchanged == 2
    assert second.topics_inserted == 0
    assert second.question_topics_inserted == 0
    assert second.question_topics_removed == 0

    # Verify ORM relationships work cleanly both directions.
    two_sum = db.scalar(select(Question).where(Question.title_slug == "two-sum"))
    assert two_sum is not None
    assert {t.slug for t in two_sum.topics} == {"array", "hash-table"}
    array_topic = db.scalar(select(Topic).where(Topic.slug == "array"))
    assert array_topic is not None
    assert [q.title_slug for q in array_topic.questions] == ["two-sum"]


def test_duplicate_submission_import_creates_no_duplicates_and_preserves_statuses(db: Session) -> None:
    import_questions(
        db,
        [
            make_question(1, "two-sum", "Two Sum"),
            make_question(3, "longest-substring", "Longest Substring", "Medium"),
        ],
    )

    submissions = [
        make_submission(2216035000, "two-sum", "Two Sum", "Wrong Answer", "2026-12-01T10:00:00+00:00", status_code=11),
        make_submission(2216035100, "two-sum", "Two Sum", "Time Limit Exceeded", "2026-12-01T10:05:00+00:00", status_code=14),
        make_submission(2216035200, "two-sum", "Two Sum", "Accepted", "2026-12-01T10:10:00+00:00", status_code=10),
        make_submission(2216035300, "two-sum", "Two Sum", "Runtime Error", "2026-12-01T10:15:00+00:00", status_code=15),
        make_submission(2216035400, "two-sum", "Two Sum", "Accepted", "2026-12-01T10:20:00+00:00", status_code=10),
        make_submission(2216035500, "longest-substring", "Longest Substring", "Compile Error", "2026-12-02T08:00:00+00:00", status_code=20),
    ]

    first = import_submissions(db, submissions)
    assert first.inserted == 6
    assert first.updated == 0
    assert first.unmapped_count == 0

    # Re-run with exact same submissions (plus an in-batch duplicate ID).
    second = import_submissions(db, submissions + [submissions[0]])
    assert second.inserted == 0
    assert second.updated == 0
    assert second.unchanged == 6

    all_rows = db.scalars(select(Submission)).all()
    assert len(all_rows) == 6
    assert {r.status_display for r in all_rows} == {
        "Wrong Answer",
        "Time Limit Exceeded",
        "Accepted",
        "Runtime Error",
        "Compile Error",
    }


def test_submission_unique_constraint_enforced_at_db_level(db: Session) -> None:
    db.add(
        Submission(
            leetcode_submission_id=2216099999,
            question_id=None,
            question_title="Two Sum",
            question_title_slug="two-sum",
            status=10,
            status_display="Accepted",
            lang="python3",
            lang_name="Python3",
            submitted_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
            url="https://leetcode.com/submissions/detail/2216099999/",
        )
    )
    db.commit()

    db.add(
        Submission(
            leetcode_submission_id=2216099999,
            question_id=None,
            question_title="Two Sum",
            question_title_slug="two-sum",
            status=10,
            status_display="Accepted",
            lang="python3",
            lang_name="Python3",
            submitted_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
            url="https://leetcode.com/submissions/detail/2216099999/",
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_progress_calculation_does_not_inflate_solved_count_for_repeated_accepts(db: Session) -> None:
    import_questions(
        db,
        [
            make_question(1, "two-sum", "Two Sum"),
            make_question(2, "add-two-numbers", "Add Two Numbers", "Medium"),
            make_question(3, "median-sorted", "Median of Two Sorted Arrays", "Hard"),
        ],
    )

    # Two Sum: 5 attempts (3 non-AC, 2 AC) -> 1 solved question, attempts_count=5
    # Add Two Numbers: 2 attempts (0 AC) -> attempted but unsolved
    # Median: 0 attempts -> unattempted and unsolved
    import_submissions(
        db,
        [
            make_submission(101, "two-sum", "Two Sum", "Wrong Answer", "2026-12-01T09:00:00+00:00"),
            make_submission(102, "two-sum", "Two Sum", "Accepted", "2026-12-01T09:10:00+00:00"),
            make_submission(103, "two-sum", "Two Sum", "Time Limit Exceeded", "2026-12-01T09:20:00+00:00"),
            make_submission(104, "two-sum", "Two Sum", "Accepted", "2026-12-01T09:30:00+00:00"),
            make_submission(105, "two-sum", "Two Sum", "Wrong Answer", "2026-12-01T09:40:00+00:00"),
            make_submission(201, "add-two-numbers", "Add Two Numbers", "Wrong Answer", "2026-12-02T12:00:00+00:00"),
            make_submission(202, "add-two-numbers", "Add Two Numbers", "Runtime Error", "2026-12-02T12:05:00+00:00"),
        ],
    )

    synced_rows = recalculate_user_progress(db)
    assert synced_rows == 2

    two_sum_q = db.scalar(select(Question).where(Question.title_slug == "two-sum"))
    assert two_sum_q is not None and two_sum_q.progress is not None
    assert two_sum_q.progress.is_solved is True
    assert two_sum_q.progress.attempts_count == 5
    assert two_sum_q.progress.accepted_count == 2
    assert two_sum_q.progress.first_submission_at == datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    assert two_sum_q.progress.last_submission_at == datetime(2026, 12, 1, 9, 40, tzinfo=timezone.utc)
    assert two_sum_q.progress.first_accepted_at == datetime(2026, 12, 1, 9, 10, tzinfo=timezone.utc)
    assert two_sum_q.progress.last_accepted_at == datetime(2026, 12, 1, 9, 30, tzinfo=timezone.utc)

    add_q = db.scalar(select(Question).where(Question.title_slug == "add-two-numbers"))
    assert add_q is not None and add_q.progress is not None
    assert add_q.progress.is_solved is False
    assert add_q.progress.attempts_count == 2
    assert add_q.progress.accepted_count == 0
    assert add_q.progress.first_accepted_at is None
    assert add_q.progress.last_accepted_at is None

    summary = get_progress_summary(db)
    assert summary.total_catalogue_questions == 3
    assert summary.total_submissions == 7
    assert summary.total_accepted_attempts == 2
    assert summary.unique_questions_solved == 1
    assert summary.unique_questions_unsolved == 2
    assert summary.questions_attempted == 2
    assert summary.unmapped_submissions_count == 0


def test_unmapped_submissions_are_reported_preserved_and_reconciled(db: Session) -> None:
    import_questions(db, [make_question(1, "two-sum", "Two Sum")])

    stats = import_submissions(
        db,
        [
            make_submission(9001, "two-sum", "Two Sum", "Accepted", "2026-12-01T10:00:00+00:00"),
            make_submission(9002, "missing-contest-problem", "Missing Contest Problem", "Accepted", "2026-12-01T11:00:00+00:00"),
        ],
    )
    assert stats.inserted == 2
    assert stats.unmapped_count == 1
    assert len(stats.unmapped_submissions) == 1
    assert stats.unmapped_submissions[0].leetcode_submission_id == 9002
    assert stats.unmapped_submissions[0].question_title_slug == "missing-contest-problem"

    recalculate_user_progress(db)
    summary_before = get_progress_summary(db)
    assert summary_before.unmapped_submissions_count == 1
    assert summary_before.unique_questions_solved == 1

    # Later importing the missing question reconciles the unmapped submission.
    q_stats = import_questions(
        db,
        [make_question(9999, "missing-contest-problem", "Missing Contest Problem", "Hard")],
    )
    assert q_stats.submissions_reconciled == 1

    recalculate_user_progress(db)
    summary_after = get_progress_summary(db)
    assert summary_after.unmapped_submissions_count == 0
    assert summary_after.unique_questions_solved == 2


def test_run_full_import_end_to_end_with_fake_source(db: Session) -> None:
    class FakeSource:
        def fetch_questions(self) -> list[NormalizedQuestion]:
            return [make_question(1, "two-sum", "Two Sum")]

        def fetch_submissions(self, since: datetime | None = None) -> list[NormalizedSubmission]:
            return [
                make_submission(5001, "two-sum", "Two Sum", "Wrong Answer", "2026-12-01T10:00:00+00:00"),
                make_submission(5002, "two-sum", "Two Sum", "Accepted", "2026-12-01T10:05:00+00:00"),
                make_submission(5003, "two-sum", "Two Sum", "Accepted", "2026-12-01T10:10:00+00:00"),
            ]

    r1 = run_full_import(db, FakeSource())
    assert r1.summary.total_catalogue_questions == 1
    assert r1.summary.total_submissions == 3
    assert r1.summary.total_accepted_attempts == 2
    assert r1.summary.unique_questions_solved == 1

    r2 = run_full_import(db, FakeSource())
    assert r2.question_stats is not None and r2.question_stats.questions_inserted == 0
    assert r2.submission_stats is not None and r2.submission_stats.inserted == 0
    assert r2.summary.total_submissions == 3
    assert r2.summary.unique_questions_solved == 1
