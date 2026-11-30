"""Multi-tiered configuration and secret resolution (`backend/config.py`).

Enforces `mandatory-secure-web-skills`:
- Zero hardcoded secret literals or literal fallback strings in code.
- Resolution order: Environment Variable -> Local Secret File -> Ephemeral CSPRNG (`secrets.token_hex(32)`)
  with a loud instance-isolation warning in development/test; strict fail-close (`RuntimeError`) in production.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import os
from pathlib import Path
import secrets

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("stride.config")


def resolve_secret(
    env_var_name: str,
    secret_file_path: str | None = None,
    app_env: str | None = None,
) -> str:
  """Resolves a cryptographic secret using the secure multi-tiered pattern.

  1. Environment variable (`env_var_name`)
  2. Local secret file (`secret_file_path`, if present on disk)
  3. In `production`: Fail close (`RuntimeError`)
  4. In `development`/`test`: Generate ephemeral `secrets.token_hex(32)` and log a warning.
  """
  active_env = (app_env or os.getenv("APP_ENV") or "development").strip().lower()

  env_val = os.getenv(env_var_name)
  if env_val and env_val.strip():
    return env_val.strip()

  if secret_file_path:
    candidate = Path(secret_file_path).resolve()
    if candidate.is_file():
      file_val = candidate.read_text(encoding="utf-8").strip()
      if file_val:
        return file_val

  if active_env == "production":
    raise RuntimeError(
        f"CRITICAL SECURITY ERROR: Required secret '{env_var_name}' is not set "
        "in production environment or Secret Manager mount. Failing closed."
    )

  logger.warning(
      "Generating ephemeral secret for '%s' in '%s' mode. Instance-isolated!",
      env_var_name,
      active_env,
  )
  return secrets.token_hex(32)


@dataclass(frozen=True)
class AppConfig:
  """Immutable application configuration for StrideAI."""

  app_env: str = field(
      default_factory=lambda: os.getenv("APP_ENV", "development").strip().lower()
  )
  web_host: str = field(
      default_factory=lambda: os.getenv("WEB_UI_HOST", "127.0.0.1").strip()
  )
  web_port: int = field(
      default_factory=lambda: int(os.getenv("WEB_UI_PORT", "8085"))
  )
  local_dev_auth: bool = field(
      default_factory=lambda: os.getenv("LOCAL_DEV_AUTH", "true").lower()
      in ("1", "true", "yes")
  )
  storage_backend: str = field(
      default_factory=lambda: os.getenv("STORAGE_BACKEND", "sqlite")
      .strip()
      .lower()
  )
  sqlite_db_path: str = field(
      default_factory=lambda: os.getenv("SQLITE_DB_PATH", ":memory:").strip()
  )
  firestore_collection_prefix: str = field(
      default_factory=lambda: os.getenv(
          "FIRESTORE_COLLECTION_PREFIX", "stride_prod"
      ).strip()
  )
  google_cloud_project: str = field(
      default_factory=lambda: os.getenv(
          "GOOGLE_CLOUD_PROJECT", "demo-gcp-free-tier"
      ).strip()
  )
  google_cloud_location: str = field(
      default_factory=lambda: os.getenv(
          "GOOGLE_CLOUD_LOCATION", "us-central1"
      ).strip()
  )
  gemini_fast_model: str = field(
      default_factory=lambda: os.getenv(
          "GEMINI_FAST_MODEL", "gemini-3.5-flash-lite"
      ).strip()
  )
  gemini_coach_model: str = field(
      default_factory=lambda: os.getenv(
          "GEMINI_COACH_MODEL", "gemini-3.8-flash"
      ).strip()
  )
  enable_live_llm: bool = field(
      default_factory=lambda: os.getenv("ENABLE_LIVE_LLM", "false").lower()
      in ("1", "true", "yes")
  )
  google_oauth_client_id: str = field(
      default_factory=lambda: os.getenv("GOOGLE_OAUTH_CLIENT_ID", "").strip()
  )
  session_secret_key: str = field(
      default_factory=lambda: resolve_secret("SESSION_SECRET_KEY")
  )
  csrf_secret_key: str = field(
      default_factory=lambda: resolve_secret("CSRF_SECRET_KEY")
  )
  session_max_age_seconds: int = 86400  # 24 hours bounded session lifetime


CONFIG = AppConfig()
