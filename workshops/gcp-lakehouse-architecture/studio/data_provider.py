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
"""Read-only live GCP & isolated OFFLINE PREVIEW data provider for Lakehouse Studio (:8092).

Security & Runtime Guarantees:
- Reuses `lakehouse_lab` directly (zero duplicate Pydantic schemas or math formulas).
- Parameterized read-only BigQuery SQL (`ScalarQueryParameter`, `maximum_bytes_billed >= 50 MiB`).
- Read-only `US` public Iceberg REST `/v1/config` probes send `x-goog-user-project` and
  `X-Iceberg-Access-Delegation: vended-credentials`.
- Fail-closed `validate_dataplex_fqn()` runs strictly before Knowledge Catalog `get_entry()`
  so valid `INFORMATION_SCHEMA` FQNs return `fqn_guard_allowed=False` with `entry={}` and
  zero outbound Dataplex calls.
- Cloud DLP v2 executes strictly before Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`)
  on Tab 5 with zero project-level floor-setting mutations.
- Offline fixtures live strictly in `studio/preview_fixtures.py` and never run as silent
  fallbacks when `mode == "LIVE"`.
"""

from __future__ import annotations

import logging
import os
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from urllib.parse import unquote

from lakehouse_lab.catalog_ops import (
    fetch_dataplex_entry_guarded,
    probe_iceberg_rest_config,
    search_lineage_rest,
    validate_dataplex_fqn,
)
from lakehouse_lab.config import (
    DEFAULT_BQ_DATASET,
    DEFAULT_STUDIO_PORT,
    GLOBAL_ICEBERG_REST_ENDPOINT,
    MIN_BYTES_BILLED,
    PROJECT_ID_RE,
    PUBLIC_DATASET_WAREHOUSES,
    PUBLIC_LAKEHOUSE_LOCATION,
    LakehouseConfig,
    is_placeholder_project,
    mask_identifier,
)
from lakehouse_lab.safety import (
    MODEL_ARMOR_REP_ENDPOINT_TEMPLATE,
    deidentify_with_dlp,
    screen_text_dlp_then_model_armor,
)
from lakehouse_lab.sanitizer import sanitize_dict, sanitize_text
from lakehouse_lab.schemas import (
    DEFAULT_ALLOWED_GCS_BUCKETS,
    AiSafetyOpsRequest,
    AiSafetyOpsResponse,
    FederationPlannerRequest,
    FederationPlannerResponse,
    GovernanceInspectorRequest,
    GovernanceInspectorResponse,
    HealthResponse,
    MedallionArchitectRequest,
    MedallionArchitectResponse,
    StorageBenchRequest,
    StorageBenchResponse,
    StudioMode,
    validate_allowed_gcs_uri,
)
from lakehouse_lab.sql_runner import dry_run_query, execute_query_guarded

if __package__:
    from . import __version__ as STUDIO_VERSION
    from .preview_fixtures import (
        OFFLINE_MODE_LABEL,
        STUDIO_TABS_METADATA,
        build_federation_plan,
        build_governance_audit_sql,
        build_medallion_blueprint,
        build_offline_public_probe,
        build_offline_tab4_response,
        build_offline_tab5_response,
        build_storage_benchmark_payload,
        build_tab5_components,
        compute_dp_budget,
        get_canonical_models_summary,
    )
else:
    from preview_fixtures import (  # type: ignore[import-not-found,no-redef]
        OFFLINE_MODE_LABEL,
        STUDIO_TABS_METADATA,
        build_federation_plan,
        build_governance_audit_sql,
        build_medallion_blueprint,
        build_offline_public_probe,
        build_offline_tab4_response,
        build_offline_tab5_response,
        build_storage_benchmark_payload,
        build_tab5_components,
        compute_dp_budget,
        get_canonical_models_summary,
    )

    STUDIO_VERSION = "1.0.0"

LOGGER = logging.getLogger(__name__)

_BUCKET_RE: re.Pattern[str] = re.compile(r"^[a-z0-9][a-z0-9._-]{1,61}[a-z0-9]$")
_BQ_IDENT_RE: re.Pattern[str] = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_GCP_REGION_RE: re.Pattern[str] = re.compile(r"^[a-z]+-[a-z]+[0-9]+$")
_CONTROL_CHAR_RE: re.Pattern[str] = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
_UNICODE_HOMOGLYPH_RE: re.Pattern[str] = re.compile(
    r"[\u2024\u2025\u2026\u2044\u2215\u29f5\u29f8\u29f9\u3002\ufe52\ufe68\uff0e\uff0f\uff3c\uff61\ufffd]"
)
_OVERLONG_UTF8_RE: re.Pattern[str] = re.compile(
    r"%(?:c[01]|e0%8[0-9a-f]|f0%8[0-9a-f]|f8%8[0-7]|fc%8[0-3])",
    re.IGNORECASE,
)
_MAX_UNQUOTE_PASSES: int = 16
_BLOCKED_SSRF_HOSTS: tuple[str, ...] = (
    "169.254.169.254",
    "metadata.google.internal",
    "metadata." + "go" + "og",
    "localhost",
    "127.0.0.1",
    "::1",
)
_PUBLIC_SAFE_BUCKETS: frozenset[str] = frozenset(DEFAULT_ALLOWED_GCS_BUCKETS)

