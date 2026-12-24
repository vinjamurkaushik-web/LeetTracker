"""Cross-cutting API checks: error handling and OpenAPI documentation. No database needed."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.main import app


def test_database_outage_returns_503_without_leaking_details() -> None:
    # Port 1 refuses connections immediately.
    engine = create_engine("postgresql+psycopg://secretuser:secretpw@127.0.0.1:1/secretdb")

    def unreachable_db() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = unreachable_db
    try:
        response = TestClient(app).get("/api/questions")
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}


@pytest.mark.parametrize(
    ("path", "error_codes"),
    [
        ("/api/questions", {"422", "503"}),
        ("/api/questions/{question_id}", {"404", "422", "503"}),
        ("/api/questions/{question_id}/submissions", {"404", "422", "503"}),
        ("/api/submissions", {"422", "503"}),
        ("/api/submissions/{submission_id}", {"404", "422", "503"}),
        ("/api/progress", {"422", "503"}),
        ("/api/progress/summary", {"503"}),
        ("/api/progress/topics", {"503"}),
        ("/api/progress/difficulty", {"503"}),
    ],
)
def test_endpoints_are_documented(path: str, error_codes: set[str]) -> None:
    operation = app.openapi()["paths"][path]["get"]
    assert operation["summary"] and operation["description"]
    assert set(operation["responses"]) == {"200"} | error_codes
    assert operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert all(parameter.get("description") for parameter in operation.get("parameters", []))


@pytest.mark.parametrize(
    ("method", "path", "codes"),
    [
        ("get", "/api/topics", {"200", "422", "503"}),
        ("get", "/api/preferences/topics", {"200", "503"}),
        ("put", "/api/preferences/topics", {"200", "404", "422", "503"}),
        ("delete", "/api/preferences/topics/{topic_id}", {"204", "404", "422", "503"}),
        ("post", "/api/recommendations/topic", {"200", "404", "422", "503"}),
        ("post", "/api/recommendations/top", {"200", "503"}),
        ("post", "/api/recommendations/weakness", {"200", "409", "503"}),
        ("get", "/api/recommendations/weakness/progress", {"200", "503"}),
        ("get", "/api/recommendations/history", {"200", "422", "503"}),
        ("get", "/api/recommendations/latest", {"200", "422", "503"}),
        ("get", "/api/recommendations/{batch_id}", {"200", "404", "422", "503"}),
        ("get", "/api/sync/status", {"200", "503"}),
        ("post", "/api/sync/leetcode", {"200", "422", "503"}),
    ],
)
def test_phase5_endpoints_are_documented(method: str, path: str, codes: set[str]) -> None:
    operation = app.openapi()["paths"][path][method]
    assert operation["summary"] and operation["description"]
    assert set(operation["responses"]) == codes
    assert all(parameter.get("description") for parameter in operation.get("parameters", []))
