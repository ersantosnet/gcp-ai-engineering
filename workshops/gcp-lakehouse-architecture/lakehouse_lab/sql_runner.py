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
"""Template rendering, free dry-run estimation, and billing-guarded BigQuery SQL execution."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from lakehouse_lab.config import MIN_BYTES_BILLED, LakehouseConfig, safe_int_repr
from lakehouse_lab.pricing import estimate_query_cost
from lakehouse_lab.sql_guard import validate_sql_guardrails


@dataclass(frozen=True, slots=True)
class QueryEstimate:
    """Result of a free BigQuery SQL dry-run paired with the 10 MiB/table cost floor."""

    total_bytes_processed: int
    billed_bytes: int
    estimated_usd: float
    location: str
    as_of: str


def render_sql_template(
    sql: str,
    cfg: LakehouseConfig,
    *,
    extra_vars: Mapping[str, str] | None = None,
) -> str:
    """Substitute standard workshop `${VAR}` and `<VAR>` placeholders in SQL."""
    replacements: dict[str, str] = {
        "PROJECT_ID": cfg.project_id,
        "BQ_LOCATION": cfg.bq_location,
        "BQ_REGION": cfg.region,
        "BQ_DATASET": cfg.bq_dataset,
        "BQ_CONNECTION": cfg.bq_connection,
        "LAKEHOUSE_CATALOG": cfg.lakehouse_catalog,
        "ICEBERG_NAMESPACE": cfg.iceberg_namespace,
        "GCS_BUCKET": cfg.gcs_bucket,
    }
    if extra_vars:
        for key, val in extra_vars.items():
            replacements[str(key).strip()] = str(val)

    rendered = sql
    for key, val in replacements.items():
        rendered = rendered.replace(f"${{{key}}}", val).replace(f"<{key}>", val)
    return rendered


def build_billing_project_kwargs(cfg: LakehouseConfig) -> dict[str, Any]:
    """Return BigQuery client kwargs that bill the caller's `cfg.project_id`."""
    return {
        "project": cfg.project_id,
        "location": cfg.bq_location,
    }


def _get_bigquery_client(cfg: LakehouseConfig, client: Any | None, location: str | None) -> Any:
    if client is not None:
        return client
    from google.cloud import bigquery

    kwargs = build_billing_project_kwargs(cfg)
    if location:
        kwargs["location"] = location
    return bigquery.Client(**kwargs)


def dry_run_query(
    sql: str,
    cfg: LakehouseConfig,
    *,
    client: Any | None = None,
    location: str | None = None,
    tables_referenced: int | None = None,
) -> QueryEstimate:
    """Run a free BigQuery dry-run (`dry_run=True`) after static SQL guardrail checks."""
    rendered = render_sql_template(sql, cfg)
    guard = validate_sql_guardrails(rendered, readonly=False, allow_ddl=True)
    if not guard.ok:
        reasons = "; ".join(f"{v.code}: {v.message}" for v in guard.violations)
        raise ValueError(f"SQL failed guardrails before dry-run: {reasons}")

    from google.cloud import bigquery

    target_loc = location or cfg.bq_location
    bq_client = _get_bigquery_client(cfg, client, target_loc)
    job_config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    job = bq_client.query(rendered, job_config=job_config, location=target_loc)
    raw_bytes = int(getattr(job, "total_bytes_processed", 0) or 0)
    if tables_referenced is None:
        ref_tables = getattr(job, "referenced_tables", None) or ()
        effective_tables = max(1, len(ref_tables))
    else:
        effective_tables = tables_referenced
    est = estimate_query_cost(raw_bytes, tables_referenced=effective_tables)
    return QueryEstimate(
        total_bytes_processed=raw_bytes,
        billed_bytes=est.billed_bytes,
        estimated_usd=est.estimated_usd,
        location=target_loc,
        as_of=est.as_of,
    )


def execute_query_guarded(
    sql: str,
    cfg: LakehouseConfig,
    *,
    client: Any | None = None,
    params: Sequence[Any] | None = None,
    readonly: bool = False,
    max_bytes_billed: int | None = None,
    location: str | None = None,
) -> list[dict[str, Any]]:
    """Execute SQL in BigQuery while enforcing `maximum_bytes_billed >= 50 MiB` and SQL guards."""
    effective_cap = cfg.max_bytes_billed if max_bytes_billed is None else max_bytes_billed
    if isinstance(effective_cap, bool) or not isinstance(effective_cap, int):
        raise ValueError("max_bytes_billed must be an integer.")
    if effective_cap < MIN_BYTES_BILLED:
        raise ValueError(
            f"max_bytes_billed ({safe_int_repr(effective_cap)}) must be >= MIN_BYTES_BILLED "
            f"({MIN_BYTES_BILLED}, 50 MiB)."
        )

    rendered = render_sql_template(sql, cfg)
    guard = validate_sql_guardrails(
        rendered,
        readonly=readonly,
        allow_ddl=not readonly,
        max_bytes_billed=effective_cap,
    )
    if not guard.ok:
        reasons = "; ".join(f"{v.code}: {v.message}" for v in guard.violations)
        raise ValueError(f"SQL blocked by guardrails: {reasons}")

    from google.cloud import bigquery

    target_loc = location or cfg.bq_location
    bq_client = _get_bigquery_client(cfg, client, target_loc)
    job_kwargs: dict[str, Any] = {"maximum_bytes_billed": effective_cap}
    if params:
        job_kwargs["query_parameters"] = list(params)
    job_config = bigquery.QueryJobConfig(**job_kwargs)
    job = bq_client.query(rendered, job_config=job_config, location=target_loc)
    rows_iter = job.result() if callable(getattr(job, "result", None)) else job
    out: list[dict[str, Any]] = []
    for row in rows_iter:
        if isinstance(row, Mapping):
            out.append(dict(row))
        elif hasattr(row, "items") and callable(row.items):
            out.append(dict(row.items()))
        else:
            out.append({"value": row})
    return out


__all__ = [
    "QueryEstimate",
    "build_billing_project_kwargs",
    "dry_run_query",
    "execute_query_guarded",
    "render_sql_template",
]
