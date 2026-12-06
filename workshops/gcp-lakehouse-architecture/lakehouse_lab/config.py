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
"""Environment, dual-location, model routing, and billing-guard config for `lakehouse_lab`."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

WORKSHOP_ROOT: Path = Path(__file__).resolve().parent.parent
PROJECT_ID_RE: re.Pattern[str] = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")
_GCP_REGION_RE: re.Pattern[str] = re.compile(r"^[a-z]+-[a-z]+[0-9]+$")

# Cost guardrails & BigQuery per-table minimum billing floor
MIN_BYTES_BILLED: int = 52_428_800  # 50 MiB minimum cost guardrail floor
DEFAULT_MAX_BYTES_BILLED: int = 104_857_600  # 100 MiB default query cap
BIGQUERY_PER_TABLE_MIN_BYTES: int = 10_485_760  # 10 MiB per referenced table floor

# Interactive Lakehouse Architecture Studio loopback port
DEFAULT_STUDIO_PORT: int = 8092
LAKEHOUSE_STUDIO_PORT: int = DEFAULT_STUDIO_PORT

# Dual-location architecture defaults (writable us-central1 + read-only US public datasets)
DEFAULT_LOCATION: str = "global"
DEFAULT_RESOURCE_REGION: str = "us-central1"
DEFAULT_BQ_LOCATION: str = "us-central1"
PUBLIC_LAKEHOUSE_LOCATION: str = "US"
DEFAULT_BQ_DATASET: str = "lakehouse_workshop"
DEFAULT_BQ_CONNECTION: str = "lakehouse_conn"
DEFAULT_LAKEHOUSE_CATALOG: str = "lakehouse_catalog"
DEFAULT_ICEBERG_NAMESPACE: str = "medallion"

# Regional safety gate templates (Cloud DLP v2 strictly before Regional Model Armor)
DEFAULT_DLP_TEMPLATE_ID: str = "lakehouse-workshop-dlp-deid"
DEFAULT_MODEL_ARMOR_TEMPLATE_ID: str = "lakehouse-workshop-ma-guard"

# Lakehouse runtime catalog Iceberg REST endpoints & read-only US public warehouses
REGIONAL_ICEBERG_REST_ENDPOINT: str = (
    "https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog"
)
GLOBAL_ICEBERG_REST_ENDPOINT: str = "https://biglake.googleapis.com/iceberg/v1/restcatalog"
PUBLIC_DATASET_WAREHOUSES: dict[str, str] = {
    "lakehouse_public_data": "gs://lakehouse-public-data",
    "nyc_taxi_iceberg": "gs://biglake-public-nyc-taxi-iceberg",
}

# Verified single-region Lakehouse Iceberg REST endpoints (`biglake.{region}.rep.googleapis.com`).
# Docs also reference a 23rd regional endpoint, confirmed dynamically during live Phase 0.2 checks.
REGIONAL_ICEBERG_REST_REGIONS: tuple[str, ...] = (
    "asia-south1",
    "asia-south2",
    "europe-west1",
    "europe-west2",
    "europe-west3",
    "europe-west4",
    "europe-west6",
    "europe-west8",
    "europe-west9",
    "europe-west10",
    "me-central2",
    "northamerica-northeast1",
    "northamerica-northeast2",
    "us-central1",
    "us-east1",
    "us-east4",
    "us-east5",
    "us-south1",
    "us-west1",
    "us-west2",
    "us-west3",
    "us-west4",
)

# Canonical active Gemini 3 / 4 & embedding model pins
DEFAULT_GEMINI_MODEL: str = "gemini-3.8-flash"
DEFAULT_GEMINI_LITE_MODEL: str = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_PRO_MODEL: str = "gemini-4-argon"
DEFAULT_GEMINI_LIVE_MODEL: str = "gemini-3.8-live"
DEFAULT_EMBEDDING_MODEL: str = "gemini-embedding-2"
DEFAULT_TEXT_EMBEDDING_MODEL: str = "text-embedding-005"
DEFAULT_MULTIMODAL_EMBEDDING_MODEL: str = "multimodalembedding@001"

CANONICAL_MODELS: tuple[str, ...] = (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GEMINI_LITE_MODEL,
    DEFAULT_GEMINI_PRO_MODEL,
    DEFAULT_GEMINI_LIVE_MODEL,
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_TEXT_EMBEDDING_MODEL,
    DEFAULT_MULTIMODAL_EMBEDDING_MODEL,
)

GLOBAL_ENDPOINT_MODELS: frozenset[str] = frozenset(
    {
        DEFAULT_GEMINI_MODEL,
        DEFAULT_GEMINI_LITE_MODEL,
        DEFAULT_GEMINI_PRO_MODEL,
        DEFAULT_EMBEDDING_MODEL,
        DEFAULT_TEXT_EMBEDDING_MODEL,
        DEFAULT_MULTIMODAL_EMBEDDING_MODEL,
    }
)
REGIONAL_ENDPOINT_MODELS: frozenset[str] = frozenset({DEFAULT_GEMINI_LIVE_MODEL})

PLACEHOLDER_VALUES: frozenset[str] = frozenset(
    {
        "",
        "my-project",
        "my-project-id",
        "my_project_id",
        "my-gcp-project-id",
        "your-project",
        "your-project-id",
        "your_project_id",
        "your-gcp-project-id",
        "project-id",
        "example-project",
        "example-project-id",
        "placeholder-project",
        "redacted-project",
        "[your-project-id]",
        "<your-project-id>",
        "[your-gcp-location]",
        "<your-gcp-location>",
        "todo",
        "changeme",
        "replace-me",
        "my-project-id-lakehouse-ws",
    }
)


def is_placeholder_project(value: str | None) -> bool:
    """Return True when `value` is blank or matches a template placeholder."""
    cleaned = (value or "").strip()
    if not cleaned:
        return True
    if cleaned.lower() in PLACEHOLDER_VALUES:
        return True
    return (cleaned.startswith("[") and cleaned.endswith("]")) or (
        cleaned.startswith("<") and cleaned.endswith(">")
    )


def mask_identifier(value: str | None) -> str:
    """Mask a live GCP project or resource identifier (for example `acm***od`) for logs."""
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
    """Parse local `.env` files while unconditionally skipping `.env.example` templates."""
    candidates: list[Path] = []
    if env_path is not None:
        candidates.append(Path(env_path))
    else:
        active_env = os.environ if environ is None else environ
        dotenv_override = active_env.get("DOTENV_PATH", "").strip()
        if dotenv_override:
            candidates.append(Path(dotenv_override))
        elif environ is None:
            candidates.extend([Path.cwd() / ".env", WORKSHOP_ROOT / ".env"])

    parsed: dict[str, str] = {}
    seen: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.expanduser().resolve()
        if (
            resolved in seen
            or resolved.name == ".env.example"
            or resolved.name.endswith(".env.example")
            or not resolved.is_file()
        ):
            continue
        seen.add(resolved)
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


def _normalize_model_id(model_id: str) -> str:
    cleaned = (model_id or "").strip()
    if "/models/" in cleaned:
        cleaned = cleaned.rsplit("/models/", 1)[-1]
    elif cleaned.lower().startswith("models/"):
        cleaned = cleaned[len("models/") :]
    return cleaned.lower()


def resolve_model_location(
    model_id: str,
    *,
    default_region: str = DEFAULT_RESOURCE_REGION,
) -> str:
    """Resolve the Gemini Enterprise Agent Platform endpoint location for `model_id`.

    Canonical text and embedding models in `GLOBAL_ENDPOINT_MODELS` always route to
    `"global"` regardless of `default_region`. Live API models in
    `REGIONAL_ENDPOINT_MODELS` route to a normalized regional location (`"us-central1"`
    when `default_region` is blank or `"global"`).
    """
    short = _normalize_model_id(model_id)
    if short in GLOBAL_ENDPOINT_MODELS:
        return "global"
    clean_region = (default_region or "").strip().lower()
    if short in REGIONAL_ENDPOINT_MODELS:
        return clean_region if (clean_region and clean_region != "global") else DEFAULT_RESOURCE_REGION
    return clean_region or DEFAULT_RESOURCE_REGION


def build_regional_rest_endpoint(region: str = DEFAULT_RESOURCE_REGION) -> str:
    """Build the regional Lakehouse Iceberg REST endpoint URL for a single GCP region."""
    clean = (region or "").strip().lower()
    if not clean or clean == "global" or not _GCP_REGION_RE.match(clean):
        raise ValueError(
            f"Regional Iceberg REST endpoint requires a valid single GCP region "
            f"(for example 'us-central1'), got {region!r}."
        )
    return f"https://biglake.{clean}.rep.googleapis.com/iceberg/v1/restcatalog"


_MAX_STR_INT_BITS: int = 350


def safe_int_repr(value: int) -> str:
    """Format `value` safely without triggering CPython's 4,300-digit `int.__str__` limit."""
    if value.bit_length() > _MAX_STR_INT_BITS:
        sign = "-" if value < 0 else ""
        return f"<{sign}int:{value.bit_length()}bits>"
    return str(value)


