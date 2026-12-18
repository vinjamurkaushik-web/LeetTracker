"""Tests for /api/submissions. Seeded submissions get IDs 1-8 in insertion order."""

import pytest
from fastapi.testclient import TestClient


def _ids(client: TestClient, query: str = "") -> list[int]:
    response = client.get(f"/api/submissions{query}")
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


def test_list_returns_documented_fields(seeded_client: TestClient) -> None:
    body = seeded_client.get("/api/submissions?language=cpp").json()
    assert body == {
        "items": [
            {
                "id": 4,
                "leetcode_submission_id": 2216035945,
                "question_id": 1,
                "question_title": "Two Sum",
                "question_title_slug": "two-sum",
                "status": 10,
                "status_display": "Accepted",
                "lang": "cpp",
                "lang_name": "C++",
                "submitted_at": "2026-12-03T09:00:00Z",
                "runtime": "12 ms",
                "memory": "18.2 MB",
                "url": "https://leetcode.com/submissions/detail/2216035945/",
            }
        ],
        "page": 1,
        "limit": 20,
        "total": 1,
        "total_pages": 1,
    }


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", [8, 7, 6, 5, 4, 3, 2, 1]),  # 5 and 6 share a timestamp; ID breaks the tie
        ("?order=asc", [1, 2, 3, 4, 5, 6, 7, 8]),
        ("?status=Accepted", [8, 7, 4, 2]),
        ("?status=wrong%20answer", [6, 5, 1]),
        ("?status=Nonsense", []),
        ("?language=C%2B%2B", [4]),
        ("?language=PYTHON3", [8, 7, 6, 5, 3, 2, 1]),
        ("?language=python", []),  # exact match: not python3
        ("?question_id=1", [4, 3, 2, 1]),
        ("?question_id=999", []),
        ("?question_slug=two-sum", [4, 3, 2, 1]),
        ("?question_slug=missing", [8]),  # unmapped
        ("?date_from=2026-12-02&date_to=2026-12-03", [4, 3]),
        ("?date_to=2026-12-01", [2, 1]),  # includes 23:59:59, excludes next midnight
        ("?date_from=2026-12-05", [8, 7]),
        ("?date_from=0001-01-01&date_to=9999-12-31&limit=1", [8]),
        ("?question_id=1&status=Accepted&language=python3&date_to=2026-12-02", [2]),
    ],
)
def test_filters_and_ordering(seeded_client: TestClient, query: str, expected: list[int]) -> None:
    assert _ids(seeded_client, query) == expected


def test_pagination_is_applied_after_filters(seeded_client: TestClient) -> None:
    body = seeded_client.get("/api/submissions?status=Accepted&limit=3&page=2").json()
    assert [s["id"] for s in body["items"]] == [2]
    assert (body["total"], body["total_pages"]) == (4, 2)


def test_detail_includes_question(seeded_client: TestClient) -> None:
    body = seeded_client.get("/api/submissions/4").json()
    assert body["leetcode_submission_id"] == 2216035945
    assert body["question"]["title_slug"] == "two-sum"
    assert [t["slug"] for t in body["question"]["topics"]] == ["array", "hash-table"]


def test_detail_of_unmapped_submission(seeded_client: TestClient) -> None:
    body = seeded_client.get("/api/submissions/8").json()
    assert body["question_id"] is None
    assert body["question"] is None
    assert (body["question_title"], body["question_title_slug"]) == ("Missing", "missing")


def test_unknown_submission_returns_404(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/submissions/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Submission not found"}


def test_empty_database_returns_empty_page(client: TestClient) -> None:
    assert _ids(client) == []


@pytest.mark.parametrize(
    "path",
    [
        "?page=0",
        "?limit=101",
        "?order=newest",
        "?date_from=yesterday",
        "?date_from=2026-12-02&date_to=2026-12-01",
        "?question_id=0",
        "?status=%00",
        "/abc",
    ],
)
def test_invalid_input_returns_422(client: TestClient, path: str) -> None:
    response = client.get(f"/api/submissions{path}")
    assert response.status_code == 422, response.text


def test_listing_runs_only_count_and_page_queries(
    seeded_client: TestClient, executed_sql: list[str]
) -> None:
    _ids(seeded_client)
    assert len(executed_sql) == 2
