"""Response schema for the health-check endpoints."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
