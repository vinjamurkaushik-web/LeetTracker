"""Shared HTTP error handling: OpenAPI documentation snippets and exception handlers."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.schemas.common import ErrorResponse

logger = logging.getLogger(__name__)

# Pass to `APIRouter(responses=...)` / a route's `responses=` so Swagger documents them.
DATABASE_UNAVAILABLE: dict[int | str, dict[str, Any]] = {
    503: {"model": ErrorResponse, "description": "The database is unavailable."}
}


def not_found(description: str) -> dict[int | str, dict[str, Any]]:
    return {404: {"model": ErrorResponse, "description": description}}


def _handle_database_unavailable(request: Request, exc: OperationalError) -> JSONResponse:
    """Log the cause; never send it to the client, as it can name the database host and user."""
    logger.error("Database error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(OperationalError, _handle_database_unavailable)
