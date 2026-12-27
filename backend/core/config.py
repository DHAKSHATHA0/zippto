"""Application configuration validated at startup."""

import os
from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseModel):
    app_name: str = "Zippto 2.0 — Retail Profit Intelligence"
    app_env: str = Field(default_factory=lambda: os.environ.get("APP_ENV", "development"))
    database_url: str = Field(
        default_factory=lambda: os.environ.get(
            "DATABASE_URL",
            f"sqlite:///{(BASE_DIR / 'storage' / 'zippto_saas.db').as_posix()}",
        )
    )
    auth_secret_key: str = Field(
        default_factory=lambda: os.environ.get("AUTH_SECRET_KEY", "dev-only-insecure-change-in-production-32chars")
    )
    token_expiry_minutes: int = Field(
        default_factory=lambda: int(os.environ.get("TOKEN_EXPIRY", "120"))
    )
    storage_root: Path = Field(
        default_factory=lambda: Path(os.environ.get("STORAGE_ROOT", str(BASE_DIR / "storage" / "tenant_data"))).resolve()
    )
    allowed_origins: List[str] = Field(
        default_factory=lambda: [
            o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "http://localhost:8501,http://127.0.0.1:8501").split(",") if o.strip()
        ]
    )
    max_upload_bytes: int = Field(default_factory=lambda: int(os.environ.get("MAX_UPLOAD_MB", "25")) * 1024 * 1024)

    def validate_startup(self) -> None:
        if self.app_env == "production" and (
            not self.auth_secret_key or "dev-only" in self.auth_secret_key or len(self.auth_secret_key) < 32
        ):
            raise ValueError("AUTH_SECRET_KEY must be a strong >=32-char secret in production.")
        self.storage_root.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.validate_startup()
    return s
