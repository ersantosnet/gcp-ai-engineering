# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Step-0 Google Cloud authentication, Colab Enterprise guard, and API preflight."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from bq_ai_lab.config import PROJECT_ID_RE, BqAiConfig, is_placeholder_project
from bq_ai_lab.sanitizer import sanitize_text

CLOUD_PLATFORM_SCOPE: str = "https://www.googleapis.com/auth/cloud-platform"
DEFAULT_REQUIRED_APIS: tuple[str, ...] = (
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "bigqueryconnection.googleapis.com",
    "aiplatform.googleapis.com",
    "storage.googleapis.com",
    "dlp.googleapis.com",
    "modelarmor.googleapis.com",
)


class BqAiPreflightError(RuntimeError):
    """Raised when GCP project configuration, ADC/RAPT, or API preflight fails."""

    def __init__(self, message: str, *, exit_code: int = 2, hint: str = "") -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.hint = hint


def is_colab_enterprise(environ: Mapping[str, str] | None = None) -> bool:
    """Return True when running inside Google Cloud Colab Enterprise."""
    active_env = os.environ if environ is None else environ
    return active_env.get("VERTEX_PRODUCT", "").strip().upper() == "COLAB_ENTERPRISE"


def maybe_authenticate_colab(environ: Mapping[str, str] | None = None) -> bool:
    """Trigger `google.colab.auth.authenticate_user()` only in consumer Colab.

    Colab Enterprise injects workspace credentials automatically via Vertex AI
    runtime ADC, so calling `authenticate_user()` there is skipped.
    """
    if "google.colab" not in sys.modules or is_colab_enterprise(environ):
        return False
    from google.colab import auth as colab_auth  # type: ignore[import-not-found]

    colab_auth.authenticate_user()
    return True


def _setup_guidance() -> str:
    return (
        "Configure live Google Cloud credentials in `.env` (gitignored) or your shell:\n"
        "  export GOOGLE_CLOUD_PROJECT=<your-gcp-project-id>\n"
        "  export GOOGLE_CLOUD_LOCATION=global\n"
        "  export GOOGLE_CLOUD_REGION=us-central1\n"
        "  export BQ_LOCATION=US\n"
        "  gcloud auth application-default login\n"
        "Or inspect rendered SQL offline using `--print-plan`."
    )


def _is_rapt_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(token in msg for token in ("invalid_rapt", "rapt", "reauth"))


def _extract_token_secret(creds: Any) -> tuple[str, ...]:
    token = getattr(creds, "token", None)
    if isinstance(token, str) and token.strip():
        return (token.strip(),)
    return ()


def _refresh_adc_credentials(creds: Any, cfg: BqAiConfig) -> None:
    """Fail fast on expired OAuth tokens or Argolis RAPT reauth expiry."""
    valid = bool(getattr(creds, "valid", False))
    expired = bool(getattr(creds, "expired", False))
    refresh_fn = getattr(creds, "refresh", None)
    if valid and not expired:
        return
    if not callable(refresh_fn):
        return

    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request

    try:
        refresh_fn(Request())
    except RefreshError as exc:
        safe_err = sanitize_text(
            f"{type(exc).__name__}: {exc}",
            project_id=cfg.project_id,
            mode="mask",
            extra_secrets=_extract_token_secret(creds),
        )
        if _is_rapt_error(exc):
            raise BqAiPreflightError(
                f"Argolis/Enterprise RAPT reauthentication required for project "
                f"`{cfg.masked_project_id}` ({safe_err}).",
                exit_code=2,
                hint=(
                    "Re-authenticate your ADC session with: "
                    "`gcloud auth login` and `gcloud auth application-default login`."
                ),
            ) from exc
        raise BqAiPreflightError(
            f"ADC credential refresh failed for project `{cfg.masked_project_id}`: {safe_err}",
            exit_code=2,
            hint="Run `gcloud auth application-default login` to refresh credentials.",
        ) from exc
    except Exception as exc:
        safe_err = sanitize_text(
            f"{type(exc).__name__}: {exc}",
            project_id=cfg.project_id,
            mode="mask",
            extra_secrets=_extract_token_secret(creds),
        )
        raise BqAiPreflightError(
            f"Unexpected ADC refresh error for project `{cfg.masked_project_id}`: {safe_err}",
            exit_code=2,
            hint="Run `gcloud auth application-default login` to refresh credentials.",
        ) from exc


