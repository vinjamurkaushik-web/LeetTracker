"""Tests for manual LeetCode submission sync (`/api/sync`)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import RecommendationBatch, Submission, UserProgress
from app.services import sync_service
from app.services.import_service import import_questions, import_submissions
from app.services.progress_service import recalculate_user_progress
from tests.factories import make_question, make_submission

BASE_TS = int(datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc).timestamp())


def raw(sub_id: int, slug: str, verdict: str = "Accepted", minutes: int = 0, **extra) -> dict:
    """A `submissionList` node exactly as LeetCode returns it (numbers as strings)."""
    node = {
        "id": str(sub_id),
        "title": slug.replace("-", " ").title(),
        "titleSlug": slug,
        "status": "10" if verdict == "Accepted" else "11",
        "statusDisplay": verdict,
        "lang": "python3",
        "langName": "Python3",
        "timestamp": str(BASE_TS + minutes * 60),
        "runtime": "12 ms" if verdict == "Accepted" else "N/A",
        "memory": "17.1 MB" if verdict == "Accepted" else "N/A",
        "url": f"/submissions/detail/{sub_id}/",
    }
    node.update(extra)
    return node


def sync(client: TestClient, submissions: list[dict], mode: str = "incremental", complete: bool = True):
    return client.post(
        "/api/sync/leetcode",
        json={"mode": mode, "complete": complete, "pages_fetched": 1, "submissions": submissions},
    )


@pytest.fixture()
def catalogue(db: Session) -> Session:
    """House Robber, Two Sum, Climbing Stairs, plus one old accepted Two Sum submission."""
    import_questions(
        db,
        [
            make_question(198, "house-robber", "House Robber", "Medium", (("Dynamic Programming", "dynamic-programming"),)),
            make_question(1, "two-sum", "Two Sum", "Easy", (("Array", "array"),)),
            make_question(70, "climbing-stairs", "Climbing Stairs", "Easy", (("Dynamic Programming", "dynamic-programming"),)),
        ],
    )
    import_submissions(db, [make_submission(100, "two-sum", "Two Sum", "Accepted", "2026-12-01T09:00:00+00:00")])
    recalculate_user_progress(db)
    return db


def count(db: Session, model) -> int:
    db.expire_all()
    return db.scalar(select(func.count()).select_from(model)) or 0


def progress_of(db: Session, slug: str) -> UserProgress | None:
    db.expire_all()
    return db.scalar(
        select(UserProgress).join(UserProgress.question).where(UserProgress.question.has(title_slug=slug))
    )


def test_inserts_new_and_preserves_every_attempt(client: TestClient, catalogue: Session) -> None:
    # House Robber: Wrong Answer, Time Limit Exceeded, then Accepted.
    response = sync(
        client,
        [
            raw(203, "house-robber", "Accepted", 20),
            raw(202, "house-robber", "Time Limit Exceeded", 10),
            raw(201, "house-robber", "Wrong Answer", 0),
        ],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "success"
    assert (body["total_retrieved"], body["new_submissions"], body["duplicates_skipped"]) == (3, 3, 0)
    assert body["newly_solved_questions"] == 1
    assert [q["title_slug"] for q in body["newly_solved"]] == ["house-robber"]
    assert body["total_submissions"] == 4 and body["solved_questions"] == 2
    assert body["message"] == "Imported 3 new submissions. 1 newly solved."

    statuses = catalogue.scalars(
        select(Submission.status_display).where(Submission.question_title_slug == "house-robber").order_by(Submission.leetcode_submission_id)
    ).all()
    assert statuses == ["Wrong Answer", "Time Limit Exceeded", "Accepted"]
    robber = progress_of(catalogue, "house-robber")
    assert robber is not None and robber.is_solved
    assert (robber.attempts_count, robber.accepted_count) == (3, 1)


def test_non_accepted_marks_attempted_unsolved(client: TestClient, catalogue: Session) -> None:
    body = sync(client, [raw(301, "climbing-stairs", "Wrong Answer"), raw(302, "climbing-stairs", "Runtime Error", 5)]).json()
    assert body["newly_solved_questions"] == 0
    stairs = progress_of(catalogue, "climbing-stairs")
    assert stairs is not None and not stairs.is_solved and stairs.attempts_count == 2
    summary = client.get("/api/progress/summary").json()
    assert summary["attempted_unsolved_questions"] == 1 and summary["solved_questions"] == 1


def test_existing_submissions_are_skipped_and_never_modified(client: TestClient, catalogue: Session) -> None:
    before = catalogue.scalar(select(Submission).where(Submission.leetcode_submission_id == 100))
    assert before is not None
    stamp = before.updated_at
    # Same ID with different contents: must be skipped, not overwritten.
    body = sync(client, [raw(100, "two-sum", "Wrong Answer"), raw(401, "two-sum", "Accepted", 30)]).json()
    assert (body["new_submissions"], body["duplicates_skipped"]) == (1, 1)
    catalogue.expire_all()
    after = catalogue.scalar(select(Submission).where(Submission.leetcode_submission_id == 100))
    assert after is not None and after.status_display == "Accepted" and after.updated_at == stamp
    assert body["newly_solved_questions"] == 0  # Two Sum was already solved


def test_repeated_sync_is_idempotent(client: TestClient, catalogue: Session) -> None:
    batch = [raw(501, "house-robber", "Wrong Answer"), raw(502, "house-robber", "Accepted", 1)]
    first = sync(client, batch).json()
    second = sync(client, batch).json()
    third = sync(client, batch, mode="full").json()
    assert first["new_submissions"] == 2
    assert second["new_submissions"] == third["new_submissions"] == 0
    assert second["message"] == "Already up to date: no new submissions."
    assert second["newly_solved_questions"] == 0
    assert count(catalogue, Submission) == 3 and count(catalogue, UserProgress) == 2


def test_repeated_records_across_pages_are_inserted_once(client: TestClient, catalogue: Session) -> None:
    # The same submission appearing on two pages (or twice in one) is one attempt.
    body = sync(client, [raw(601, "house-robber"), raw(602, "climbing-stairs"), raw(601, "house-robber")]).json()
    assert (body["total_retrieved"], body["new_submissions"]) == (2, 2)
    assert count(catalogue, Submission) == 3


def test_unknown_problem_is_kept_unmapped_and_reported(client: TestClient, catalogue: Session) -> None:
    body = sync(client, [raw(701, "brand-new-problem", "Accepted"), raw(702, "two-sum", "Wrong Answer", 1)]).json()
    assert body["status"] == "warning"
    assert body["unmapped_submissions"] == 1 and body["unmapped_slugs"] == ["brand-new-problem"]
    assert "not in the local catalogue" in body["message"]
    stored = catalogue.scalar(select(Submission).where(Submission.leetcode_submission_id == 701))
    assert stored is not None and stored.question_id is None
    # Not counted as solved, and no question record is invented.
    assert body["solved_questions"] == 1
    assert client.get("/api/progress/summary").json()["unmapped_submissions"] == 1


def test_empty_history(client: TestClient, db: Session) -> None:
    body = sync(client, []).json()
    assert (body["total_retrieved"], body["new_submissions"], body["total_submissions"]) == (0, 0, 0)
    assert body["status"] == "success"


@pytest.mark.parametrize(
    "bad",
    [
        {"titleSlug": ""},
        {"titleSlug": "Bad Slug!"},
        {"id": "12x"},
        {"id": "0"},
        {"timestamp": "abc"},
        {"timestamp": "100"},
        {"statusDisplay": ""},
        {"status": "-1"},
    ],
)
def test_invalid_submission_data_imports_nothing(client: TestClient, catalogue: Session, bad: dict) -> None:
    response = sync(client, [raw(801, "house-robber"), raw(802, "house-robber", **bad)])
    assert response.status_code == 422
    assert count(catalogue, Submission) == 1


def test_missing_fields_and_incomplete_retrieval_are_rejected(client: TestClient, catalogue: Session) -> None:
    node = raw(901, "house-robber")
    del node["statusDisplay"]
    assert sync(client, [node]).status_code == 422
    response = sync(client, [raw(902, "house-robber")], complete=False)
    assert response.status_code == 422
    assert "Incomplete retrievals are never imported" in response.text
    assert client.post("/api/sync/leetcode", json={"mode": "incremental"}).status_code == 422
    assert sync(client, [], mode="sometimes").status_code == 422
    assert count(catalogue, Submission) == 1


def test_database_failure_rolls_back_everything(
    client: TestClient, catalogue: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(db: Session) -> int:
        raise RuntimeError("simulated failure during progress recalculation")

    monkeypatch.setattr(sync_service, "recalculate_user_progress", broken)
    with pytest.raises(RuntimeError):
        sync(client, [raw(1001, "house-robber"), raw(1002, "climbing-stairs")])
    assert count(catalogue, Submission) == 1
    assert progress_of(catalogue, "house-robber") is None


def test_status_reports_newest_stored_submission(client: TestClient, catalogue: Session) -> None:
    status = client.get("/api/sync/status").json()
    assert status["total_submissions"] == 1 and status["latest_leetcode_submission_id"] == 100
    sync(client, [raw(1101, "house-robber", minutes=5), raw(1102, "house-robber", minutes=9)])
    status = client.get("/api/sync/status").json()
    assert status["latest_leetcode_submission_id"] == 1102
    assert status["latest_submission_at"].startswith("2026-12-20T09:09:00")
    assert status["solved_questions"] == 2


def test_status_when_empty(client: TestClient, db: Session) -> None:
    assert client.get("/api/sync/status").json() == {
        "total_submissions": 0,
        "solved_questions": 0,
        "latest_submission_at": None,
        "latest_leetcode_submission_id": None,
    }


def test_progress_and_recommendations_use_synced_data(client: TestClient, catalogue: Session) -> None:
    dp = next(t["id"] for t in client.get("/api/topics").json() if t["name"] == "Dynamic Programming")
    first = client.post("/api/recommendations/topic", json={"topic_ids": [dp]}).json()
    assert {i["question"]["title_slug"] for i in first["items"]} == {"house-robber", "climbing-stairs"}

    sync(client, [raw(1201, "house-robber", "Accepted")])

    # Existing batch is not rewritten: same items, now showing the question as solved.
    stored = client.get(f"/api/recommendations/{first['id']}").json()
    assert [i["question"]["id"] for i in stored["items"]] == [i["question"]["id"] for i in first["items"]]
    robber = next(i for i in stored["items"] if i["question"]["title_slug"] == "house-robber")
    assert robber["question"]["is_solved"] and stored["solved_count"] == 1
    assert count(catalogue, RecommendationBatch) == 1  # sync generates no batch

    # New batches exclude the newly solved question.
    second = client.post("/api/recommendations/topic", json={"topic_ids": [dp]}).json()
    assert [i["question"]["title_slug"] for i in second["items"]] == ["climbing-stairs"]

    topics = {t["name"]: t for t in client.get("/api/progress/topics").json()}
    assert topics["Dynamic Programming"]["solved"] == 1
    medium = next(r for r in client.get("/api/progress/difficulty").json() if r["difficulty"] == "Medium")
    assert medium["solved"] == 1
    assert client.get("/api/questions", params={"attempt_status": "solved"}).json()["total"] == 2
    progress = client.get("/api/progress", params={"is_solved": True}).json()
    assert {i["question"]["title_slug"] for i in progress["items"]} == {"two-sum", "house-robber"}


def test_overlapping_syncs_do_not_duplicate(
    pg_test_schema, catalogue: Session
) -> None:
    """Two sessions syncing the same data at once: the lock + unique index keep one copy."""
    import threading

    _, TestSession = pg_test_schema
    batch = [raw(1300 + i, "house-robber", "Wrong Answer", i) for i in range(50)]
    results: list[int] = []
    errors: list[BaseException] = []

    def run() -> None:
        try:
            with TestSession() as session:
                results.append(sync_service.sync_submissions(session, batch, mode="full").new_submissions)
        except BaseException as error:  # pragma: no cover - reported below
            errors.append(error)

    threads = [threading.Thread(target=run) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not errors, errors
    assert sorted(results) == [0, 0, 50]
    assert count(catalogue, Submission) == 51
    robber = progress_of(catalogue, "house-robber")
    assert robber is not None and robber.attempts_count == 50
