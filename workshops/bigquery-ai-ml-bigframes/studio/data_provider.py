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
"""Live-first BigQuery AI Showcase Studio data provider with OFFLINE PREVIEW fallback.

Defaults to live read-only parameterized BigQuery execution (strictly enforcing
`maximum_bytes_billed >= MIN_BYTES_BILLED`, `ScalarQueryParameter`, and caller
billing project) when Google Cloud ADC and a non-placeholder project ID are
available. Falls back cleanly to visibly badged `OFFLINE PREVIEW` backed by
`studio.preview_fixtures` when unauthenticated or explicitly toggled offline.
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Iterable, Mapping, Sequence
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any
from urllib.parse import unquote

from bq_ai_lab.config import (
    DEFAULT_BQ_DATASET,
    DEFAULT_GEMINI_LITE_MODEL,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_STUDIO_PORT,
    MIN_BYTES_BILLED,
    PROJECT_ID_RE,
    BqAiConfig,
    mask_identifier,
)
from bq_ai_lab.pricing import estimate_workload_cost
from bq_ai_lab.sanitizer import sanitize_dict, sanitize_text

if __package__:
    from .preview_fixtures import (
        RANKER_MODEL,
        STUDIO_VERTICALS,
        build_offline_tab1_response,
        build_offline_tab2_response,
        build_offline_tab3_response,
        build_offline_tab4_response,
        build_offline_tab5_response,
        build_tab1_sql_template,
        get_canonical_models_summary,
    )
else:
    from preview_fixtures import (  # type: ignore[import-not-found,no-redef]
        RANKER_MODEL,
        STUDIO_VERTICALS,
        build_offline_tab1_response,
        build_offline_tab2_response,
        build_offline_tab3_response,
        build_offline_tab4_response,
        build_offline_tab5_response,
        build_tab1_sql_template,
        get_canonical_models_summary,
    )

LOGGER = logging.getLogger(__name__)

DEFAULT_ALLOWED_GCS_BUCKETS: tuple[str, ...] = (
    "cloud-samples-data",
    "my-project-id-bq-ai-workshop",
)
_BUCKET_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,61}[a-z0-9]$")
_BQ_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_BQ_LOCATION_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{1,31}$")
_BQ_CONN_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]{0,127}$")
_BQ_CONN_FQN_RE = re.compile(
    r"^[a-z][a-z0-9-]{4,28}[a-z0-9]\.[A-Za-z][A-Za-z0-9_-]{1,31}\.[A-Za-z_][A-Za-z0-9_-]{0,127}$"
)
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
_MAX_UNQUOTE_PASSES: int = 5
_PUBLIC_SAFE_BUCKETS: frozenset[str] = frozenset(
    {
        "cloud-samples-data",
        "my-project-id-bq-ai-workshop",
    }
)
_BLOCKED_SSRF_HOSTS: frozenset[str] = frozenset(
    {
        "169.254.169.254",
        "metadata.google.internal",
        "metadata",
        "localhost",
        "127.0.0.1",
        "::1",
    }
)


_LIVE_TAB2_RAW_DOCAI_SQL_TEMPLATE: str = (
    "SELECT chunk_id, start_page, end_page, content, status\n"
    "FROM AI.CHUNK_DOCUMENT(\n"
    "  (\n"
    "    SELECT\n"
    "      @gcs_uri AS uri,\n"
    "      OBJ.MAKE_REF(@gcs_uri, '${BQ_CONNECTION_FQN}') AS doc_ref,\n"
    "      AI.PARSE_DOCUMENT(\n"
    "        OBJ.MAKE_REF(@gcs_uri, '${BQ_CONNECTION_FQN}'),\n"
    "        connection_id => '${BQ_CONNECTION_FQN}',\n"
    "        options => JSON '{\"schema\": \"raw-docai\"}'\n"
    "      ) AS parsed_document\n"
    "  ),\n"
    "  chunk_size => ${CHUNK_SIZE}\n"
    ")\n"
    "LIMIT 25"
)

_LIVE_TAB2_LAYOUT_V1_SQL_TEMPLATE: str = (
    "SELECT\n"
    "  @gcs_uri AS uri,\n"
    "  TO_JSON_STRING(\n"
    "    AI.PARSE_DOCUMENT(\n"
    "      OBJ.MAKE_REF(@gcs_uri, '${BQ_CONNECTION_FQN}'),\n"
    "      connection_id => '${BQ_CONNECTION_FQN}',\n"
    "      options => JSON '{\"schema\": \"layout-v1\"}'\n"
    "    )\n"
    "  ) AS parsed_json"
)

_LIVE_TAB3_SQL_TEMPLATE: str = (
    "WITH stage1_candidates AS (\n"
    "  SELECT doc_id, ticker, filing_type, section_name, body_text\n"
    "  FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`\n"
    "  LIMIT @top_k\n"
    ")\n"
    "SELECT rank, score, doc_id, ticker, section_name, body_text\n"
    "FROM AI.RANK(\n"
    "  (SELECT * FROM stage1_candidates LIMIT ${TOP_K}),\n"
    "  'body_text',\n"
    "  @query_text,\n"
    "  model => 'semantic-ranker-default@latest',\n"
    "  top_n => ${RERANK_TOP_N}\n"
    ")\n"
    "ORDER BY rank ASC"
)

_LIVE_TAB4_SQL_TEMPLATES: dict[str, str] = {
    "tabfm_vs_xgb": (
        "WITH train_cohort AS (\n"
        "  SELECT\n"
        "    annual_income_usd, debt_to_income, credit_score, loan_amount_usd,\n"
        "    delinquencies_2y, employment_years, loan_purpose, region,\n"
        "    IF(default_flag = 1, 'default', 'repaid') AS default_label\n"
        "  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`\n"
        "  WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96\n"
        "),\n"
        "pred_cohort AS (\n"
        "  SELECT\n"
        "    annual_income_usd, debt_to_income, credit_score, loan_amount_usd,\n"
        "    delinquencies_2y, employment_years, loan_purpose, region\n"
        "  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`\n"
        "  WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96\n"
        ")\n"
        "SELECT *\n"
        "FROM AI.PREDICT(\n"
        "  (SELECT * FROM train_cohort),\n"
        "  (SELECT * FROM pred_cohort),\n"
        "  label_col => 'default_label',\n"
        "  n_ensembles => ${ENSEMBLE_SIZE}\n"
        ")\n"
        "LIMIT 20"
    ),
    "timesfm3_multivariate": (
        "WITH single_series_grid AS (\n"
        "  SELECT\n"
        "    ts, load_mw, solar_mw, wind_mw, temp_c,\n"
        "    CAST(IF(EXTRACT(HOUR FROM ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour\n"
        "  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`\n"
        "  WHERE substation_id = 'SUB-NORTH-01'\n"
        "  UNION ALL\n"
        "  SELECT\n"
        "    f_ts AS ts,\n"
        "    CAST(NULL AS FLOAT64) AS load_mw,\n"
        "    CAST(NULL AS FLOAT64) AS solar_mw,\n"
        "    CAST(NULL AS FLOAT64) AS wind_mw,\n"
        "    ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c,\n"
        "    CAST(IF(EXTRACT(HOUR FROM f_ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour\n"
        "  FROM UNNEST(\n"
        "    GENERATE_TIMESTAMP_ARRAY(\n"
        "      TIMESTAMP('2026-01-06 00:00:00+00'),\n"
        "      TIMESTAMP_ADD(TIMESTAMP('2026-01-06 00:00:00+00'), INTERVAL ${HORIZON_OFFSET} HOUR),\n"
        "      INTERVAL 1 HOUR\n"
        "    )\n"
        "  ) AS f_ts\n"
        ")\n"
        "SELECT\n"
        "  ts,\n"
        "  ROUND(load_mw.value, 2) AS forecast_load_mw,\n"
        "  ROUND(load_mw.prediction_interval_lower_bound, 2) AS prediction_interval_lower,\n"
        "  ROUND(load_mw.prediction_interval_upper_bound, 2) AS prediction_interval_upper,\n"
        "  ROUND(solar_mw.value, 2) AS forecast_solar_mw,\n"
        "  time_series_type,\n"
        "  confidence_level,\n"
        "  ai_forecast_status\n"
        "FROM AI.FORECAST(\n"
        "  (SELECT * FROM single_series_grid),\n"
        "  model => 'TimesFM 3.0',\n"
        "  timestamp_col => 'ts',\n"
        "  target_cols => ['load_mw', 'solar_mw'],\n"
        "  past_covariate_cols => ['wind_mw'],\n"
        "  future_covariate_cols => ['temp_c', 'is_peak_hour'],\n"
        "  horizon => ${HORIZON},\n"
        "  confidence_level => 0.95\n"
        ")\n"
        "ORDER BY ts\n"
        "LIMIT 60"
    ),
    "causal_effect": (
        "SELECT *\n"
        "FROM AI.CAUSAL_EFFECT(\n"
        "  (\n"
        "    SELECT\n"
        "      TIMESTAMP(sale_date) AS sale_ts,\n"
        "      category_name,\n"
        "      total_sales_usd\n"
        "    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`\n"
        "  ),\n"
        "  data_col => 'total_sales_usd',\n"
        "  timestamp_col => 'sale_ts',\n"
        "  intervention_timestamp => TIMESTAMP '2024-03-01 00:00:00+00',\n"
        "  id_cols => ['category_name'],\n"
        "  confidence_level => 0.95,\n"
        "  output_time_series => TRUE\n"
        ")\n"
        "LIMIT @horizon"
    ),
}


def _render_scoped_sql(template: str, *, project_id: str, dataset: str) -> str:
    """Substitute strictly regex-validated BigQuery project and dataset identifiers."""
    proj = _safe_project_id(project_id)
    ds = _safe_bq_dataset(dataset)
    return template.replace("${PROJECT_ID}", proj).replace("${BQ_DATASET}", ds)


def _is_truthy_env(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


_ACTIVE_ALLOWED_BUCKETS: ContextVar[tuple[str, ...] | None] = ContextVar(
    "studio_active_allowed_gcs_buckets",
    default=None,
)


def _mask_bucket_list(
    buckets: Sequence[str],
    *,
    project_id: str | None = None,
) -> list[str]:
    """Mask non-public GCS bucket names so error messages and `/api/config` never leak project IDs."""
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


def compute_allowed_gcs_buckets(cfg: BqAiConfig | None = None) -> tuple[str, ...]:
    """Return deduplicated allowlisted GCS bucket names for Document Explorer."""
    buckets: list[str] = ["cloud-samples-data"]
    resolved_cfg = cfg
    if resolved_cfg is None:
        try:
            resolved_cfg = BqAiConfig.from_env()
        except Exception:
            resolved_cfg = None
    if resolved_cfg is not None and resolved_cfg.gcs_bucket:
        clean = resolved_cfg.gcs_bucket.removeprefix("gs://").strip("/").lower()
        if _BUCKET_NAME_RE.match(clean) and clean not in buckets:
            buckets.append(clean)
    env_bucket = os.environ.get("GCS_BUCKET", "").strip().removeprefix("gs://").strip("/").lower()
    if env_bucket and _BUCKET_NAME_RE.match(env_bucket) and env_bucket not in buckets:
        buckets.append(env_bucket)
    if "my-project-id-bq-ai-workshop" not in buckets:
        buckets.append("my-project-id-bq-ai-workshop")
    return tuple(buckets)


def validate_allowed_gcs_uri(
    uri: str,
    allowed_buckets: Sequence[str] | None = None,
) -> str:
    """Validate a `gs://` URI against scheme, SSRF, path-traversal, and bucket allowlists.

    Checks control characters (`\\r`, `\\n`, `\\t`, `\\x00`, ASCII control range) BEFORE
    stripping whitespace, iteratively percent-decodes up to 5 passes until fixpoint
    (rejecting deeper nested encodings), and enforces every security invariant across
    the raw URI and every decoded pass. Raises `ValueError` so Pydantic v2 returns
    deterministic HTTP 422.
    """
    if not isinstance(uri, str) or not uri:
        raise ValueError("gcs_uri must not be empty.")
    if _CONTROL_CHAR_RE.search(uri) or any(ch in uri for ch in ("\r", "\n", "\t", "\x00")):
        raise ValueError("gcs_uri contains forbidden control or newline characters.")

    raw = uri.strip()
    if not raw:
        raise ValueError("gcs_uri must not be empty.")
    if len(raw) > 1024:
        raise ValueError("gcs_uri exceeds maximum allowed length (1024 characters).")
    if any(ch.isspace() for ch in raw):
        raise ValueError("gcs_uri contains forbidden whitespace characters.")

    decoded_passes: list[str] = [raw]
    current = raw
    for _ in range(_MAX_UNQUOTE_PASSES):
        nxt = unquote(current)
        if nxt == current:
            break
        decoded_passes.append(nxt)
        current = nxt
    else:
        if unquote(current) != current:
            raise ValueError(
                "gcs_uri exceeds maximum percent-encoding depth; nested encodings are forbidden."
            )

    ctx_allowlist = _ACTIVE_ALLOWED_BUCKETS.get()
    if allowed_buckets is not None:
        effective_allowlist = tuple(allowed_buckets)
    elif ctx_allowlist is not None:
        effective_allowlist = ctx_allowlist
    else:
        effective_allowlist = compute_allowed_gcs_buckets()

    canonical_bucket: str | None = None
    for candidate in decoded_passes:
        if _CONTROL_CHAR_RE.search(candidate) or any(ch.isspace() for ch in candidate):
            raise ValueError("gcs_uri contains forbidden whitespace or control characters.")
        if not candidate.startswith("gs://"):
            raise ValueError(
                "gcs_uri must use the gs:// scheme; http, https, and file URIs are forbidden."
            )
        if "\\" in candidate:
            raise ValueError("gcs_uri must not contain backslash path separators.")
        if "?" in candidate or "#" in candidate:
            raise ValueError("gcs_uri must not include query strings or URL fragments.")

        lowered = candidate.lower()
        for blocked in _BLOCKED_SSRF_HOSTS:
            if blocked in lowered:
                raise ValueError("gcs_uri references a forbidden metadata or loopback host.")

        remainder = candidate[len("gs://") :]
        if "/" not in remainder:
            raise ValueError("gcs_uri must specify both an allowlisted bucket and an object path.")

        bucket, obj_path = remainder.split("/", 1)
        if not _BUCKET_NAME_RE.match(bucket):
            raise ValueError("gcs_uri contains an invalid GCS bucket name.")
        if canonical_bucket is None:
            canonical_bucket = bucket
        elif bucket != canonical_bucket:
            raise ValueError("gcs_uri bucket component must not use percent-encoding.")
        if bucket not in effective_allowlist:
            safe_allowlist = _mask_bucket_list(effective_allowlist)
            raise ValueError(
                f"GCS bucket '{bucket}' is not in the Studio allowlist ({', '.join(safe_allowlist)})."
            )

        if not obj_path or obj_path.startswith("/") or "//" in obj_path:
            raise ValueError("gcs_uri object path is malformed or contains empty segments.")
        segments = obj_path.split("/")
        if any(seg in {"", ".", ".."} or ".." in seg for seg in segments):
            raise ValueError("gcs_uri must not contain path traversal segments ('..').")

    return raw


def _safe_bq_dataset(dataset: str) -> str:
    clean = (dataset or DEFAULT_BQ_DATASET).strip()
    if not _BQ_IDENT_RE.match(clean):
        raise ValueError("Invalid BigQuery dataset identifier in configuration.")
    return clean


def _safe_project_id(project_id: str) -> str:
    clean = (project_id or "").strip()
    if not PROJECT_ID_RE.match(clean):
        raise ValueError("Invalid Google Cloud project identifier in configuration.")
    return clean


def _safe_bq_connection_fqn(cfg: BqAiConfig) -> str:
    """Validate project, BigQuery location, and connection ID before assembling connection FQN."""
    proj = _safe_project_id(cfg.project_id)
    bq_loc = (cfg.bq_location or "").strip()
    bq_conn = (cfg.bq_connection or "").strip()
    if not _BQ_LOCATION_RE.match(bq_loc):
        raise ValueError("Invalid BigQuery location identifier in configuration.")
    if not _BQ_CONN_ID_RE.match(bq_conn):
        raise ValueError("Invalid BigQuery connection identifier in configuration.")
    conn_fqn = f"{proj}.{bq_loc}.{bq_conn}"
    if not _BQ_CONN_FQN_RE.match(conn_fqn):
        raise ValueError("Invalid BigQuery connection FQN in configuration.")
    return conn_fqn


def _safe_bounded_int(value: int, *, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not (minimum <= value <= maximum):
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}.")
    return int(value)


def _has_live_adc() -> bool:
    """Probe whether Google Application Default Credentials are loadable without network I/O."""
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


def _serialize_cell(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Mapping):
        return {str(k): _serialize_cell(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize_cell(v) for v in value]
    return str(value)


def _rows_to_dicts(raw_rows: Iterable[Any], *, project_id: str | None = None) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for row in raw_rows:
        if isinstance(row, Mapping):
            item: dict[str, Any] = {str(k): _serialize_cell(v) for k, v in row.items()}
        elif hasattr(row, "items"):
            item = {str(k): _serialize_cell(v) for k, v in row.items()}
        else:
            item = {"value": _serialize_cell(row)}
        sanitized = sanitize_dict(item, project_id=project_id, mode="placeholder")
        result.append(sanitized if isinstance(sanitized, dict) else {"value": sanitized})
    return result


def _normalize_live_audit_trace(
    raw_trace: Sequence[Mapping[str, Any]],
    *,
    verdict_obj: Any,
    cfg: BqAiConfig,
) -> list[dict[str, Any]]:
    """Normalize live `bq_ai_lab.safety` trace entries to match Studio UI & offline schemas."""
    normalized: list[dict[str, Any]] = []
    for idx, raw_entry in enumerate(raw_trace, start=1):
        entry = dict(raw_entry)
        step_num = int(entry.get("step") or entry.get("order") or idx)
        stage_name = str(entry.get("stage") or entry.get("service") or "").strip().lower()

        if stage_name in {"dlp_deidentify", "cloud_dlp_v2", "dlp"}:
            findings = int(entry.get("findings_count", verdict_obj.dlp_findings_count) or 0)
            status = (
                "ERROR"
                if entry.get("error_type")
                else ("REDACTED" if findings > 0 else "CLEAN")
            )
            item: dict[str, Any] = {
                **entry,
                "step": step_num,
                "order": step_num,
                "service": "cloud_dlp_v2",
                "stage": "dlp_deidentify",
                "action": str(entry.get("action") or "deidentify_content"),
                "status": status,
                "findings_count": findings,
                "template_id": str(entry.get("template_id") or cfg.dlp_template_id),
                "region": str(entry.get("region") or cfg.resource_region),
                "order_rule": "dlp_strictly_before_model_armor",
            }
        elif stage_name in {"model_armor", "regional_model_armor"}:
            raw_ma_state = (
                entry.get("filter_match_state")
                or entry.get("verdict")
                or verdict_obj.model_armor_verdict
                or ("UNAVAILABLE" if entry.get("error_type") else "UNKNOWN")
            )
            ma_state = str(raw_ma_state).strip().upper()
            if ma_state == "MATCH_FOUND":
                status = "BLOCKED"
            elif ma_state == "UNAVAILABLE":
                status = "UNAVAILABLE"
            elif entry.get("error_type"):
                status = "ERROR"
            elif ma_state == "SKIPPED":
                status = "SKIPPED"
            elif ma_state in {"MATCH_NOT_FOUND", "NO_MATCH_FOUND"}:
                status = "CLEAN"
            else:
                status = ma_state or "UNKNOWN"
            item = {
                **entry,
                "step": step_num,
                "order": step_num,
                "service": "regional_model_armor",
                "stage": "model_armor",
                "action": str(entry.get("action") or "sanitize_user_prompt_and_response"),
                "endpoint": str(entry.get("endpoint") or cfg.model_armor_endpoint),
                "template_id": str(entry.get("template_id") or cfg.model_armor_template_id),
                "status": status,
                "filter_match_state": ma_state,
                "verdict": ma_state,
                "floor_settings_mutated": False,
            }
        else:
            fallback_status = str(
                entry.get("status")
                or entry.get("verdict")
                or ("ERROR" if entry.get("error_type") else "UNKNOWN")
            ).strip().upper()
            item = {
                **entry,
                "step": step_num,
                "order": step_num,
                "service": str(entry.get("service") or entry.get("stage") or "safety_stage"),
                "stage": str(entry.get("stage") or entry.get("service") or "safety_stage"),
                "status": fallback_status,
            }
        normalized.append(item)

    sanitized = sanitize_dict(normalized, project_id=cfg.project_id, mode="placeholder")
    return list(sanitized) if isinstance(sanitized, list) else []


class StudioDataProvider:
    """Executes live parameterized read-only BigQuery AI calls or badged offline previews."""

    def __init__(
        self,
        *,
        force_offline: bool | None = None,
        config: BqAiConfig | None = None,
        bq_client: Any | None = None,
        dlp_client: Any | None = None,
        ma_client: Any | None = None,
    ) -> None:
        self._config: BqAiConfig = config if config is not None else BqAiConfig.from_env()
        self._bq_client = bq_client
        self._dlp_client = dlp_client
        self._ma_client = ma_client
        self._force_offline = force_offline
        self._mode: str = self._resolve_mode()

    def _resolve_mode(self) -> str:
        if self._force_offline is True:
            return "offline_preview"
        if self._force_offline is None and _is_truthy_env("BQ_AI_STUDIO_OFFLINE"):
            return "offline_preview"
        if not self._config.is_valid_project:
            return "offline_preview"
        if self._bq_client is not None:
            return "live"
        if self._force_offline is False:
            return "live"
        return "live" if _has_live_adc() else "offline_preview"

    @property
    def config(self) -> BqAiConfig:
        return self._config

    @property
    def is_offline(self) -> bool:
        return self._mode != "live"

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def badge(self) -> str:
        return "OFFLINE PREVIEW" if self.is_offline else "LIVE BIGQUERY"

    @property
    def project_masked(self) -> str:
        if self.is_offline:
            return "offline-preview"
        return self._config.masked_project_id or "offline-preview"

    @property
    def allowed_gcs_buckets(self) -> tuple[str, ...]:
        return compute_allowed_gcs_buckets(self._config)

    def get_health_payload(self, *, host: str, port: int) -> dict[str, Any]:
        """Return exact `/api/health` and `/health` JSON contract."""
        return {
            "status": "ok",
            "service": "bigquery-ai-showcase-studio",
            "host": host,
            "port": port,
            "mode": self.mode,
            "badge": self.badge,
            "project_masked": self.project_masked,
        }

    def _masked_allowed_gcs_buckets(self) -> list[str]:
        """Return allowlisted bucket names with live private project prefixes masked for `/api/config`."""
        return _mask_bucket_list(
            self.allowed_gcs_buckets,
            project_id=None if self.is_offline else self._config.project_id,
        )

    def get_config_payload(self, *, port: int = DEFAULT_STUDIO_PORT) -> dict[str, Any]:
        """Return exact `/api/config` JSON contract."""
        return {
            "mode": self.mode,
            "badge": self.badge,
            "project_masked": self.project_masked,
            "studio_port": port,
            "max_bytes_billed_floor": MIN_BYTES_BILLED,
            "models": get_canonical_models_summary(),
            "allowed_gcs_buckets": self._masked_allowed_gcs_buckets(),
            "verticals": [dict(v) for v in STUDIO_VERTICALS],
        }

    def _run_readonly_live_sql(
        self,
        sql: str,
        params: Sequence[Any],
        *,
        max_bytes_billed: int | None = None,
    ) -> list[dict[str, Any]]:
        """Validate read-only SQL guardrails and execute guarded parameterized query."""
        from bq_ai_lab.sql_guard import validate_sql_guardrails
        from bq_ai_lab.sql_runner import execute_query_guarded

        guard = validate_sql_guardrails(
            sql,
            location=self._config.bq_location,
            readonly_only=True,
        )
        if not guard.ok:
            raise ValueError(f"SQL guardrail blocked query: {'; '.join(guard.errors)}")

        cap = max(
            MIN_BYTES_BILLED,
            max_bytes_billed if max_bytes_billed is not None else self._config.max_bytes_billed,
        )
        rows = execute_query_guarded(
            sql,
            self._config,
            max_bytes_billed=cap,
            params=list(params),
            client=self._bq_client,
            check_guards=True,
            readonly_only=True,
            render_placeholders=False,
        )
        return _rows_to_dicts(rows, project_id=self._config.project_id)

    def _sanitize_sql_for_response(self, sql: str) -> str:
        return sanitize_text(sql, project_id=self._config.project_id, mode="placeholder")

    def run_tab1_sql_playground(
        self,
        *,
        operation: str,
        prompt_text: str,
        target_language: str,
        limit: int,
    ) -> dict[str, Any]:
        """Execute Tab 1 AI SQL Playground (live parameterized BigQuery or offline preview)."""
        if self.is_offline:
            return build_offline_tab1_response(
                operation=operation,
                prompt_text=prompt_text,
                target_language=target_language,
                limit=limit,
            )

        from google.cloud import bigquery

        proj = _safe_project_id(self._config.project_id)
        dataset = _safe_bq_dataset(self._config.bq_dataset)
        table_fqn = f"{proj}.{dataset}.retail_multilingual_reviews"
        sql = build_tab1_sql_template(operation, dataset=f"{proj}.{dataset}")
        # Replace dataset table path cleanly without interpolating user values
        sql = sql.replace(f"`{proj}.{dataset}.retail_multilingual_reviews`", f"`{table_fqn}`")

        params: list[Any] = [
            bigquery.ScalarQueryParameter("prompt_text", "STRING", prompt_text),
            bigquery.ScalarQueryParameter("row_limit", "INT64", limit),
        ]
        if operation == "translate":
            params.append(bigquery.ScalarQueryParameter("target_language", "STRING", target_language))

        rows = self._run_readonly_live_sql(sql, params)
        est_prompt_tokens = max(24, (len(prompt_text) + sum(len(str(r)) for r in rows)) // 4)
        est_output_tokens = max(32, len(rows) * 40)
        active_model = DEFAULT_GEMINI_LITE_MODEL if operation == "pipe_finops" else DEFAULT_GEMINI_MODEL
        cost = estimate_workload_cost(
            bytes_scanned=10 * 1024 * 1024,
            tables_referenced=1,
            prompt_tokens=est_prompt_tokens,
            output_tokens=est_output_tokens,
            model=active_model,
        )
        return {
            "mode": self.mode,
            "badge": self.badge,
            "operation": operation,
            "model": active_model,
            "sql": self._sanitize_sql_for_response(sql),
            "rows": rows,
            "token_estimate": est_prompt_tokens + est_output_tokens,
            "cost_estimate_usd": round(cost.total_usd, 6),
            "billed_bytes_floor": cost.billed_bytes_floor,
        }

    def run_tab2_document_explorer(
        self,
        *,
        gcs_uri: str,
        parse_mode: str,
        chunk_size: int,
    ) -> dict[str, Any]:
        """Execute Tab 2 Document Explorer (live AI.PARSE_DOCUMENT/AI.CHUNK_DOCUMENT or preview)."""
        validated_uri = validate_allowed_gcs_uri(gcs_uri, self.allowed_gcs_buckets)
        if self.is_offline:
            return build_offline_tab2_response(
                gcs_uri=validated_uri,
                parse_mode=parse_mode,
                chunk_size=chunk_size,
            )

        from google.cloud import bigquery

        conn_fqn = _safe_bq_connection_fqn(self._config)
        safe_chunk_size = _safe_bounded_int(chunk_size, name="chunk_size", minimum=1, maximum=2000)
        if parse_mode == "raw-docai":
            sql = (
                _LIVE_TAB2_RAW_DOCAI_SQL_TEMPLATE.replace("${BQ_CONNECTION_FQN}", conn_fqn)
                .replace("${CHUNK_SIZE}", str(safe_chunk_size))
            )
            params = [
                bigquery.ScalarQueryParameter("gcs_uri", "STRING", validated_uri),
            ]
            rows = self._run_readonly_live_sql(sql, params)
            chunks = [
                {
                    "chunk_id": str(r.get("chunk_id", f"CHK-{idx:03d}")),
                    "start_page": int(r.get("start_page") or 1),
                    "end_page": int(r.get("end_page") or 1),
                    "char_count": len(str(r.get("content", ""))[:safe_chunk_size]),
                    "token_estimate": max(4, len(str(r.get("content", ""))[:safe_chunk_size]) // 4),
                    "content": str(r.get("content", ""))[:safe_chunk_size],
                    "chunker_ready": True,
                }
                for idx, r in enumerate(rows, start=1)
            ]
            blocks = [
                {
                    "block_id": f"BLK-{idx:02d}",
                    "page": c["start_page"],
                    "block_type": "CHUNK",
                    "text": c["content"][:280],
                }
                for idx, c in enumerate(chunks[:10], start=1)
            ]
            note = "Executed live AI.PARSE_DOCUMENT(raw-docai) -> AI.CHUNK_DOCUMENT."
        else:
            sql = _LIVE_TAB2_LAYOUT_V1_SQL_TEMPLATE.replace("${BQ_CONNECTION_FQN}", conn_fqn)
            params = [bigquery.ScalarQueryParameter("gcs_uri", "STRING", validated_uri)]
            rows = self._run_readonly_live_sql(sql, params)
            parsed_text = str(rows[0].get("parsed_json", ""))[:1600] if rows else ""
            blocks = [
                {
                    "block_id": "BLK-01",
                    "page": 1,
                    "block_type": "LAYOUT_V1_JSON",
                    "text": parsed_text,
                }
            ]
            chunks = [
                {
                    "chunk_id": "CHK-LAYOUT-INFO",
                    "start_page": 1,
                    "end_page": 1,
                    "char_count": min(len(parsed_text), safe_chunk_size),
                    "token_estimate": max(4, min(len(parsed_text), safe_chunk_size) // 4),
                    "content": parsed_text[:safe_chunk_size],
                    "chunker_ready": False,
                }
            ]
            note = "Executed live AI.PARSE_DOCUMENT(layout-v1); switch to raw-docai for AI.CHUNK_DOCUMENT."

        return {
            "mode": self.mode,
            "badge": self.badge,
            "gcs_uri": sanitize_text(validated_uri, project_id=self._config.project_id, mode="placeholder"),
            "parse_mode": parse_mode,
            "chunk_size": chunk_size,
            "compatibility_note": note,
            "sql": self._sanitize_sql_for_response(sql),
            "blocks": blocks,
            "chunks": chunks,
        }

    def run_tab3_hybrid_rank(
        self,
        *,
        query: str,
        search_mode: str,
        top_k: int,
        rerank_top_n: int,
    ) -> dict[str, Any]:
        """Execute Tab 3 Hybrid Search & AI.RANK (live parameterized BigQuery or offline preview)."""
        if self.is_offline:
            return build_offline_tab3_response(
                query=query,
                search_mode=search_mode,
                top_k=top_k,
                rerank_top_n=rerank_top_n,
            )

        from google.cloud import bigquery

        safe_top_k = _safe_bounded_int(top_k, name="top_k", minimum=1, maximum=50)
        safe_rerank_n = _safe_bounded_int(rerank_top_n, name="rerank_top_n", minimum=1, maximum=10)
        # Two-stage candidate selection + verified positional AI.RANK((SELECT ...), col, query, ...)
        sql = (
            _render_scoped_sql(
                _LIVE_TAB3_SQL_TEMPLATE,
                project_id=self._config.project_id,
                dataset=self._config.bq_dataset,
            )
            .replace("${TOP_K}", str(safe_top_k))
            .replace("${RERANK_TOP_N}", str(safe_rerank_n))
        )
        params = [
            bigquery.ScalarQueryParameter("query_text", "STRING", query),
            bigquery.ScalarQueryParameter("top_k", "INT64", safe_top_k),
        ]
        reranked = self._run_readonly_live_sql(sql, params)
        candidates = [
            {
                "stage1_rank": idx,
                "doc_id": r.get("doc_id", f"DOC-{idx}"),
                "ticker": r.get("ticker", "ACME"),
                "section_name": r.get("section_name", ""),
                "body_text": r.get("body_text", ""),
                "stage1_score": r.get("score", 0.0),
            }
            for idx, r in enumerate(reranked, start=1)
        ]
        return {
            "mode": self.mode,
            "badge": self.badge,
            "query": query,
            "search_mode": search_mode,
            "embedding_model": self._config.embedding_model,
            "ranker_model": RANKER_MODEL,
            "sql": self._sanitize_sql_for_response(sql),
            "candidates": candidates,
            "reranked": reranked,
        }

    def run_tab4_foundation_ml(
        self,
        *,
        scenario: str,
        horizon: int,
        ensemble_size: int,
    ) -> dict[str, Any]:
        """Execute Tab 4 Foundation ML & Causal Lab (live parameterized BigQuery or offline preview)."""
        if self.is_offline:
            return build_offline_tab4_response(
                scenario=scenario,
                horizon=horizon,
                ensemble_size=ensemble_size,
            )

        from google.cloud import bigquery

        safe_horizon = _safe_bounded_int(horizon, name="horizon", minimum=1, maximum=30)
        safe_ensemble = _safe_bounded_int(ensemble_size, name="ensemble_size", minimum=1, maximum=32)

        sql = (
            _render_scoped_sql(
                _LIVE_TAB4_SQL_TEMPLATES[scenario],
                project_id=self._config.project_id,
                dataset=self._config.bq_dataset,
            )
            .replace("${ENSEMBLE_SIZE}", str(safe_ensemble))
            .replace("${HORIZON}", str(safe_horizon))
            .replace("${HORIZON_OFFSET}", str(max(0, safe_horizon - 1)))
        )

        if scenario == "tabfm_vs_xgb":
            rows = self._run_readonly_live_sql(sql, [])
            metrics = {
                "scenario": scenario,
                "ensemble_size": safe_ensemble,
                "rows_scored": len(rows),
            }
            summary = f"Live TabFM 1.1 AI.PREDICT scored {len(rows)} credit applications (n_ensembles={safe_ensemble})."
        elif scenario == "timesfm3_multivariate":
            rows = self._run_readonly_live_sql(sql, [])
            metrics = {
                "scenario": scenario,
                "model": "TimesFM 3.0 (multivariate)",
                "horizon_steps": safe_horizon,
                "forecast_points": len(rows),
                "confidence_level": 0.95,
            }
            summary = f"Live TimesFM 3.0 multivariate AI.FORECAST generated {len(rows)} forecast points across horizon={safe_horizon}."
        else:
            params = [bigquery.ScalarQueryParameter("horizon", "INT64", safe_horizon)]
            rows = self._run_readonly_live_sql(sql, params)
            metrics = {
                "scenario": scenario,
                "horizon_days": safe_horizon,
                "rows_returned": len(rows),
                "confidence_level": 0.95,
            }
            summary = f"Live AI.CAUSAL_EFFECT returned {len(rows)} post-intervention causal rows."

        return {
            "mode": self.mode,
            "badge": self.badge,
            "scenario": scenario,
            "sql": self._sanitize_sql_for_response(sql),
            "metrics": metrics,
            "series": rows,
            "summary": summary,
        }

    def run_tab5_safety_agent(
        self,
        *,
        prompt_text: str,
        tool_output: str,
        include_graph_preview: bool,
    ) -> dict[str, Any]:
        """Execute Tab 5 Safety Gates (Cloud DLP v2 BEFORE Regional Model Armor) & Telemetry."""
        if self.is_offline:
            return build_offline_tab5_response(
                prompt_text=prompt_text,
                tool_output=tool_output,
                include_graph_preview=include_graph_preview,
                resource_region=self._config.resource_region,
            )

        from bq_ai_lab.safety import screen_text_dlp_then_model_armor

        combined = prompt_text if not tool_output else f"{prompt_text}\n[TOOL_OUTPUT]\n{tool_output}"
        verdict_obj = screen_text_dlp_then_model_armor(
            combined,
            self._config,
            direction="prompt",
            dlp_client=self._dlp_client,
            ma_client=self._ma_client,
        )

        if verdict_obj.stage == "error" or verdict_obj.model_armor_verdict == "UNAVAILABLE":
            verdict_label = "ERROR_SAFETY_UNAVAILABLE"
            event_status = "ERROR"
        elif not verdict_obj.allowed or verdict_obj.model_armor_verdict == "MATCH_FOUND":
            verdict_label = "BLOCK_MODEL_ARMOR"
            event_status = "BLOCKED"
        elif verdict_obj.dlp_findings_count > 0:
            verdict_label = "ALLOW_AFTER_DLP_REDACTION"
            event_status = "REDACTED"
        else:
            verdict_label = "ALLOW"
            event_status = "OK"

        normalized_trace = _normalize_live_audit_trace(
            verdict_obj.audit_trace,
            verdict_obj=verdict_obj,
            cfg=self._config,
        )
        now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        raw_events: list[dict[str, Any]] = [
            {
                "event_id": f"evt-live-{now_iso}",
                "event_type": "SAFETY_GATE_DECISION",
                "agent": "bq_ai_showcase_studio",
                "latency_ms": 0,
                "status": event_status,
                "detail": (
                    f"stage={verdict_obj.stage} | dlp_findings={verdict_obj.dlp_findings_count} "
                    f"| model_armor={verdict_obj.model_armor_verdict}"
                ),
            }
        ]
        sanitized_events = sanitize_dict(
            raw_events,
            project_id=self._config.project_id,
            mode="placeholder",
        )

        graph_preview: dict[str, Any] | None = None
        if include_graph_preview:
            preview_stub = build_offline_tab5_response(
                prompt_text=prompt_text,
                tool_output="",
                include_graph_preview=True,
                resource_region=self._config.resource_region,
            )
            graph_preview = preview_stub["graph_preview"]

        return {
            "mode": self.mode,
            "badge": self.badge,
            "verdict": verdict_label,
            "stage": verdict_obj.stage,
            "dlp_findings_count": verdict_obj.dlp_findings_count,
            "redacted_text": sanitize_text(
                verdict_obj.redacted_text,
                project_id=self._config.project_id,
                mode="placeholder",
            ),
            "model_armor_verdict": verdict_obj.model_armor_verdict,
            "audit_trace": normalized_trace,
            "agent_events": list(sanitized_events) if isinstance(sanitized_events, list) else [],
            "graph_preview": graph_preview,
        }