def _parse_int_env(raw: str, *, field_name: str, default: int) -> int:
    cleaned = (raw or "").strip()
    if not cleaned:
        return default
    digits = cleaned.lstrip("+-")
    if len(cleaned) > 32 or not digits or not digits.isascii() or not digits.isdigit():
        preview = cleaned if len(cleaned) <= 40 else f"{cleaned[:37]}..."
        raise ValueError(f"{field_name} must be a valid integer, got {preview!r}.")
    return int(cleaned)


@dataclass(frozen=True, slots=True)
class LakehouseConfig:
    """Immutable dual-location Google Cloud Lakehouse, safety, and Studio configuration."""

    project_id: str = "my-project-id"
    location: str = DEFAULT_LOCATION
    region: str = DEFAULT_RESOURCE_REGION
    bq_location: str = DEFAULT_BQ_LOCATION
    bq_dataset: str = DEFAULT_BQ_DATASET
    bq_connection: str = DEFAULT_BQ_CONNECTION
    lakehouse_catalog: str = DEFAULT_LAKEHOUSE_CATALOG
    iceberg_namespace: str = DEFAULT_ICEBERG_NAMESPACE
    gcs_bucket: str = ""
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED
    dlp_template_id: str = DEFAULT_DLP_TEMPLATE_ID
    model_armor_template_id: str = DEFAULT_MODEL_ARMOR_TEMPLATE_ID
    gemini_model: str = DEFAULT_GEMINI_MODEL
    gemini_lite_model: str = DEFAULT_GEMINI_LITE_MODEL
    gemini_pro_model: str = DEFAULT_GEMINI_PRO_MODEL
    gemini_live_model: str = DEFAULT_GEMINI_LIVE_MODEL
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    studio_port: int = DEFAULT_STUDIO_PORT
    owner_tag: str = "workshop"

    def __post_init__(self) -> None:
        if isinstance(self.max_bytes_billed, bool) or not isinstance(self.max_bytes_billed, int):
            raise ValueError(
                f"max_bytes_billed must be an integer, got {type(self.max_bytes_billed).__name__}."
            )
        if self.max_bytes_billed < MIN_BYTES_BILLED:
            raise ValueError(
                f"max_bytes_billed ({safe_int_repr(self.max_bytes_billed)}) must be >= "
                f"MIN_BYTES_BILLED ({MIN_BYTES_BILLED}, 50 MiB)."
            )

        if isinstance(self.studio_port, bool) or not isinstance(self.studio_port, int):
            raise ValueError(
                f"studio_port must be an integer, got {type(self.studio_port).__name__}."
            )
        if not (1024 <= self.studio_port <= 65535):
            raise ValueError(
                f"studio_port ({safe_int_repr(self.studio_port)}) must be an unprivileged port "
                "(1024..65535)."
            )

        clean_project = (self.project_id or "").strip() or "my-project-id"
        object.__setattr__(self, "project_id", clean_project)

        clean_loc = (self.location or "").strip().lower() or DEFAULT_LOCATION
        object.__setattr__(self, "location", clean_loc)

        clean_region = (self.region or "").strip().lower()
        if not clean_region or clean_region == "global":
            clean_region = clean_loc if clean_loc != "global" else DEFAULT_RESOURCE_REGION
        object.__setattr__(self, "region", clean_region)

        clean_bq_loc = (self.bq_location or "").strip() or DEFAULT_BQ_LOCATION
        object.__setattr__(self, "bq_location", clean_bq_loc)

        prefix = clean_project if not is_placeholder_project(clean_project) else "my-project-id"
        if not (self.gcs_bucket or "").strip():
            object.__setattr__(self, "gcs_bucket", f"{prefix}-lakehouse-ws")
        else:
            cleaned_bucket = self.gcs_bucket.strip().removeprefix("gs://").strip("/")
            object.__setattr__(self, "gcs_bucket", cleaned_bucket)

        clean_owner = (self.owner_tag or "").strip() or "workshop"
        object.__setattr__(self, "owner_tag", clean_owner)

    @property
    def is_valid_project(self) -> bool:
        """Return True when `project_id` is a non-placeholder syntactically valid GCP project ID."""
        return (
            bool(self.project_id)
            and not is_placeholder_project(self.project_id)
            and bool(PROJECT_ID_RE.match(self.project_id))
        )

    @property
    def regional_rest_endpoint(self) -> str:
        """Return the regional Lakehouse Iceberg REST catalog endpoint for `self.region`."""
        return build_regional_rest_endpoint(self.region)

    @property
    def masked_project(self) -> str:
        """Return a masked representation of `self.project_id` suitable for safe logging."""
        return mask_identifier(self.project_id)

    @property
    def iceberg_warehouse_uri(self) -> str:
        """Return the `gs://` warehouse root URI backed by `self.gcs_bucket`."""
        return f"gs://{self.gcs_bucket}"

    @property
    def dlp_template_name(self) -> str:
        """Return the fully qualified regional Cloud DLP v2 de-identify template name."""
        return (
            f"projects/{self.project_id}/locations/{self.region}"
            f"/deidentifyTemplates/{self.dlp_template_id}"
        )

    @property
    def model_armor_template_name(self) -> str:
        """Return the fully qualified regional Model Armor template name."""
        return (
            f"projects/{self.project_id}/locations/{self.region}"
            f"/templates/{self.model_armor_template_id}"
        )

    @property
    def connection_fqn(self) -> str:
        """Return the BigQuery Cloud Resource connection FQN in `self.bq_location`."""
        return f"{self.project_id}.{self.bq_location}.{self.bq_connection}"

    @property
    def dataset_fqn(self) -> str:
        """Return the primary writable BigQuery dataset FQN."""
        return f"{self.project_id}.{self.bq_dataset}"

    @classmethod
    def from_env(
        cls,
        *,
        environ: Mapping[str, str] | None = None,
        env_path: Path | None = None,
    ) -> LakehouseConfig:
        """Load configuration from `environ` overlaid onto local gitignored `.env`."""
        active_env = os.environ if environ is None else environ
        dotenv_vals = load_dotenv_file(
            env_path=env_path,
            include_placeholders=True,
            environ=environ,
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
            explicit = next(
                (
                    active_env.get(k, "").strip()
                    for k in ("GOOGLE_CLOUD_PROJECT", "PROJECT_ID", "GCP_PROJECT_ID")
                    if active_env.get(k, "").strip()
                ),
                "",
            )
            project_id = explicit or _pick(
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
                default="my-project-id",
                allow_placeholder=True,
            )

        location = _pick("GOOGLE_CLOUD_LOCATION", default=DEFAULT_LOCATION)
        region = _pick(
            "GOOGLE_CLOUD_REGION",
            "LAKEHOUSE_REGION",
            default=DEFAULT_RESOURCE_REGION,
        )
        bq_location = _pick("BQ_LOCATION", default=DEFAULT_BQ_LOCATION)
        bq_dataset = _pick("BQ_DATASET", default=DEFAULT_BQ_DATASET)
        bq_connection = _pick("BQ_CONNECTION", default=DEFAULT_BQ_CONNECTION)
        lakehouse_catalog = _pick("LAKEHOUSE_CATALOG", default=DEFAULT_LAKEHOUSE_CATALOG)
        iceberg_namespace = _pick("ICEBERG_NAMESPACE", default=DEFAULT_ICEBERG_NAMESPACE)

        prefix = project_id if not is_placeholder_project(project_id) else "my-project-id"
        gcs_bucket = _pick("GCS_BUCKET", "LAKEHOUSE_GCS_BUCKET", default=f"{prefix}-lakehouse-ws")

        max_bytes_raw = _pick(
            "BQ_MAX_BYTES_BILLED",
            default=str(DEFAULT_MAX_BYTES_BILLED),
            allow_placeholder=True,
        )
        max_bytes_billed = _parse_int_env(
            max_bytes_raw,
            field_name="BQ_MAX_BYTES_BILLED",
            default=DEFAULT_MAX_BYTES_BILLED,
        )

        studio_port_raw = _pick(
            "LAKEHOUSE_STUDIO_PORT",
            default=str(DEFAULT_STUDIO_PORT),
            allow_placeholder=True,
        )
        studio_port = _parse_int_env(
            studio_port_raw,
            field_name="LAKEHOUSE_STUDIO_PORT",
            default=DEFAULT_STUDIO_PORT,
        )

        return cls(
            project_id=project_id,
            location=location,
            region=region,
            bq_location=bq_location,
            bq_dataset=bq_dataset,
            bq_connection=bq_connection,
            lakehouse_catalog=lakehouse_catalog,
            iceberg_namespace=iceberg_namespace,
            gcs_bucket=gcs_bucket,
            max_bytes_billed=max_bytes_billed,
            dlp_template_id=_pick("DLP_TEMPLATE_ID", default=DEFAULT_DLP_TEMPLATE_ID),
            model_armor_template_id=_pick(
                "MODEL_ARMOR_TEMPLATE_ID",
                default=DEFAULT_MODEL_ARMOR_TEMPLATE_ID,
            ),
            gemini_model=_pick("GEMINI_MODEL", default=DEFAULT_GEMINI_MODEL),
            gemini_lite_model=_pick("GEMINI_LITE_MODEL", default=DEFAULT_GEMINI_LITE_MODEL),
            gemini_pro_model=_pick("GEMINI_PRO_MODEL", default=DEFAULT_GEMINI_PRO_MODEL),
            gemini_live_model=_pick("GEMINI_LIVE_MODEL", default=DEFAULT_GEMINI_LIVE_MODEL),
            embedding_model=_pick("EMBEDDING_MODEL", default=DEFAULT_EMBEDDING_MODEL),
            studio_port=studio_port,
            owner_tag=_pick("LAKEHOUSE_OWNER_TAG", default="workshop"),
        )


__all__ = [
    "BIGQUERY_PER_TABLE_MIN_BYTES",
    "CANONICAL_MODELS",
    "DEFAULT_BQ_CONNECTION",
    "DEFAULT_BQ_DATASET",
    "DEFAULT_BQ_LOCATION",
    "DEFAULT_DLP_TEMPLATE_ID",
    "DEFAULT_EMBEDDING_MODEL",
    "DEFAULT_GEMINI_LITE_MODEL",
    "DEFAULT_GEMINI_LIVE_MODEL",
    "DEFAULT_GEMINI_MODEL",
    "DEFAULT_GEMINI_PRO_MODEL",
    "DEFAULT_ICEBERG_NAMESPACE",
    "DEFAULT_LAKEHOUSE_CATALOG",
    "DEFAULT_LOCATION",
    "DEFAULT_MAX_BYTES_BILLED",
    "DEFAULT_MODEL_ARMOR_TEMPLATE_ID",
    "DEFAULT_MULTIMODAL_EMBEDDING_MODEL",
    "DEFAULT_RESOURCE_REGION",
    "DEFAULT_STUDIO_PORT",
    "DEFAULT_TEXT_EMBEDDING_MODEL",
    "GLOBAL_ENDPOINT_MODELS",
    "GLOBAL_ICEBERG_REST_ENDPOINT",
    "LAKEHOUSE_STUDIO_PORT",
    "MIN_BYTES_BILLED",
    "PLACEHOLDER_VALUES",
    "PROJECT_ID_RE",
    "PUBLIC_DATASET_WAREHOUSES",
    "PUBLIC_LAKEHOUSE_LOCATION",
    "REGIONAL_ENDPOINT_MODELS",
    "REGIONAL_ICEBERG_REST_ENDPOINT",
    "REGIONAL_ICEBERG_REST_REGIONS",
    "WORKSHOP_ROOT",
    "LakehouseConfig",
    "build_regional_rest_endpoint",
    "is_placeholder_project",
    "load_dotenv_file",
    "mask_identifier",
    "resolve_model_location",
    "safe_int_repr",
]
