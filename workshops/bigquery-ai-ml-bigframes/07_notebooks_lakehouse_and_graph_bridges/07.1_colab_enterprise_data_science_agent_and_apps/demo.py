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
"""Lesson 07.1 Demo: Colab Enterprise, Data Science Agent & Geospatial Data Apps.

Supports:
  --print-plan   Offline SQL rendering, guardrail validation, and Colab Enterprise auth audit.
  --sql-dry-run  Live BigQuery dry-run byte and cost estimation (USD 0.00 billed).
  (default)      Guarded live BigQuery execution (`maximum_bytes_billed >= 50 MiB`).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import (  # noqa: E402
    is_colab_enterprise,
    maybe_authenticate_colab,
    verify_gcp_preflight,
)
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "create_demo_logistics_geo_hubs_view",
        """
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.demo_logistics_geo_hubs` AS
SELECT
  origin_hub,
  carrier,
  ST_GEOGPOINT(AVG(origin_lon), AVG(origin_lat)) AS hub_point,
  COUNT(*) AS shipment_count,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
  ROUND(100.0 * AVG(CAST(delay_flag AS FLOAT64)), 2) AS delay_rate_pct
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY origin_hub, carrier
""".strip(),
    ),
    (
        "hub_corridor_distance_to_ewr",
        """
WITH hub_coords AS (
  SELECT
    origin_hub,
    ST_GEOGPOINT(AVG(origin_lon), AVG(origin_lat)) AS hub_geog,
    COUNT(*) AS shipments,
    ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
    ROUND(100.0 * AVG(CAST(delay_flag AS FLOAT64)), 2) AS delay_rate_pct
  FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
  GROUP BY origin_hub
),
ewr_anchor AS (
  SELECT ST_GEOGPOINT(-74.1745, 40.6895) AS ewr_geog
)
SELECT
  h.origin_hub,
  h.shipments,
  h.avg_transit_hours,
  h.delay_rate_pct,
  ROUND(ST_DISTANCE(h.hub_geog, a.ewr_geog) / 1000.0, 1) AS distance_to_ewr_km,
  ST_DWITHIN(h.hub_geog, a.ewr_geog, 1500000.0) AS within_1500km_east_corridor
FROM hub_coords AS h
CROSS JOIN ewr_anchor AS a
ORDER BY distance_to_ewr_km ASC
""".strip(),
    ),
    (
        "citibike_station_dbscan_clusters",
        """
WITH active_stations AS (
  SELECT
    station_id,
    name AS station_name,
    capacity,
    ST_GEOGPOINT(longitude, latitude) AS station_geog
  FROM `bigquery-public-data.new_york_citibike.citibike_stations`
  WHERE is_installed = TRUE
    AND capacity > 0
    AND latitude BETWEEN 40.5 AND 40.95
    AND longitude BETWEEN -74.25 AND -73.7
),
clustered AS (
  SELECT
    station_id,
    capacity,
    ST_CLUSTERDBSCAN(station_geog, 600.0, 5) OVER () AS geo_cluster_id
  FROM active_stations
)
SELECT
  COALESCE(CAST(geo_cluster_id AS STRING), 'noise') AS cluster_label,
  COUNT(*) AS station_count,
  SUM(capacity) AS total_dock_capacity,
  ROUND(AVG(capacity), 1) AS avg_docks_per_station
FROM clustered
GROUP BY cluster_label
ORDER BY station_count DESC
LIMIT 10
""".strip(),
    ),
    (
        "citibike_daily_trend_feed",
        """
SELECT
  trip_date,
  rider_type,
  trip_count,
  avg_trip_minutes
FROM `${PROJECT_ID}.${BQ_DATASET}.v_citibike_daily_trips`
ORDER BY trip_date DESC, trip_count DESC
LIMIT 10
""".strip(),
    ),
)

COLAB_DATA_APP_QUERY: str = """
SELECT
  origin_hub,
  carrier,
  shipment_count,
  avg_transit_hours,
  delay_rate_pct
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_logistics_geo_hubs`
WHERE carrier = @carrier
ORDER BY avg_transit_hours DESC
LIMIT 10
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 07.1 Demo: Colab Enterprise, Data Science Agent & Geospatial Data Apps."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--print-plan",
        action="store_true",
        help="Render SQL and verify guardrails offline without calling GCP APIs.",
    )
    mode.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run free BigQuery dry-run byte estimation on each SQL step.",
    )
    parser.add_argument(
        "--carrier",
        default="PacificFreight",
        help="Parameterized carrier filter for the Colab Data App query.",
    )
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig, carrier: str) -> int:
    print("=== Lesson 07.1 Demo Plan (Offline Render & Guardrail Audit) ===")
    print(
        f"Project: {cfg.masked_project_id or 'my-project-id'} | "
        f"Dataset: {cfg.bq_dataset} ({cfg.bq_location}) | "
        f"Cap: {cfg.max_bytes_billed:,} B"
    )
    print(
        "Colab Enterprise Auth Guard: "
        f"is_colab_enterprise={is_colab_enterprise()} | "
        f"simulated_ce_env={is_colab_enterprise({'VERTEX_PRODUCT': 'COLAB_ENTERPRISE'})} | "
        f"maybe_authenticate_colab={maybe_authenticate_colab({'VERTEX_PRODUCT': 'COLAB_ENTERPRISE'})}"
    )

    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)

    app_rendered = render_sql_template(COLAB_DATA_APP_QUERY, cfg)
    app_guard = validate_sql_guardrails(app_rendered, location=cfg.bq_location, readonly_only=True)
    if not app_guard.ok:
        raise ValueError(f"Guardrail failure in colab_data_app_query: {app_guard.errors}")
    print(f"\n--- Step {len(DEMO_STEPS) + 1}: colab_data_app_query (@carrier={carrier!r}) [guard=OK] ---")
    print(app_rendered)

    finops = estimate_workload_cost(bytes_scanned=20_971_520, tables_referenced=2)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig, carrier: str) -> int:
    from google.api_core.exceptions import NotFound

    print(
        f"=== Lesson 07.1 SQL Dry-Run (USD 0.00 Billed) · project={mask_identifier(cfg.project_id)} ==="
    )
    total_bytes = 0
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        try:
            est = dry_run_query(raw_sql, cfg)
        except NotFound:
            if idx > 1 and "demo_logistics_geo_hubs" in raw_sql:
                print(
                    f"Step {idx} ({step_name}): skipped dry-run "
                    "(404 NotFound — depends on script-scoped view declared in Step 1)."
                )
                continue
            raise
        total_bytes += est.total_bytes_processed
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
        )

    app_step_idx = len(DEMO_STEPS) + 1
    try:
        app_est = dry_run_query(
            COLAB_DATA_APP_QUERY,
            cfg,
            params={"carrier": carrier},
            readonly_only=True,
        )
        total_bytes += app_est.total_bytes_processed
        print(
            f"Step {app_step_idx} (colab_data_app_query @carrier={carrier!r}): "
            f"bytes={app_est.total_bytes_processed:,} | est_usd=${app_est.estimated_usd:.6f}"
        )
    except NotFound:
        print(
            f"Step {app_step_idx} (colab_data_app_query @carrier={carrier!r}): skipped dry-run "
            "(404 NotFound — depends on script-scoped view `demo_logistics_geo_hubs` declared in Step 1)."
        )
    print(f"Total dry-run bytes across checked steps: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig, carrier: str) -> int:
    maybe_authenticate_colab()
    print(f"=== Lesson 07.1 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        result = execute_query_guarded(
            raw_sql,
            cfg,
            max_bytes_billed=cfg.max_bytes_billed,
        )
        rows = [dict(r) for r in result] if result is not None else []
        print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "create_demo_logistics_geo_hubs_view":
            record_resource(
                "bq_view",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_logistics_geo_hubs",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.1", "scope": "demo"},
            )

    app_result = execute_query_guarded(
        COLAB_DATA_APP_QUERY,
        cfg,
        params={"carrier": carrier},
        max_bytes_billed=cfg.max_bytes_billed,
        readonly_only=True,
    )
    app_rows = [dict(r) for r in app_result] if app_result is not None else []
    print(f"\nColab Data App parameterized query (@carrier={carrier!r}): {len(app_rows)} row(s)")
    for row in app_rows[:5]:
        print(" ", row)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        return run_print_plan(BqAiConfig.from_env(), args.carrier)
    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        return run_dry_run(cfg, args.carrier)
    return run_live(cfg, args.carrier)


if __name__ == "__main__":
    raise SystemExit(main())
