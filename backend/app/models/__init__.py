"""SQLAlchemy ORM models: the database tables.

Every new model module must be imported here so that Alembic's autogenerate
discovers it via `Base.metadata`.

Models must not be returned directly from API routes - convert them to Pydantic
schemas from `app/schemas/` first.
"""

from app.database.base import Base
from app.models.question import Question
from app.models.question_topic import QuestionTopic
from app.models.recommendation import (
    RecommendationBatch,
    RecommendationBatchTopic,
    RecommendationItem,
    UserTopicPreference,
)
from app.models.submission import Submission
from app.models.topic import Topic
from app.models.user_progress import UserProgress

__all__ = [
    "Base",
    "Question",
    "QuestionTopic",
    "RecommendationBatch",
    "RecommendationBatchTopic",
    "RecommendationItem",
    "Submission",
    "Topic",
    "UserProgress",
    "UserTopicPreference",
]
