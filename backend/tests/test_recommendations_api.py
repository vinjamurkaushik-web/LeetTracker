"""API tests for topics, weak-topic preferences and the three recommendation modes.

Each test builds its own small catalogue in the isolated test schema (see conftest.py).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    RecommendationBatch,
    RecommendationBatchTopic,
    RecommendationItem,
    Topic,
    UserTopicPreference,
)
from app.recommendation.config import RecommendationConfig
from app.services import recommendation_service
from app.services.import_service import import_questions, import_submissions
from app.services.progress_service import recalculate_user_progress
from tests.factories import make_question, make_submission

_next_submission = iter(range(10_000, 99_999))


def _slug(name: str) -> str:
    return name.lower().replace(" ", "-")


def add_questions(
    db: Session,
    first_id: int,
    count: int,
    topics: Iterable[str],
    difficulty: str = "Easy",
    *,
    is_paid_only: bool = False,
) -> list[int]:
    """Add `count` questions numbered from `first_id`; returns their LeetCode numbers."""
    tags = tuple((name, _slug(name)) for name in topics)
    numbers = list(range(first_id, first_id + count))
    import_questions(
        db,
        [
            make_question(n, f"q-{n}", f"Question {n}", difficulty, tags, is_paid_only=is_paid_only)
            for n in numbers
        ],
    )
    return numbers


def submit(db: Session, number: int, status: str = "Accepted", day: int = 1, times: int = 1) -> None:
    import_submissions(
        db,
        [
            make_submission(
                next(_next_submission), f"q-{number}", f"Question {number}", status,
                f"2026-12-{day:02d}T09:00:00+00:00",
            )
            for _ in range(times)
        ],
    )
    recalculate_user_progress(db)


def topic_ids(client: TestClient) -> dict[str, int]:
    return {t["name"]: t["id"] for t in client.get("/api/topics").json()}


def numbers(batch: dict) -> list[int]:
    return [int(item["question"]["frontend_id"]) for item in batch["items"]]


def recommend_topics(client: TestClient, *ids: int) -> dict:
    response = client.post("/api/recommendations/topic", json={"topic_ids": list(ids)})
    assert response.status_code == 200, response.text
    return response.json()


def save_preferences(client: TestClient, prefs: dict[int, str]) -> list[dict]:
    body = {"topics": [{"topic_id": t, "priority": p} for t, p in prefs.items()]}
    response = client.put("/api/preferences/topics", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def recommend_weakness(client: TestClient) -> dict:
    response = client.post("/api/recommendations/weakness")
    assert response.status_code == 200, response.text
    return response.json()


# --- Topics -------------------------------------------------------------------------------


def test_topics_list_with_counts_and_search(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 3, ["Dynamic Programming"])
    add_questions(db, 10, 1, ["Graph", "Dynamic Programming"])
    rows = client.get("/api/topics").json()
    assert [(r["name"], r["question_count"]) for r in rows] == [
        ("Dynamic Programming", 4),
        ("Graph", 1),
    ]
    assert [r["name"] for r in client.get("/api/topics", params={"search": "dyn"}).json()] == [
        "Dynamic Programming"
    ]
    assert client.get("/api/topics", params={"search": "zzz"}).json() == []
    assert client.get("/api/topics", params={"bogus": "1"}).status_code == 422


# --- Preferences --------------------------------------------------------------------------


def test_preferences_persist_update_and_delete(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 1, ["Array", "Graph", "Tree"])
    ids = topic_ids(client)
    assert client.get("/api/preferences/topics").json() == []

    save_preferences(client, {ids["Tree"]: "low", ids["Graph"]: "high"})
    # A new request uses a new session: the data really is in PostgreSQL.
    saved = client.get("/api/preferences/topics").json()
    assert [(p["topic"]["name"], p["priority"]) for p in saved] == [("Graph", "high"), ("Tree", "low")]
    created = {p["topic"]["name"]: p["created_at"] for p in saved}

    # Replace: Tree changes priority, Graph is dropped, Array is added.
    save_preferences(client, {ids["Tree"]: "medium", ids["Array"]: "high"})
    saved = client.get("/api/preferences/topics").json()
    assert [(p["topic"]["name"], p["priority"]) for p in saved] == [("Array", "high"), ("Tree", "medium")]
    assert next(p for p in saved if p["topic"]["name"] == "Tree")["created_at"] == created["Tree"]

    assert client.delete(f"/api/preferences/topics/{ids['Tree']}").status_code == 204
    assert client.delete(f"/api/preferences/topics/{ids['Tree']}").status_code == 404
    assert [p["topic"]["name"] for p in client.get("/api/preferences/topics").json()] == ["Array"]
    # Deleting a preference never deletes the topic.
    assert db.scalar(select(func.count()).select_from(Topic)) == 3


def test_preferences_validation(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 1, ["Array"])
    array = topic_ids(client)["Array"]
    save_preferences(client, {array: "high"})

    duplicate = {"topics": [{"topic_id": array, "priority": "high"}] * 2}
    assert client.put("/api/preferences/topics", json=duplicate).status_code == 422
    bad_priority = {"topics": [{"topic_id": array, "priority": "urgent"}]}
    assert client.put("/api/preferences/topics", json=bad_priority).status_code == 422

    unknown = {"topics": [{"topic_id": 999, "priority": "low"}, {"topic_id": array, "priority": "low"}]}
    response = client.put("/api/preferences/topics", json=unknown)
    assert response.status_code == 404 and "999" in response.json()["detail"]
    # Nothing changed.
    assert client.get("/api/preferences/topics").json()[0]["priority"] == "high"

    assert client.put("/api/preferences/topics", json={"topics": []}).json() == []
    assert client.delete("/api/preferences/topics/0").status_code == 422


# --- Mode 1: choose your topics -----------------------------------------------------------


def test_topic_mode_returns_only_matching_easy_and_medium(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 4, ["Graph"], "Easy")
    add_questions(db, 10, 4, ["Graph"], "Medium")
    add_questions(db, 20, 4, ["Graph"], "Hard")
    add_questions(db, 30, 10, ["Array"], "Easy")
    add_questions(db, 50, 3, ["Graph"], "Easy", is_paid_only=True)
    batch = recommend_topics(client, topic_ids(client)["Graph"])

    assert batch["returned_count"] == batch["requested_count"] == 5
    for item in batch["items"]:
        assert "Graph" in [t["name"] for t in item["question"]["topics"]]
        assert item["question"]["difficulty"] in {"Easy", "Medium"}
        assert not item["question"]["is_paid_only"]
        assert item["reason"] == "Matches Graph."
    assert Counter(i["question"]["difficulty"] for i in batch["items"]) == {"Easy": 2, "Medium": 3}


def test_solved_and_attempted_questions_are_never_recommended(
    client: TestClient, db: Session
) -> None:
    add_questions(db, 1, 7, ["Graph"])
    submit(db, 1, "Accepted")
    submit(db, 2, "Wrong Answer")
    submit(db, 3, "Wrong Answer")
    submit(db, 3, "Accepted", day=2)  # solved on a later try
    graph = topic_ids(client)["Graph"]

    for _ in range(4):  # later batches must relax repeat avoidance, never these rules
        batch = recommend_topics(client, graph)
        assert set(numbers(batch)).isdisjoint({1, 2, 3})
        assert all(not i["question"]["is_attempted"] for i in batch["items"])


def test_topic_mode_two_topics_without_duplicates(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 3, ["Graph", "Dynamic Programming"], "Medium")
    add_questions(db, 10, 5, ["Graph"])
    add_questions(db, 20, 5, ["Dynamic Programming"])
    ids = topic_ids(client)
    batch = recommend_topics(client, ids["Graph"], ids["Dynamic Programming"])
    got = numbers(batch)
    assert len(got) == len(set(got)) == 5
    # Questions covering both topics are preferred and say so.
    assert {1, 2, 3} <= set(got)
    assert "Covers both Graph and Dynamic Programming." in [i["reason"] for i in batch["items"]]
    assert [t["topic"]["name"] for t in batch["topics"]] == ["Graph", "Dynamic Programming"]


def test_topic_mode_validation(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 1, ["Graph"])
    graph = topic_ids(client)["Graph"]
    post = lambda body: client.post("/api/recommendations/topic", json=body)  # noqa: E731
    assert post({"topic_ids": []}).status_code == 422
    assert post({"topic_ids": [graph, graph]}).status_code == 422
    assert post({"topic_ids": [1, 2, 3]}).status_code == 422
    assert post({}).status_code == 422
    response = post({"topic_ids": [graph, 999]})
    assert response.status_code == 404 and response.json() == {"detail": "Unknown topic id(s): 999"}
    assert client.get("/api/recommendations/history").json()["total"] == 0


def test_refresh_avoids_recent_batches(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 20, ["Graph"], "Medium")
    graph = topic_ids(client)["Graph"]
    seen: set[int] = set()
    for _ in range(4):
        batch = recommend_topics(client, graph)
        assert not batch["repeat_relaxed"]
        assert seen.isdisjoint(numbers(batch))
        seen |= set(numbers(batch))


def test_older_recommendations_become_eligible_again(db: Session) -> None:
    add_questions(db, 1, 10, ["Graph"], "Medium")
    graph = db.scalar(select(Topic.id))
    config = RecommendationConfig(repeat_window_batches=1)
    first = recommendation_service.recommend_for_topics(db, [graph], config)
    second = recommendation_service.recommend_for_topics(db, [graph], config)
    third = recommendation_service.recommend_for_topics(db, [graph], config)
    ids = lambda b: {i.question_id for i in b.items}  # noqa: E731
    assert ids(first).isdisjoint(ids(second))
    # First batch is now outside the 1-batch window: eligible again without relaxation.
    assert ids(third) == ids(first) and not third.repeat_relaxed
    assert "Recommended in an earlier batch" in third.items[0].reason


def test_repeat_avoidance_relaxes_and_explains(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 6, ["Graph"], "Medium")
    graph = topic_ids(client)["Graph"]
    first = recommend_topics(client, graph)
    second = recommend_topics(client, graph)
    assert second["repeat_relaxed"] and second["returned_count"] == 5
    # The one question that was not in the first batch is always included.
    unseen = (set(range(1, 7)) - set(numbers(first))).pop()
    assert unseen in numbers(second)
    assert any("most recent" in note or "avoided at first" in note for note in second["notes"])


def test_insufficient_candidates_return_fewer_with_explanation(
    client: TestClient, db: Session
) -> None:
    add_questions(db, 1, 3, ["Graph"])
    add_questions(db, 10, 5, ["Graph"], "Hard")
    batch = recommend_topics(client, topic_ids(client)["Graph"])
    assert batch["returned_count"] == 3 and batch["requested_count"] == 5
    assert any(note.startswith("Only 3 of 5") for note in batch["notes"])

    for number in (1, 2, 3):
        submit(db, number)
    empty = recommend_topics(client, topic_ids(client)["Graph"])
    assert empty["returned_count"] == 0 and empty["items"] == []
    assert empty["notes"][-1].startswith("No questions could be recommended")


# --- Mode 2: top recommended --------------------------------------------------------------


def test_top_mode_prioritises_demonstrated_difficulty(client: TestClient, db: Session) -> None:
    # Struggle: 4 attempted, 1 solved -> demonstrated difficulty.
    struggle = add_questions(db, 1, 4, ["Struggle"])
    add_questions(db, 100, 10, ["Struggle"], "Medium")
    submit(db, struggle[0])
    for number in struggle[1:]:
        submit(db, number, "Wrong Answer")
    # Comfort: 5 of 5 solved first try, recently -> strong, so not recommended.
    for number in add_questions(db, 20, 5, ["Comfort"]):
        submit(db, number, day=20)
    add_questions(db, 200, 10, ["Comfort"])
    # Fresh: never practised, many questions -> exploration, never "weak".
    add_questions(db, 300, 40, ["Fresh"])
    add_questions(db, 400, 10, ["Paid"], is_paid_only=True)

    response = client.post("/api/recommendations/top")
    assert response.status_code == 200
    batch = response.json()
    by_topic = {item["topic"]["name"]: item for item in batch["items"]}
    assert batch["items"][0]["topic"]["name"] == "Struggle"
    assert by_topic["Struggle"]["reason"].startswith(
        "You have a low success rate in Struggle: 1 of 4 attempted questions solved."
    )
    assert "Comfort" not in by_topic and "Paid" not in by_topic
    assert "Exploration pick" in by_topic["Fresh"]["reason"]
    assert "low success" not in by_topic["Fresh"]["reason"]
    assert all(not i["question"]["is_attempted"] for i in batch["items"])
    assert all(i["question"]["difficulty"] != "Hard" for i in batch["items"])
    assert batch["returned_count"] == 5


def test_low_exposure_topic_is_exploration_not_weakness(client: TestClient, db: Session) -> None:
    # Two failed attempts is too little evidence to call the topic weak.
    attempted = add_questions(db, 1, 2, ["Heap"])
    add_questions(db, 10, 40, ["Heap"])
    for number in attempted:
        submit(db, number, "Wrong Answer", times=3)
    batch = client.post("/api/recommendations/top").json()
    reasons = {item["reason"] for item in batch["items"]}
    assert reasons and all("Exploration pick" in reason for reason in reasons)
    assert all("low success rate" not in reason for reason in reasons)


def test_top_mode_with_no_history_explains_exploration(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 40, ["Array"])
    batch = client.post("/api/recommendations/top").json()
    assert batch["returned_count"] == 5
    assert batch["notes"][0].startswith("There is no submission history")


# --- Mode 3: weaknesses -------------------------------------------------------------------


def test_weakness_requires_saved_topics(client: TestClient) -> None:
    response = client.post("/api/recommendations/weakness")
    assert response.status_code == 409
    assert response.json() == {"detail": "Save at least one weak topic first"}


def test_weakness_returns_ten_shared_by_priority(client: TestClient, db: Session) -> None:
    for first, name in [(1, "DP"), (100, "Graphs"), (200, "Trees"), (300, "Bits")]:
        add_questions(db, first, 8, [name], "Easy")
        add_questions(db, first + 50, 8, [name], "Medium")
    ids = topic_ids(client)
    save_preferences(client, {ids["DP"]: "high", ids["Graphs"]: "high", ids["Trees"]: "medium"})
    batch = recommend_weakness(client)

    assert batch["returned_count"] == batch["requested_count"] == 10
    per_topic = Counter(item["topic"]["name"] for item in batch["items"])
    assert per_topic == {"DP": 4, "Graphs": 4, "Trees": 2}
    assert len(set(numbers(batch))) == 10
    assert Counter(i["question"]["difficulty"] for i in batch["items"]) == {"Easy": 4, "Medium": 6}
    assert batch["items"][0]["reason"].startswith("High priority weak topic: DP.")
    assert [(t["topic"]["name"], t["priority"]) for t in batch["topics"]] == [
        ("DP", "high"), ("Graphs", "high"), ("Trees", "medium")
    ]


def test_high_priority_gets_more_than_low(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 20, ["High One"], "Medium")
    add_questions(db, 100, 20, ["Low One"], "Medium")
    ids = topic_ids(client)
    save_preferences(client, {ids["Low One"]: "low", ids["High One"]: "high"})
    per_topic = Counter(i["topic"]["name"] for i in recommend_weakness(client)["items"])
    assert per_topic["High One"] > per_topic["Low One"] >= 1


def test_weakness_redistributes_and_explains_short_topics(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 1, ["Rare"])
    add_questions(db, 100, 20, ["Common"], "Medium")
    ids = topic_ids(client)
    save_preferences(client, {ids["Rare"]: "high", ids["Common"]: "low"})
    batch = recommend_weakness(client)
    assert batch["returned_count"] == 10
    assert Counter(i["topic"]["name"] for i in batch["items"]) == {"Rare": 1, "Common": 9}
    assert any(note.startswith("Rare had only 1 eligible question") for note in batch["notes"])


def test_weakness_multi_tag_questions_are_not_duplicated(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 12, ["DP", "Graphs"], "Medium")
    ids = topic_ids(client)
    save_preferences(client, {ids["DP"]: "high", ids["Graphs"]: "high"})
    got = numbers(recommend_weakness(client))
    assert len(got) == len(set(got)) == 10


def _weakness_catalogue(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 30, ["DP"], "Easy")
    add_questions(db, 100, 30, ["DP"], "Medium")
    add_questions(db, 200, 10, ["DP"], "Hard")
    save_preferences(client, {topic_ids(client)["DP"]: "high"})


def test_hard_is_excluded_until_six_of_ten_solved(client: TestClient, db: Session) -> None:
    _weakness_catalogue(client, db)
    first = recommend_weakness(client)
    assert not first["hard_eligible"]
    assert all(i["question"]["difficulty"] != "Hard" for i in first["items"])

    for number in numbers(first)[:5]:  # 5 of 10: not enough
        submit(db, number)
    progress = client.get("/api/recommendations/weakness/progress").json()
    assert not progress["hard_eligible"] and progress["required_solved"] == 6
    assert progress["previous_batch"]["solved_count"] == 5
    second = recommend_weakness(client)
    assert not second["hard_eligible"]
    assert all(i["question"]["difficulty"] != "Hard" for i in second["items"])


def test_hard_becomes_eligible_after_six_of_ten_solved(client: TestClient, db: Session) -> None:
    _weakness_catalogue(client, db)
    first = recommend_weakness(client)
    for number in numbers(first)[:6]:
        submit(db, number)

    progress = client.get("/api/recommendations/weakness/progress").json()
    assert progress["hard_eligible"]
    assert progress["message"].startswith("Hard unlocked: you solved 6 of 10")
    second = recommend_weakness(client)
    assert second["hard_eligible"]
    difficulties = Counter(i["question"]["difficulty"] for i in second["items"])
    assert difficulties["Hard"] >= 1 and difficulties["Easy"] >= 1 and difficulties["Medium"] >= 1
    hard_item = next(i for i in second["items"] if i["question"]["difficulty"] == "Hard")
    assert "Hard is unlocked" in hard_item["reason"]

    # Only the *previous* batch counts: nothing of the second batch is solved yet.
    assert not client.get("/api/recommendations/weakness/progress").json()["hard_eligible"]


def test_hard_eligibility_ignores_home_batches(client: TestClient, db: Session) -> None:
    _weakness_catalogue(client, db)
    dp = topic_ids(client)["DP"]
    for _ in range(2):  # solve every question of two Home batches
        for number in numbers(recommend_topics(client, dp)):
            submit(db, number)
    progress = client.get("/api/recommendations/weakness/progress").json()
    assert not progress["hard_eligible"] and progress["previous_batch"] is None
    batch = recommend_weakness(client)
    assert all(i["question"]["difficulty"] != "Hard" for i in batch["items"])


# --- History ------------------------------------------------------------------------------


def test_batch_and_items_are_stored(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 3, ["Graph"])
    graph = topic_ids(client)["Graph"]
    batch = recommend_topics(client, graph)

    stored = db.scalar(select(RecommendationBatch))
    assert stored is not None and stored.id == batch["id"]
    assert (stored.mode, stored.requested_count, stored.returned_count) == ("topic", 5, 3)
    assert [t.topic_id for t in db.scalars(select(RecommendationBatchTopic))] == [graph]
    items = db.scalars(select(RecommendationItem).order_by(RecommendationItem.position)).all()
    assert [i.position for i in items] == [1, 2, 3]
    assert [i.question_id for i in items] == [i["question"]["id"] for i in batch["items"]]
    assert all(i.reason == "Matches Graph." and i.topic_id == graph for i in items)


def test_history_and_batch_detail(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 20, ["Graph"])
    graph = topic_ids(client)["Graph"]
    first = recommend_topics(client, graph)
    client.post("/api/recommendations/top")
    submit(db, numbers(first)[0])  # solved after it was recommended

    history = client.get("/api/recommendations/history").json()
    assert history["total"] == 2 and [b["mode"] for b in history["items"]] == ["top", "topic"]
    assert history["items"][1]["solved_count"] == 1
    only_topic = client.get("/api/recommendations/history", params={"mode": "topic"}).json()
    assert [b["id"] for b in only_topic["items"]] == [first["id"]]

    detail = client.get(f"/api/recommendations/{first['id']}").json()
    assert detail["solved_count"] == 1 and detail["items"][0]["question"]["is_solved"]
    assert client.get("/api/recommendations/999").status_code == 404
    assert client.get("/api/recommendations/0").status_code == 422
    assert client.get("/api/recommendations/history", params={"mode": "x"}).status_code == 422


def test_latest_batch_per_mode(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 20, ["Graph"])
    graph = topic_ids(client)["Graph"]
    latest = lambda mode: client.get("/api/recommendations/latest", params={"mode": mode})  # noqa: E731
    assert latest("topic").status_code == 200 and latest("topic").json() is None
    recommend_topics(client, graph)
    second = recommend_topics(client, graph)
    client.post("/api/recommendations/top")
    assert latest("topic").json()["id"] == second["id"]
    assert latest("topic").json()["items"] == second["items"]
    assert latest("weakness").json() is None
    assert latest("bogus").status_code == 422
    assert client.get("/api/recommendations/latest").status_code == 422


def test_history_has_no_n_plus_one(
    client: TestClient, db: Session, executed_sql: list[str]
) -> None:
    add_questions(db, 1, 60, ["Graph", "Array"])
    graph = topic_ids(client)["Graph"]
    for _ in range(6):
        recommend_topics(client, graph)
    executed_sql.clear()
    assert client.get("/api/recommendations/history").json()["total"] == 6
    assert len(executed_sql) <= 10, executed_sql


def test_preferences_table_has_one_row_per_topic(client: TestClient, db: Session) -> None:
    add_questions(db, 1, 1, ["Array"])
    array = topic_ids(client)["Array"]
    for priority in ("high", "low", "medium"):
        save_preferences(client, {array: priority})
    assert db.scalar(select(func.count()).select_from(UserTopicPreference)) == 1
