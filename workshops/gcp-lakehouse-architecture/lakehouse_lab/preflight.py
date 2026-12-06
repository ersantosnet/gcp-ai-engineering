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
"""Step-0 Google Cloud authentication, Colab Enterprise guard, RAPT check, and API preflight."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from lakehouse_lab.config import PROJECT_ID_RE, LakehouseConfig, is_placeholder_project
from lakehouse_lab.sanitizer import sanitize_text

CLOUD_PLATFORM_SCOPE: str = "https://www.googleapis.com/auth/cloud-platform"
DEFAULT_REQUIRED_APIS: tuple[str, ...] = (
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "bigqueryconnection.googleapis.com",
    "biglake.googleapis.com",
    "dataplex.googleapis.com",
    "storage.googleapis.com",
    "dlp.googleapis.com",
    "modelarmor.googleapis.com",
    "aiplatform.googleapis.com",
)


class LakehousePreflightError(RuntimeError):
    """Raised when GCP project configuration, ADC/RAPT credentials, or API preflight fails."""

    def __init__(self, message: str, *, exit_code: int = 2, hint: str = "") -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.hint = hint


def is_colab_enterprise(environ: Mapping[str, str] | None = None) -> bool:
    """Return True when executing inside Google Cloud Colab Enterprise."""
    active_env = os.environ if environ is None else environ
    return active_env.get("VERTEX_PRODUCT", "").strip().upper() == "COLAB_ENTERPRISE"


def maybe_authenticate_colab(environ: Mapping[str, str] | None = None) -> bool:
    """Invoke `google.colab.auth.authenticate_user()` only in consumer Colab runtimes.

    Colab Enterprise injects workspace credentials automatically via runtime ADC, so
    explicit interactive Colab auth is skipped there.
    """
    if "google.colab" not in sys.modules or is_colab_enterprise(environ):
        return False
    from google.colab import auth as colab_auth  # type: ignore[import-not-found]

    colab_auth.authenticate_user()
    return True


def _setup_hint() -> str:
    return (
        "Configure live Google Cloud settings in `.env` (gitignored) or your shell:\n"
        "  export GOOGLE_CLOUD_PROJECT=<your-gcp-project-id>\n"
        "  export GOOGLE_CLOUD_LOCATION=global\n"
        "  export GOOGLE_CLOUD_REGION=us-central1\n"
        "  export BQ_LOCATION=us-central1\n"
        "  gcloud auth application-default login\n"
        "Or preview plans offline with `--print-plan`."
    )


def _is_rapt_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(needle in msg for needle in ("invalid_rapt", "rapt", "reauth"))


def _extract_secret(creds: Any) -> tuple[str, ...]:
    raw_val = getattr(creds, "token", None)
    if isinstance(raw_val, str) and raw_val.strip():
        return (raw_val.strip(),)
    return ()


def _refresh_adc(creds: Any, cfg: LakehouseConfig) -> None:
    """Refresh ADC credentials and fail fast on expired Argolis/Enterprise RAPT sessions."""
    if bool(getattr(creds, "valid", False)) and not bool(getattr(creds, "expired", False)):
        return
    refresh_fn = getattr(creds, "refresh", None)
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
            extra_secrets=_extract_secret(creds),
        )
        if _is_rapt_error(exc):
            raise LakehousePreflightError(
                f"Argolis/Enterprise RAPT reauthentication required (`invalid_rapt`) for project "
                f"`{cfg.masked_project}`: {safe_err}",
                exit_code=2,
                hint=(
                    "Re-authenticate your session with `gcloud auth login` and "
                    "`gcloud auth application-default login`."
                ),
            ) from exc
        raise LakehousePreflightError(
            f"ADC credential refresh failed for project `{cfg.masked_project}`: {safe_err}",
            exit_code=2,
            hint="Run `gcloud auth application-default login` to refresh credentials.",
        ) from exc
    except Exception as exc:
        safe_err = sanitize_text(
            f"{type(exc).__name__}: {exc}",
            project_id=cfg.project_id,
            mode="mask",
            extra_secrets=_extract_secret(creds),
        )
        raise LakehousePreflightError(
            f"Unexpected ADC refresh error for project `{cfg.masked_project}`: {safe_err}",
            exit_code=2,
            hint="Run `gcloud auth application-default login` to refresh credentials.",
        ) from exc


def _probe_apis(cfg: LakehouseConfig, creds: Any, required_apis: Sequence[str]) -> list[str]:
    """Verify required Google Cloud APIs are ENABLED using Service Usage REST."""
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
                extra_secrets=_extract_secret(creds),
            )
            hint = (
                "Re-authenticate with `gcloud auth login` and `gcloud auth application-default login`."
                if _is_rapt_error(exc)
                else "Run `gcloud auth application-default login` to refresh credentials."
            )
            raise LakehousePreflightError(
                f"ADC refresh failed while checking `{api}` on `{cfg.masked_project}`: {safe_err}",
                exit_code=2,
                hint=hint,
            ) from exc
        except TransportError as exc:
            safe_err = sanitize_text(
                f"{type(exc).__name__}: {exc}",
                project_id=cfg.project_id,
                mode="mask",
                extra_secrets=_extract_secret(creds),
            )
            raise LakehousePreflightError(
                f"Network error checking `{api}` on `{cfg.masked_project}`: {safe_err}",
                exit_code=2,
                hint="Verify outbound HTTPS connectivity and rerun preflight.",
            ) from exc

        if resp.status_code == 401:
            raise LakehousePreflightError(
                f"ADC credentials returned HTTP 401 checking `{api}` on `{cfg.masked_project}`.",
                exit_code=2,
                hint="Run `gcloud auth application-default login` to refresh credentials.",
            )
        if resp.status_code == 403:
            raise LakehousePreflightError(
                f"Principal returned HTTP 403 checking `{api}` on `{cfg.masked_project}`.",
                exit_code=2,
                hint=(
                    "Enable `serviceusage.googleapis.com` and grant "
                    "`roles/serviceusage.serviceUsageConsumer`."
                ),
            )
        if resp.status_code >= 400:
            snippet = sanitize_text(
                (getattr(resp, "text", "") or "")[:1024],
                project_id=cfg.project_id,
                mode="mask",
                extra_secrets=_extract_secret(creds),
            )[:200]
            raise LakehousePreflightError(
                f"Service Usage check for `{api}` failed with HTTP {resp.status_code}: {snippet}",
                exit_code=2,
            )

        payload = resp.json()
        if str(payload.get("state", "")).upper() == "ENABLED":
            enabled.append(api)
        else:
            disabled.append(api)

    if disabled:
        raise LakehousePreflightError(
            f"Required Google Cloud APIs are disabled in `{cfg.masked_project}`: "
            f"{', '.join(disabled)}.",
            exit_code=2,
            hint=(
                f"Enable them with: gcloud services enable {' '.join(disabled)} "
                "--project=$GOOGLE_CLOUD_PROJECT"
            ),
        )
    return enabled


def verify_gcp_preflight(
    *,
    env_path: Path | None = None,
    environ: Mapping[str, str] | None = None,
    check_live_apis: bool = True,
    require_project: bool = True,
    required_apis: Sequence[str] = DEFAULT_REQUIRED_APIS,
) -> LakehouseConfig:
    """Validate project config, ADC/RAPT freshness, and required live Google Cloud APIs."""
    maybe_authenticate_colab(environ)
    cfg = LakehouseConfig.from_env(environ=environ, env_path=env_path)

    if require_project and (
        is_placeholder_project(cfg.project_id) or not PROJECT_ID_RE.match(cfg.project_id)
    ):
        raise LakehousePreflightError(
            f"Invalid or placeholder GOOGLE_CLOUD_PROJECT ({cfg.project_id!r}).",
            exit_code=2,
            hint=_setup_hint(),
        )

    if not check_live_apis and not require_project:
        return cfg

    import google.auth
    from google.auth.exceptions import DefaultCredentialsError

    try:
        creds, adc_project = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
    except DefaultCredentialsError as exc:
        raise LakehousePreflightError(
            "Google Cloud Application Default Credentials (ADC) were not found.",
            exit_code=2,
            hint=_setup_hint(),
        ) from exc

    if is_placeholder_project(cfg.project_id) and adc_project and PROJECT_ID_RE.match(adc_project):
        cfg = LakehouseConfig(
            project_id=adc_project,
            location=cfg.location,
            region=cfg.region,
            bq_location=cfg.bq_location,
            bq_dataset=cfg.bq_dataset,
            bq_connection=cfg.bq_connection,
            lakehouse_catalog=cfg.lakehouse_catalog,
            iceberg_namespace=cfg.iceberg_namespace,
            max_bytes_billed=cfg.max_bytes_billed,
            dlp_template_id=cfg.dlp_template_id,
            model_armor_template_id=cfg.model_armor_template_id,
            gemini_model=cfg.gemini_model,
            gemini_lite_model=cfg.gemini_lite_model,
            gemini_pro_model=cfg.gemini_pro_model,
            gemini_live_model=cfg.gemini_live_model,
            embedding_model=cfg.embedding_model,
            studio_port=cfg.studio_port,
            owner_tag=cfg.owner_tag,
        )

    if check_live_apis:
        _refresh_adc(creds, cfg)
        if required_apis:
            _probe_apis(cfg, creds, required_apis)

    return cfg


__all__ = [
    "CLOUD_PLATFORM_SCOPE",
    "DEFAULT_REQUIRED_APIS",
    "LakehousePreflightError",
    "is_colab_enterprise",
    "maybe_authenticate_colab",
    "verify_gcp_preflight",
]
