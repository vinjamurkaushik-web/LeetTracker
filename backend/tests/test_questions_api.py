"""Tests for /api/questions."""

import pytest
from fastapi.testclient import TestClient


def _ids(client: TestClient, query: str = "") -> list[int]:
    response = client.get(f"/api/questions{query}")
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


def test_list_returns_documented_fields_and_metadata(seeded_client: TestClient) -> None:
    body = seeded_client.get("/api/questions").json()
    assert {k: v for k, v in body.items() if k != "items"} == {
        "page": 1,
        "limit": 20,
        "total": 5,
        "total_pages": 1,
    }
    assert body["items"][0] == {
        "id": 1,
        "frontend_id": "1",
        "title": "Two Sum",
        "title_slug": "two-sum",
        "difficulty": "Easy",
        "url": "https://leetcode.com/problems/two-sum/",
        "is_paid_only": False,
        "topics": [
            {"name": "Array", "slug": "array"},
            {"name": "Hash Table", "slug": "hash-table"},
        ],
        "is_solved": True,
        "is_attempted": True,
    }


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("?difficulty=Medium", [2, 4]),
        ("?topic=Array", [1, 3, 4]),
        ("?topic=hash-table", [1]),
        ("?topic=HASH%20TABLE", [1]),
        ("?topic=Unknown", []),
        ("?is_solved=true", [1, 4]),
        ("?is_solved=false", [2, 3, 5]),  # attempted-unsolved and never attempted
        ("?attempt_status=solved", [1, 4]),
        ("?attempt_status=attempted_unsolved", [2]),
        ("?attempt_status=unattempted", [3, 5]),
        ("?attempt_status=unattempted&difficulty=Hard", [3]),
        ("?attempt_status=attempted_unsolved&is_solved=true", []),
        ("?search=sum", [1, 4]),
        ("?search=%25", [5]),  # LIKE wildcards are matched literally
        ("?search=_", [5]),
        ("?difficulty=Medium&topic=Array&is_solved=true&search=3s", [4]),
        ("?difficulty=Hard&is_solved=true", []),
        ("", [1, 2, 3, 4, 5]),  # numeric order: 1, 2, 10, 15, 100
        ("?sort_by=frontend_id&order=desc", [5, 4, 3, 2, 1]),
        ("?sort_by=title", [5, 4, 2, 3, 1]),
        ("?sort_by=difficulty", [1, 5, 2, 4, 3]),
    ],
)
def test_filters_and_sorting(seeded_client: TestClient, query: str, expected: list[int]) -> None:
    assert _ids(seeded_client, query) == expected


def test_pagination_covers_every_filtered_row_once(seeded_client: TestClient) -> None:
    pages = [
        seeded_client.get(f"/api/questions?topic=array&limit=2&page={n}").json() for n in (1, 2, 3)
    ]
    assert [[q["id"] for q in p["items"]] for p in pages] == [[1, 3], [4], []]
    assert all((p["total"], p["total_pages"]) == (3, 2) for p in pages)


def test_empty_database_returns_empty_page(client: TestClient) -> None:
    assert client.get("/api/questions").json() == {
        "items": [],
        "page": 1,
        "limit": 20,
        "total": 0,
        "total_pages": 0,
    }


def test_detail_includes_topics_and_progress(seeded_client: TestClient) -> None:
    body = seeded_client.get("/api/questions/1").json()
    assert [t["slug"] for t in body["topics"]] == ["array", "hash-table"]
    assert body["is_solved"] is True
    assert body["progress"] == {
        "is_solved": True,
        "attempts_count": 4,
        "accepted_count": 2,
        "first_submission_at": "2026-12-01T09:00:00Z",
        "last_submission_at": "2026-12-03T09:00:00Z",
        "first_accepted_at": "2026-12-01T23:59:59Z",
        "last_accepted_at": "2026-12-03T09:00:00Z",
    }


def test_detail_without_progress_row(seeded_client: TestClient) -> None:
    body = seeded_client.get("/api/questions/3").json()
    assert body["is_solved"] is False
    assert body["is_attempted"] is False
    assert body["progress"] is None


def test_question_submissions_order_and_pagination(seeded_client: TestClient) -> None:
    url = "/api/questions/1/submissions"
    newest_first = seeded_client.get(url).json()
    assert newest_first["total"] == 4
    newest_ids = [s["leetcode_submission_id"] for s in newest_first["items"]]
    assert newest_ids == [2216035945, 103, 102, 101]

    second_page = seeded_client.get(f"{url}?order=asc&limit=3&page=2").json()
    assert [s["leetcode_submission_id"] for s in second_page["items"]] == [2216035945]


def test_question_without_submissions_returns_empty_page(seeded_client: TestClient) -> None:
    body = seeded_client.get("/api/questions/3/submissions").json()
    assert (body["items"], body["total"]) == ([], 0)


@pytest.mark.parametrize("path", ["/api/questions/999", "/api/questions/999/submissions"])
def test_unknown_question_returns_404(seeded_client: TestClient, path: str) -> None:
    response = seeded_client.get(path)
    assert response.status_code == 404
    assert response.json() == {"detail": "Question not found"}


@pytest.mark.parametrize(
    "path",
    [
        "?page=0",
        "?page=99999999999999999999",
        "?limit=0",
        "?limit=-1",
        "?limit=101",
        "?page=abc",
        "?difficulty=Impossible",
        "?is_solved=maybe",
        "?attempt_status=attempted",
        "?sort_by=password",
        "?order=sideways",
        "?search=",
        "?topic=%00",
        "?dificulty=Easy",  # misspelled parameter
        "/abc",
        "/0",
        "/99999999999",
    ],
)
def test_invalid_input_returns_422(client: TestClient, path: str) -> None:
    response = client.get(f"/api/questions{path}")
    assert response.status_code == 422, response.text
    assert response.json()["detail"]


def test_largest_page_number_is_handled(seeded_client: TestClient) -> None:
    assert _ids(seeded_client, "?page=1000000&limit=100") == []


def test_listing_does_not_cause_n_plus_one_queries(
    seeded_client: TestClient, executed_sql: list[str]
) -> None:
    _ids(seeded_client)
    assert len(executed_sql) == 3  # count, page joined to progress, topics


def test_is_attempted_distinguishes_attempted_from_unattempted(seeded_client: TestClient) -> None:
    items = seeded_client.get("/api/questions").json()["items"]
    flags = {q["id"]: (q["is_solved"], q["is_attempted"]) for q in items}
    assert flags == {
        1: (True, True),
        2: (False, True),
        3: (False, False),
        4: (True, True),
        5: (False, False),
    }
