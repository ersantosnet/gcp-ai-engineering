# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Multi-tiered application configuration and fail-close secret resolution."""

from __future__ import annotations

import logging
import os
import secrets
import threading
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("stride.config")

THIRTY_DAYS_SECONDS: int = 30 * 24 * 60 * 60  # 2,592,000 seconds
OAUTH_STATE_TTL_SECONDS: int = 600  # 10 minutes
MIN_PRODUCTION_SECRET_LEN: int = 16

_FORBIDDEN_SECRET_PLACEHOLDERS: frozenset[str] = frozenset({
    "replace-in-production-via-secret-manager",
    "changeme",
    "change-me",
    "change_me",
    "placeholder",
    "your-secret-key",
    "your_secret_key",
    "secret",
    "password",
    "default",
    "example",
    "todo",
})
_FORBIDDEN_SECRET_PREFIXES: tuple[str, ...] = (
    "replace-with-",
    "replace_with_",
    "replace-in-production",
    "replace_in_production",
    "your-secret-",
    "your_secret_",
    "changeme",
    "change-me",
    "change_me",
    "<replace",
    "todo-",
    "todo_",
)
_EPHEMERAL_SECRET_CACHE: dict[str, str] = {}
_EPHEMERAL_SECRET_LOCK = threading.Lock()


def _is_placeholder_secret(value: str) -> bool:
    lowered = value.strip().lower()
    if lowered in _FORBIDDEN_SECRET_PLACEHOLDERS:
        return True
    return any(lowered.startswith(prefix) for prefix in _FORBIDDEN_SECRET_PREFIXES)


def _validate_production_secret(secret_name: str, value: str) -> str:
    """Enforces non-empty, `>= 16`-char, non-placeholder cryptographic secrets in production."""
    cleaned = value.strip()
    if not cleaned:
        raise RuntimeError(
            f"CRITICAL SECURITY ERROR: Required secret '{secret_name}' is not set "
            "in production environment or Secret Manager mount. Failing closed."
        )
    if len(cleaned) < MIN_PRODUCTION_SECRET_LEN or _is_placeholder_secret(cleaned):
        raise RuntimeError(
            f"CRITICAL SECURITY ERROR: Required secret '{secret_name}' is weak or uses "
            f"a placeholder (< {MIN_PRODUCTION_SECRET_LEN} chars or template value) in "
            "production. Failing closed."
        )
    return cleaned


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _parse_email_csv(raw: str) -> tuple[str, ...]:
    items = {part.strip().lower() for part in raw.split(",") if part.strip()}
    return tuple(sorted(items))


def _read_optional_secret(
    env_var_name: str,
    secret_file_path: str | None = None,
) -> str:
    """Reads an optional integration secret from env or file without hardcoded defaults."""
    env_val = os.getenv(env_var_name)
    if env_val and env_val.strip():
        return env_val.strip()

    file_candidate = secret_file_path or os.getenv(f"{env_var_name}_FILE", "").strip() or None
    if file_candidate:
        resolved = Path(file_candidate).resolve()
        if resolved.is_file():
            file_val = resolved.read_text(encoding="utf-8").strip()
            if file_val:
                return file_val
    return ""


def resolve_secret(
    env_var_name: str,
    secret_file_path: str | None = None,
    app_env: str | None = None,
) -> str:
    """Resolves a required cryptographic secret with production fail-close semantics.

    Resolution order:
    1. Environment variable (`env_var_name`)
    2. Secret file (`secret_file_path` or `<env_var_name>_FILE`)
    3. `production`: fail close by raising `RuntimeError` (also rejecting weak/placeholder values)
    4. `development` / `test`: generate & cache a process-level ephemeral `secrets.token_hex(32)`
    """
    active_env = (app_env or os.getenv("APP_ENV") or "development").strip().lower()

    found = _read_optional_secret(env_var_name, secret_file_path)
    if found:
        if active_env == "production":
            return _validate_production_secret(env_var_name, found)
        return found

    if active_env == "production":
        raise RuntimeError(
            f"CRITICAL SECURITY ERROR: Required secret '{env_var_name}' is not set "
            "in production environment or Secret Manager mount. Failing closed."
        )

    with _EPHEMERAL_SECRET_LOCK:
        cached = _EPHEMERAL_SECRET_CACHE.get(env_var_name)
        if cached is None:
            logger.warning(
                "Generating process-cached ephemeral secret for '%s' in '%s' mode. Instance-isolated!",
                env_var_name,
                active_env,
            )
            cached = secrets.token_hex(32)
            _EPHEMERAL_SECRET_CACHE[env_var_name] = cached
        return cached


