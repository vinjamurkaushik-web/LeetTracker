"""Tests for /api/progress and its statistics endpoints."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Topic


def _question_ids(client: TestClient, query: str = "") -> list[int]:
    response = client.get(f"/api/progress{query}")
    assert response.status_code == 200, response.text
    return [item["question"]["id"] for item in response.json()["items"]]


def _counts(total: int, attempted: int, solved: int, percentage: float) -> dict[str, float]:
    return {
        "total_questions": total,
        "attempted": attempted,
        "solved": solved,
        "attempted_unsolved": attempted - solved,
        "unattempted": total - attempted,
        "solved_percentage": percentage,
    }


def test_summary(seeded_client: TestClient) -> None:
    """Two Sum was accepted twice but is one solved question; the unmapped submission
    counts as a submission but not as a question."""
    assert seeded_client.get("/api/progress/summary").json() == {
        "total_questions": 5,
        "attempted_questions": 3,
        "solved_questions": 2,
        "attempted_unsolved_questions": 1,
        "unattempted_questions": 2,
        "total_submissions": 8,
        "accepted_submissions": 4,
        "unmapped_submissions": 1,
        "solved_easy": 1,
        "solved_medium": 1,
        "solved_hard": 0,
    }


def test_difficulty_statistics(seeded_client: TestClient) -> None:
    assert seeded_client.get("/api/progress/difficulty").json() == [
        {"difficulty": "Easy", **_counts(2, 1, 1, 50.0)},
        {"difficulty": "Medium", **_counts(2, 2, 1, 50.0)},
        {"difficulty": "Hard", **_counts(1, 0, 0, 0.0)},
    ]


def test_topic_statistics(seeded_client: TestClient, db: Session) -> None:
    db.add(Topic(name="Unused", slug="unused"))
    db.commit()
    assert seeded_client.get("/api/progress/topics").json() == [
        {"name": "Array", "slug": "array", **_counts(3, 2, 2, 66.67)},
        {"name": "Hash Table", "slug": "hash-table", **_counts(1, 1, 1, 100.0)},
        {"name": "Linked List", "slug": "linked-list", **_counts(1, 1, 0, 0.0)},
        {"name": "Math", "slug": "math", **_counts(1, 1, 0, 0.0)},
        {"name": "Unused", "slug": "unused", **_counts(0, 0, 0, 0.0)},
    ]


def test_statistics_on_empty_database(client: TestClient) -> None:
    assert set(client.get("/api/progress/summary").json().values()) == {0}
    assert client.get("/api/progress/topics").json() == []
    assert client.get("/api/progress/difficulty").json() == [
        {"difficulty": level, **_counts(0, 0, 0, 0.0)} for level in ("Easy", "Medium", "Hard")
    ]
    assert client.get("/api/progress").json()["total"] == 0


def test_list_item_shape(seeded_client: TestClient) -> None:
    item = seeded_client.get("/api/progress?topic=math").json()["items"][0]
    assert item["question"]["title"] == "Add Two Numbers"
    assert [t["slug"] for t in item["question"]["topics"]] == ["linked-list", "math"]
    assert (item["is_solved"], item["attempts_count"], item["accepted_count"]) == (False, 2, 0)
    assert item["first_accepted_at"] is None


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", [4, 2, 1]),  # attempted questions only, latest first
        ("?is_solved=true", [4, 1]),
        ("?is_solved=false", [2]),
        ("?difficulty=Medium", [4, 2]),
        ("?topic=Array", [4, 1]),
        ("?topic=unknown", []),
        ("?difficulty=Medium&topic=array&is_solved=true", [4]),
        ("?limit=2&page=2", [1]),
    ],
)
def test_list_filters_and_pagination(
    seeded_client: TestClient, query: str, expected: list[int]
) -> None:
    assert _question_ids(seeded_client, query) == expected


@pytest.mark.parametrize("query", ["?page=0", "?limit=101", "?difficulty=easy", "?is_solved=x"])
def test_invalid_input_returns_422(client: TestClient, query: str) -> None:
    assert client.get(f"/api/progress{query}").status_code == 422


def test_query_counts_do_not_grow_with_rows(
    seeded_client: TestClient, executed_sql: list[str]
) -> None:
    _question_ids(seeded_client)
    assert len(executed_sql) == 3  # count, page joined to question, topics
    executed_sql.clear()
    seeded_client.get("/api/progress/topics")
    assert len(executed_sql) == 1
