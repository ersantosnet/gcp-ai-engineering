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
"""Lesson 05.4 [LIVE-CORE] — Gold Serving: MVs, Cross-Cloud Replicas, BI Engine, Geo & JSON Search."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import (  # noqa: E402
    bigquery_join_billing_floor,
    cross_cloud_egress_breakeven,
)
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

LESSON_ID = "05.4"
LESSON_TITLE = "Gold Serving: MV Replicas, BI Engine, Geospatial, JSON Search & LookML Preview"
EXEC_TAG: ExecTag = "LIVE-CORE"

LIVE_GEO_SQL = """
SELECT
  shipment_id,
  hub_name,
  ST_CONTAINS(service_zone, origin_point) AS inside_zone,
  ROUND(ST_DISTANCE(origin_point, ST_GEOGPOINT(-93.6091, 41.5868)) / 1000.0, 2) AS distance_km
FROM `${PROJECT_ID}.lakehouse_silver.shipments_geo`
ORDER BY distance_km ASC
LIMIT 10
""".strip()

LIVE_JSON_SEARCH_SQL = """
SELECT
  order_id,
  region,
  status,
  CAST(total_usd AS FLOAT64) AS total_usd,
  JSON_VALUE(payload_json, '$.promo') AS promo_code
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
WHERE SEARCH(payload_json, '`CAMP-1`')
ORDER BY order_ts DESC
LIMIT 10
""".strip()

SEMANTIC_LAYER_PREVIEW: dict[str, Any] = {
    "looker_lookml": {
        "primitives": ["model", "explore", "view", "dimension", "measure", "datagroup"],
        "pdt_modes": ["sql_derived", "native_explore_source", "incremental_pdt", "aggregate_table", "materialized_view: yes"],
        "bq_oauth_pdt_requirement": "Separate service account in PDT Overrides plus Temp Project / Temp Database.",
        "vpc_sc_connector_note": "Looker BI connector cannot reach Looker instances inside a VPC Service Controls perimeter.",
    },
    "dbt_metricflow": {
        "primitives": ["semantic_models", "entities", "dimensions", "measures", "metrics"],
        "catalog_sync": "Knowledge Catalog Managed Connectivity (`manifest.json` + semantic metadata).",
    },
}


def build_cross_cloud_mv_replica_ddl(
    cfg: LakehouseConfig,
    *,
    source_table: str,
    mv_name: str = "mv_s3_orders_daily_replica",
    refresh_minutes: int = 60,
    max_staleness_hours: int = 2,
) -> str:
    """Render a borderless Cross-Cloud Materialized View Replica DDL template."""
    if refresh_minutes < 1 or max_staleness_hours < 1:
        raise ValueError("refresh_minutes and max_staleness_hours must be >= 1.")
    return (
        f"CREATE MATERIALIZED VIEW IF NOT EXISTS `{cfg.project_id}.lakehouse_gold.{mv_name}`\n"
        "OPTIONS (\n"
        "  enable_refresh = true,\n"
        f"  refresh_interval_minutes = {refresh_minutes},\n"
        f"  max_staleness = INTERVAL {max_staleness_hours} HOUR\n"
        ") AS\n"
        "SELECT region, order_date, COUNT(*) AS order_count, SUM(total_usd) AS gross_revenue_usd\n"
        f"FROM `{source_table}`\n"
        "GROUP BY region, order_date;"
    )


def estimate_bi_engine_reservation_gb(
    *,
    hot_gold_physical_gb: float,
    headroom_multiplier: float = 1.5,
) -> int:
    """Estimate regional BI Engine in-memory reservation GiB (minimum 1 GiB)."""
    if hot_gold_physical_gb < 0.0 or headroom_multiplier < 1.0:
        raise ValueError("hot_gold_physical_gb must be >= 0 and headroom_multiplier >= 1.0.")
    return max(1, int(-(-hot_gold_physical_gb * headroom_multiplier // 1)))


def _run_live(cfg: LakehouseConfig) -> int:
    geo_rows = execute_query_guarded(LIVE_GEO_SQL, cfg, readonly=True, location=cfg.bq_location)
    json_rows = execute_query_guarded(
        LIVE_JSON_SEARCH_SQL, cfg, readonly=True, location=cfg.bq_location
    )
    egress_low_hit = cross_cloud_egress_breakeven(
        dataset_size_tb=10.0, monthly_scan_tb=80.0, cache_hit_rate=0.20, use_cci=False
    )
    egress_high_hit = cross_cloud_egress_breakeven(
        dataset_size_tb=10.0, monthly_scan_tb=80.0, cache_hit_rate=0.90, use_cci=False
    )
    floor = bigquery_join_billing_floor(table_actual_bytes=[8_192])
    print(
        json.dumps(
            {
                "location": cfg.bq_location,
                "geo_rows": geo_rows,
                "json_search_rows": json_rows,
                "replica_breakeven_20pct_hit": egress_low_hit,
                "replica_breakeven_90pct_hit": egress_high_hit,
                "single_table_billing_floor": floor,
                "bi_engine_recommended_gb_for_12gb_gold": estimate_bi_engine_reservation_gb(
                    hot_gold_physical_gb=12.0
                ),
                "semantic_preview_engines": sorted(SEMANTIC_LAYER_PREVIEW.keys()),
            },
            indent=2,
            default=str,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for Lesson 05.4."""
    steps = (
        (
            "Materialized Views & Smart Tuning",
            "Validate incremental `mv_regional_orders_serving` (`enable_refresh`, `max_staleness`) "
            "over regional `us-central1` tables and BigLake/Iceberg Smart Tuning pattern.",
        ),
        (
            "Cross-Cloud MV Replicas (Formula #4)",
            "Evaluate borderless S3/Iceberg egress vs local Capacitor replica break-even.",
        ),
        (
            "BI Engine Capacity Sizing",
            "Size regional `us-central1` in-memory reservation for sub-second concurrent BI.",
        ),
        (
            "Geospatial & JSON SEARCH INDEX",
            "Run guarded `ST_CONTAINS`/`ST_DISTANCE` on `shipments_geo` and `SEARCH(payload_json, 'CAMP-1')` "
            "on `orders_raw` (keeping `US` `geo_us_boundaries` isolated).",
        ),
        (
            "LookML & dbt MetricFlow Preview",
            "Bridge Gold serving views to LookML models/Explores/PDTs/datagroups and MetricFlow (Module 09).",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
