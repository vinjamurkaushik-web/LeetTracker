"""Top-level API router: collects every route module under the `/api` prefix.

When you add a new file in `routes/`, include its router here.
"""

from fastapi import APIRouter

from app.api.routes import (
    health,
    preferences,
    progress,
    questions,
    recommendations,
    submissions,
    sync,
    topics,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(questions.router)
api_router.include_router(submissions.router)
api_router.include_router(progress.router)
api_router.include_router(topics.router)
api_router.include_router(preferences.router)
api_router.include_router(recommendations.router)
api_router.include_router(sync.router)
