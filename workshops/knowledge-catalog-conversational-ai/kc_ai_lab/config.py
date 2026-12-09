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
"""Environment, model routing, and billing-guard configuration for `kc_ai_lab`."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

WORKSHOP_ROOT: Path = Path(__file__).resolve().parent.parent
PROJECT_ID_RE: re.Pattern[str] = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")
AIP122_ID_RE: re.Pattern[str] = re.compile(r"^[a-z][a-z0-9-]{0,62}$")

MIN_BYTES_BILLED: int = 52_428_800  # 50 MiB minimum cost guardrail floor
DEFAULT_MAX_BYTES_BILLED: int = 104_857_600  # 100 MiB default query cap
DEFAULT_STUDIO_HOST: str = "127.0.0.1"
DEFAULT_STUDIO_PORT: int = 8092
KC_AI_STUDIO_PORT: int = DEFAULT_STUDIO_PORT

DEFAULT_LOCATION: str = "global"
DEFAULT_RESOURCE_REGION: str = "us-central1"
DEFAULT_BQ_LOCATION: str = "US"
DEFAULT_BQ_DATASET: str = "kc_ai_workshop"
DEFAULT_BQ_CONNECTION: str = "kc_ai_conn"
DEFAULT_PUBSUB_TOPIC: str = "kc-ai-metadata-feeds"
DEFAULT_DLP_TEMPLATE_ID: str = "kc-ai-workshop-dlp-deid"
DEFAULT_MODEL_ARMOR_TEMPLATE_ID: str = "kc-ai-workshop-ma-guard"

DEFAULT_GEMINI_MODEL: str = "gemini-3.8-flash"
DEFAULT_GEMINI_LITE_MODEL: str = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_PRO_MODEL: str = "gemini-4-argon"
DEFAULT_EMBEDDING_MODEL: str = "gemini-embedding-2"

CANONICAL_MODELS: tuple[str, ...] = (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GEMINI_LITE_MODEL,
    DEFAULT_GEMINI_PRO_MODEL,
    DEFAULT_EMBEDDING_MODEL,
)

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
        "your-gcp-project-id-kc-ai-workshop",
    }
)


def is_placeholder_project(value: str | None) -> bool:
    """Return True when `value` is empty or matches a template placeholder."""
    cleaned = (value or "").strip()
    if not cleaned:
        return True
    if cleaned.lower() in PLACEHOLDER_VALUES:
        return True
    return (cleaned.startswith("[") and cleaned.endswith("]")) or (
        cleaned.startswith("<") and cleaned.endswith(">")
    )


def mask_identifier(value: str | None) -> str:
    """Mask a live GCP project or resource identifier (for example `acm***od`) for safe logs."""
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
            if not include_placeholders and key == "GOOGLE_CLOUD_PROJECT":
                if is_placeholder_project(val):
                    continue
            parsed[key] = val
    return parsed


@dataclass(frozen=True, slots=True)
class KcAiConfig:
    """Immutable runtime configuration for Knowledge Catalog & Conversational AI labs."""

    project_id: str = ""
    location: str = DEFAULT_LOCATION
    resource_region: str = DEFAULT_RESOURCE_REGION
    bq_location: str = DEFAULT_BQ_LOCATION
    bq_dataset: str = DEFAULT_BQ_DATASET
    bq_connection: str = DEFAULT_BQ_CONNECTION
    gcs_bucket: str = ""
    pubsub_topic: str = DEFAULT_PUBSUB_TOPIC
    studio_host: str = DEFAULT_STUDIO_HOST
    studio_port: int = DEFAULT_STUDIO_PORT
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED
    gemini_model: str = DEFAULT_GEMINI_MODEL
    gemini_lite_model: str = DEFAULT_GEMINI_LITE_MODEL
    gemini_pro_model: str = DEFAULT_GEMINI_PRO_MODEL
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    dlp_template_id: str = DEFAULT_DLP_TEMPLATE_ID
    model_armor_template_id: str = DEFAULT_MODEL_ARMOR_TEMPLATE_ID

    def __post_init__(self) -> None:
        if isinstance(self.max_bytes_billed, bool) or not isinstance(self.max_bytes_billed, int):
            raise ValueError("`max_bytes_billed` must be an integer byte count.")
        if self.max_bytes_billed < MIN_BYTES_BILLED:
            raise ValueError(
                f"`max_bytes_billed` ({self.max_bytes_billed}) must be >= {MIN_BYTES_BILLED} "
                "(50 MiB minimum cost guardrail floor)."
            )
        if not (1024 <= int(self.studio_port) <= 65535):
            raise ValueError(f"`studio_port` must be an unprivileged port (got {self.studio_port}).")
        if self.studio_host not in {"127.0.0.1", "localhost"}:
            raise ValueError(
                f"`studio_host` must bind loopback 127.0.0.1 or localhost (got {self.studio_host!r})."
            )
        for field_name, tpl_id in (
            ("dlp_template_id", self.dlp_template_id),
            ("model_armor_template_id", self.model_armor_template_id),
        ):
            if not AIP122_ID_RE.match(tpl_id):
                raise ValueError(f"`{field_name}` ({tpl_id!r}) must follow lowercase AIP-122 hyphen format.")

    @property
    def is_valid_project(self) -> bool:
        """Return True when `project_id` is non-placeholder and matches GCP ID syntax."""
        return not is_placeholder_project(self.project_id) and bool(
            PROJECT_ID_RE.match(self.project_id)
        )

    @property
    def masked_project_id(self) -> str:
        """Return the masked project ID safe for logs and screenshots."""
        return mask_identifier(self.project_id)

    @property
    def effective_bucket(self) -> str:
        """Return configured GCS bucket or deterministic project-scoped workshop bucket."""
        if self.gcs_bucket.strip():
            return self.gcs_bucket.strip()
        return f"{self.project_id}-kc-ai-workshop" if self.project_id else ""

    @property
    def dataset_fqn(self) -> str:
        """Return `project.dataset` BigQuery FQN."""
        return f"{self.project_id}.{self.bq_dataset}"

    @property
    def connection_fqn(self) -> str:
        """Return `project.location.connection` BigQuery Cloud Resource connection ID."""
        return f"{self.project_id}.{self.bq_location}.{self.bq_connection}"

    @property
    def dlp_template_name(self) -> str:
        """Return full regional Cloud DLP v2 de-identification template resource name."""
        return (
            f"projects/{self.project_id}/locations/{self.resource_region}"
            f"/deidentifyTemplates/{self.dlp_template_id}"
        )

    @property
    def model_armor_template_name(self) -> str:
        """Return full regional Model Armor template resource name."""
        return (
            f"projects/{self.project_id}/locations/{self.resource_region}"
            f"/templates/{self.model_armor_template_id}"
        )

    @property
    def dataplex_entry_location(self) -> str:
        """Return lowercase Dataplex location matching `bq_location` (for example `us`)."""
        return self.bq_location.lower()


def _parse_int_env(raw: str | None, default: int, name: str) -> int:
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}.") from exc


def load_config(
    *,
    environ: Mapping[str, str] | None = None,
    env_path: Path | None = None,
) -> KcAiConfig:
    """Resolve `KcAiConfig` from `environ` (taking precedence) plus optional `.env` file."""
    dotenv_vals = load_dotenv_file(env_path=env_path, environ=environ)
    active_env = os.environ if environ is None else environ

    def _get(key: str, default: str = "") -> str:
        if key in active_env and active_env[key].strip():
            return active_env[key].strip()
        return dotenv_vals.get(key, default).strip()

    project_id = (
        _get("GOOGLE_CLOUD_PROJECT")
        or _get("GCP_PROJECT_ID")
        or _get("GCLOUD_PROJECT")
        or _get("CLOUDSDK_CORE_PROJECT")
    )
    max_bytes = _parse_int_env(
        _get("KC_AI_MAX_BYTES_BILLED") or None,
        DEFAULT_MAX_BYTES_BILLED,
        "KC_AI_MAX_BYTES_BILLED",
    )
    studio_port = _parse_int_env(
        _get("KC_AI_STUDIO_PORT") or None,
        DEFAULT_STUDIO_PORT,
        "KC_AI_STUDIO_PORT",
    )
    return KcAiConfig(
        project_id=project_id,
        location=_get("GOOGLE_CLOUD_LOCATION", DEFAULT_LOCATION) or DEFAULT_LOCATION,
        resource_region=_get("KC_AI_RESOURCE_REGION", DEFAULT_RESOURCE_REGION)
        or DEFAULT_RESOURCE_REGION,
        bq_location=_get("KC_AI_BQ_LOCATION", DEFAULT_BQ_LOCATION) or DEFAULT_BQ_LOCATION,
        bq_dataset=_get("KC_AI_BQ_DATASET", DEFAULT_BQ_DATASET) or DEFAULT_BQ_DATASET,
        bq_connection=_get("KC_AI_BQ_CONNECTION", DEFAULT_BQ_CONNECTION) or DEFAULT_BQ_CONNECTION,
        gcs_bucket=_get("KC_AI_GCS_BUCKET", ""),
        pubsub_topic=_get("KC_AI_PUBSUB_TOPIC", DEFAULT_PUBSUB_TOPIC) or DEFAULT_PUBSUB_TOPIC,
        studio_host=_get("KC_AI_STUDIO_HOST", DEFAULT_STUDIO_HOST) or DEFAULT_STUDIO_HOST,
        studio_port=studio_port,
        max_bytes_billed=max_bytes,
        gemini_model=_get("KC_AI_GEMINI_MODEL", DEFAULT_GEMINI_MODEL) or DEFAULT_GEMINI_MODEL,
        gemini_lite_model=_get("KC_AI_GEMINI_LITE_MODEL", DEFAULT_GEMINI_LITE_MODEL)
        or DEFAULT_GEMINI_LITE_MODEL,
        gemini_pro_model=_get("KC_AI_GEMINI_PRO_MODEL", DEFAULT_GEMINI_PRO_MODEL)
        or DEFAULT_GEMINI_PRO_MODEL,
        embedding_model=_get("KC_AI_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
        or DEFAULT_EMBEDDING_MODEL,
        dlp_template_id=_get("KC_AI_DLP_TEMPLATE_ID", DEFAULT_DLP_TEMPLATE_ID)
        or DEFAULT_DLP_TEMPLATE_ID,
        model_armor_template_id=_get(
            "KC_AI_MODEL_ARMOR_TEMPLATE_ID", DEFAULT_MODEL_ARMOR_TEMPLATE_ID
        )
        or DEFAULT_MODEL_ARMOR_TEMPLATE_ID,
    )
