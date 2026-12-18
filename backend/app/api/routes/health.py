"""Health-check endpoints used to confirm the API (and its database) are reachable."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import check_database_connection, get_db
from app.schemas.health import HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
def health() -> HealthResponse:
    """The API process is running."""
    return HealthResponse(status="ok")


@router.get("/db", response_model=HealthResponse)
def database_health(db: Annotated[Session, Depends(get_db)]) -> HealthResponse:
    """The API can reach PostgreSQL."""
    check_database_connection(db)
    return HealthResponse(status="ok")
