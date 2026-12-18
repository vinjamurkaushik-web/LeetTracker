"""Application settings, loaded from environment variables.

Values are read from real environment variables first, then from the project-root
`.env` file (if present). Nothing secret is hard-coded here: required values such as
DATABASE_URL have no default, so the app fails fast if they are missing.

Use `get_settings()` everywhere instead of reading `os.environ` directly.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> parents[3] is the project root that holds .env.
# (Inside the Docker container this path has no .env; Compose passes env vars instead.)
_PROJECT_ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_PROJECT_ROOT_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",  # the shared .env also holds POSTGRES_* and VITE_* values
    )

    app_name: str = "LeetCode Tracker API"
    app_env: str = "development"
    database_url: str
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS_ORIGINS as a list (the env var is a comma-separated string)."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the settings, created once and cached for the process lifetime."""
    return Settings()
