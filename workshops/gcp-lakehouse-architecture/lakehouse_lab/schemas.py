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
"""Shared strict Pydantic v2 (`extra='forbid'`) schemas for runtime and Studio (:8092)."""

from __future__ import annotations

import os
import re
import unicodedata
import urllib.parse
from collections.abc import Collection
from typing import Any, Literal

from lakehouse_lab.config import PROJECT_ID_RE, is_placeholder_project
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

StudioMode = Literal["LIVE", "OFFLINE PREVIEW"]
MedallionPattern = Literal["physical", "copy_on_write", "logical", "hybrid"]
StorageFormat = Literal[
    "bigquery_native",
    "iceberg_rest",
    "bq_managed_iceberg",
    "delta_uniform",
    "object_table",
]
PublicWarehouseUri = Literal[
    "gs://lakehouse-public-data",
    "gs://biglake-public-nyc-taxi-iceberg",
]
SourcePlatform = Literal[
    "databricks_aws",
    "databricks_gcp",
    "databricks_azure",
    "aws_glue_s3",
    "snowflake_horizon",
    "azure_fabric_onelake",
    "sap_bdc",
    "workday",
    "salesforce_data360",
    "onprem_hadoop_hive",
]

DEFAULT_ALLOWED_GCS_BUCKETS: frozenset[str] = frozenset(
    {
        "lakehouse-public-data",
        "biglake-public-nyc-taxi-iceberg",
        "my-project-id-lakehouse-ws",
    }
)

_GCS_BUCKET_NAME_RE: re.Pattern[str] = re.compile(r"^[a-z0-9][a-z0-9._-]{1,61}[a-z0-9]$")
_GCP_REGION_RE: re.Pattern[str] = re.compile(r"^[a-z]+-[a-z]+[0-9]+$")
_DOMAIN_SNAKE_RE: re.Pattern[str] = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
_DOMAIN_SLUG_RE: re.Pattern[str] = re.compile(r"^[a-z][a-z0-9_-]{1,48}$")
_MCP_NAME_RE: re.Pattern[str] = re.compile(r"^[a-z][a-z0-9_-]{1,40}$")
_FQN_SEGMENT_RE: re.Pattern[str] = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
CONTROL_CHAR_RE: re.Pattern[str] = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
OVERLONG_UTF8_RE: re.Pattern[str] = re.compile(
    r"%(?:c0|c1)%[89ab][0-9a-f]"
    r"|%e0%(?:80|81|9[0-9a-f])%[89ab][0-9a-f]"
    r"|%f0%80%[89ab][0-9a-f]",
    re.IGNORECASE,
)
UNICODE_PATH_HOMOGLYPHS: frozenset[str] = frozenset(
    {
        "\u2024",  # one dot leader
        "\u2025",  # two dot leader
        "\u2026",  # horizontal ellipsis
        "\uff0e",  # fullwidth full stop
        "\u3002",  # ideographic full stop
        "\uff61",  # halfwidth ideographic full stop
        "\ufe52",  # small full stop
        "\uff0f",  # fullwidth solidus
        "\uff3c",  # fullwidth reverse solidus
        "\ufe68",  # small reverse solidus
        "\u2044",  # fraction slash
        "\u2215",  # division slash
        "\u29f5",  # reverse solidus operator
    }
)
_SSRF_TOKENS: tuple[str, ...] = (
    "169.254.169.254",
    "metadata.google.internal",
    "metadata." + "go" + "og",
    "localhost",
    "127.0.0.1",
    "[::1]",
)
_DISALLOWED_SCHEME_RE: re.Pattern[str] = re.compile(
    r"(?:^|\b)(?:https?|file|ftp|gopher|dict|ldap|s3|abfs|abfss|wasbs?)://",
    re.IGNORECASE,
)


