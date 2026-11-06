"""Google Cloud pre-flight helpers for the 20 ``☁️ scale_on_gcp`` notebooks.

Bridges Google Cloud's interactive Colab / Workbench ``# @param`` notebook pattern with
``learning/.env`` local configuration while enforcing quality gate ``Q10`` (never echoing
unmasked ``GOOGLE_CLOUD_PROJECT`` identifiers into saved notebook outputs).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from dataclasses import dataclass

from learnkit import colab, paths

__all__ = [
    "GCPConfig",
    "PLACEHOLDER_LOCATIONS",
    "PLACEHOLDER_PROJECTS",
    "is_placeholder_location",
    "is_placeholder_project",
    "mask_project_id",
    "preflight",
]

PLACEHOLDER_PROJECTS: frozenset[str] = frozenset({
    "",
    "[your-project-id]",
    "my-project",
    "my-project-id",
    "my-gcp-project-id",
    "project-id",
    "your-project",
    "your-project-id",
    "your-gcp-project-id",
    "example-project",
})

PLACEHOLDER_LOCATIONS: frozenset[str] = frozenset({
    "",
    "[your-gcp-location]",
    "[your-gcp-region]",
    "your-location",
    "your-region",
})


@dataclass(frozen=True)
class GCPConfig:
    """Resolved Google Cloud configuration for a ``☁️ scale_on_gcp`` notebook."""

    project_id: str
    location: str
    is_placeholder: bool
    masked_project: str
    labels: dict[str, str]


def is_placeholder_project(value: str | None) -> bool:
    """Return ``True`` if ``value`` is unset or a template placeholder."""
    if value is None:
        return True
    cleaned = value.strip()
    return cleaned in PLACEHOLDER_PROJECTS or (cleaned.startswith("[") and cleaned.endswith("]"))


def is_placeholder_location(value: str | None) -> bool:
    """Return ``True`` if ``value`` is unset or a template placeholder."""
    if value is None:
        return True
    cleaned = value.strip()
    return cleaned in PLACEHOLDER_LOCATIONS or (cleaned.startswith("[") and cleaned.endswith("]"))


def mask_project_id(project_id: str | None) -> str:
    """Return a ``Q10``-safe masked display string that never leaks a real GCP project ID."""
    if is_placeholder_project(project_id):
        return (project_id or "my-project-id").strip() or "my-project-id"
    cleaned = (project_id or "").strip()
    if len(cleaned) <= 6:
        return "***"
    return f"{cleaned[:3]}***{cleaned[-2:]}"


def _colab_userdata_get(key: str) -> str:
    """Best-effort lookup in Google Colab's ``userdata`` secrets store."""
    if "google.colab" not in sys.modules:
        return ""
    try:
        from google.colab import userdata  # type: ignore[import-not-found]

        val = userdata.get(key)
        return str(val).strip() if val else ""
    except Exception:
        return ""


def _adc_default_project() -> str:
    """Best-effort project lookup via ``google.auth.default()`` on remote notebook runtimes."""
    try:
        import google.auth  # type: ignore[import-not-found]

        _, proj = google.auth.default()
        return str(proj).strip() if proj else ""
    except Exception:
        return ""


def _iter_project_candidates(project_id: str | None) -> Iterator[str]:
    yield (project_id or "").strip()
    yield os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    yield os.environ.get("GCP_PROJECT_ID", "").strip()
    if colab.is_remote_notebook_runtime():
        yield os.environ.get("CLOUDSDK_CORE_PROJECT", "").strip()
        yield _colab_userdata_get("GOOGLE_CLOUD_PROJECT")
        yield _colab_userdata_get("GCP_PROJECT_ID")
        yield _adc_default_project()


def _iter_location_candidates(location: str | None) -> Iterator[str]:
    yield (location or "").strip()
    yield os.environ.get("GOOGLE_CLOUD_LOCATION", "").strip()
    yield os.environ.get("GOOGLE_CLOUD_REGION", "").strip()
    yield _colab_userdata_get("GOOGLE_CLOUD_LOCATION")
    yield _colab_userdata_get("GOOGLE_CLOUD_REGION")


def preflight(
    *,
    folder: str,
    project_id: str | None = None,
    location: str | None = None,
    default_location: str = "us-central1",
    quiet: bool = False,
) -> GCPConfig:
    """Resolve ``PROJECT_ID`` and ``LOCATION`` across ``# @param``, ``.env``, and remote runtimes.

    * Synchronizes ``GOOGLE_CLOUD_LOCATION`` and ``GOOGLE_CLOUD_REGION`` in ``os.environ``.
    * Updates ``os.environ["GOOGLE_CLOUD_PROJECT"]`` and ``os.environ["GCP_PROJECT_ID"]`` when a
      real ``project_id`` is resolved.
    * Prints a ``Q10``-safe summary using :func:`mask_project_id` unless ``quiet=True``.
    """
    paths.load_dotenv(paths.LEARNING_ROOT / ".env")
    paths.sync_gcp_location_env()

    candidate_project = next(
        (c for c in _iter_project_candidates(project_id) if not is_placeholder_project(c)),
        "my-project-id",
    )
    resolved_location = next(
        (c for c in _iter_location_candidates(location) if not is_placeholder_location(c)),
        None,
    )
    used_default_location = resolved_location is None
    candidate_location = resolved_location or default_location

    placeholder = is_placeholder_project(candidate_project)
    if not placeholder:
        os.environ["GOOGLE_CLOUD_PROJECT"] = candidate_project
        os.environ["GCP_PROJECT_ID"] = candidate_project
    os.environ["GOOGLE_CLOUD_LOCATION"] = candidate_location
    os.environ["GOOGLE_CLOUD_REGION"] = candidate_location
    if used_default_location:
        paths._DOTENV_MANAGED_ENV["GOOGLE_CLOUD_LOCATION"] = candidate_location
        paths._DOTENV_MANAGED_ENV["GOOGLE_CLOUD_REGION"] = candidate_location

    folder_num = str(folder).strip().split("-", 1)[0].zfill(2)
    labels = {
        "learning-folder": folder_num,
        "managed-by": "learnkit",
    }
    cfg = GCPConfig(
        project_id=candidate_project,
        location=candidate_location,
        is_placeholder=placeholder,
        masked_project=mask_project_id(candidate_project),
        labels=labels,
    )
    if not quiet:
        print(
            f"☁️ GCP pre-flight · project={cfg.masked_project} · "
            f"location={cfg.location} · ready={not cfg.is_placeholder}"
        )
    return cfg
