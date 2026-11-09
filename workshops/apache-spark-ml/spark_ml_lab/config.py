"""Environment and Lakehouse configuration loader for `workshops/apache-spark-ml/`."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ID_RE = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")

PLACEHOLDER_VALUES: frozenset[str] = frozenset({
    "",
    "my-project",
    "my-project-id",
    "my-gcp-project-id",
    "your-project",
    "your-project-id",
    "your-gcp-project-id",
    "project-id",
    "example-project",
    "enterprise-mlops-prod",
    "[your-project-id]",
    "[your-gcp-location]",
    "todo",
    "changeme",
    "my-project-id-spark-staging",
    "my-project-id-lakehouse",
})


def is_placeholder_project(value: str | None) -> bool:
    """Return True when `value` is empty or matches a template placeholder."""
    cleaned = (value or "").strip()
    if not cleaned:
        return True
    lowered = cleaned.lower()
    if lowered in PLACEHOLDER_VALUES:
        return True
    return (cleaned.startswith("[") and cleaned.endswith("]")) or (
        cleaned.startswith("<") and cleaned.endswith(">")
    )


def mask_identifier(value: str | None) -> str:
    """Mask a live GCP project or resource identifier (`gcp***ml`) for safe display."""
    cleaned = (value or "").strip()
    if not cleaned or is_placeholder_project(cleaned):
        return cleaned
    if len(cleaned) <= 6:
        return "***"
    return f"{cleaned[:3]}***{cleaned[-2:]}"


def load_dotenv_file(
    env_path: Path | None = None,
    *,
    include_placeholders: bool = False,
    environ: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Parse local `.env` files without ever loading `.env.example` as active config."""
    candidates: list[Path] = []
    if env_path is not None:
        candidates.append(Path(env_path))
    else:
        active_env = os.environ if environ is None else environ
        dotenv_override = active_env.get("DOTENV_PATH", "").strip()
        if dotenv_override:
            candidates.append(Path(dotenv_override))
        else:
            candidates.extend([Path.cwd() / ".env", WORKSHOP_ROOT / ".env"])

    parsed: dict[str, str] = {}
    seen_files: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.expanduser().resolve()
        if resolved in seen_files or resolved.name == ".env.example" or not resolved.is_file():
            continue
        seen_files.add(resolved)
        for raw_line in resolved.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.removeprefix("export ").split("=", 1)
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
                val = val[1:-1]
            if not key or key in parsed:
                continue
            if not include_placeholders and is_placeholder_project(val):
                continue
            parsed[key] = val
    return parsed