def has_unicode_path_homoglyph(value: str) -> bool:
    """Return True if `value` contains Unicode dot/slash/backslash homoglyphs or NFKC tricks."""
    if any(ch in UNICODE_PATH_HOMOGLYPHS for ch in value):
        return True
    nfkc = unicodedata.normalize("NFKC", value)
    if nfkc != value and any(ch in nfkc for ch in (".", "/", "\\")):
        return True
    return False


def iter_unquote_strict(value: str, *, max_passes: int = 12) -> list[str]:
    """Iteratively percent-decode `value` to a fixed point, failing closed on deep nesting.

    Rejects overlong UTF-8 escape sequences, control characters, and Unicode dot/slash
    homoglyphs at every pass.
    """
    candidates: list[str] = []
    current = value
    for _ in range(max_passes + 1):
        if CONTROL_CHAR_RE.search(current):
            raise ValueError("Input contains disallowed control characters.")
        if OVERLONG_UTF8_RE.search(current):
            raise ValueError("Input contains disallowed overlong UTF-8 percent-encoding.")
        if has_unicode_path_homoglyph(current):
            raise ValueError("Input contains disallowed Unicode path homoglyph characters.")
        candidates.append(current)
        if "%" not in current:
            return candidates
        nxt = urllib.parse.unquote(current)
        if nxt == current:
            return candidates
        current = nxt
    raise ValueError("Input exceeds maximum nested percent-encoding depth.")


def _has_traversal_or_ssrf(value: str) -> bool:
    """Return True when raw or decoded forms carry control chars, homoglyphs, traversal, or SSRF."""
    try:
        candidates = iter_unquote_strict(value)
    except ValueError:
        return True
    for cand in candidates:
        nfkc = unicodedata.normalize("NFKC", cand)
        for form in (cand, nfkc):
            if "\\" in form or ".." in form:
                return True
            lowered = form.lower()
            if any(tok in lowered for tok in _SSRF_TOKENS):
                return True
            if _DISALLOWED_SCHEME_RE.search(form):
                return True
    return False


def _active_allowed_gcs_buckets(extra_allowed_buckets: Collection[str] = ()) -> set[str]:
    allowed = set(DEFAULT_ALLOWED_GCS_BUCKETS)
    for bucket in extra_allowed_buckets:
        cleaned = (bucket or "").strip().removeprefix("gs://").strip("/")
        if cleaned and _GCS_BUCKET_NAME_RE.match(cleaned):
            allowed.add(cleaned)
    env_bucket = os.environ.get("GCS_BUCKET", "").strip().removeprefix("gs://").strip("/")
    if env_bucket and _GCS_BUCKET_NAME_RE.match(env_bucket):
        allowed.add(env_bucket)
    env_proj = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    if env_proj and not is_placeholder_project(env_proj) and PROJECT_ID_RE.match(env_proj):
        allowed.add(f"{env_proj}-lakehouse-ws")
    return allowed