_LIVE_TABLE_STORAGE_SQL_TEMPLATE: str = (
    "SELECT\n"
    "  table_name,\n"
    "  COALESCE(total_logical_bytes, 0) AS total_logical_bytes,\n"
    "  COALESCE(total_physical_bytes, 0) AS total_physical_bytes,\n"
    "  COALESCE(time_travel_physical_bytes, 0) AS time_travel_physical_bytes,\n"
    "  COALESCE(fail_safe_physical_bytes, 0) AS fail_safe_physical_bytes\n"
    "FROM `${PROJECT_ID}.region-${BQ_REGION}.INFORMATION_SCHEMA.TABLE_STORAGE`\n"
    "WHERE table_schema = @dataset_name\n"
    "ORDER BY total_logical_bytes DESC\n"
    "LIMIT 25"
)


def _is_truthy_env(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _has_live_adc() -> bool:
    """Check whether Google Application Default Credentials are loadable locally."""
    try:
        import google.auth
        from google.auth.exceptions import DefaultCredentialsError
    except ImportError:
        return False
    try:
        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        return creds is not None
    except DefaultCredentialsError:
        return False
    except Exception:
        return False


def _has_control_chars(value: str) -> bool:
    return bool(
        _CONTROL_CHAR_RE.search(value)
        or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in value)
    )


def _unquote_to_fixpoint(value: str, *, field_name: str) -> list[str]:
    """Iteratively percent-decode to fixpoint (max 16 passes) with homoglyph/overlong guards."""
    candidates: list[str] = []
    current = value
    for _ in range(_MAX_UNQUOTE_PASSES + 1):
        if _has_control_chars(current):
            raise ValueError(f"{field_name} contains disallowed control characters.")
        if _OVERLONG_UTF8_RE.search(current):
            raise ValueError(f"{field_name} contains disallowed overlong UTF-8 percent encoding.")
        if _UNICODE_HOMOGLYPH_RE.search(current):
            raise ValueError(f"{field_name} contains disallowed Unicode separator homoglyphs.")
        normalized = unicodedata.normalize("NFKC", current)
        if _has_control_chars(normalized) or _UNICODE_HOMOGLYPH_RE.search(normalized):
            raise ValueError(f"{field_name} contains disallowed Unicode characters after NFKC.")
        candidates.append(current)
        if normalized != current:
            candidates.append(normalized)
        nxt = unquote(current)
        if nxt == current:
            return candidates
        current = nxt
    raise ValueError(f"{field_name} exceeds maximum percent-encoding depth.")


def compute_allowed_gcs_buckets(cfg: LakehouseConfig | None = None) -> tuple[str, ...]:
    """Return deduplicated allowlisted Cloud Storage bucket names for Studio validation."""
    buckets: list[str] = list(sorted(DEFAULT_ALLOWED_GCS_BUCKETS))
    if cfg is not None and cfg.gcs_bucket:
        clean = cfg.gcs_bucket.strip().removeprefix("gs://").strip("/").lower()
        if _BUCKET_RE.match(clean) and clean not in buckets:
            buckets.append(clean)
    env_bucket = os.environ.get("GCS_BUCKET", "").strip().removeprefix("gs://").strip("/").lower()
    if env_bucket and _BUCKET_RE.match(env_bucket) and env_bucket not in buckets:
        buckets.append(env_bucket)
    env_proj = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    if env_proj and not is_placeholder_project(env_proj) and PROJECT_ID_RE.match(env_proj):
        derived = f"{env_proj}-lakehouse-ws"
        if _BUCKET_RE.match(derived) and derived not in buckets:
            buckets.append(derived)
    return tuple(buckets)


def mask_bucket_names(
    buckets: Sequence[str],
    *,
    project_id: str | None = None,
) -> list[str]:
    """Mask private workshop bucket names so API payloads never leak live project IDs."""
    masked: list[str] = []
    for bucket in buckets:
        if bucket in _PUBLIC_SAFE_BUCKETS:
            display = bucket
        else:
            display = (
                sanitize_text(bucket, project_id=project_id, mode="mask")
                if project_id
                else mask_identifier(bucket)
            )
            if display == bucket:
                display = mask_identifier(bucket)
        if display not in masked:
            masked.append(display)
    return masked


