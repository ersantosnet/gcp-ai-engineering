# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
"""Environment, model, and Vertex AI configuration loader for ADK 2.15 workshops."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from pathlib import Path

SHARED_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ID_RE = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_GEMINI_LITE_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_PRO_MODEL = "gemini-4-argon"
DEFAULT_GEMINI_LIVE_MODEL = "gemini-3.8-live"
DEFAULT_EMBEDDING_MODEL = "gemini-embedding-2"
DEFAULT_LOCATION = "us-central1"
DEFAULT_RESOURCE_REGION = "us-central1"
DEFAULT_THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"

# Verified Vertex AI endpoint availability:
# - Global-endpoint models serve on `global` (`aiplatform.googleapis.com`).
# - Regional-only models (Live API) serve on regional endpoints (e.g., `us-central1`).
GLOBAL_ENDPOINT_MODELS: frozenset[str] = frozenset({
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GEMINI_LITE_MODEL,
    DEFAULT_GEMINI_PRO_MODEL,
    DEFAULT_EMBEDDING_MODEL,
})
REGIONAL_ENDPOINT_MODELS: frozenset[str] = frozenset({
    DEFAULT_GEMINI_LIVE_MODEL,
})

PLACEHOLDER_VALUES: frozenset[str] = frozenset({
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
    "my-project-id-adk-artifacts",
    "my-project-id-adk-basics",
    "my-project-id-adk-intermediate",
    "my-project-id-adk-advanced",
    "my-project-id-adk-agentcli",
})

_TRUTHY_STRINGS: frozenset[str] = frozenset({"1", "true", "yes", "on"})
_FALSY_STRINGS: frozenset[str] = frozenset({"0", "false", "no", "off"})


def _parse_bool(value: str | None, *, default: bool) -> bool:
    cleaned = (value or "").strip().lower()
    if cleaned in _TRUTHY_STRINGS:
        return True
    if cleaned in _FALSY_STRINGS:
        return False
    return default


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
    workshop_root: Path | None = None,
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
        else:
            if environ is None:
                candidates.append(Path.cwd() / ".env")
            if workshop_root is not None:
                candidates.append(Path(workshop_root) / ".env")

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


def _normalize_model_name(model: str) -> str:
    cleaned = (model or "").strip()
    if "/models/" in cleaned:
        cleaned = cleaned.rsplit("/models/", 1)[-1]
    return cleaned.lower()


def is_routed_vertex_model(model: str) -> bool:
    """Return True when `model` has a known global-vs-regional Vertex AI endpoint rule."""
    cleaned = (model or "").strip()
    if not cleaned or cleaned.startswith("projects/"):
        return False
    short_name = _normalize_model_name(cleaned)
    return short_name in GLOBAL_ENDPOINT_MODELS or short_name in REGIONAL_ENDPOINT_MODELS


def resolve_model_location(
    model: str,
    configured_location: str = DEFAULT_LOCATION,
    resource_region: str = DEFAULT_RESOURCE_REGION,
) -> str:
    """Resolve the effective Vertex AI endpoint location for a publisher model.

    Global-endpoint models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`,
    `gemini-4-argon`, `gemini-embedding-2`) resolve to `"global"` even when
    `configured_location` is regional (e.g., `"us-central1"`). Regional-only
    models (`gemini-3.8-live`) resolve to `configured_location` when regional,
    or to `resource_region` (defaulting to `"us-central1"`) when
    `configured_location` is `"global"`.
    """
    clean_loc = (configured_location or "").strip().lower() or DEFAULT_LOCATION
    clean_region = (resource_region or "").strip().lower()
    if not clean_region or clean_region == "global":
        clean_region = (
            clean_loc if clean_loc != "global" else DEFAULT_RESOURCE_REGION
        )

    short_name = _normalize_model_name(model)
    if short_name in GLOBAL_ENDPOINT_MODELS:
        return "global"
    if short_name in REGIONAL_ENDPOINT_MODELS:
        return clean_region if clean_loc == "global" else clean_loc
    return clean_loc


@dataclass(frozen=True, slots=True)
class AdkLabConfig:
    """Immutable Google Cloud + Vertex AI + ADK 2.15 workshop configuration."""

    project_id: str = ""
    location: str = DEFAULT_LOCATION
    use_enterprise: bool = True
    capture_message_content_in_spans: bool = False
    gemini_model: str = DEFAULT_GEMINI_MODEL
    gemini_lite_model: str = DEFAULT_GEMINI_LITE_MODEL
    gemini_pro_model: str = DEFAULT_GEMINI_PRO_MODEL
    gemini_live_model: str = DEFAULT_GEMINI_LIVE_MODEL
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    bq_workshop_dataset: str = "adk_workshop"
    bq_analytics_dataset: str = "agent_analytics"
    artifacts_bucket: str = ""
    thelook_dataset: str = DEFAULT_THELOOK_DATASET
    resource_region: str = ""

    def __post_init__(self) -> None:
        valid_proj = bool(self.project_id) and not is_placeholder_project(self.project_id)
        prefix = self.project_id if valid_proj else "my-project-id"
        if not self.artifacts_bucket:
            object.__setattr__(self, "artifacts_bucket", f"{prefix}-adk-artifacts")
        else:
            cleaned_bucket = self.artifacts_bucket.removeprefix("gs://").strip("/")
            object.__setattr__(self, "artifacts_bucket", cleaned_bucket)

        clean_loc = (self.location or "").strip().lower() or DEFAULT_LOCATION
        object.__setattr__(self, "location", clean_loc)

        clean_region = (self.resource_region or "").strip().lower()
        if not clean_region or clean_region == "global":
            clean_region = (
                clean_loc
                if clean_loc != "global"
                else DEFAULT_RESOURCE_REGION
            )
        object.__setattr__(self, "resource_region", clean_region)

    @classmethod
    def from_env(
        cls,
        env_path: Path | None = None,
        *,
        workshop_root: Path | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> AdkLabConfig:
        """Load config from `environ` overlaid onto local gitignored `.env`."""
        active_env = os.environ if environ is None else environ
        dotenv_vals = load_dotenv_file(
            env_path=env_path,
            workshop_root=workshop_root,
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

        location = _pick(
            "GOOGLE_CLOUD_LOCATION",
            "GOOGLE_CLOUD_REGION",
            default=DEFAULT_LOCATION,
        )
        explicit_region = _pick(
            "GOOGLE_CLOUD_REGION",
            "ADK_LAB_REGION",
            default="",
        )
        enterprise_raw = _pick(
            "GOOGLE_GENAI_USE_ENTERPRISE",
            "GOOGLE_GENAI_USE_VERTEXAI",
            default="TRUE",
            allow_placeholder=True,
        )
        capture_raw = _pick(
            "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS",
            default="false",
            allow_placeholder=True,
        )

        valid_proj = bool(project_id) and not is_placeholder_project(project_id)
        default_bucket = f"{project_id}-adk-artifacts" if valid_proj else "my-project-id-adk-artifacts"
        artifacts_bucket = _pick("ADK_ARTIFACTS_BUCKET", "GCS_ARTIFACTS_BUCKET", default=default_bucket)

        return cls(
            project_id=project_id,
            location=location,
            use_enterprise=_parse_bool(enterprise_raw, default=True),
            capture_message_content_in_spans=_parse_bool(capture_raw, default=False),
            gemini_model=_pick("GEMINI_MODEL", default=DEFAULT_GEMINI_MODEL),
            gemini_lite_model=_pick("GEMINI_LITE_MODEL", default=DEFAULT_GEMINI_LITE_MODEL),
            gemini_pro_model=_pick("GEMINI_PRO_MODEL", default=DEFAULT_GEMINI_PRO_MODEL),
            gemini_live_model=_pick("GEMINI_LIVE_MODEL", default=DEFAULT_GEMINI_LIVE_MODEL),
            embedding_model=_pick("EMBEDDING_MODEL", default=DEFAULT_EMBEDDING_MODEL),
            bq_workshop_dataset=_pick("BQ_WORKSHOP_DATASET", default="adk_workshop"),
            bq_analytics_dataset=_pick("BQ_ANALYTICS_DATASET", default="agent_analytics"),
            artifacts_bucket=artifacts_bucket,
            thelook_dataset=_pick("THELOOK_DATASET", default=DEFAULT_THELOOK_DATASET),
            resource_region=explicit_region,
        )

    def apply_warning_free_env(
        self,
        target_env: MutableMapping[str, str] | None = None,
    ) -> dict[str, str]:
        """Populate Vertex AI/Enterprise env vars without ADK 2.15 DeprecationWarnings.

        ADK 2.15 emits a DeprecationWarning when `GOOGLE_GENAI_USE_VERTEXAI` is set
        without `GOOGLE_GENAI_USE_ENTERPRISE`. Setting both to the same boolean string
        keeps ADK 2.15 warning-free while preserving compatibility with `agents-cli`.
        """
        env = os.environ if target_env is None else target_env
        flag = "TRUE" if self.use_enterprise else "FALSE"
        env["GOOGLE_GENAI_USE_ENTERPRISE"] = flag
        env["GOOGLE_GENAI_USE_VERTEXAI"] = flag
        env.setdefault(
            "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS",
            "true" if self.capture_message_content_in_spans else "false",
        )
        env.setdefault("GEMINI_MODEL", self.gemini_model)
        raw_loc = env.get("GOOGLE_CLOUD_LOCATION", "").strip()
        if not raw_loc or is_placeholder_project(raw_loc):
            env["GOOGLE_CLOUD_LOCATION"] = self.location
        else:
            env["GOOGLE_CLOUD_LOCATION"] = raw_loc.lower()
        if self.is_valid_project:
            env.setdefault("GOOGLE_CLOUD_PROJECT", self.project_id)
        return {
            "GOOGLE_GENAI_USE_ENTERPRISE": env["GOOGLE_GENAI_USE_ENTERPRISE"],
            "GOOGLE_GENAI_USE_VERTEXAI": env["GOOGLE_GENAI_USE_VERTEXAI"],
            "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": env["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"],
            "GEMINI_MODEL": env["GEMINI_MODEL"],
            "GOOGLE_CLOUD_LOCATION": env["GOOGLE_CLOUD_LOCATION"],
        }

    @property
    def region(self) -> str:
        """Return regional GCP resource region (never `"global"`)."""
        return self.resource_region

    def model_location(self, model: str | None = None) -> str:
        """Resolve the Vertex AI endpoint location for `model` (defaults to `gemini_model`)."""
        return resolve_model_location(
            model if model is not None else self.gemini_model,
            configured_location=self.location,
            resource_region=self.resource_region,
        )

    @property
    def vertex_model_location(self) -> str:
        """Return resolved Vertex AI endpoint location for `gemini_model`."""
        return self.model_location(self.gemini_model)

    @property
    def is_valid_project(self) -> bool:
        """Return True when `project_id` is non-placeholder and valid per GCP rules."""
        return not is_placeholder_project(self.project_id) and bool(
            PROJECT_ID_RE.match(self.project_id)
        )

    @property
    def masked_project_id(self) -> str:
        """Return masked project identifier safe for logs and committed text."""
        return mask_identifier(self.project_id)

    @property
    def artifacts_gcs_uri(self) -> str:
        """Return GCS URI for ADK workshop artifacts (`gs://<bucket>`)."""
        return f"gs://{self.artifacts_bucket}"

    # Uppercase environment-style aliases for ergonomic interoperability
    @property
    def GOOGLE_CLOUD_PROJECT(self) -> str:
        return self.project_id

    @property
    def GOOGLE_CLOUD_LOCATION(self) -> str:
        return self.location

    @property
    def GOOGLE_CLOUD_REGION(self) -> str:
        return self.resource_region

    @property
    def GEMINI_MODEL(self) -> str:
        return self.gemini_model

    @property
    def GEMINI_LITE_MODEL(self) -> str:
        return self.gemini_lite_model

    @property
    def GEMINI_PRO_MODEL(self) -> str:
        return self.gemini_pro_model

    @property
    def GEMINI_LIVE_MODEL(self) -> str:
        return self.gemini_live_model

    @property
    def EMBEDDING_MODEL(self) -> str:
        return self.embedding_model

    @property
    def BQ_WORKSHOP_DATASET(self) -> str:
        return self.bq_workshop_dataset

    @property
    def BQ_ANALYTICS_DATASET(self) -> str:
        return self.bq_analytics_dataset

    @property
    def THELOOK_DATASET(self) -> str:
        return self.thelook_dataset
