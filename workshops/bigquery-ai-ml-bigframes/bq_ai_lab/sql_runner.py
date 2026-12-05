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
"""Guarded BigQuery SQL template rendering, dry-run estimation, and billed execution."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from bq_ai_lab.config import MIN_BYTES_BILLED, BqAiConfig
from bq_ai_lab.datasets import build_billing_project_kwargs
from bq_ai_lab.pricing import (
    BYTES_PER_TIB,
    MIN_BILLABLE_BYTES_PER_TABLE,
    estimate_workload_cost,
)
from bq_ai_lab.sql_guard import validate_sql_guardrails

_PLACEHOLDER_RE = re.compile(r"\$\{([A-Z0-9_]+)\}")
_UNSAFE_IDENT_CHARS_RE = re.compile(r"[\s;'\"`\\]|--|\*/|/\*")


@dataclass(frozen=True, slots=True)
class QueryEstimate:
    """BigQuery dry-run byte, billing-floor, USD, and output schema summary."""

    total_bytes_processed: int
    billed_bytes_floor: int
    estimated_usd: float
    schema_fields: list[str]
    referenced_tables: list[str]


def _validate_placeholder_value(key: str, value: str) -> str:
    cleaned = str(value).strip()
    if _UNSAFE_IDENT_CHARS_RE.search(cleaned):
        raise ValueError(
            f"Unsafe characters detected in SQL template variable `{key}`: {cleaned!r}."
        )
    return cleaned


def render_sql_template(
    sql: str,
    cfg: BqAiConfig,
    *,
    extra_vars: Mapping[str, str] | None = None,
) -> str:
    """Safely substitute workshop `${...}` placeholders in a single non-recursive pass."""
    project_val = cfg.project_id if cfg.is_valid_project else "my-project-id"
    mapping: dict[str, str] = {
        "PROJECT_ID": _validate_placeholder_value("PROJECT_ID", project_val),
        "BQ_DATASET": _validate_placeholder_value("BQ_DATASET", cfg.bq_dataset),
        "BQ_LOCATION": _validate_placeholder_value("BQ_LOCATION", cfg.bq_location),
        "BQ_CONNECTION": _validate_placeholder_value("BQ_CONNECTION", cfg.bq_connection),
        "GCS_BUCKET": _validate_placeholder_value("GCS_BUCKET", cfg.gcs_bucket),
        "GOOGLE_CLOUD_LOCATION": _validate_placeholder_value(
            "GOOGLE_CLOUD_LOCATION", cfg.location
        ),
        "GOOGLE_CLOUD_REGION": _validate_placeholder_value(
            "GOOGLE_CLOUD_REGION", cfg.resource_region
        ),
        "GEMINI_MODEL": _validate_placeholder_value("GEMINI_MODEL", cfg.gemini_model),
        "GEMINI_LITE_MODEL": _validate_placeholder_value(
            "GEMINI_LITE_MODEL", cfg.gemini_lite_model
        ),
        "GEMINI_PRO_MODEL": _validate_placeholder_value(
            "GEMINI_PRO_MODEL", cfg.gemini_pro_model
        ),
        "EMBEDDING_MODEL": _validate_placeholder_value("EMBEDDING_MODEL", cfg.embedding_model),
        "TEXT_EMBEDDING_MODEL": _validate_placeholder_value(
            "TEXT_EMBEDDING_MODEL", cfg.text_embedding_model
        ),
        "MULTIMODAL_EMBEDDING_MODEL": _validate_placeholder_value(
            "MULTIMODAL_EMBEDDING_MODEL", cfg.multimodal_embedding_model
        ),
    }
    if extra_vars:
        for k, v in extra_vars.items():
            mapping[str(k).strip().upper()] = _validate_placeholder_value(str(k), str(v))

    def _sub(match: re.Match[str]) -> str:
        key = match.group(1)
        return mapping.get(key, match.group(0))

    return _PLACEHOLDER_RE.sub(_sub, sql)


def _infer_bq_param_type(value: Any) -> str:
    if isinstance(value, bool):
        return "BOOL"
    if isinstance(value, int):
        return "INT64"
    if isinstance(value, float):
        return "FLOAT64"
    return "STRING"


def _build_query_parameters(params: Mapping[str, Any] | Sequence[Any] | None) -> list[Any]:
    if not params:
        return []
    if isinstance(params, Mapping):
        from google.cloud import bigquery

        out: list[Any] = []
        for name, val in params.items():
            if isinstance(val, (list, tuple)):
                elem_type = _infer_bq_param_type(val[0]) if val else "STRING"
                out.append(bigquery.ArrayQueryParameter(str(name), elem_type, list(val)))
            else:
                out.append(
                    bigquery.ScalarQueryParameter(str(name), _infer_bq_param_type(val), val)
                )
        return out
    return list(params)


def _resolve_client(cfg: BqAiConfig, client: Any | None) -> Any:
    if client is not None:
        return client
    from google.cloud import bigquery

    kwargs = build_billing_project_kwargs(cfg)
    return bigquery.Client(**kwargs)


def _format_table_ref(ref: Any) -> str:
    if isinstance(ref, str):
        return ref
    proj = getattr(ref, "project", "") or getattr(ref, "project_id", "")
    ds = getattr(ref, "dataset_id", "")
    tbl = getattr(ref, "table_id", "")
    parts = [p for p in (proj, ds, tbl) if p]
    return ".".join(parts) if parts else str(ref)


def dry_run_query(
    sql: str,
    cfg: BqAiConfig,
    *,
    params: Mapping[str, Any] | Sequence[Any] | None = None,
    client: Any | None = None,
    render_placeholders: bool = True,
    check_guards: bool = True,
    readonly_only: bool = False,
) -> QueryEstimate:
    """Execute a free BigQuery dry-run (`dry_run=True, use_query_cache=False`) and estimate cost."""
    rendered = render_sql_template(sql, cfg) if render_placeholders else sql
    if check_guards:
        guard = validate_sql_guardrails(
            rendered,
            location=cfg.bq_location,
            readonly_only=readonly_only,
        )
        if not guard.ok:
            raise ValueError(f"SQL guardrail violation(s): {'; '.join(guard.errors)}")

    from google.cloud import bigquery

    bq_client = _resolve_client(cfg, client)
    job_config = bigquery.QueryJobConfig(
        dry_run=True,
        use_query_cache=False,
        query_parameters=_build_query_parameters(params),
    )
    job = bq_client.query(rendered, job_config=job_config, location=cfg.bq_location)

    total_bytes = int(getattr(job, "total_bytes_processed", 0) or 0)
    raw_refs = getattr(job, "referenced_tables", None) or ()
    referenced_tables = [_format_table_ref(r) for r in raw_refs]
    raw_schema = getattr(job, "schema", None) or ()
    schema_fields = [str(getattr(f, "name", f)) for f in raw_schema]

    tables_for_floor = len(referenced_tables) if referenced_tables else (1 if total_bytes > 0 else 0)
    cost = estimate_workload_cost(
        bytes_scanned=total_bytes,
        tables_referenced=tables_for_floor,
    )
    return QueryEstimate(
        total_bytes_processed=total_bytes,
        billed_bytes_floor=cost.billed_bytes_floor,
        estimated_usd=cost.bq_scan_usd,
        schema_fields=schema_fields,
        referenced_tables=referenced_tables,
    )


def execute_query_guarded(
    sql: str,
    cfg: BqAiConfig,
    *,
    max_bytes_billed: int | None = None,
    params: Mapping[str, Any] | Sequence[Any] | None = None,
    client: Any | None = None,
    check_guards: bool = True,
    readonly_only: bool = False,
    render_placeholders: bool = True,
    dry_run: bool = False,
    print_plan: bool = False,
) -> Any:
    """Execute BigQuery SQL with mandatory `sql_guard` checks and `>= 50 MiB` byte cap.

    Supports offline `--print-plan` (`print_plan=True`), free `--sql-dry-run`
    (`dry_run=True`), and live billed execution against `cfg.project_id`.
    """
    cap = cfg.max_bytes_billed if max_bytes_billed is None else max_bytes_billed
    if isinstance(cap, bool) or not isinstance(cap, int):
        raise ValueError(f"max_bytes_billed must be an integer, got {type(cap).__name__}.")
    if cap < MIN_BYTES_BILLED:
        raise ValueError(
            f"max_bytes_billed ({cap}) must be >= MIN_BYTES_BILLED ({MIN_BYTES_BILLED}, 50 MiB)."
        )

    rendered = render_sql_template(sql, cfg) if render_placeholders else sql
    if check_guards:
        guard = validate_sql_guardrails(
            rendered,
            location=cfg.bq_location,
            readonly_only=readonly_only,
        )
        if not guard.ok:
            raise ValueError(f"SQL guardrail violation(s): {'; '.join(guard.errors)}")

    if print_plan:
        return {
            "mode": "print_plan",
            "project_masked": cfg.masked_project_id,
            "location": cfg.bq_location,
            "max_bytes_billed": cap,
            "sql": rendered,
        }

    if dry_run:
        return dry_run_query(
            rendered,
            cfg,
            params=params,
            client=client,
            render_placeholders=False,
            check_guards=False,
            readonly_only=readonly_only,
        )

    from google.cloud import bigquery

    bq_client = _resolve_client(cfg, client)
    job_config = bigquery.QueryJobConfig(
        maximum_bytes_billed=cap,
        use_query_cache=True,
        query_parameters=_build_query_parameters(params),
    )
    job = bq_client.query(rendered, job_config=job_config, location=cfg.bq_location)
    result_fn = getattr(job, "result", None)
    return result_fn() if callable(result_fn) else job


__all__ = [
    "BYTES_PER_TIB",
    "MIN_BILLABLE_BYTES_PER_TABLE",
    "QueryEstimate",
    "dry_run_query",
    "execute_query_guarded",
    "render_sql_template",
]
