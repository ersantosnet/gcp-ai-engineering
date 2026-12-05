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
"""Lesson 07.2 Solution: BigLake Parquet Governance, Storage Read API & Billing Advisor.

Uses `solution_` prefixed BigQuery external tables and GCS prefixes so concurrent runs never collide with `demo_`.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

_SAFE_CARRIER_RE = re.compile(r"^[A-Za-z0-9_ -]{1,40}$")


def _render_step_sql(raw_sql: str, cfg: BqAiConfig) -> str:
    """Render workshop SQL placeholders including lowercase BigQuery region qualifiers."""
    return render_sql_template(
        raw_sql,
        cfg,
        extra_vars={"BQ_LOCATION_LOWER": cfg.bq_location.lower()},
    )


def build_biglake_storage_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL steps for Parquet export, BigLake DDL, and TABLE_STORAGE advisor."""
    del cfg
    return [
        (
            "export_solution_shipments_parquet",
            """
EXPORT DATA OPTIONS (
  uri = 'gs://${GCS_BUCKET}/lakehouse/solution_shipments/part-*.parquet',
  format = 'PARQUET',
  overwrite = true
) AS
SELECT
  shipment_id,
  origin_hub,
  dest_hub,
  carrier,
  transit_hours,
  delay_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
""".strip(),
        ),
        (
            "create_solution_biglake_shipments_parquet",
            """
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_biglake_shipments_parquet`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://${GCS_BUCKET}/lakehouse/solution_shipments/*.parquet']
)
""".strip(),
        ),
        (
            "query_solution_biglake_carrier_summary",
            """
SELECT
  carrier,
  COUNT(*) AS total_shipments,
  SUM(delay_flag) AS delayed_shipments,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_biglake_shipments_parquet`
GROUP BY carrier
ORDER BY delayed_shipments DESC, carrier ASC
""".strip(),
        ),
        (
            "storage_plane_metadata_audit",
            """
SELECT
  t.table_type,
  COUNT(DISTINCT t.table_name) AS table_count,
  COUNTIF(o.option_name = 'uris') AS external_uri_bindings,
  IF(t.table_type = 'EXTERNAL', 'BIGLAKE_GCS_STORAGE', 'NATIVE_CAPACITOR_STORAGE') AS storage_plane
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` AS t
LEFT JOIN `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLE_OPTIONS` AS o
  ON t.table_name = o.table_name
GROUP BY t.table_type
ORDER BY table_count DESC
LIMIT 15
""".strip(),
        ),
    ]


def stream_carrier_arrow_batch(cfg: BqAiConfig, *, carrier: str = "PacificFreight") -> dict[str, Any]:
    """Stream projected Arrow batches for one validated carrier via BigQuery Storage Read API."""
    if not _SAFE_CARRIER_RE.fullmatch(carrier):
        raise ValueError(f"Invalid carrier filter value: {carrier!r}")

    from google.cloud.bigquery_storage import BigQueryReadClient, types

    client = BigQueryReadClient()
    table_path = f"projects/{cfg.project_id}/datasets/{cfg.bq_dataset}/tables/logistics_shipments"
    read_options = types.ReadSession.TableReadOptions(
        selected_fields=["shipment_id", "origin_hub", "carrier", "transit_hours", "delay_flag"],
        row_restriction=f"carrier = '{carrier}'",
    )
    session = client.create_read_session(
        parent=f"projects/{cfg.project_id}",
        read_session=types.ReadSession(
            table=table_path,
            data_format=types.DataFormat.ARROW,
            read_options=read_options,
        ),
        max_stream_count=2,
    )
    row_count = 0
    columns: list[str] = []
    for stream in session.streams:
        for page in client.read_rows(stream.name).rows(session).pages:
            batch = page.to_arrow()
            if not columns:
                columns = list(batch.schema.names)
            row_count += batch.num_rows
    return {
        "carrier": carrier,
        "streams": len(session.streams),
        "columns": columns,
        "row_count": row_count,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 07.2 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 07.2 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_biglake_storage_steps(cfg), start=1):
            rendered = _render_step_sql(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_biglake_storage_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 07.2 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(steps, start=1):
            if step_name == "query_solution_biglake_carrier_summary":
                print(f"Step {idx} ({step_name}): deferred until BigLake table is created live.")
                continue
            rendered = _render_step_sql(raw_sql, cfg)
            est = dry_run_query(rendered, cfg, render_placeholders=False)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    print(f"=== Lesson 07.2 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    advisor_rows: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        rendered = _render_step_sql(raw_sql, cfg)
        res = execute_query_guarded(
            rendered,
            cfg,
            max_bytes_billed=cfg.max_bytes_billed,
            render_placeholders=False,
        )
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "export_solution_shipments_parquet":
            record_resource(
                "gcs_prefix",
                f"gs://{cfg.gcs_bucket}/lakehouse/solution_shipments",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.2", "scope": "solution"},
            )
        elif step_name == "create_solution_biglake_shipments_parquet":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_biglake_shipments_parquet",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.2", "scope": "solution"},
            )
        elif step_name == "storage_plane_metadata_audit":
            advisor_rows = rows

    arrow_res = stream_carrier_arrow_batch(cfg, carrier="PacificFreight")
    assert arrow_res["row_count"] >= 1, "Expected >= 1 projected Arrow row for PacificFreight."
    assert len(advisor_rows) >= 1, "Expected >= 1 dataset INFORMATION_SCHEMA.TABLES audit row."
    print(f"Solution verified: Storage Read API={arrow_res} | storage_rows={len(advisor_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