def _probe_required_apis(
    cfg: BqAiConfig,
    creds: Any,
    required_apis: Sequence[str],
) -> list[str]:
    """Verify required Google Cloud APIs are ENABLED via Service Usage."""
    from google.auth.exceptions import RefreshError, TransportError
    from google.auth.transport.requests import AuthorizedSession

    session = AuthorizedSession(creds)
    headers = {"x-goog-user-project": cfg.project_id}
    enabled: list[str] = []
    disabled: list[str] = []

    for api in required_apis:
        url = (
            f"https://serviceusage.googleapis.com/v1/projects/{cfg.project_id}"
            f"/services/{api}"
        )
        try:
            resp = session.get(url, headers=headers, timeout=20)
        except RefreshError as exc:
            safe_err = sanitize_text(
                f"{type(exc).__name__}: {exc}",
                project_id=cfg.project_id,
                mode="mask",
                extra_secrets=_extract_token_secret(creds),
            )
            hint = (
                "Re-authenticate with `gcloud auth login` and `gcloud auth application-default login`."
                if _is_rapt_error(exc)
                else "Run `gcloud auth application-default login` to refresh credentials."
            )
            raise BqAiPreflightError(
                f"ADC refresh failed while checking `{api}` on `{cfg.masked_project_id}`: {safe_err}",
                exit_code=2,
                hint=hint,
            ) from exc
        except TransportError as exc:
            safe_err = sanitize_text(
                f"{type(exc).__name__}: {exc}",
                project_id=cfg.project_id,
                mode="mask",
                extra_secrets=_extract_token_secret(creds),
            )
            raise BqAiPreflightError(
                f"Network error checking `{api}` on `{cfg.masked_project_id}`: {safe_err}",
                exit_code=2,
                hint="Verify network connectivity and rerun preflight.",
            ) from exc

        if resp.status_code == 401:
            raise BqAiPreflightError(
                f"ADC credentials were rejected with HTTP 401 checking `{api}` on "
                f"`{cfg.masked_project_id}`.",
                exit_code=2,
                hint="Run `gcloud auth application-default login` to refresh credentials.",
            )
        if resp.status_code == 403:
            raise BqAiPreflightError(
                f"Authenticated principal received HTTP 403 checking `{api}` on "
                f"`{cfg.masked_project_id}`.",
                exit_code=2,
                hint=(
                    "Enable `serviceusage.googleapis.com` and grant "
                    "`roles/serviceusage.serviceUsageConsumer`."
                ),
            )
        if resp.status_code >= 400:
            snippet = sanitize_text(
                (getattr(resp, "text", "") or "")[:2048],
                project_id=cfg.project_id,
                mode="mask",
                extra_secrets=_extract_token_secret(creds),
            )[:200]
            raise BqAiPreflightError(
                f"Service Usage check for `{api}` returned HTTP {resp.status_code}: {snippet}",
                exit_code=2,
            )
        payload = resp.json()
        if str(payload.get("state", "")).upper() == "ENABLED":
            enabled.append(api)
        else:
            disabled.append(api)

    if disabled:
        joined = " ".join(disabled)
        raise BqAiPreflightError(
            f"Required Google Cloud APIs are disabled in project `{cfg.masked_project_id}`: "
            f"{', '.join(disabled)}.",
            exit_code=2,
            hint=f"Enable them with: gcloud services enable {joined} --project=$GOOGLE_CLOUD_PROJECT",
        )
    return enabled