@dataclass(frozen=True)
class AppConfig:
    """Immutable runtime configuration for Stride (`127.0.0.1:8086` default)."""

    app_env: str = field(
        default_factory=lambda: os.getenv("APP_ENV", "development").strip().lower()
    )
    web_host: str = field(
        default_factory=lambda: os.getenv("WEB_UI_HOST", "127.0.0.1").strip()
    )
    web_port: int = field(
        default_factory=lambda: int(os.getenv("WEB_UI_PORT", "8086"))
    )
    public_base_url: str = field(
        default_factory=lambda: os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8086").strip().rstrip("/")
    )
    local_dev_auth: bool = field(
        default_factory=lambda: _env_bool("LOCAL_DEV_AUTH", default=True)
    )

    # Storage configuration (defaults to isolated :memory: SQLite when unset)
    storage_backend: str = field(
        default_factory=lambda: os.getenv("STORAGE_BACKEND", "sqlite").strip().lower()
    )
    sqlite_db_path: str = field(
        default_factory=lambda: os.getenv("SQLITE_DB_PATH", ":memory:").strip()
    )
    firestore_collection_prefix: str = field(
        default_factory=lambda: os.getenv("FIRESTORE_COLLECTION_PREFIX", "stride_prod").strip()
    )
    google_cloud_project: str = field(
        default_factory=lambda: os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
    )
    google_cloud_location: str = field(
        default_factory=lambda: os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1").strip()
    )

    # Session & CSRF secrets (resolved in __post_init__ against self.app_env)
    session_secret_key: str = ""
    session_secret_file: str | None = field(
        default_factory=lambda: os.getenv("SESSION_SECRET_FILE", "").strip() or None
    )
    csrf_secret_key: str = ""
    csrf_secret_file: str | None = field(
        default_factory=lambda: os.getenv("CSRF_SECRET_FILE", "").strip() or None
    )
    session_max_age_seconds: int = field(
        default_factory=lambda: int(os.getenv("SESSION_MAX_AGE_SECONDS", str(THIRTY_DAYS_SECONDS)))
    )
    oauth_state_ttl_seconds: int = OAUTH_STATE_TTL_SECONDS
    rate_limit_max_requests: int = field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "120"))
    )
    rate_limit_window_seconds: float = field(
        default_factory=lambda: float(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60.0"))
    )

    # Google OAuth 2.0 & invite-only gate
    google_oauth_client_id: str = field(
        default_factory=lambda: os.getenv("GOOGLE_OAUTH_CLIENT_ID", "").strip()
    )
    google_oauth_client_secret: str = field(
        default_factory=lambda: _read_optional_secret("GOOGLE_OAUTH_CLIENT_SECRET")
    )
    google_oauth_redirect_uri: str = field(
        default_factory=lambda: os.getenv(
            "GOOGLE_OAUTH_REDIRECT_URI",
            "",
        ).strip()
    )
    bootstrap_admin_emails: tuple[str, ...] = field(
        default_factory=lambda: _parse_email_csv(os.getenv("BOOTSTRAP_ADMIN_EMAILS", ""))
    )

    # Cloud Scheduler OIDC Cron Verification
    cron_oidc_audience: str = field(
        default_factory=lambda: os.getenv("CRON_OIDC_AUDIENCE", "").strip()
    )
    cron_service_account_email: str = field(
        default_factory=lambda: os.getenv("CRON_SERVICE_ACCOUNT_EMAIL", "").strip().lower()
    )

    # VAPID Web Push Reminders
    enable_web_push: bool = field(
        default_factory=lambda: _env_bool("ENABLE_WEB_PUSH", default=False)
    )
    vapid_subject: str = field(
        default_factory=lambda: os.getenv("VAPID_SUBJECT", "mailto:admin@example.com").strip()
    )
    vapid_public_key: str = field(
        default_factory=lambda: os.getenv("VAPID_PUBLIC_KEY", "").strip()
    )
    vapid_private_key: str = field(
        default_factory=lambda: _read_optional_secret("VAPID_PRIVATE_KEY")
    )

    # SMTP Email Reminders
    enable_smtp_email: bool = field(
        default_factory=lambda: _env_bool("ENABLE_SMTP_EMAIL", default=False)
    )
    smtp_host: str = field(
        default_factory=lambda: os.getenv("SMTP_HOST", "").strip()
    )
    smtp_port: int = field(
        default_factory=lambda: int(os.getenv("SMTP_PORT", "587"))
    )
    smtp_username: str = field(
        default_factory=lambda: os.getenv("SMTP_USERNAME", "").strip()
    )
    smtp_password: str = field(
        default_factory=lambda: _read_optional_secret("SMTP_PASSWORD")
    )
    smtp_from_email: str = field(
        default_factory=lambda: os.getenv("SMTP_FROM_EMAIL", "stride@example.com").strip()
    )
    smtp_use_tls: bool = field(
        default_factory=lambda: _env_bool("SMTP_USE_TLS", default=True)
    )

    # Objective 2x2 Diagnostic Thresholds (Q3, A-06)
    diag_adherence_cutoff_pct: int = field(
        default_factory=lambda: int(os.getenv("DIAG_ADHERENCE_CUTOFF_PCT", "70"))
    )
    diag_on_pace_tolerance_pct: int = field(
        default_factory=lambda: int(os.getenv("DIAG_ON_PACE_TOLERANCE_PCT", "-10"))
    )

    # Optional Single-Shot Gemini / Vertex AI Plan Drafter (F26, Q0, A-16, A-21)
    enable_ai_planner: bool = field(
        default_factory=lambda: _env_bool("ENABLE_AI_PLANNER", default=False)
    )
    stride_plan_model: str = field(
        default_factory=lambda: os.getenv("STRIDE_PLAN_MODEL", "gemini-3.8-flash").strip()
    )
    google_genai_use_vertexai: bool = field(
        default_factory=lambda: _env_bool(
            "GOOGLE_GENAI_USE_VERTEXAI",
            default=(os.getenv("APP_ENV", "development").strip().lower() == "production"),
        )
    )
    gemini_api_key: str | None = field(
        default_factory=lambda: _read_optional_secret("GEMINI_API_KEY") or None
    )
    ai_planner_max_requests_per_day: int = field(
        default_factory=lambda: int(os.getenv("AI_PLANNER_MAX_REQUESTS_PER_DAY", "10"))
    )
    ai_planner_timeout_seconds: int = field(
        default_factory=lambda: int(os.getenv("AI_PLANNER_TIMEOUT_SECONDS", "15"))
    )
    model_armor_template: str | None = field(
        default_factory=lambda: os.getenv("MODEL_ARMOR_TEMPLATE", "").strip() or None
    )

    def __post_init__(self) -> None:
        normalized_env = (self.app_env or "development").strip().lower()
        object.__setattr__(self, "app_env", normalized_env)
        object.__setattr__(self, "web_host", (self.web_host or "").strip())
        object.__setattr__(
            self,
            "public_base_url",
            (self.public_base_url or "").strip().rstrip("/"),
        )
        normalized_backend = (self.storage_backend or "").strip().lower()
        object.__setattr__(self, "storage_backend", normalized_backend)
        if normalized_backend not in ("sqlite", "firestore"):
            raise ValueError(
                f"Invalid STORAGE_BACKEND {self.storage_backend!r}; expected 'sqlite' or 'firestore'."
            )
        if self.session_max_age_seconds <= 0:
            raise ValueError("session_max_age_seconds must be positive.")
        if not (0 <= self.diag_adherence_cutoff_pct <= 100):
            raise ValueError("diag_adherence_cutoff_pct must be between 0 and 100.")
        if not (-100 <= self.diag_on_pace_tolerance_pct <= 100):
            raise ValueError("diag_on_pace_tolerance_pct must be between -100 and 100.")
        if (
            isinstance(self.ai_planner_max_requests_per_day, bool)
            or not (1 <= int(self.ai_planner_max_requests_per_day) <= 1000)
        ):
            raise ValueError("ai_planner_max_requests_per_day must be between 1 and 1000.")
        if (
            isinstance(self.ai_planner_timeout_seconds, bool)
            or not (1 <= int(self.ai_planner_timeout_seconds) <= 60)
        ):
            raise ValueError("ai_planner_timeout_seconds must be between 1 and 60.")

        object.__setattr__(self, "enable_ai_planner", bool(self.enable_ai_planner))
        object.__setattr__(
            self,
            "stride_plan_model",
            (self.stride_plan_model or "").strip() or "gemini-3.8-flash",
        )
        object.__setattr__(
            self,
            "model_armor_template",
            self.model_armor_template.strip() or None if self.model_armor_template else None,
        )
        cleaned_gemini_key = (
            self.gemini_api_key.strip() or None if self.gemini_api_key else None
        )
        if normalized_env == "production":
            # Production strictly uses Vertex AI + Application Default Credentials (A-16).
            object.__setattr__(self, "google_genai_use_vertexai", True)
            object.__setattr__(self, "gemini_api_key", None)
        else:
            object.__setattr__(
                self,
                "google_genai_use_vertexai",
                bool(self.google_genai_use_vertexai),
            )
            object.__setattr__(self, "gemini_api_key", cleaned_gemini_key)

        for str_attr in (
            "sqlite_db_path",
            "firestore_collection_prefix",
            "google_cloud_project",
            "google_cloud_location",
            "google_oauth_client_id",
            "google_oauth_client_secret",
            "google_oauth_redirect_uri",
            "cron_oidc_audience",
            "vapid_subject",
            "vapid_public_key",
            "vapid_private_key",
            "smtp_host",
            "smtp_username",
            "smtp_password",
            "smtp_from_email",
        ):
            object.__setattr__(self, str_attr, (getattr(self, str_attr) or "").strip())

        object.__setattr__(
            self,
            "cron_service_account_email",
            (self.cron_service_account_email or "").strip().lower(),
        )
        object.__setattr__(
            self,
            "session_secret_file",
            self.session_secret_file.strip() or None if self.session_secret_file else None,
        )
        object.__setattr__(
            self,
            "csrf_secret_file",
            self.csrf_secret_file.strip() or None if self.csrf_secret_file else None,
        )

        if isinstance(self.bootstrap_admin_emails, str):
            object.__setattr__(
                self,
                "bootstrap_admin_emails",
                _parse_email_csv(self.bootstrap_admin_emails),
            )
        else:
            object.__setattr__(
                self,
                "bootstrap_admin_emails",
                tuple(
                    sorted({e.strip().lower() for e in self.bootstrap_admin_emails if e and e.strip()})
                ),
            )

        raw_session_secret = self.session_secret_key or ""
        stripped_session_secret = raw_session_secret.strip()
        if raw_session_secret != "" and normalized_env == "production":
            object.__setattr__(
                self,
                "session_secret_key",
                _validate_production_secret("SESSION_SECRET_KEY", stripped_session_secret),
            )
        elif not stripped_session_secret:
            object.__setattr__(
                self,
                "session_secret_key",
                resolve_secret(
                    "SESSION_SECRET_KEY", self.session_secret_file, app_env=normalized_env
                ),
            )
        else:
            object.__setattr__(self, "session_secret_key", stripped_session_secret)

        raw_csrf_secret = self.csrf_secret_key or ""
        stripped_csrf_secret = raw_csrf_secret.strip()
        if raw_csrf_secret != "" and normalized_env == "production":
            object.__setattr__(
                self,
                "csrf_secret_key",
                _validate_production_secret("CSRF_SECRET_KEY", stripped_csrf_secret),
            )
        elif not stripped_csrf_secret:
            object.__setattr__(
                self,
                "csrf_secret_key",
                resolve_secret("CSRF_SECRET_KEY", self.csrf_secret_file, app_env=normalized_env),
            )
        else:
            object.__setattr__(self, "csrf_secret_key", stripped_csrf_secret)

    @property
    def is_local_dev_auth_allowed(self) -> bool:
        """Permits dev persona switching only outside production when LOCAL_DEV_AUTH is enabled."""
        return bool(self.local_dev_auth) and self.app_env != "production"


CONFIG = AppConfig()
