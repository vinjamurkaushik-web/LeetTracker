"""FastAPI application entry point.

Creates the app, configures cross-cutting middleware (CORS) and mounts the API
router. Endpoints themselves live in `app/api/routes/`; this file should stay small.

Run locally (from the `backend/` folder):
    uvicorn app.main:app --reload
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_exception_handlers
from app.api.router import api_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.6.0",
    description=(
        "Local LeetCode question catalogue, submission history and progress statistics "
        "(read-only), weak-topic preferences, the recommendation engine and manual LeetCode "
        "submission sync. "
        "Timestamps are UTC. List endpoints share `page` and `limit`; unknown query "
        "parameters are rejected with 422."
    ),
)
register_exception_handlers(app)

# Allow the React frontend (a different origin, e.g. localhost:5173) to call the API.
# The Chrome extension does not need this: its host_permissions bypass CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
