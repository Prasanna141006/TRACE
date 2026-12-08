from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TRACE_", env_file=PROJECT_ROOT / ".env", extra="ignore", validate_by_name=True,
    )

    environment: Literal["development", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    frontend_dist: Path = PROJECT_ROOT / "frontend" / "dist"
    firebase_project_id: str | None = None
    report_photos_bucket: str | None = None
    request_diagnostics: bool = False
    gemini_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("TRACE_GEMINI_API_KEY", "GEMINI_API_KEY"),
    )
    gemini_model: str = "gemini-3.5-flash-lite"
