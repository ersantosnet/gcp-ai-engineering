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
"""Environment, model routing, and billing-guard configuration for `bq_ai_lab`."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from pathlib import Path

WORKSHOP_ROOT: Path = Path(__file__).resolve().parent.parent
PROJECT_ID_RE: re.Pattern[str] = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")

MIN_BYTES_BILLED: int = 52_428_800  # 50 MiB minimum cost guardrail floor
DEFAULT_MAX_BYTES_BILLED: int = 104_857_600  # 100 MiB default query cap
DEFAULT_STUDIO_PORT: int = 8091
BQ_AI_STUDIO_PORT: int = DEFAULT_STUDIO_PORT

DEFAULT_LOCATION: str = "global"
DEFAULT_RESOURCE_REGION: str = "us-central1"
DEFAULT_BQ_LOCATION: str = "US"
DEFAULT_BQ_DATASET: str = "bq_ai_workshop"
DEFAULT_BQ_CONNECTION: str = "bq_ai_conn"
DEFAULT_DLP_TEMPLATE_ID: str = "bq-ai-workshop-dlp-deid"
DEFAULT_MODEL_ARMOR_TEMPLATE_ID: str = "bq-ai-workshop-ma-guard"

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
        "my-project-id-bq-ai-workshop",
    }
)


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
    """Mask a live GCP project or resource identifier (for example `gcp***wk`) for logs."""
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
    """Parse local `.env` files while unconditionally skipping `.env.example`."""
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
    seen_files: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.expanduser().resolve()
        if (
            resolved in seen_files
            or resolved.name == ".env.example"
            or resolved.name.endswith(".env.example")
            or not resolved.is_file()
        ):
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


def _normalize_model_name(model: str) -> str:
    cleaned = (model or "").strip()
    if "/models/" in cleaned:
        cleaned = cleaned.rsplit("/models/", 1)[-1]
    elif cleaned.lower().startswith("models/"):
        cleaned = cleaned[len("models/") :]
    return cleaned.lower()


def resolve_model_location(
    model: str,
    configured_location: str = DEFAULT_LOCATION,
    resource_region: str = DEFAULT_RESOURCE_REGION,
) -> str:
    """Resolve the Vertex AI endpoint location for `model`.

    Gemini 3/4 text and embedding models route to `"global"`. Live API
    bidirectional audio (`gemini-3.8-live`) routes to a regional endpoint
    (`"us-central1"` by default when `configured_location` is `"global"`).
    """
    clean_loc = (configured_location or "").strip().lower() or DEFAULT_LOCATION
    clean_region = (resource_region or "").strip().lower()
    if not clean_region or clean_region == "global":
        clean_region = clean_loc if clean_loc != "global" else DEFAULT_RESOURCE_REGION

    short_name = _normalize_model_name(model)
    if short_name in REGIONAL_ENDPOINT_MODELS:
        return clean_region if clean_loc == "global" else clean_loc
    if short_name in GLOBAL_ENDPOINT_MODELS:
        return "global"
    return clean_loc


def _parse_int_env(raw: str, *, field_name: str, default: int) -> int:
    cleaned = (raw or "").strip()
    if not cleaned:
        return default
    if len(cleaned) > 32 or not cleaned.lstrip("+-").isdigit():
        raise ValueError(f"{field_name} must be a valid integer, got {cleaned!r}.")
    return int(cleaned)


@dataclass(frozen=True, slots=True)
class BqAiConfig:
    """Immutable Google Cloud, BigQuery AI, safety, and Studio configuration."""

    project_id: str = ""
    location: str = DEFAULT_LOCATION
    resource_region: str = DEFAULT_RESOURCE_REGION
    bq_location: str = DEFAULT_BQ_LOCATION
    bq_dataset: str = DEFAULT_BQ_DATASET
    bq_connection: str = DEFAULT_BQ_CONNECTION
    gcs_bucket: str = ""
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED
    studio_port: int = DEFAULT_STUDIO_PORT
    gemini_model: str = DEFAULT_GEMINI_MODEL
    gemini_lite_model: str = DEFAULT_GEMINI_LITE_MODEL
    gemini_pro_model: str = DEFAULT_GEMINI_PRO_MODEL
    gemini_live_model: str = DEFAULT_GEMINI_LIVE_MODEL
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    text_embedding_model: str = DEFAULT_TEXT_EMBEDDING_MODEL
    multimodal_embedding_model: str = DEFAULT_MULTIMODAL_EMBEDDING_MODEL
    dlp_template_id: str = DEFAULT_DLP_TEMPLATE_ID
    model_armor_template_id: str = DEFAULT_MODEL_ARMOR_TEMPLATE_ID
    owner_tag: str = "default"

    def __post_init__(self) -> None:
        if isinstance(self.max_bytes_billed, bool) or not isinstance(self.max_bytes_billed, int):
            raise ValueError(
                f"max_bytes_billed must be an integer, got {type(self.max_bytes_billed).__name__}."
            )
        if self.max_bytes_billed < MIN_BYTES_BILLED:
            raise ValueError(
                f"max_bytes_billed ({self.max_bytes_billed}) must be >= MIN_BYTES_BILLED "
                f"({MIN_BYTES_BILLED}, 50 MiB)."
            )

        if isinstance(self.studio_port, bool) or not isinstance(self.studio_port, int):
            raise ValueError(
                f"studio_port must be an integer, got {type(self.studio_port).__name__}."
            )
        if not (1024 <= self.studio_port <= 65535):
            raise ValueError(
                f"studio_port ({self.studio_port}) must be an unprivileged port (1024..65535)."
            )

        clean_loc = (self.location or "").strip().lower() or DEFAULT_LOCATION
        object.__setattr__(self, "location", clean_loc)

        clean_region = (self.resource_region or "").strip().lower()
        if not clean_region or clean_region == "global":
            clean_region = clean_loc if clean_loc != "global" else DEFAULT_RESOURCE_REGION
        object.__setattr__(self, "resource_region", clean_region)

        clean_bq_loc = (self.bq_location or "").strip() or DEFAULT_BQ_LOCATION
        object.__setattr__(self, "bq_location", clean_bq_loc)

        valid_proj = bool(self.project_id) and not is_placeholder_project(self.project_id)
        prefix = self.project_id if valid_proj else "my-project-id"
        if not self.gcs_bucket:
            object.__setattr__(self, "gcs_bucket", f"{prefix}-bq-ai-workshop")
        else:
            cleaned_bucket = self.gcs_bucket.removeprefix("gs://").strip("/")
            object.__setattr__(self, "gcs_bucket", cleaned_bucket)

        clean_owner = (self.owner_tag or "").strip() or "default"
        object.__setattr__(self, "owner_tag", clean_owner)

    @classmethod
    def from_env(
        cls,
        env_path: Path | None = None,
        *,
        environ: Mapping[str, str] | None = None,
    ) -> BqAiConfig:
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

        location = _pick("GOOGLE_CLOUD_LOCATION", default=DEFAULT_LOCATION)
        resource_region = _pick(
            "GOOGLE_CLOUD_REGION",
            "BQ_AI_RESOURCE_REGION",
            default=DEFAULT_RESOURCE_REGION,
        )
        bq_location = _pick("BQ_LOCATION", default=DEFAULT_BQ_LOCATION)
        bq_dataset = _pick("BQ_DATASET", default=DEFAULT_BQ_DATASET)
        bq_connection = _pick("BQ_CONNECTION", default=DEFAULT_BQ_CONNECTION)

        valid_proj = bool(project_id) and not is_placeholder_project(project_id)
        default_bucket = (
            f"{project_id}-bq-ai-workshop" if valid_proj else "my-project-id-bq-ai-workshop"
        )
        gcs_bucket = _pick("GCS_BUCKET", "BQ_AI_GCS_BUCKET", default=default_bucket)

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
            "BQ_AI_STUDIO_PORT",
            default=str(DEFAULT_STUDIO_PORT),
            allow_placeholder=True,
        )
        studio_port = _parse_int_env(
            studio_port_raw,
            field_name="BQ_AI_STUDIO_PORT",
            default=DEFAULT_STUDIO_PORT,
        )

        return cls(
            project_id=project_id,
            location=location,
            resource_region=resource_region,
            bq_location=bq_location,
            bq_dataset=bq_dataset,
            bq_connection=bq_connection,
            gcs_bucket=gcs_bucket,
            max_bytes_billed=max_bytes_billed,
            studio_port=studio_port,
            gemini_model=_pick("GEMINI_MODEL", default=DEFAULT_GEMINI_MODEL),
            gemini_lite_model=_pick("GEMINI_LITE_MODEL", default=DEFAULT_GEMINI_LITE_MODEL),
            gemini_pro_model=_pick("GEMINI_PRO_MODEL", default=DEFAULT_GEMINI_PRO_MODEL),
            gemini_live_model=_pick("GEMINI_LIVE_MODEL", default=DEFAULT_GEMINI_LIVE_MODEL),
            embedding_model=_pick("EMBEDDING_MODEL", default=DEFAULT_EMBEDDING_MODEL),
            text_embedding_model=_pick(
                "TEXT_EMBEDDING_MODEL",
                default=DEFAULT_TEXT_EMBEDDING_MODEL,
            ),
            multimodal_embedding_model=_pick(
                "MULTIMODAL_EMBEDDING_MODEL",
                default=DEFAULT_MULTIMODAL_EMBEDDING_MODEL,
            ),
            dlp_template_id=_pick("DLP_TEMPLATE_ID", default=DEFAULT_DLP_TEMPLATE_ID),
            model_armor_template_id=_pick(
                "MODEL_ARMOR_TEMPLATE_ID",
                default=DEFAULT_MODEL_ARMOR_TEMPLATE_ID,
            ),
            owner_tag=_pick("BQ_AI_OWNER_TAG", default="default"),
        )

    def apply_warning_free_env(
        self,
        target_env: MutableMapping[str, str] | None = None,
    ) -> dict[str, str]:
        """Populate Vertex AI/Enterprise env vars without ADK 2.15 deprecation warnings."""
        env = os.environ if target_env is None else target_env
        env["GOOGLE_GENAI_USE_ENTERPRISE"] = "TRUE"
        env["GOOGLE_GENAI_USE_VERTEXAI"] = "TRUE"
        env.setdefault("GOOGLE_CLOUD_LOCATION", self.location)
        env.setdefault("GOOGLE_CLOUD_REGION", self.resource_region)
        if self.is_valid_project:
            env.setdefault("GOOGLE_CLOUD_PROJECT", self.project_id)
        return {
            "GOOGLE_GENAI_USE_ENTERPRISE": env["GOOGLE_GENAI_USE_ENTERPRISE"],
            "GOOGLE_GENAI_USE_VERTEXAI": env["GOOGLE_GENAI_USE_VERTEXAI"],
            "GOOGLE_CLOUD_LOCATION": env["GOOGLE_CLOUD_LOCATION"],
            "GOOGLE_CLOUD_REGION": env["GOOGLE_CLOUD_REGION"],
        }

    def model_location(self, model: str | None = None) -> str:
        """Return effective Vertex AI endpoint location for `model` (defaults to `gemini_model`)."""
        return resolve_model_location(
            model if model is not None else self.gemini_model,
            configured_location=self.location,
            resource_region=self.resource_region,
        )

    @property
    def is_valid_project(self) -> bool:
        """Return True when `project_id` is non-placeholder and matches GCP naming rules."""
        return not is_placeholder_project(self.project_id) and bool(
            PROJECT_ID_RE.match(self.project_id)
        )

    @property
    def masked_project_id(self) -> str:
        """Return masked project identifier safe for logs, UI badges, and outputs."""
        return mask_identifier(self.project_id)

    @property
    def gcs_bucket_uri(self) -> str:
        """Return workshop GCS bucket URI (`gs://<bucket>`)."""
        return f"gs://{self.gcs_bucket}"

    @property
    def bq_connection_fqn(self) -> str:
        """Return BigQuery SQL connection identifier (`<project>.<bq_location>.<conn>`)."""
        proj = self.project_id if self.is_valid_project else "my-project-id"
        return f"{proj}.{self.bq_location}.{self.bq_connection}"

    @property
    def bq_connection_resource_name(self) -> str:
        """Return full BigQuery Connection API resource path."""
        proj = self.project_id if self.is_valid_project else "my-project-id"
        return (
            f"projects/{proj}/locations/{self.bq_location.lower()}"
            f"/connections/{self.bq_connection}"
        )

    @property
    def dlp_template_name(self) -> str:
        """Return regional Cloud DLP v2 de-identify template resource name."""
        proj = self.project_id if self.is_valid_project else "my-project-id"
        return (
            f"projects/{proj}/locations/{self.resource_region}"
            f"/deidentifyTemplates/{self.dlp_template_id}"
        )

    @property
    def model_armor_template_name(self) -> str:
        """Return regional Model Armor template resource name."""
        proj = self.project_id if self.is_valid_project else "my-project-id"
        return (
            f"projects/{proj}/locations/{self.resource_region}"
            f"/templates/{self.model_armor_template_id}"
        )

    @property
    def model_armor_endpoint(self) -> str:
        """Return verified regional Model Armor REP API endpoint."""
        return f"modelarmor.{self.resource_region}.rep.googleapis.com"

    @property
    def GOOGLE_CLOUD_PROJECT(self) -> str:  # noqa: N802
        return self.project_id

    @property
    def GOOGLE_CLOUD_LOCATION(self) -> str:  # noqa: N802
        return self.location

    @property
    def GOOGLE_CLOUD_REGION(self) -> str:  # noqa: N802
        return self.resource_region

    @property
    def BQ_LOCATION(self) -> str:  # noqa: N802
        return self.bq_location

    @property
    def BQ_DATASET(self) -> str:  # noqa: N802
        return self.bq_dataset

    @property
    def BQ_CONNECTION(self) -> str:  # noqa: N802
        return self.bq_connection

    @property
    def GCS_BUCKET(self) -> str:  # noqa: N802
        return self.gcs_bucket


__all__ = [
    "BQ_AI_STUDIO_PORT",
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
    "DEFAULT_LOCATION",
    "DEFAULT_MAX_BYTES_BILLED",
    "DEFAULT_MODEL_ARMOR_TEMPLATE_ID",
    "DEFAULT_MULTIMODAL_EMBEDDING_MODEL",
    "DEFAULT_RESOURCE_REGION",
    "DEFAULT_STUDIO_PORT",
    "DEFAULT_TEXT_EMBEDDING_MODEL",
    "GLOBAL_ENDPOINT_MODELS",
    "MIN_BYTES_BILLED",
    "PLACEHOLDER_VALUES",
    "PROJECT_ID_RE",
    "REGIONAL_ENDPOINT_MODELS",
    "WORKSHOP_ROOT",
    "BqAiConfig",
    "is_placeholder_project",
    "load_dotenv_file",
    "mask_identifier",
    "resolve_model_location",
]