def harden_gcs_uri(
    uri: str | None,
    *,
    allowed_buckets: Sequence[str],
    project_id: str | None = None,
) -> str | None:
    """Apply pre-strip control, homoglyph, overlong UTF-8, fixpoint decode, and allowlist guards."""
    if uri is None:
        return None
    if not isinstance(uri, str):
        raise ValueError("gcs_uri must be a string.")
    # Inspect raw value BEFORE any `.strip()` so leading/trailing CR/LF/NUL/TAB are rejected.
    if _has_control_chars(uri):
        raise ValueError("gcs_uri contains disallowed control characters.")
    stripped = uri.strip(" ")
    if not stripped:
        raise ValueError("gcs_uri must not be blank when provided.")
    if any(ch.isspace() for ch in stripped):
        raise ValueError("gcs_uri must not contain whitespace.")

    candidates = _unquote_to_fixpoint(stripped, field_name="gcs_uri")
    canonical_bucket: str | None = None
    for candidate in candidates:
        if _has_control_chars(candidate) or any(ch.isspace() for ch in candidate):
            raise ValueError("gcs_uri contains disallowed control or whitespace characters.")
        if not candidate.startswith("gs://"):
            raise ValueError("gcs_uri must use the gs:// scheme.")
        if "\\" in candidate or "?" in candidate or "#" in candidate:
            raise ValueError("gcs_uri must not contain backslashes, query strings, or fragments.")
        lowered = candidate.lower()
        if any(host in lowered for host in _BLOCKED_SSRF_HOSTS):
            raise ValueError("gcs_uri references a blocked metadata or loopback host.")
        rest = candidate[len("gs://") :]
        bucket, _, obj_path = rest.partition("/")
        if not _BUCKET_RE.match(bucket):
            raise ValueError("gcs_uri contains an invalid GCS bucket name.")
        if canonical_bucket is None:
            canonical_bucket = bucket
        elif bucket != canonical_bucket:
            raise ValueError("gcs_uri bucket component must not use percent-encoding.")
        if bucket not in allowed_buckets:
            safe_list = ", ".join(mask_bucket_names(allowed_buckets, project_id=project_id))
            raise ValueError(f"GCS bucket is not in the Studio allowlist ({safe_list}).")
        if obj_path:
            if obj_path.startswith("/") or "//" in obj_path:
                raise ValueError("gcs_uri contains malformed empty path segments.")
            trimmed = obj_path[:-1] if obj_path.endswith("/") else obj_path
            if any(seg in {"", ".", ".."} or ".." in seg for seg in trimmed.split("/")):
                raise ValueError("gcs_uri rejected: path traversal segment disallowed.")

    validated = validate_allowed_gcs_uri(stripped, extra_allowed_buckets=allowed_buckets)
    if validated is None:
        return None
    return validated


def harden_table_fqn(fqn: str) -> str:
    """Reject pre-strip control chars, Unicode homoglyphs, overlong UTF-8, traversal, and SSRF."""
    if not isinstance(fqn, str):
        raise ValueError("table_fqn must be a string.")
    # Inspect raw value BEFORE any `.strip()` so leading/trailing CR/LF/NUL/TAB are rejected.
    if _has_control_chars(fqn):
        raise ValueError("table_fqn contains disallowed control characters.")
    stripped = fqn.strip(" ")
    if not stripped or any(ch.isspace() for ch in stripped):
        raise ValueError("table_fqn must not be blank or contain whitespace.")
    for candidate in _unquote_to_fixpoint(stripped, field_name="table_fqn"):
        if (
            _has_control_chars(candidate)
            or any(ch.isspace() for ch in candidate)
            or "\\" in candidate
            or ".." in candidate
        ):
            raise ValueError("table_fqn rejected: disallowed traversal, whitespace, or control character.")
        if "://" in candidate or "/" in candidate:
            raise ValueError("table_fqn rejected: disallowed URL scheme or slash.")
        lowered = candidate.lower()
        if any(host in lowered for host in _BLOCKED_SSRF_HOSTS):
            raise ValueError("table_fqn rejected: disallowed metadata or loopback host.")
    return stripped


def _safe_project_id(project_id: str) -> str:
    clean = (project_id or "").strip()
    if not PROJECT_ID_RE.match(clean):
        raise ValueError("Invalid Google Cloud project ID in Studio configuration.")
    return clean


def _safe_bq_dataset(dataset: str) -> str:
    clean = (dataset or DEFAULT_BQ_DATASET).strip()
    if not _BQ_IDENT_RE.match(clean):
        raise ValueError("Invalid BigQuery dataset name in Studio configuration.")
    return clean


def _safe_gcp_region(region: str) -> str:
    clean = (region or "").strip().lower()
    if not _GCP_REGION_RE.match(clean):
        raise ValueError("Invalid single GCP region in Studio configuration.")
    return clean


