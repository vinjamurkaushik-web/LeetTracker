"""SQLAlchemy engine and session management.

- `engine`: the single connection pool to PostgreSQL.
- `SessionLocal`: factory for database sessions (one unit of work each).
- `get_db`: FastAPI dependency that gives a route one session per request.

Creating the engine does not open a connection; the first query does.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Yield a session for one request and always close it afterwards."""
    with SessionLocal() as session:
        yield session


def check_database_connection(db: Session) -> None:
    """Run a trivial query; raises if PostgreSQL is unreachable."""
    db.execute(text("SELECT 1"))
