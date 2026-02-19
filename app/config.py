"""
app/config.py — Application settings loaded from environment variables
"""
import os
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ── App ──────────────────────────────────────────────────────────────
    app_env: str = "development"
    app_port: int = 8000
    secret_key: str = "change-me"
    log_level: str = "INFO"
    log_file: str = "logs/app.log"

    # ── Google Gemini ────────────────────────────────────────────────────
    gemini_api_key: str
    gemini_model_pro: str = "gemini-1.5-pro"
    gemini_model_flash: str = "gemini-1.5-flash"

    # ── LINE ─────────────────────────────────────────────────────────────
    line_channel_secret: str
    line_access_token: str

    # ── Database — individual components (Docker Compose overrides these) ─
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "itin_db"
    db_user: str = "itin_user"
    db_password: str = "itin_pass"
    # Literal fallback (used only when DB_HOST is not set via compose)
    database_url: str = "postgresql+asyncpg://itin_user:itin_pass@localhost:5432/itin_db"

    # ── Redis — individual components ──────────────────────────────────────
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_url: str = "redis://localhost:6379/0"

    # ── n8n ───────────────────────────────────────────────────────────────
    n8n_enabled: bool = True
    n8n_webhook_url: str = "http://localhost:5678/webhook"
    n8n_callback_secret: str = "change-me"

    # ── OpenClaw Gateway ──────────────────────────────────────────────────
    openclaw_api_url: str = "http://localhost:3000"
    openclaw_callback_secret: str = "change-me-openclaw"

    # ── File paths ────────────────────────────────────────────────────────
    upload_dir: str = "data/uploads"
    output_dir: str = "data/outputs"
    template_dir: str = "templates"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"  # silently skip WEBSITE_URL, OPENAI_API_KEY, etc.

    @property
    def effective_database_url(self) -> str:
        """
        Build the DB URL from components so Docker Compose's DB_HOST=db
        override takes precedence over the localhost literal in .env.
        """
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def effective_redis_url(self) -> str:
        """Build Redis URL from components for the same reason."""
        return f"redis://{self.redis_host}:{self.redis_port}/0"


@lru_cache()
def get_settings() -> Settings:
    return Settings()

