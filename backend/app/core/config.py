from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    log_level: str = "INFO"
    # Public demo: every visitor gets a private, seeded, temporary workspace and no external account is touched.
    demo_mode: bool = False
    demo_requests_per_10_min: int = 30
    demo_requests_per_day: int = 500
    # Comma-separated origins allowed to call the API from another host.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_bytes: int = 1_000_000
    gemini_api_key: str = "changeme"
    gemini_model: str = "gemini-flash-lite-latest"
    gemini_timeout_seconds: int = 30
    database_url: str = "sqlite:///./data/sqlite/student_life_os.db"
    # Public https address of this server. With it, Telegram delivers messages by webhook
    # instead of polling. Render sets RENDER_EXTERNAL_URL by itself.
    public_url: str = Field(default="", validation_alias=AliasChoices("PUBLIC_URL", "RENDER_EXTERNAL_URL"))
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    telegram_mock_mode: bool = True
    telegram_polling_enabled: bool = True
    google_client_secrets_file: str = "credentials.json"
    google_token_file: str = "data/google_token.json"
    leetcode_username: str | None = None
    leetcode_poll_interval_seconds: int = 60
    leetcode_enabled: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def gemini_configured(self) -> bool:
        return self.gemini_api_key.strip() not in {"", "changeme"}

    @model_validator(mode="after")
    def isolate_demo(self) -> "Settings":
        if self.demo_mode:
            # Visitors connect their own chat; nobody may message the owner's.
            self.telegram_chat_id = None
            self.telegram_mock_mode = not self.telegram_bot_token
            self.leetcode_enabled = False
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


BASE_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = BASE_DIR / "data"
SQLITE_DIR = DATA_DIR / "sqlite"
UPLOAD_DIR = DATA_DIR / "uploads"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"


def ensure_data_directories() -> None:
    """Create the local directories required by the application."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SQLITE_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