@dataclass(frozen=True, slots=True)
class LabConfig:
    """Immutable Google Cloud + Open Lakehouse configuration for Spark ML lessons."""

    project_id: str
    location: str = "us-central1"
    gpu_location: str = "us-central1"
    bq_location: str = "US"
    vpc_name: str = "spark-ml-vpc"
    spark_subnet: str = "spark-ml-us-central1"
    gpu_subnet: str = "spark-ml-us-central1"
    gcs_staging_bucket: str = ""
    gcs_lakehouse_bucket: str = ""
    bq_dataset: str = "spark_ml_workshop"
    biglake_catalog: str = "project_lakehouse"
    bq_spark_connection: str = "spark-lakehouse-conn"
    spark_service_account: str | None = None
    venv_archive_gcs_uri: str | None = None
    gemini_model: str = "gemini-3.8-flash"
    gemini_lite_model: str = "gemini-3.5-flash-lite"
    gemini_pro_model: str = "gemini-4-argon"
    embedding_model: str = "gemini-embedding-2"

    def __post_init__(self) -> None:
        valid_proj = bool(self.project_id) and not is_placeholder_project(self.project_id)
        prefix = self.project_id if valid_proj else "my-project-id"
        if not self.gcs_staging_bucket:
            object.__setattr__(self, "gcs_staging_bucket", f"{prefix}-spark-staging")
        if not self.gcs_lakehouse_bucket:
            object.__setattr__(self, "gcs_lakehouse_bucket", f"{prefix}-lakehouse")

    @classmethod
    def from_env(
        cls,
        env_path: Path | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> LabConfig:
        """Load configuration from `environ` overlaid onto local gitignored `.env`."""
        active_env = os.environ if environ is None else environ
        dotenv_vals = load_dotenv_file(
            env_path=env_path,
            include_placeholders=True,
            environ=active_env,
        )

        def _pick(*keys: str, default: str = "", allow_placeholder: bool = False) -> str:
            for key in keys:
                env_val = active_env.get(key, "").strip()
                if env_val and (allow_placeholder or not is_placeholder_project(env_val)):
                    return env_val
            for key in keys:
                file_val = dotenv_vals.get(key, "").strip()
                if file_val and (allow_placeholder or not is_placeholder_project(file_val)):
                    return file_val
            return default

        project_id = _pick(
            "GOOGLE_CLOUD_PROJECT",
            "PROJECT_ID",
            "GCP_PROJECT_ID",
            default="",
            allow_placeholder=False,
        )
        if not project_id:
            explicit_primary = ""
            for pk in ("GOOGLE_CLOUD_PROJECT", "PROJECT_ID", "GCP_PROJECT_ID"):
                ev = active_env.get(pk, "").strip()
                if ev:
                    explicit_primary = ev
                    break
            if explicit_primary:
                project_id = explicit_primary
            else:
                project_id = _pick(
                    "CLOUDSDK_CORE_PROJECT",
                    default="",
                    allow_placeholder=False,
                )
        if not project_id:
            project_id = _pick(
                "GOOGLE_CLOUD_PROJECT",
                "PROJECT_ID",
                "GCP_PROJECT_ID",
                "CLOUDSDK_CORE_PROJECT",
                default="",
                allow_placeholder=True,
            )

        location = _pick("GOOGLE_CLOUD_LOCATION", "GOOGLE_CLOUD_REGION", default="us-central1")
        gpu_location = _pick("GOOGLE_CLOUD_GPU_LOCATION", default=location)
        bq_location = _pick("BQ_LOCATION", default="US")
        vpc_name = _pick("SPARK_VPC", default="spark-ml-vpc")
        spark_subnet = _pick("SPARK_SUBNET", default=f"spark-ml-{location}")
        default_gpu_subnet = spark_subnet if gpu_location == location else f"spark-ml-{gpu_location}"
        gpu_subnet = _pick("SPARK_GPU_SUBNET", default=default_gpu_subnet)

        valid_proj = bool(project_id) and not is_placeholder_project(project_id)
        staging_default = f"{project_id}-spark-staging" if valid_proj else "my-project-id-spark-staging"
        lakehouse_default = f"{project_id}-lakehouse" if valid_proj else "my-project-id-lakehouse"
        gcs_staging_bucket = _pick("GCS_STAGING_BUCKET", default=staging_default)
        gcs_lakehouse_bucket = _pick("GCS_LAKEHOUSE_BUCKET", default=lakehouse_default)

        bq_dataset = _pick("BQ_DATASET", default="spark_ml_workshop")
        biglake_catalog = _pick("BIGLAKE_CATALOG", default="project_lakehouse")
        bq_spark_connection = _pick("BQ_SPARK_CONNECTION", default="spark-lakehouse-conn")

        sa_raw = _pick("SPARK_SERVICE_ACCOUNT", default="")
        venv_raw = _pick("VENV_ARCHIVE_GCS_URI", default="")

        return cls(
            project_id=project_id,
            location=location,
            gpu_location=gpu_location,
            bq_location=bq_location,
            vpc_name=vpc_name,
            spark_subnet=spark_subnet,
            gpu_subnet=gpu_subnet,
            gcs_staging_bucket=gcs_staging_bucket.removeprefix("gs://").strip("/"),
            gcs_lakehouse_bucket=gcs_lakehouse_bucket.removeprefix("gs://").strip("/"),
            bq_dataset=bq_dataset,
            biglake_catalog=biglake_catalog,
            bq_spark_connection=bq_spark_connection,
            spark_service_account=sa_raw or None,
            venv_archive_gcs_uri=venv_raw or None,
            gemini_model=_pick("GEMINI_MODEL", default="gemini-3.8-flash"),
            gemini_lite_model=_pick("GEMINI_LITE_MODEL", default="gemini-3.5-flash-lite"),
            gemini_pro_model=_pick("GEMINI_PRO_MODEL", default="gemini-4-argon"),
            embedding_model=_pick("EMBEDDING_MODEL", default="gemini-embedding-2"),
        )

    @property
    def is_valid_project(self) -> bool:
        """Return True if `project_id` is non-placeholder and matches GCP naming rules."""
        return not is_placeholder_project(self.project_id) and bool(
            PROJECT_ID_RE.match(self.project_id)
        )

    @property
    def masked_project_id(self) -> str:
        """Return masked representation (`gcp***ml`) safe for logs and committed outputs."""
        return mask_identifier(self.project_id)

    @property
    def subnetwork_uri(self) -> str:
        """Return primary Private Google Access subnetwork URI in `location`."""
        return f"projects/{self.project_id}/regions/{self.location}/subnetworks/{self.spark_subnet}"

    @property
    def gpu_subnetwork_uri(self) -> str:
        """Return Private Google Access subnetwork URI in `gpu_location`."""
        return f"projects/{self.project_id}/regions/{self.gpu_location}/subnetworks/{self.gpu_subnet}"

    def subnetwork_uri_for_region(self, region: str | None = None) -> str:
        """Resolve the appropriate Private Google Access subnetwork URI for `region`."""
        target = (region or self.location).strip()
        if target == self.location:
            return self.subnetwork_uri
        if target == self.gpu_location:
            return self.gpu_subnetwork_uri
        return f"projects/{self.project_id}/regions/{target}/subnetworks/spark-ml-{target}"

    @property
    def lakehouse_warehouse_uri(self) -> str:
        """Return GCS warehouse URI backing the writable `project_lakehouse` Iceberg catalog."""
        return f"gs://{self.gcs_lakehouse_bucket}"

    @property
    def staging_gcs_uri(self) -> str:
        """Return GCS URI for Managed Spark staging and dependencies."""
        return f"gs://{self.gcs_staging_bucket}"

    @property
    def bq_spark_connection_uri(self) -> str:
        """Return fully qualified BigQuery Spark connection resource ID."""
        return (
            f"projects/{self.project_id}/locations/{self.bq_location}"
            f"/connections/{self.bq_spark_connection}"
        )

    # Uppercase environment-style aliases for ergonomic interoperability
    @property
    def GOOGLE_CLOUD_PROJECT(self) -> str:  # noqa: N802
        return self.project_id

    @property
    def PROJECT_ID(self) -> str:  # noqa: N802
        return self.project_id

    @property
    def GOOGLE_CLOUD_LOCATION(self) -> str:  # noqa: N802
        return self.location

    @property
    def BQ_LOCATION(self) -> str:  # noqa: N802
        return self.bq_location

    @property
    def GCS_STAGING_BUCKET(self) -> str:  # noqa: N802
        return self.gcs_staging_bucket

    @property
    def GCS_LAKEHOUSE_BUCKET(self) -> str:  # noqa: N802
        return self.gcs_lakehouse_bucket

    @property
    def BQ_DATASET(self) -> str:  # noqa: N802
        return self.bq_dataset

    @property
    def BIGLAKE_CATALOG(self) -> str:  # noqa: N802
        return self.biglake_catalog

    @property
    def SPARK_SERVICE_ACCOUNT(self) -> str | None:  # noqa: N802
        return self.spark_service_account

    @property
    def VENV_ARCHIVE_GCS_URI(self) -> str | None:  # noqa: N802
        return self.venv_archive_gcs_uri

    @property
    def BQ_SPARK_CONNECTION(self) -> str:  # noqa: N802
        return self.bq_spark_connection
