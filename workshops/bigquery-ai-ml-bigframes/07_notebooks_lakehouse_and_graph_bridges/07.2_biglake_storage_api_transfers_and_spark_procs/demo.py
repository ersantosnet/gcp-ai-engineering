#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 07.2 Demo: BigLake Tables, Storage Read API, Transfers & Spark Procedures.

Supports:
  --print-plan   Offline SQL rendering, guardrail checks, and Storage Read API session plan.
  --sql-dry-run  Live BigQuery dry-run byte and cost estimation (USD 0.00 billed).
  (default)      Guarded live BigQuery execution + gRPC Storage Read API Arrow streaming.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "export_logistics_to_gcs_parquet",
        """
EXPORT DATA OPTIONS (
  uri = 'gs://${GCS_BUCKET}/lakehouse/demo_shipments/part-*.parquet',
  format = 'PARQUET',
  overwrite = true
) AS
SELECT
  shipment_id,
  origin_hub,
  dest_hub,
  origin_lat,
  origin_lon,
  carrier,
  transit_hours,
  delay_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
""".strip(),
    ),
    (
        "create_demo_biglake_shipments_csv",
        """
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_biglake_shipments_csv`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  format = 'CSV',
  skip_leading_rows = 1,
  uris = ['gs://${GCS_BUCKET}/multimodal_samples/tabular/logistics_shipments.csv']
)
""".strip(),
    ),
    (
        "create_demo_biglake_shipments_parquet",
        """
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_biglake_shipments_parquet`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://${GCS_BUCKET}/lakehouse/demo_shipments/*.parquet']
)
""".strip(),
    ),
    (
        "query_biglake_parquet_pruned_columns",
        """
SELECT
  origin_hub,
  carrier,
  COUNT(*) AS shipment_count,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
  SUM(delay_flag) AS delayed_shipments
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_biglake_shipments_parquet`
GROUP BY origin_hub, carrier
ORDER BY delayed_shipments DESC, avg_transit_hours DESC
LIMIT 10
""".strip(),
    ),
    (
        "audit_dataset_table_metadata",
        """
SELECT
  t.table_name,
  t.table_type,
  t.creation_time,
  COUNT(o.option_name) AS configured_option_count,
  STRING_AGG(o.option_name, ', ' ORDER BY o.option_name) AS table_options
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` AS t
LEFT JOIN `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLE_OPTIONS` AS o
  ON t.table_name = o.table_name
GROUP BY t.table_name, t.table_type, t.creation_time
ORDER BY t.table_type, t.table_name
LIMIT 15
""".strip(),
    ),
)

STORAGE_API_SPEC: dict[str, Any] = {
    "table": "logistics_shipments",
    "data_format": "ARROW",
    "selected_fields": ["shipment_id", "origin_hub", "carrier", "transit_hours", "delay_flag"],
    "row_restriction": "delay_flag = 1",
    "max_stream_count": 2,
}


def stream_projected_arrow_rows(cfg: BqAiConfig) -> dict[str, Any]:
    """Read projected, filtered Arrow batches via BigQuery Storage Read API (gRPC)."""
    from google.cloud.bigquery_storage import BigQueryReadClient, types

    client = BigQueryReadClient()
    table_path = f"projects/{cfg.project_id}/datasets/{cfg.bq_dataset}/tables/{STORAGE_API_SPEC['table']}"
    read_options = types.ReadSession.TableReadOptions(
        selected_fields=list(STORAGE_API_SPEC["selected_fields"]),
        row_restriction=str(STORAGE_API_SPEC["row_restriction"]),
    )
    requested_session = types.ReadSession(
        table=table_path,
        data_format=types.DataFormat.ARROW,
        read_options=read_options,
    )
    session = client.create_read_session(
        parent=f"projects/{cfg.project_id}",
        read_session=requested_session,
        max_stream_count=int(STORAGE_API_SPEC["max_stream_count"]),
    )

    total_rows = 0
    schema_cols: list[str] = []
    for stream in session.streams:
        reader = client.read_rows(stream.name)
        for page in reader.rows(session).pages:
            batch = page.to_arrow()
            if not schema_cols:
                schema_cols = list(batch.schema.names)
            total_rows += batch.num_rows

    return {
        "streams_allocated": len(session.streams),
        "projected_columns": schema_cols,
        "delayed_rows_streamed": total_rows,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 07.2 Demo: BigLake Tables, Storage API, Transfers & Spark Procedures."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--print-plan",
        action="store_true",
        help="Render SQL and Storage API plan offline without calling GCP APIs.",
    )
    mode.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run free BigQuery dry-run byte estimation on SQL steps.",
    )
    return parser.parse_args(argv)


def _render_step_sql(raw_sql: str, cfg: BqAiConfig) -> str:
    """Render workshop SQL placeholders including lowercase BigQuery region qualifiers."""
    return render_sql_template(
        raw_sql,
        cfg,
        extra_vars={"BQ_LOCATION_LOWER": cfg.bq_location.lower()},
    )


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 07.2 Demo Plan (Offline Render & Guardrail Audit) ===")
    print(
        f"Project: {cfg.masked_project_id or 'my-project-id'} | "
        f"Dataset: {cfg.bq_dataset} ({cfg.bq_location}) | "
        f"Connection: {cfg.bq_connection} | Bucket: gs://{cfg.gcs_bucket}"
    )
    print(f"Storage Read API Plan (gRPC Arrow): {STORAGE_API_SPEC}")

    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = _render_step_sql(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)

    finops = estimate_workload_cost(bytes_scanned=10_485_760, tables_referenced=2)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(
        f"=== Lesson 07.2 SQL Dry-Run (USD 0.00 Billed) · project={mask_identifier(cfg.project_id)} ==="
    )
    total_bytes = 0
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        if step_name == "query_biglake_parquet_pruned_columns":
            print(f"Step {idx} ({step_name}): deferred until BigLake Parquet table is created live.")
            continue
        rendered = _render_step_sql(raw_sql, cfg)
        est = dry_run_query(rendered, cfg, render_placeholders=False)
        total_bytes += est.total_bytes_processed
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
        )
    print(f"Total dry-run bytes across checked steps: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 07.2 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = _render_step_sql(raw_sql, cfg)
        result = execute_query_guarded(
            rendered,
            cfg,
            max_bytes_billed=cfg.max_bytes_billed,
            render_placeholders=False,
        )
        rows = [dict(r) for r in result] if result is not None else []
        print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "export_logistics_to_gcs_parquet":
            record_resource(
                "gcs_prefix",
                f"gs://{cfg.gcs_bucket}/lakehouse/demo_shipments",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.2", "scope": "demo"},
            )
        elif step_name == "create_demo_biglake_shipments_csv":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_biglake_shipments_csv",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.2", "scope": "demo"},
            )
        elif step_name == "create_demo_biglake_shipments_parquet":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_biglake_shipments_parquet",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.2", "scope": "demo"},
            )

    arrow_summary = stream_projected_arrow_rows(cfg)
    print(f"\nBigQuery Storage Read API (Arrow gRPC): {arrow_summary}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        return run_print_plan(BqAiConfig.from_env())
    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        return run_dry_run(cfg)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
