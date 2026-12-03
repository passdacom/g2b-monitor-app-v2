import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    DATABASE_URL: str = "postgresql+psycopg://localhost/g2b_monitor"
    SECRET_KEY: str = Field(default="", repr=False)
    G2B_API_KEY: str = Field(default="", repr=False)
    TELEGRAM_BOT_TOKEN: str = Field(default="", repr=False)
    TELEGRAM_DRY_RUN: bool = False
    ENABLE_SCHEDULER: bool = True
    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:18081",
    ]
    SESSION_COOKIE_NAME: str = "g2b_session"
    SESSION_LIFETIME_DAYS: int = Field(default=7, gt=0)
    COOKIE_SECURE: bool = False
    LOG_DIR: Path = BACKEND_DIR / "logs"
    TZ: str = "Asia/Seoul"

    @field_validator("LOG_DIR")
    @classmethod
    def shared_log_dir(cls, path):
        return path if path.is_absolute() else BACKEND_DIR / path

    @field_validator("CORS_ORIGINS", mode="wrap")
    @classmethod
    def parse_origins(cls, value, handler):
        if isinstance(value, str):
            if value.lstrip().startswith("["):
                value = json.loads(value)
            else:
                value = [origin.strip() for origin in value.split(",") if origin.strip()]
        origins = handler(value)
        if "*" in origins:
            raise ValueError("CORS_ORIGINS cannot contain wildcard '*'")
        return origins

    @model_validator(mode="after")
    def validate_secret(self):
        if self.APP_ENV == "test" and not self.SECRET_KEY:
            self.SECRET_KEY = "test-only-secret"
        if not self.SECRET_KEY.strip() or (
            self.APP_ENV in {"production", "staging"}
            and self.SECRET_KEY == "changeme_in_production"
        ):
            raise ValueError("Set SECRET_KEY to a private signing key")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