def verify_gcp_preflight(
    *,
    env_path: Path | None = None,
    environ: Mapping[str, str] | None = None,
    check_live_apis: bool = False,
    required_apis: Sequence[str] = DEFAULT_REQUIRED_APIS,
    refresh_token: bool | None = None,
) -> BqAiConfig:
    """Validate project configuration, ADC/RAPT freshness, and optional live APIs.

    When `check_live_apis=False` (default), validates local project settings and ADC
    discovery without making outbound network requests. When `check_live_apis=True`
    (or `refresh_token=True`), eagerly refreshes ADC to fail fast on expired Argolis
    RAPT sessions (`invalid_rapt`) and verifies `required_apis` via Service Usage.
    Never prints raw credentials or unmasked project IDs.
    """
    cfg = BqAiConfig.from_env(env_path=env_path, environ=environ)

    if not cfg.project_id or is_placeholder_project(cfg.project_id):
        raise BqAiPreflightError(
            f"GOOGLE_CLOUD_PROJECT is missing or set to a placeholder ({cfg.project_id!r}). "
            "Live BigQuery AI workloads require a real Google Cloud project ID.",
            exit_code=2,
            hint=_setup_guidance(),
        )

    if not PROJECT_ID_RE.match(cfg.project_id):
        raise BqAiPreflightError(
            f"Invalid GOOGLE_CLOUD_PROJECT format ({cfg.masked_project_id!r}). "
            "GCP project IDs must be 6-30 lowercase letters, digits, or hyphens.",
            exit_code=2,
            hint=_setup_guidance(),
        )

    try:
        import google.auth
        from google.auth.exceptions import DefaultCredentialsError, RefreshError
    except ImportError as exc:
        raise BqAiPreflightError(
            "The `google-auth` package is not installed in the active virtual environment.",
            exit_code=2,
            hint="Run `uv sync --directory workshops/bigquery-ai-ml-bigframes` first.",
        ) from exc

    try:
        creds, _ = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
    except DefaultCredentialsError as exc:
        raise BqAiPreflightError(
            f"No active Google Cloud Application Default Credentials (ADC) detected for "
            f"`{cfg.masked_project_id}`.",
            exit_code=2,
            hint=_setup_guidance(),
        ) from exc
    except RefreshError as exc:
        safe_err = sanitize_text(
            f"{type(exc).__name__}: {exc}",
            project_id=cfg.project_id,
            mode="mask",
        )
        hint = (
            "Re-authenticate your ADC session with: "
            "`gcloud auth login` and `gcloud auth application-default login`."
            if _is_rapt_error(exc)
            else _setup_guidance()
        )
        raise BqAiPreflightError(
            f"ADC/RAPT credential error for `{cfg.masked_project_id}`: {safe_err}",
            exit_code=2,
            hint=hint,
        ) from exc
    except Exception as exc:
        safe_err = sanitize_text(
            f"{type(exc).__name__}: {exc}",
            project_id=cfg.project_id,
            mode="mask",
        )
        raise BqAiPreflightError(
            f"Failed to load Application Default Credentials for `{cfg.masked_project_id}`: "
            f"{safe_err}",
            exit_code=2,
            hint=_setup_guidance(),
        ) from exc

    if creds is None:
        raise BqAiPreflightError(
            f"google.auth.default() returned None credentials for `{cfg.masked_project_id}`.",
            exit_code=2,
            hint=_setup_guidance(),
        )

    should_refresh = check_live_apis if refresh_token is None else refresh_token
    if should_refresh:
        _refresh_adc_credentials(creds, cfg)

    if environ is None:
        cfg.apply_warning_free_env()

    if check_live_apis and required_apis:
        _probe_required_apis(cfg, creds, required_apis)

    return cfg


__all__ = [
    "CLOUD_PLATFORM_SCOPE",
    "DEFAULT_REQUIRED_APIS",
    "BqAiPreflightError",
    "is_colab_enterprise",
    "maybe_authenticate_colab",
    "verify_gcp_preflight",
]