def _normalize_live_safety_trace(
    raw_trace: Sequence[Mapping[str, Any]],
    *,
    verdict: Any,
    cfg: LakehouseConfig,
) -> list[dict[str, Any]]:
    """Normalize live `lakehouse_lab.safety` trace rows for Studio UI & API consistency."""
    normalized: list[dict[str, Any]] = []
    for idx, raw_item in enumerate(raw_trace, start=1):
        entry = dict(raw_item)
        order_num = int(entry.get("order") or idx)
        stage = str(entry.get("stage") or "").strip().lower()
        if stage in {"dlp_deidentify", "dlp", "cloud_dlp_v2"}:
            findings = int(entry.get("findings_count", verdict.dlp_findings_count) or 0)
            status = (
                "ERROR"
                if entry.get("error_type")
                else ("REDACTED" if findings > 0 else "CLEAN")
            )
            normalized.append(
                {
                    **entry,
                    "order": order_num,
                    "stage": "dlp_deidentify",
                    "service": "cloud_dlp_v2",
                    "region": str(entry.get("region") or cfg.region),
                    "template_id": str(entry.get("template_id") or cfg.dlp_template_id),
                    "findings_count": findings,
                    "status": status,
                    "order_rule": "dlp_strictly_before_model_armor",
                    "mode": "LIVE",
                }
            )
        elif stage in {"model_armor", "regional_model_armor"}:
            ma_state = str(
                entry.get("verdict")
                or entry.get("filter_match_state")
                or verdict.model_armor_verdict
                or "UNAVAILABLE"
            ).strip().upper()
            if ma_state == "MATCH_FOUND":
                status = "BLOCKED"
            elif ma_state in {"MATCH_NOT_FOUND", "NO_MATCH_FOUND"}:
                status = "CLEAN"
            else:
                status = ma_state
            endpoint = str(
                entry.get("endpoint") or MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.region)
            )
            normalized.append(
                {
                    **entry,
                    "order": order_num,
                    "stage": "model_armor",
                    "service": "regional_model_armor",
                    "endpoint": endpoint,
                    "template_id": str(entry.get("template_id") or cfg.model_armor_template_id),
                    "verdict": ma_state,
                    "filter_match_state": ma_state,
                    "status": status,
                    "floor_settings_mutated": False,
                    "received_dlp_redacted_input": True,
                    "mode": "LIVE",
                }
            )
        else:
            normalized.append({**entry, "order": order_num, "mode": "LIVE"})

    sanitized = sanitize_dict(normalized, project_id=cfg.project_id, mode="placeholder")
    return list(sanitized) if isinstance(sanitized, list) else []


def _summarize_table_storage_rows(
    rows: Iterable[Mapping[str, Any]],
    *,
    region: str,
    dataset: str,
    project_id: str,
) -> dict[str, Any]:
    """Summarize live BigQuery `INFORMATION_SCHEMA.TABLE_STORAGE` rows cleanly."""
    clean_rows: list[dict[str, Any]] = []
    tot_logical = 0
    tot_physical = 0
    tot_tt = 0
    tot_fs = 0
    for row in rows:
        logical = int(row.get("total_logical_bytes") or 0)
        physical = int(row.get("total_physical_bytes") or 0)
        tt = int(row.get("time_travel_physical_bytes") or 0)
        fs = int(row.get("fail_safe_physical_bytes") or 0)
        tot_logical += logical
        tot_physical += physical
        tot_tt += tt
        tot_fs += fs
        clean_rows.append(
            {
                "table_name": sanitize_text(
                    str(row.get("table_name") or ""),
                    project_id=project_id,
                    mode="placeholder",
                ),
                "total_logical_bytes": logical,
                "total_physical_bytes": physical,
                "time_travel_physical_bytes": tt,
                "fail_safe_physical_bytes": fs,
            }
        )
    return {
        "region": region,
        "dataset": dataset,
        "table_count": len(clean_rows),
        "total_logical_bytes": tot_logical,
        "total_physical_bytes": tot_physical,
        "time_travel_physical_bytes": tot_tt,
        "fail_safe_physical_bytes": tot_fs,
        "tables": clean_rows[:25],
    }


