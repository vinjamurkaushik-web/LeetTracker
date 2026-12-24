"""Shared fixtures.

Database tests run against PostgreSQL inside an isolated temporary schema (created per test
module and dropped afterwards) so the user's real imported data is never touched.
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlencode, urlparse, urlunparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.database.session import get_db
from app.main import app
from app.services.import_service import import_questions, import_submissions
from app.services.progress_service import recalculate_user_progress
from tests.factories import make_question, make_submission

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _url_with_search_path(base_url: str, schema: str) -> str:
    parsed = urlparse(base_url)
    option_param = urlencode({"options": f"-csearch_path={schema}"})
    new_query = f"{parsed.query}&{option_param}" if parsed.query else option_param
    return urlunparse(parsed._replace(query=new_query))


@pytest.fixture(scope="module")
def pg_test_schema() -> Iterator[tuple[str, sessionmaker[Session]]]:
    """Create a temporary PostgreSQL schema, run Alembic upgrade, and drop it at teardown."""
    base_url = get_settings().database_url
    schema_name = f"test_phase2_{uuid.uuid4().hex[:10]}"

    admin_engine = create_engine(base_url)
    with admin_engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema_name}"'))

    schema_url = _url_with_search_path(base_url, schema_name)
    env = os.environ.copy()
    env["PGOPTIONS"] = f"-c search_path={schema_name}"

    # Run real Alembic migration inside the isolated schema.
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        with admin_engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
        admin_engine.dispose()
        pytest.fail(f"Alembic upgrade failed:\n{result.stdout}\n{result.stderr}")

    test_engine = create_engine(schema_url)
    TestSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

    try:
        yield schema_name, TestSession
    finally:
        test_engine.dispose()
        with admin_engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
        admin_engine.dispose()


@pytest.fixture()
def db(pg_test_schema: tuple[str, sessionmaker[Session]]) -> Iterator[Session]:
    """Provide a clean session and truncate only the isolated test schema tables per test."""
    schema_name, TestSession = pg_test_schema
    with TestSession() as session:
        session.execute(
            text(
                f'TRUNCATE TABLE "{schema_name}".recommendation_items, '
                f'"{schema_name}".recommendation_batch_topics, '
                f'"{schema_name}".recommendation_batches, '
                f'"{schema_name}".user_topic_preferences, '
                f'"{schema_name}".user_progress, '
                f'"{schema_name}".submissions, '
                f'"{schema_name}".question_topics, '
                f'"{schema_name}".topics, '
                f'"{schema_name}".questions RESTART IDENTITY CASCADE'
            )
        )
        session.commit()
        yield session


@pytest.fixture()
def client(
    db: Session, pg_test_schema: tuple[str, sessionmaker[Session]]
) -> Iterator[TestClient]:
    """API client whose requests use the (empty) isolated schema, one new session each."""
    _, TestSession = pg_test_schema

    def override_get_db() -> Iterator[Session]:
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture()
def seeded_client(client: TestClient, db: Session) -> TestClient:
    """Client over a small catalogue. Tables start empty, so IDs follow insertion order.

    | id | question        | difficulty | topics            | submissions       |
    |----|-----------------|------------|-------------------|-------------------|
    | 1  | Two Sum         | Easy       | Array, Hash Table | 4 (2 Accepted)    |
    | 2  | Add Two Numbers | Medium     | Linked List, Math | 2 (none Accepted) |
    | 3  | Median          | Hard       | Array             | none              |
    | 4  | 3Sum            | Medium     | Array             | 1 (Accepted)      |
    | 5  | 100% Match_Up   | Easy       | none              | none              |

    Submission 8 (Accepted) is unmapped: its question is not in the catalogue.
    """
    array, hash_table = ("Array", "array"), ("Hash Table", "hash-table")
    linked_list, math = ("Linked List", "linked-list"), ("Math", "math")
    import_questions(
        db,
        [
            make_question(1, "two-sum", "Two Sum", "Easy", (hash_table, array)),
            make_question(2, "add-two-numbers", "Add Two Numbers", "Medium", (linked_list, math)),
            make_question(10, "median", "Median", "Hard", (array,)),
            make_question(15, "3sum", "3Sum", "Medium", (array,)),
            make_question(100, "match-up", "100% Match_Up", "Easy", ()),
        ],
    )

    two_sum = ("two-sum", "Two Sum")
    add_two = ("add-two-numbers", "Add Two Numbers")
    cpp = {"lang": "cpp", "lang_name": "C++"}
    import_submissions(
        db,
        [
            make_submission(101, *two_sum, "Wrong Answer", "2026-12-01T09:00:00+00:00"),
            make_submission(102, *two_sum, "Accepted", "2026-12-01T23:59:59+00:00"),
            make_submission(103, *two_sum, "Runtime Error", "2026-12-02T00:00:00+00:00"),
            make_submission(2216035945, *two_sum, "Accepted", "2026-12-03T09:00:00+00:00", **cpp),
            make_submission(201, *add_two, "Wrong Answer", "2026-12-04T09:00:00+00:00"),
            make_submission(202, *add_two, "Wrong Answer", "2026-12-04T09:00:00+00:00"),
            make_submission(301, "3sum", "3Sum", "Accepted", "2026-12-05T09:00:00+00:00"),
            make_submission(901, "missing", "Missing", "Accepted", "2026-12-06T09:00:00+00:00"),
        ],
    )
    recalculate_user_progress(db)
    return client


@pytest.fixture()
def executed_sql(pg_test_schema: tuple[str, sessionmaker[Session]]) -> Iterator[list[str]]:
    """Collects the SELECT statements run on the test engine."""
    _, TestSession = pg_test_schema
    engine = TestSession.kw["bind"]
    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany) -> None:
        if statement.startswith("SELECT"):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)
