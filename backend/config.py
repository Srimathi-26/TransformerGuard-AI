from __future__ import annotations

import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
UPLOADS_DIR = BASE_DIR / "uploads"

for directory in (DATA_DIR, MODELS_DIR, UPLOADS_DIR):
    directory.mkdir(parents=True, exist_ok=True)


class Settings:
    """Centralized backend configuration loaded strictly from environment variables."""

    def __init__(self) -> None:
        self.app_name: str = "TransformerGuard AI"
        self.app_version: str = "1.0.0"
        self.team_name: str = "NEXORA"
        self.hackathon: str = "Odisha Energy Innovation Hackathon 2027"
        self.problem_statement: str = "Problem 4 — Predictive Maintenance of Distribution Transformers"

        # Backend-only remote Parquet manifest configuration (NEVER sent to frontend)
        self._env_path: Path = BASE_DIR / ".env"
        self._env_mtime: float = self._env_path.stat().st_mtime if self._env_path.exists() else 0.0
        self.manifest_url: str = os.getenv("MANIFEST_URL", "").strip()
        self.manifest_auth_token: str = os.getenv("MANIFEST_AUTH_TOKEN", "").strip()

        # Security / Auth
        self.secret_key: str = os.getenv(
            "SECRET_KEY",
            "transformerguard-dev-local-secret-change-in-production-2027",
        )
        self.access_token_expire_minutes: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480")
        )
        self.remember_me_expire_minutes: int = int(
            os.getenv("REMEMBER_ME_EXPIRE_MINUTES", str(60 * 24 * 30))
        )

        # SMTP Email Configuration (for password reset)
        self.smtp_host: str = os.getenv("SMTP_HOST", "").strip()
        self.smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_username: str = os.getenv("SMTP_USERNAME", "").strip()
        self.smtp_password: str = os.getenv("SMTP_PASSWORD", "").strip()
        self.smtp_from_email: str = os.getenv("SMTP_FROM_EMAIL", "").strip()
        self.smtp_use_tls: bool = os.getenv("SMTP_USE_TLS", "true").strip().lower() in ("1", "true", "yes")
        self.frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")

        # Database
        default_db = f"sqlite:///{(DATA_DIR / 'transformerguard.db').as_posix()}"
        raw_db_url = os.getenv("DATABASE_URL", "").strip()
        if raw_db_url.startswith("sqlite:///./"):
            rel_path = raw_db_url.replace("sqlite:///./", "", 1)
            self.database_url: str = f"sqlite:///{(BASE_DIR / rel_path).as_posix()}"
        else:
            self.database_url = raw_db_url or default_db

        # CORS
        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        )
        self.cors_origins: List[str] = [
            o.strip() for o in raw_origins.split(",") if o.strip()
        ]

        # Logging
        self.log_level: str = os.getenv("LOG_LEVEL", "INFO").upper()

        # Upload limits (25 MB)
        self.max_upload_bytes: int = 25 * 1024 * 1024

        # Risk thresholds (0-100 scale)
        self.high_risk_threshold: float = 70.0
        self.medium_risk_threshold: float = 40.0

    @property
    def is_manifest_configured(self) -> bool:
        return bool(self.manifest_url)

    @property
    def is_smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from_email)

    def reload_env(self) -> None:
        """Reload .env only if changed on disk so process env vars (Docker/pytest/shell) are never wiped."""
        if self._env_path.exists():
            current_mtime = self._env_path.stat().st_mtime
            if current_mtime != self._env_mtime:
                load_dotenv(self._env_path, override=True)
                self._env_mtime = current_mtime
        self.manifest_url = os.getenv("MANIFEST_URL", "").strip()
        self.manifest_auth_token = os.getenv("MANIFEST_AUTH_TOKEN", "").strip()
        self.smtp_host = os.getenv("SMTP_HOST", "").strip()
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_username = os.getenv("SMTP_USERNAME", "").strip()
        self.smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
        self.smtp_from_email = os.getenv("SMTP_FROM_EMAIL", "").strip()
        self.smtp_use_tls = os.getenv("SMTP_USE_TLS", "true").strip().lower() in ("1", "true", "yes")
        self.frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def classify_risk(score: float) -> str:
    """Standardized risk classification across the platform."""
    settings = get_settings()
    if score >= settings.high_risk_threshold:
        return "High"
    if score >= settings.medium_risk_threshold:
        return "Medium"
    return "Low"


def configure_logging() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )


DEMO_DATA_DISCLAIMER = "SIMULATED DEMONSTRATION DATA – NOT ACTUAL DISCOM RECORDS"