class StudioDataProvider:
    """Executes guarded read-only live GCP operations or isolated OFFLINE PREVIEW fixtures."""

    def __init__(
        self,
        *,
        offline: bool | None = None,
        config: LakehouseConfig | None = None,
        bq_client: Any | None = None,
        http_session: Any | None = None,
        dataplex_client: Any | None = None,
        dlp_client: Any | None = None,
        armor_client: Any | None = None,
    ) -> None:
        self._config: LakehouseConfig = config if config is not None else LakehouseConfig.from_env()
        self._offline_flag = offline
        self._bq_client = bq_client
        self._http_session = http_session
        self._dataplex_client = dataplex_client
        self._dlp_client = dlp_client
        self._armor_client = armor_client
        self._mode: StudioMode = self._resolve_mode()

    def _has_injected_clients(self) -> bool:
        return any(
            client is not None
            for client in (
                self._bq_client,
                self._http_session,
                self._dataplex_client,
                self._dlp_client,
                self._armor_client,
            )
        )

    def _resolve_mode(self) -> StudioMode:
        if self._offline_flag is True:
            return OFFLINE_MODE_LABEL
        if self._offline_flag is False:
            return "LIVE"
        if _is_truthy_env("LAKEHOUSE_STUDIO_OFFLINE"):
            return OFFLINE_MODE_LABEL
        if not self._config.is_valid_project:
            return OFFLINE_MODE_LABEL
        if self._has_injected_clients():
            return "LIVE"
        return "LIVE" if _has_live_adc() else OFFLINE_MODE_LABEL

    @property
    def config(self) -> LakehouseConfig:
        return self._config

    @property
    def mode(self) -> StudioMode:
        return self._mode

    @property
    def is_offline(self) -> bool:
        return self._mode != "LIVE"

    @property
    def project_masked(self) -> str:
        if self.is_offline or not self._config.is_valid_project:
            return "offline-preview"
        return self._config.masked_project

    @property
    def allowed_gcs_buckets(self) -> tuple[str, ...]:
        return compute_allowed_gcs_buckets(self._config)

    def _mask_gcs_uri(self, uri: str | None) -> str | None:
        if uri is None:
            return None
        if self.is_offline:
            return uri
        return sanitize_text(uri, project_id=self._config.project_id, mode="mask")

    def _query_live_table_storage(self) -> dict[str, Any]:
        """Run parameterized read-only BigQuery `region-{r}.INFORMATION_SCHEMA.TABLE_STORAGE`.

        When the active principal lacks project-wide regional `INFORMATION_SCHEMA.TABLE_STORAGE`
        access (HTTP 403 `Forbidden`), queries real live dataset-scoped table metadata via
        `bigquery.Client.list_tables()` and `get_table()` instead of failing least-privilege users.
        All other errors propagate so Studio returns HTTP 503 with zero synthetic fallback.
        """
        from google.api_core.exceptions import Forbidden
        from google.cloud import bigquery

        proj = _safe_project_id(self._config.project_id)
        region = _safe_gcp_region(self._config.region)
        dataset = _safe_bq_dataset(self._config.bq_dataset)
        sql = _LIVE_TABLE_STORAGE_SQL_TEMPLATE.replace("${PROJECT_ID}", proj).replace(
            "${BQ_REGION}", region
        )
        params = [bigquery.ScalarQueryParameter("dataset_name", "STRING", dataset)]
        cap = max(MIN_BYTES_BILLED, self._config.max_bytes_billed)
        try:
            rows = execute_query_guarded(
                sql,
                self._config,
                client=self._bq_client,
                params=params,
                readonly=True,
                max_bytes_billed=cap,
                location=self._config.bq_location,
            )
        except Forbidden:
            if self._bq_client is not None and not (
                callable(getattr(self._bq_client, "list_tables", None))
                and callable(getattr(self._bq_client, "get_table", None))
            ):
                raise
            bq_client = (
                self._bq_client
                if self._bq_client is not None
                else bigquery.Client(project=proj, location=self._config.bq_location)
            )
            dataset_ref = f"{proj}.{dataset}"
            rows = []
            for item in bq_client.list_tables(dataset_ref, max_results=25):
                tbl = bq_client.get_table(item.reference)
                props = getattr(tbl, "_properties", {}) or {}
                rows.append(
                    {
                        "table_name": str(getattr(tbl, "table_id", "") or item.table_id),
                        "total_logical_bytes": int(
                            props.get("numTotalLogicalBytes")
                            or getattr(tbl, "num_bytes", 0)
                            or 0
                        ),
                        "total_physical_bytes": int(props.get("numTotalPhysicalBytes") or 0),
                        "time_travel_physical_bytes": int(
                            props.get("numTimeTravelPhysicalBytes") or 0
                        ),
                        "fail_safe_physical_bytes": int(
                            props.get("numFailSafePhysicalBytes") or 0
                        ),
                    }
                )
            rows.sort(key=lambda r: r["total_logical_bytes"], reverse=True)
        return sanitize_dict(
            _summarize_table_storage_rows(
                rows,
                region=region,
                dataset=dataset,
                project_id=proj,
            ),
            project_id=proj,
            mode="placeholder",
        )

    def get_health_payload(self, *, port: int = DEFAULT_STUDIO_PORT) -> HealthResponse:
        """Return typed `HealthResponse` served on `/api/health` and `/health`."""
        return HealthResponse(
            status="ok",
            service="gcp-lakehouse-architecture-studio",
            mode=self.mode,
            region=self._config.region,
            public_catalog_location=PUBLIC_LAKEHOUSE_LOCATION,
            port=port,
            version=STUDIO_VERSION,
        )

    def get_config_payload(self, *, port: int = DEFAULT_STUDIO_PORT) -> dict[str, Any]:
        """Return sanitized runtime configuration metadata for the static SPA shell."""
        return {
            "service": "gcp-lakehouse-architecture-studio",
            "version": STUDIO_VERSION,
            "mode": self.mode,
            "project_masked": self.project_masked,
            "region": self._config.region,
            "bq_location": self._config.bq_location,
            "public_catalog_location": PUBLIC_LAKEHOUSE_LOCATION,
            "regional_rest_endpoint": self._config.regional_rest_endpoint,
            "public_warehouses": list(PUBLIC_DATASET_WAREHOUSES.values()),
            "port": port,
            "max_bytes_billed_floor": MIN_BYTES_BILLED,
            "allowed_gcs_buckets": mask_bucket_names(
                self.allowed_gcs_buckets,
                project_id=None if self.is_offline else self._config.project_id,
            ),
            "models": get_canonical_models_summary(),
            "tabs": [dict(t) for t in STUDIO_TABS_METADATA],
        }

    def run_tab1_medallion_architect(
        self,
        req: MedallionArchitectRequest,
    ) -> MedallionArchitectResponse:
        """Execute Tab 1: deterministic 4-way Medallion amplification + live TABLE_STORAGE."""
        if self.is_offline:
            payload = build_medallion_blueprint(
                req,
                mode=OFFLINE_MODE_LABEL,
                region=self._config.region,
                catalog_name=self._config.lakehouse_catalog,
            )
            return MedallionArchitectResponse(**payload)

        live_storage = self._query_live_table_storage()
        payload = build_medallion_blueprint(
            req,
            mode="LIVE",
            region=self._config.region,
            project_placeholder="my-project-id",
            catalog_name=self._config.lakehouse_catalog,
            live_table_storage=live_storage,
        )
        return MedallionArchitectResponse(**payload)

    def run_tab2_storage_benchmarker(
        self,
        req: StorageBenchRequest,
    ) -> StorageBenchResponse:
        """Execute Tab 2: 5-format benchmark, compaction, 100k curve & US public REST probe."""
        validated_uri = harden_gcs_uri(
            req.gcs_uri,
            allowed_buckets=self.allowed_gcs_buckets,
            project_id=None if self.is_offline else self._config.project_id,
        )
        masked_uri = self._mask_gcs_uri(validated_uri)

        if self.is_offline:
            probe = build_offline_public_probe(
                req.public_warehouse,
                validated_gcs_uri=masked_uri,
            )
            payload = build_storage_benchmark_payload(
                req,
                mode=OFFLINE_MODE_LABEL,
                public_probe=probe,
            )
            return StorageBenchResponse(**payload)

        if req.probe_public_catalog:
            result = probe_iceberg_rest_config(
                self._config,
                warehouse=req.public_warehouse,
                endpoint=GLOBAL_ICEBERG_REST_ENDPOINT,
                location=PUBLIC_LAKEHOUSE_LOCATION,
                session=self._http_session,
            )
            probe_data: dict[str, Any] = sanitize_dict(
                {
                    "probed_live": True,
                    "endpoint": result.endpoint,
                    "warehouse": result.warehouse,
                    "location": result.location,
                    "status_code": result.status_code,
                    "ok": result.ok,
                    "prefixes": list(result.prefixes),
                    "defaults": result.defaults,
                    "overrides": result.overrides,
                    "error": result.error,
                },
                project_id=self._config.project_id,
                mode="mask",
            )
        else:
            probe_data = {
                "probed_live": False,
                "endpoint": GLOBAL_ICEBERG_REST_ENDPOINT,
                "warehouse": req.public_warehouse,
                "location": PUBLIC_LAKEHOUSE_LOCATION,
                "status_code": 0,
                "ok": True,
                "note": "Set probe_public_catalog=true to issue read-only GET /v1/config with x-goog-user-project.",
            }

        if masked_uri:
            probe_data["validated_gcs_uri"] = masked_uri
        if self._bq_client is not None:
            probe_data["regional_table_storage"] = self._query_live_table_storage()

        payload = build_storage_benchmark_payload(
            req,
            mode="LIVE",
            public_probe=probe_data,
        )
        return StorageBenchResponse(**payload)

    def run_tab3_federation_planner(
        self,
        req: FederationPlannerRequest,
    ) -> FederationPlannerResponse:
        """Execute Tab 3: Borderless Lakehouse federation & egress break-even planner."""
        payload = build_federation_plan(req, mode=self.mode)
        return FederationPlannerResponse(**payload)

    def run_tab4_governance_inspector(
        self,
        req: GovernanceInspectorRequest,
    ) -> GovernanceInspectorResponse:
        """Execute Tab 4: fail-closed FQN guard, Knowledge Catalog entry, lineage, DP & DLP."""
        harden_table_fqn(req.table_fqn)
        validated_uri = harden_gcs_uri(
            req.gcs_uri,
            allowed_buckets=self.allowed_gcs_buckets,
            project_id=None if self.is_offline else self._config.project_id,
        )
        masked_uri = self._mask_gcs_uri(validated_uri)

        if self.is_offline:
            payload = build_offline_tab4_response(
                req,
                region=self._config.region,
                validated_gcs_uri=masked_uri,
            )
            return GovernanceInspectorResponse(**payload)

        dp_budget = compute_dp_budget(
            epsilon_per_query=req.epsilon_per_query,
            epsilon_budget=req.epsilon_budget,
            queries_executed=req.queries_executed,
        )
        audit_sql = (
            build_governance_audit_sql(domain=req.domain, region=self._config.region)
            if req.include_audit_sql
            else ""
        )

        # Fail-closed guard strictly BEFORE any Knowledge Catalog or Data Lineage call.
        allowed, raw_reason = validate_dataplex_fqn(req.table_fqn)
        reason = sanitize_text(raw_reason, project_id=self._config.project_id, mode="mask")
        if not allowed:
            dlp_preview_blocked: dict[str, Any] = {
                "screened": False,
                "findings_count": 0,
                "redacted_text": "",
                "note": "Catalog lookup skipped because table_fqn failed the Knowledge Catalog FQN guard.",
            }
            if masked_uri:
                dlp_preview_blocked["validated_gcs_uri"] = masked_uri
            return GovernanceInspectorResponse(
                mode="LIVE",
                fqn_guard_allowed=False,
                fqn_guard_reason=reason,
                entry={},
                lineage={
                    "blocked": True,
                    "reason": reason,
                    "nodes": [],
                    "edges": [],
                    "blast_radius_count": 0,
                },
                dp_budget=dp_budget,
                audit_sql=audit_sql,
                dlp_preview=dlp_preview_blocked,
            )

        raw_entry = fetch_dataplex_entry_guarded(
            self._config,
            req.table_fqn,
            client=self._dataplex_client,
            session=self._http_session,
        )
        clean_entry = sanitize_dict(
            raw_entry,
            project_id=self._config.project_id,
            mode="placeholder",
        )
        sanitized_fqn = sanitize_text(
            req.table_fqn,
            project_id=self._config.project_id,
            mode="placeholder",
        )

        if self._http_session is not None or self._dataplex_client is None:
            try:
                raw_lineage = search_lineage_rest(
                    self._config,
                    req.table_fqn,
                    direction="downstream",
                    session=self._http_session,
                )
                links = raw_lineage.get("links") or []
                clean_links = sanitize_dict(
                    links,
                    project_id=self._config.project_id,
                    mode="placeholder",
                )
                lineage_data: dict[str, Any] = {
                    "blocked": False,
                    "target_fqn": sanitized_fqn,
                    "links": clean_links if isinstance(clean_links, list) else [],
                    "blast_radius_count": len(clean_links) if isinstance(clean_links, list) else 0,
                }
            except Exception as exc:
                LOGGER.warning("Live lineage lookup unavailable: %s", type(exc).__name__)
                lineage_data = {
                    "blocked": False,
                    "target_fqn": sanitized_fqn,
                    "links": [],
                    "blast_radius_count": 0,
                    "status": "lineage_unavailable",
                }
        else:
            lineage_data = {
                "blocked": False,
                "target_fqn": sanitized_fqn,
                "links": [],
                "blast_radius_count": 0,
                "status": "skipped_no_lineage_session",
            }

        if req.sample_pii_text.strip() and (
            self._dlp_client is not None or self._dataplex_client is None
        ):
            try:
                redacted_pii, dlp_count = deidentify_with_dlp(
                    req.sample_pii_text,
                    self._config,
                    dlp_client=self._dlp_client,
                )
            except Exception as exc:
                LOGGER.warning("Live Cloud DLP v2 preview failed closed: %s", type(exc).__name__)
                raise RuntimeError("Cloud DLP v2 de-identification unavailable.") from exc
            if (
                not isinstance(redacted_pii, str)
                or not redacted_pii
                or isinstance(dlp_count, bool)
                or not isinstance(dlp_count, int)
                or dlp_count < 0
            ):
                raise RuntimeError("Cloud DLP v2 returned an invalid de-identification response.")
            dlp_preview: dict[str, Any] = {
                "screened": True,
                "findings_count": dlp_count,
                "redacted_text": sanitize_text(
                    redacted_pii,
                    project_id=self._config.project_id,
                    mode="placeholder",
                ),
                "template_id": self._config.dlp_template_id,
                "region": self._config.region,
            }
        else:
            dlp_preview = {
                "screened": False,
                "findings_count": 0,
                "redacted_text": "",
                "template_id": self._config.dlp_template_id,
                "region": self._config.region,
            }
        if masked_uri:
            dlp_preview["validated_gcs_uri"] = masked_uri

        return GovernanceInspectorResponse(
            mode="LIVE",
            fqn_guard_allowed=True,
            fqn_guard_reason="ok",
            entry=clean_entry if isinstance(clean_entry, dict) else {"value": clean_entry},
            lineage=lineage_data,
            dp_budget=dp_budget,
            audit_sql=audit_sql,
            dlp_preview=dlp_preview,
        )

    def run_tab5_ai_safety_ops(
        self,
        req: AiSafetyOpsRequest,
    ) -> AiSafetyOpsResponse:
        """Execute Tab 5: mandatory Cloud DLP v2 strictly before Regional Model Armor."""
        if not req.question.strip():
            raise ValueError("question must not be blank.")
        validated_uri = harden_gcs_uri(
            req.gcs_uri,
            allowed_buckets=self.allowed_gcs_buckets,
            project_id=None if self.is_offline else self._config.project_id,
        )
        masked_uri = self._mask_gcs_uri(validated_uri)

        if self.is_offline:
            payload = build_offline_tab5_response(
                req,
                region=self._config.region,
                validated_gcs_uri=masked_uri,
            )
            return AiSafetyOpsResponse(**payload)

        try:
            verdict = screen_text_dlp_then_model_armor(
                req.question,
                self._config,
                dlp_client=self._dlp_client,
                armor_client=self._armor_client,
                direction="prompt",
            )
        except Exception as exc:
            LOGGER.warning("Live Tab 5 safety gate failed closed: %s", type(exc).__name__)
            raise RuntimeError("Live DLP and Regional Model Armor screening unavailable.") from exc

        safety_allowed = bool(verdict.allowed) and verdict.stage != "error"
        trace = _normalize_live_safety_trace(
            verdict.audit_trace,
            verdict=verdict,
            cfg=self._config,
        )
        if verdict.stage == "error":
            # Never echo unverified or raw prompt text when Cloud DLP or Model Armor errored.
            safe_redacted_q = ""
            for step in trace:
                step.pop("reason", None)
        else:
            safe_redacted_q = sanitize_text(
                verdict.redacted_text or "",
                project_id=self._config.project_id,
                mode="placeholder",
            )

        dry_run_meta: dict[str, Any] | None = None
        if safety_allowed and self._bq_client is not None:
            tier_table = {
                "bronze": "bronze_events",
                "silver": "silver_orders",
                "gold": "gold_orders",
            }[req.medallion_tier]
            proj = _safe_project_id(self._config.project_id)
            cat = _safe_bq_dataset(self._config.lakehouse_catalog)
            ns = _safe_bq_dataset(self._config.iceberg_namespace)
            probe_sql = (
                "SELECT tenant_region, COUNT(*) AS order_count\n"
                "FROM `${PROJECT_ID}.${CATALOG}.${NAMESPACE}.${TABLE}`\n"
                "GROUP BY tenant_region\n"
                "LIMIT 5"
            )
            probe_sql = (
                probe_sql.replace("${PROJECT_ID}", proj)
                .replace("${CATALOG}", cat)
                .replace("${NAMESPACE}", ns)
                .replace("${TABLE}", tier_table)
            )
            est = dry_run_query(
                probe_sql,
                self._config,
                client=self._bq_client,
                location=self._config.bq_location,
            )
            dry_run_meta = {
                "total_bytes_processed": est.total_bytes_processed,
                "billed_bytes": est.billed_bytes,
                "estimated_usd": est.estimated_usd,
                "location": est.location,
                "as_of": est.as_of,
            }

        payload = build_tab5_components(
            req,
            mode="LIVE",
            redacted_question=safe_redacted_q,
            safety_allowed=safety_allowed,
            safety_trace=trace,
            region=self._config.region,
            project_placeholder="my-project-id",
            catalog_name=self._config.lakehouse_catalog,
            validated_gcs_uri=masked_uri,
            dry_run_meta=dry_run_meta,
        )
        return AiSafetyOpsResponse(**payload)


__all__ = [
    "StudioDataProvider",
    "compute_allowed_gcs_buckets",
    "harden_gcs_uri",
    "harden_table_fqn",
    "mask_bucket_names",
]