def validate_allowed_gcs_uri(
    uri: str | None,
    *,
    extra_allowed_buckets: Collection[str] = (),
) -> str | None:
    """Enforce strict `gs://` allowlist and reject SSRF, homoglyphs, CRLF, and path traversal."""
    if uri is None:
        return None
    if not isinstance(uri, str):
        raise ValueError("gcs_uri must be a string.")
    # Reject control characters and whitespace BEFORE `.strip()` so trailing CRLF never sneaks past
    if CONTROL_CHAR_RE.search(uri) or any(ch.isspace() for ch in uri):
        raise ValueError("gcs_uri must not contain control characters or whitespace.")
    cleaned = uri.strip()
    if not cleaned:
        raise ValueError("gcs_uri must not be blank when provided.")
    if len(cleaned) > 512:
        raise ValueError("gcs_uri exceeds 512 characters.")
    if _has_traversal_or_ssrf(cleaned):
        raise ValueError("gcs_uri rejected: disallowed scheme, SSRF target, homoglyph, or traversal.")
    if not cleaned.startswith("gs://"):
        raise ValueError("gcs_uri must start with 'gs://'.")

    allowed_buckets = _active_allowed_gcs_buckets(extra_allowed_buckets)
    for cand in iter_unquote_strict(cleaned):
        if any(ch.isspace() for ch in cand):
            raise ValueError("gcs_uri must not contain whitespace (raw or encoded).")
        if "?" in cand or "#" in cand or "\\" in cand:
            raise ValueError("gcs_uri must not contain query strings, fragments, or backslashes.")
        if not cand.startswith("gs://"):
            raise ValueError("gcs_uri must start with 'gs://'.")
        rest = cand[len("gs://") :]
        if not rest or rest.startswith("/"):
            raise ValueError("gcs_uri is missing a valid bucket name.")
        bucket, _, obj_path = rest.partition("/")
        if not _GCS_BUCKET_NAME_RE.match(bucket):
            raise ValueError(f"Invalid GCS bucket name in gcs_uri: {bucket!r}.")
        if bucket not in allowed_buckets:
            raise ValueError(f"GCS bucket {bucket!r} is not in the workshop allowlist.")
        if obj_path:
            if obj_path.startswith("/") or "//" in obj_path:
                raise ValueError("gcs_uri rejected: empty path segment disallowed.")
            trimmed = obj_path[:-1] if obj_path.endswith("/") else obj_path
            for seg in trimmed.split("/"):
                if seg in {"", ".", ".."} or ".." in seg:
                    raise ValueError("gcs_uri rejected: relative path segment disallowed.")
    return cleaned


def validate_safe_table_fqn_syntax(fqn: str) -> str:
    """Validate BigQuery/Iceberg table FQN syntax (2-4 dot parts) while blocking SSRF/traversal.

    Syntactically valid `INFORMATION_SCHEMA` FQNs intentionally pass Pydantic validation so
    Studio Tab 4 returns `HTTP 200` with `fqn_guard_allowed=False` and `entry={}`.
    """
    if not isinstance(fqn, str):
        raise ValueError("table_fqn must be a string.")
    # Reject control chars and whitespace BEFORE `.strip()`
    if CONTROL_CHAR_RE.search(fqn) or any(ch.isspace() for ch in fqn):
        raise ValueError("table_fqn must not contain control characters or whitespace.")
    cleaned = fqn.strip()
    if len(cleaned) < 3 or len(cleaned) > 256:
        raise ValueError("table_fqn length must be between 3 and 256 characters.")
    if _has_traversal_or_ssrf(cleaned):
        raise ValueError("table_fqn rejected: disallowed URL scheme, SSRF, homoglyph, or traversal.")
    for cand in iter_unquote_strict(cleaned):
        if "://" in cand or "/" in cand or any(ch.isspace() for ch in cand):
            raise ValueError("table_fqn rejected: disallowed URL scheme, slash, or whitespace.")
    raw_parts = cleaned.split(".")
    if not (2 <= len(raw_parts) <= 4):
        raise ValueError("table_fqn must contain 2 to 4 dot-separated identifier parts.")
    parts: list[str] = []
    for raw_part in raw_parts:
        if raw_part.startswith("`") or raw_part.endswith("`"):
            if len(raw_part) < 3 or not (raw_part.startswith("`") and raw_part.endswith("`")):
                raise ValueError(f"Unbalanced backticks in table_fqn segment: {raw_part!r}.")
            part = raw_part[1:-1]
            if "`" in part:
                raise ValueError(f"Repeated backticks in table_fqn segment: {raw_part!r}.")
        else:
            part = raw_part
        if not part or not _FQN_SEGMENT_RE.match(part):
            raise ValueError(f"Invalid table_fqn segment: {part!r}.")
        parts.append(part)
    return ".".join(parts)


