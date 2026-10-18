"""GCP Environment & Credential Preflight Validator (`mlops_lab.preflight`)."""

from __future__ import annotations

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class PreflightConfig:
    project_id: str
    location: str
    staging_bucket: str
    bq_dataset: str


def load_preflight_config(project_override: str | None = None, location_override: str | None = None) -> PreflightConfig:
    project_id = (
        project_override
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or os.environ.get("GCP_PROJECT_ID")
        or "my-gcp-project-id"
    )
    location = location_override or os.environ.get("GOOGLE_CLOUD_LOCATION") or "us-central1"
    staging_bucket = os.environ.get("MLOPS_STAGING_BUCKET") or f"gs://{project_id}-mlops-staging-{location}"
    bq_dataset = os.environ.get("BQ_DATASET_ID") or "agent_platform_mlops_workshop"
    return PreflightConfig(
        project_id=project_id,
        location=location,
        staging_bucket=staging_bucket,
        bq_dataset=bq_dataset,
    )


def verify_live_preflight(config: PreflightConfig) -> tuple[bool, str]:
    """Verify ADC credentials and non-placeholder project ID before `--live` execution."""
    if not config.project_id or config.project_id in {"my-gcp-project-id", "your-project-id", "enterprise-mlops-prod"}:
        return (
            False,
            "GOOGLE_CLOUD_PROJECT is not set to a real GCP project ID. Export GOOGLE_CLOUD_PROJECT=<your-project> or pass --project.",
        )
    try:
        import google.auth
        creds, detected_project = google.auth.default()
        if creds is None:
            return False, "No Application Default Credentials (ADC) found. Run `gcloud auth application-default login`."
    except Exception as exc:
        return False, f"ADC credential verification failed: {exc}"
    return True, f"Verified ADC credentials for project `{config.project_id}` in `{config.location}`."
