"""Step-0 Google Cloud authentication and Lakehouse preflight verification."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from spark_ml_lab.config import PROJECT_ID_RE, LabConfig, is_placeholder_project

CLOUD_PLATFORM_SCOPE = "https://www.googleapis.com/auth/cloud-platform"
BIGLAKE_ICEBERG_CONFIG_URL = "https://biglake.googleapis.com/iceberg/v1/restcatalog/v1/config"


class GcpPreflightError(RuntimeError):
    """Raised when Google Cloud project configuration, ADC, or IAM/quota preflight fails."""


def verify_gcp_preflight(
    require_gpu: bool = False,
    *,
    env_path: Path | None = None,
    environ: Mapping[str, str] | None = None,
    check_live_apis: bool = False,
) -> LabConfig:
    """Validate Step-0 GCP project and ADC credentials without any local Spark fallback.

    Follows `google-cloud-auth-verification`:
      1. Rejects missing or placeholder project IDs (`my-project-id`, empty, invalid syntax).
      2. Verifies Application Default Credentials (`google.auth.default`) and stops immediately
         with `gcloud auth application-default login` instructions if unauthenticated.
      3. Optionally probes BigLake Iceberg REST (`check_live_apis=True`) and regional L4 GPU
         quotas (`require_gpu=True`), distinguishing `401` auth errors from `403` IAM errors.
    """
    cfg = LabConfig.from_env(env_path=env_path, environ=environ)

    if not cfg.project_id or is_placeholder_project(cfg.project_id):
        raise GcpPreflightError(
            "GOOGLE_CLOUD_PROJECT is missing or set to a template placeholder "
            f"({cfg.project_id!r}). Set a real Google Cloud project ID in "
            "`workshops/apache-spark-ml/.env` (or export GOOGLE_CLOUD_PROJECT) before running "
            "Managed Spark workloads. Local Spark fallback is disabled by policy."
        )

    if not PROJECT_ID_RE.match(cfg.project_id):
        raise GcpPreflightError(
            f"Invalid GOOGLE_CLOUD_PROJECT format ({cfg.masked_project_id!r}). "
            "GCP project IDs must be 6-30 lowercase letters, digits, or hyphens."
        )

    try:
        import google.auth
        from google.auth.exceptions import DefaultCredentialsError
    except ImportError as exc:
        raise GcpPreflightError(
            "The `google-auth` package is not installed in the active virtual environment. "
            "Run `uv sync --directory workshops/apache-spark-ml` first."
        ) from exc

    try:
        creds, _ = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
    except DefaultCredentialsError as exc:
        raise GcpPreflightError(
            "No active Google Cloud Application Default Credentials (ADC) detected. "
            "HARD STOP: run `gcloud auth login` and `gcloud auth application-default login` "
            "in your terminal before executing Managed Spark workloads."
        ) from exc
    except Exception as exc:
        raise GcpPreflightError(
            f"Failed to load Application Default Credentials: {type(exc).__name__}: {exc}. "
            "Run `gcloud auth application-default login` to establish credentials."
        ) from exc

    if creds is None:
        raise GcpPreflightError(
            "google.auth.default() returned None credentials. "
            "Run `gcloud auth application-default login` before proceeding."
        )

    if require_gpu and not cfg.gpu_location.strip():
        raise GcpPreflightError(
            "GOOGLE_CLOUD_GPU_LOCATION must be non-empty when `require_gpu=True`."
        )

    if check_live_apis:
        _probe_live_lakehouse_and_gpu(cfg, creds, require_gpu=require_gpu)

    return cfg


def _probe_live_lakehouse_and_gpu(
    cfg: LabConfig,
    creds: Any,
    *,
    require_gpu: bool,
) -> None:
    """Verify BigLake Iceberg REST reachability and optional NVIDIA L4 GPU quota."""
    from google.auth.transport.requests import AuthorizedSession

    session = AuthorizedSession(creds)
    headers = {
        "x-goog-user-project": cfg.project_id,
        "X-Iceberg-Access-Delegation": "vended-credentials",
    }
    resp = session.get(
        BIGLAKE_ICEBERG_CONFIG_URL,
        params={"warehouse": "gs://lakehouse-public-data"},
        headers=headers,
        timeout=20,
    )
    if resp.status_code == 401:
        raise GcpPreflightError(
            "ADC token was rejected with HTTP 401 by BigLake Iceberg REST Catalog. "
            "Re-authenticate via `gcloud auth application-default login`."
        )
    if resp.status_code == 403:
        raise GcpPreflightError(
            f"Authenticated principal received HTTP 403 Forbidden on project "
            f"{cfg.masked_project_id} when probing BigLake Iceberg REST Catalog. "
            "Do NOT re-run `gcloud auth login`; instead enable `biglake.googleapis.com` and "
            "grant `roles/biglake.viewer` / `roles/serviceusage.serviceUsageConsumer`."
        )
    if resp.status_code >= 400:
        raise GcpPreflightError(
            f"BigLake Iceberg REST preflight returned HTTP {resp.status_code}: {resp.text[:240]}"
        )

    if require_gpu:
        quota_url = (
            f"https://compute.googleapis.com/compute/v1/projects/{cfg.project_id}"
            f"/regions/{cfg.gpu_location}"
        )
        q_resp = session.get(quota_url, timeout=20)
        if q_resp.status_code == 403:
            raise GcpPreflightError(
                f"HTTP 403 checking Compute Engine GPU quotas in {cfg.gpu_location} "
                f"for project {cfg.masked_project_id}. Ensure `compute.googleapis.com` is enabled."
            )
        if q_resp.status_code == 200:
            quotas = q_resp.json().get("quotas", [])
            for item in quotas:
                if item.get("metric") in {"NVIDIA_L4_GPUS", "PREEMPTIBLE_NVIDIA_L4_GPUS"}:
                    limit = float(item.get("limit", 0.0))
                    usage = float(item.get("usage", 0.0))
                    if limit - usage >= 1.0:
                        break
            else:
                # Only fail if NVIDIA_L4_GPUS was explicitly reported as 0
                l4_entries = [q for q in quotas if q.get("metric") == "NVIDIA_L4_GPUS"]
                if l4_entries and float(l4_entries[0].get("limit", 0.0)) < 1.0:
                    raise GcpPreflightError(
                        f"Regional NVIDIA_L4_GPUS quota in {cfg.gpu_location} is 0. "
                        "Set GOOGLE_CLOUD_GPU_LOCATION to a region with L4 GPU quota >= 1."
                    )
