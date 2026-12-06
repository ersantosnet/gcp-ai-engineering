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
"""Lesson 09.4 [LIVE-CORE]: BigQuery Studio Prep, Canvas, Lazy BigFrames & Last-Mile BI."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    DEFAULT_GEMINI_MODEL,
    MIN_BYTES_BILLED,
    PUBLIC_DATASET_WAREHOUSES,
    PUBLIC_LAKEHOUSE_LOCATION,
    LakehouseConfig,
)
from lakehouse_lab.medallion_model import bigquery_join_billing_floor  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent


def build_data_prep_and_canvas_specs(cfg: LakehouseConfig) -> dict[str, Any]:
    """Build specifications for BigQuery Studio Data Preparation and Data Canvas."""
    return {
        "data_preparation": {
            "name": "bronze_to_gold_orders_prep",
            "location": cfg.bq_location,
            "source_table": f"{cfg.project_id}.lakehouse_bronze.orders_raw",
            "target_view": f"{cfg.project_id}.{cfg.bq_dataset}.bi_connected_sheets_orders_v",
            "error_table": f"{cfg.project_id}.{cfg.bq_dataset}.orders_prep_errors",
            "ai_assisted_steps": [
                "trim_and_normalize_strings(order_id, customer_id, region, channel, status)",
                "validate_non_negative(total_usd >= 0) -> route failures to error_table",
                "deduplicate(partition_by=[order_id], order_by=[order_ts DESC])",
                "mask_display_email(EMAIL_MASK defense-in-depth)",
            ],
            "emits_automatic_lineage": True,
        },
        "data_canvas": {
            "name": "regional_tier_revenue_canvas",
            "assistant_model": DEFAULT_GEMINI_MODEL,
            "nodes": [
                {"id": "n1_orders", "kind": "table", "depends_on": []},
                {"id": "n2_customers", "kind": "table", "depends_on": []},
                {"id": "n3_join", "kind": "sql_join", "depends_on": ["n1_orders", "n2_customers"], "join_key": "customer_id"},
                {"id": "n4_pivot", "kind": "aggregation", "depends_on": ["n3_join"]},
                {"id": "n5_chart", "kind": "visualization", "depends_on": ["n4_pivot"]},
            ],
            "export_targets": ["sql_script", "colab_enterprise_notebook"],
        },
    }


def build_bigframes_session_configs(cfg: LakehouseConfig) -> dict[str, dict[str, Any]]:
    """Return strictly isolated dual-location BigFrames session configs (no cross-loc joins)."""
    return {
        "writable_regional": {
            "project": cfg.project_id,
            "location": cfg.bq_location,
            "target_table": f"{cfg.project_id}.{cfg.bq_dataset}.bi_connected_sheets_orders_v",
            "iceberg_table": (
                f"{cfg.project_id}.{cfg.lakehouse_catalog}.{cfg.iceberg_namespace}.gold_orders"
            ),
            "maximum_bytes_billed": cfg.max_bytes_billed,
            "lazy_import": True,
        },
        "readonly_us_public": {
            "project": cfg.project_id,
            "location": PUBLIC_LAKEHOUSE_LOCATION,
            "public_warehouse": PUBLIC_DATASET_WAREHOUSES["lakehouse_public_data"],
            "public_namespace": "ga4_obfuscated_sample_ecommerce",
            "maximum_bytes_billed": cfg.max_bytes_billed,
            "read_only": True,
            "lazy_import": True,
        },
    }


def run_bigframes_lazy_summary(
    cfg: LakehouseConfig,
    *,
    session_mode: Literal["writable_regional", "readonly_us_public"] = "writable_regional",
) -> list[dict[str, Any]]:
    """Lazily import `bigframes.pandas` inside the runtime helper and aggregate in BigQuery."""
    # Lazy import isolates CLI startup time and upstream NumPy timedelta deprecation warnings.
    import bigframes.pandas as bpd

    configs = build_bigframes_session_configs(cfg)
    selected = configs[session_mode]
    max_bytes = int(selected["maximum_bytes_billed"])
    if max_bytes < MIN_BYTES_BILLED:
        raise ValueError(
            f"maximum_bytes_billed ({max_bytes}) must be >= MIN_BYTES_BILLED "
            f"({MIN_BYTES_BILLED}, 50 MiB)."
        )
    bpd.close_session()
    bpd.options.bigquery.project = selected["project"]
    bpd.options.bigquery.location = selected["location"]
    bpd.options.bigquery.ordering_mode = "partial"
    bpd.options.compute.maximum_bytes_billed = max_bytes

    if session_mode == "writable_regional":
        df = bpd.read_gbq(
            selected["target_table"],
            max_results=1_000,
        )
        summary = (
            df.groupby(["region", "customer_tier"], as_index=False)["total_usd"]
            .sum()
            .to_pandas()
        )
        return summary.to_dict(orient="records")

    raise ValueError(
        "Read-only US public Iceberg demo requires an explicit US catalog table reference "
        "(e.g., ga4_obfuscated_sample_ecommerce under gs://lakehouse-public-data)."
    )


def build_last_mile_bi_matrix(cfg: LakehouseConfig) -> list[dict[str, Any]]:
    """Summarize Connected Sheets and Looker Studio Pro governance and VPC-SC boundaries."""
    return [
        {
            "surface": "connected_sheets_bigquery",
            "in_database_execution": True,
            "preserves_rls_and_dlp_masking": True,
            "csv_export_required": False,
            "vpc_sc_supported": True,
            "automation": ["scheduled_refresh", "apps_script", "google_sheets_api"],
        },
        {
            "surface": "connected_sheets_looker",
            "in_database_execution": True,
            "preserves_rls_and_dlp_masking": True,
            "csv_export_required": False,
            "vpc_sc_supported": True,
            "looker_min_quicklink_version": "25.20+",
            "audit_explore": "System Activity History",
        },
        {
            "surface": "looker_studio_pro_looker_connector",
            "in_database_execution": True,
            "preserves_rls_and_dlp_masking": True,
            "csv_export_required": False,
            "vpc_sc_supported": False,
            "vpc_sc_note": (
                "Looker connector cannot connect to Looker instances inside a VPC Service "
                "Controls perimeter."
            ),
            "license_cli_flag": "--linked-lsp-project-number",
            "project_masked": cfg.masked_project,
        },
    ]


def compute_pushdown_reduction(
    *,
    raw_rows: int,
    raw_row_bytes: int,
    grouped_rows: int,
    grouped_row_bytes: int,
) -> float:
    """Compute wire-transfer reduction ratio of in-database pushdown vs. raw CSV export."""
    if raw_rows <= 0 or raw_row_bytes <= 0 or grouped_rows <= 0 or grouped_row_bytes <= 0:
        raise ValueError("All row and byte dimensions must be positive.")
    return round((raw_rows * raw_row_bytes) / (grouped_rows * grouped_row_bytes), 2)


def validate_canvas_dag(nodes: Sequence[Mapping[str, Any]]) -> bool:
    """Return True iff the Data Canvas node graph has valid dependencies and no cycles."""
    by_id = {str(n["id"]): [str(d) for d in n.get("depends_on", ())] for n in nodes}
    visiting: set[str] = set()
    visited: set[str] = set()

    def _dfs(node_id: str) -> bool:
        if node_id in visited:
            return True
        if node_id in visiting or node_id not in by_id:
            return False
        visiting.add(node_id)
        for dep in by_id[node_id]:
            if not _dfs(dep):
                return False
        visiting.remove(node_id)
        visited.add(node_id)
        return True

    return all(_dfs(nid) for nid in by_id)


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    statements = [s.strip() for s in sql_text.split(";") if s.strip()]
    for idx, stmt in enumerate(statements, start=1):
        rows = execute_query_guarded(stmt, cfg, readonly=(idx > 1))
        print(f"[LIVE] Statement {idx}/{len(statements)} succeeded ({len(rows)} rows).")
        if idx == len(statements) and rows:
            print(json.dumps(rows[:5], indent=2, default=str))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    cfg = LakehouseConfig.from_env()
    studio = build_data_prep_and_canvas_specs(cfg)
    assert validate_canvas_dag(studio["data_canvas"]["nodes"])
    assert "bigframes" not in sys.modules, "bigframes must remain lazily imported."

    bf_cfgs = build_bigframes_session_configs(cfg)
    assert bf_cfgs["writable_regional"]["location"] != bf_cfgs["readonly_us_public"]["location"]
    assert bf_cfgs["writable_regional"]["maximum_bytes_billed"] >= MIN_BYTES_BILLED

    bi_matrix = build_last_mile_bi_matrix(cfg)
    reduction = compute_pushdown_reduction(
        raw_rows=10_000_000,
        raw_row_bytes=256,
        grouped_rows=40,
        grouped_row_bytes=64,
    )
    join_floor = bigquery_join_billing_floor(table_actual_bytes=[4_096, 65_536])

    steps = (
        (
            "Data Preparation & Canvas",
            f"{len(studio['data_preparation']['ai_assisted_steps'])} AI prep steps (auto-lineage=True) | Canvas DAG valid ({len(studio['data_canvas']['nodes'])} nodes)",
        ),
        (
            "Lazy BigFrames Sessions",
            f"writable={bf_cfgs['writable_regional']['location']} vs. public={bf_cfgs['readonly_us_public']['location']} (ga4_obfuscated_sample_ecommerce) | bigframes_loaded={'bigframes' in sys.modules}",
        ),
        (
            "Governed Last-Mile BI",
            f"{len(bi_matrix)} in-database surfaces (RLS + DLP masking preserved; Looker Studio Pro connector blocked inside VPC-SC)",
        ),
        (
            "Pushdown Transfer Savings",
            f"{reduction:,.0f}x wire reduction vs. CSV export | 2-table min billing floor={join_floor['billed_bytes']:,} B",
        ),
    )
    return run_lesson_cli(
        lesson_id="09.4",
        title="BigQuery Studio Prep, Canvas, Lazy BigFrames & Connected Sheets",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