def _extra_buckets_from_info(info: ValidationInfo) -> Collection[str]:
    ctx = info.context
    if isinstance(ctx, dict):
        extra = ctx.get("extra_allowed_buckets", ())
        if isinstance(extra, Collection) and not isinstance(extra, (str, bytes)):
            return extra
    return ()


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MedallionArchitectRequest(_StrictModel):
    """Tab 1 request: 4-way Medallion storage amplification & DDL/IAM blueprint generator."""

    pattern: MedallionPattern
    bronze_tb: float = Field(ge=0.1, le=10000.0)
    daily_churn_pct: float = Field(ge=0.0, le=100.0)
    retention_days: int = Field(ge=1, le=3650)
    tier_count: int = Field(default=3, ge=2, le=5)
    domain_name: str = Field(pattern=_DOMAIN_SNAKE_RE.pattern)
    enable_rls: bool = True
    use_authorized_dataset: bool = True


class MedallionArchitectResponse(_StrictModel):
    """Tab 1 response with deterministic amplification, comparison, DDL, IAM, and Aspect JSON."""

    mode: StudioMode
    pattern: MedallionPattern
    amplification: dict[str, Any]
    comparison: list[dict[str, Any]]
    ddl: str
    iam_policy: dict[str, Any]
    aspect_json: dict[str, Any]


class StorageBenchRequest(_StrictModel):
    """Tab 2 request: 5-format Lakehouse storage benchmarker and US public dataset probe."""

    formats: list[StorageFormat] = Field(min_length=1, max_length=5)
    public_warehouse: PublicWarehouseUri = "gs://lakehouse-public-data"
    table_size_tb: float = Field(ge=0.01, le=1000.0)
    update_pct: float = Field(ge=0.0, le=100.0)
    file_count: int = Field(ge=1, le=500000)
    probe_public_catalog: bool = False
    gcs_uri: str | None = None

    @field_validator("gcs_uri")
    @classmethod
    def _check_gcs_uri(cls, value: str | None, info: ValidationInfo) -> str | None:
        return validate_allowed_gcs_uri(value, extra_allowed_buckets=_extra_buckets_from_info(info))


class StorageBenchResponse(_StrictModel):
    """Tab 2 response comparing storage formats, compaction costs, small files, and catalog probe."""

    mode: StudioMode
    formats: list[dict[str, Any]]
    compaction: list[dict[str, Any]]
    small_file_curve: list[dict[str, Any]]
    public_probe: dict[str, Any]


class FederationPlannerRequest(_StrictModel):
    """Tab 3 request: Borderless Lakehouse cross-cloud planner and egress break-even estimator."""

    source_platform: SourcePlatform
    target_region: str = "us-central1"
    monthly_scan_tb: float = Field(ge=0.1, le=5000.0)
    dataset_size_tb: float = Field(ge=0.1, le=5000.0)
    cache_hit_rate: float = Field(ge=0.0, le=0.99)
    use_cci: bool = False
    bidirectional_sap_publish: bool = False

    @field_validator("target_region")
    @classmethod
    def _check_region(cls, value: str) -> str:
        clean = value.strip().lower()
        if not _GCP_REGION_RE.match(clean):
            raise ValueError(f"target_region must be a valid single GCP region, got {value!r}.")
        return clean


class FederationPlannerResponse(_StrictModel):
    """Tab 3 response detailing borderless pillar recommendation, egress analysis, and blueprint."""

    mode: StudioMode
    recommended_pillar: str
    egress_analysis: dict[str, Any]
    region_pairing: dict[str, Any]
    blueprint: dict[str, Any]


class GovernanceInspectorRequest(_StrictModel):
    """Tab 4 request: Knowledge Catalog, FQN guard, OpenLineage, DP budget, and DLP preview."""

    domain: str = Field(pattern=_DOMAIN_SLUG_RE.pattern)
    table_fqn: str = Field(min_length=3, max_length=256)
    epsilon_per_query: float = Field(default=1.0, gt=0.0, le=100.0)
    epsilon_budget: float = Field(default=10.0, gt=0.0, le=1000.0)
    queries_executed: int = Field(default=3, ge=0, le=100000)
    include_audit_sql: bool = True
    sample_pii_text: str = Field(default="", max_length=2000)
    gcs_uri: str | None = None

    @field_validator("table_fqn")
    @classmethod
    def _check_table_fqn(cls, value: str) -> str:
        return validate_safe_table_fqn_syntax(value)

    @field_validator("gcs_uri")
    @classmethod
    def _check_gcs_uri(cls, value: str | None, info: ValidationInfo) -> str | None:
        return validate_allowed_gcs_uri(value, extra_allowed_buckets=_extra_buckets_from_info(info))


class GovernanceInspectorResponse(_StrictModel):
    """Tab 4 response with fail-closed `fqn_guard_allowed`, catalog entry, lineage, and DP budget."""

    mode: StudioMode
    fqn_guard_allowed: bool
    fqn_guard_reason: str
    entry: dict[str, Any]
    lineage: dict[str, Any]
    dp_budget: dict[str, Any]
    audit_sql: str
    dlp_preview: dict[str, Any]


class AiSafetyOpsRequest(_StrictModel):
    """Tab 5 request: Semantic lookup, guarded SQL, DLP->Model Armor trace, Identity, and AIOps."""

    question: str = Field(min_length=1, max_length=2000)
    medallion_tier: Literal["bronze", "silver", "gold"] = "gold"
    mcp_servers: list[str] = Field(default_factory=lambda: ["bigquery", "dataplex"], max_length=20)
    context_budget_tokens: int = Field(default=4000, ge=256, le=64000)
    agent_identity_mode: Literal["agent_identity_spiffe", "service_account"] = (
        "agent_identity_spiffe"
    )
    include_aiops_playbook: bool = True
    gcs_uri: str | None = None

    @field_validator("mcp_servers")
    @classmethod
    def _check_mcp_servers(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in values:
            name = item.strip().lower()
            if not _MCP_NAME_RE.match(name):
                raise ValueError(f"Invalid MCP server identifier: {item!r}.")
            cleaned.append(name)
        return cleaned

    @field_validator("gcs_uri")
    @classmethod
    def _check_gcs_uri(cls, value: str | None, info: ValidationInfo) -> str | None:
        return validate_allowed_gcs_uri(value, extra_allowed_buckets=_extra_buckets_from_info(info))


class AiSafetyOpsResponse(_StrictModel):
    """Tab 5 response containing grounded context, guarded SQL, safety trace, identity, and AIOps."""

    mode: StudioMode
    context_payload: dict[str, Any]
    guarded_sql: str
    safety_trace: list[dict[str, Any]]
    identity_policy: dict[str, Any]
    mcp_allowlist: list[dict[str, Any]]
    aiops_playbook: dict[str, Any]


class HealthResponse(_StrictModel):
    """Loopback Studio liveness response returned on `/api/health` and `/health`."""

    status: Literal["ok"]
    service: str
    mode: StudioMode
    region: str
    public_catalog_location: str
    port: int
    version: str


__all__ = [
    "CONTROL_CHAR_RE",
    "DEFAULT_ALLOWED_GCS_BUCKETS",
    "OVERLONG_UTF8_RE",
    "UNICODE_PATH_HOMOGLYPHS",
    "AiSafetyOpsRequest",
    "AiSafetyOpsResponse",
    "FederationPlannerRequest",
    "FederationPlannerResponse",
    "GovernanceInspectorRequest",
    "GovernanceInspectorResponse",
    "HealthResponse",
    "MedallionArchitectRequest",
    "MedallionArchitectResponse",
    "MedallionPattern",
    "PublicWarehouseUri",
    "SourcePlatform",
    "StorageBenchRequest",
    "StorageBenchResponse",
    "StorageFormat",
    "StudioMode",
    "has_unicode_path_homoglyph",
    "iter_unquote_strict",
    "validate_allowed_gcs_uri",
    "validate_safe_table_fqn_syntax",
]
