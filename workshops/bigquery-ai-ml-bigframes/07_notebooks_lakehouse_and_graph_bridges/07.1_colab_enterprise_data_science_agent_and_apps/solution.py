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
"""Lesson 07.1 Solution: Geospatial Hub Clustering & Parameterized Data App Query.

Uses `solution_` prefixed BigQuery views so concurrent runs never collide with `demo_`.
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
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_geospatial_app_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated geospatial SQL steps for hub proximity bands and CitiBike DBSCAN."""
    del cfg
    return [
        (
            "create_solution_logistics_geo_clusters",
            """
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.solution_logistics_geo_clusters` AS
SELECT
  shipment_id,
  origin_hub,
  dest_hub,
  carrier,
  transit_hours,
  delay_flag,
  ST_GEOGPOINT(origin_lon, origin_lat) AS origin_geog,
  ROUND(
    ST_DISTANCE(
      ST_GEOGPOINT(origin_lon, origin_lat),
      ST_GEOGPOINT(-87.9073, 41.9742)
    ) / 1000.0,
    1
  ) AS distance_to_ord_km
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
""".strip(),
        ),
        (
            "summarize_corridor_bands",
            """
SELECT
  carrier,
  IF(distance_to_ord_km <= 1200.0, 'midwest_core', 'long_haul') AS corridor_band,
  COUNT(*) AS shipment_count,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
  ROUND(100.0 * AVG(CAST(delay_flag AS FLOAT64)), 2) AS delay_rate_pct
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_logistics_geo_clusters`
GROUP BY carrier, corridor_band
ORDER BY delay_rate_pct DESC, shipment_count DESC
LIMIT 10
""".strip(),
        ),
        (
            "cluster_midtown_citibike_stations",
            """
WITH midtown_stations AS (
  SELECT
    station_id,
    capacity,
    ST_GEOGPOINT(longitude, latitude) AS station_geog,
    ROUND(
      ST_DISTANCE(
        ST_GEOGPOINT(longitude, latitude),
        ST_GEOGPOINT(-73.9855, 40.7580)
      ),
      1
    ) AS meters_from_times_square
  FROM `bigquery-public-data.new_york_citibike.citibike_stations`
  WHERE is_installed = TRUE
    AND capacity > 0
    AND ST_DWITHIN(
      ST_GEOGPOINT(longitude, latitude),
      ST_GEOGPOINT(-73.9855, 40.7580),
      3000.0
    )
),
clustered AS (
  SELECT
    station_id,
    capacity,
    meters_from_times_square,
    ST_CLUSTERDBSCAN(station_geog, 450.0, 4) OVER () AS geo_cluster_id
  FROM midtown_stations
)
SELECT
  COALESCE(CAST(geo_cluster_id AS STRING), 'unclustered') AS cluster_label,
  COUNT(*) AS station_count,
  SUM(capacity) AS total_docks,
  ROUND(AVG(meters_from_times_square), 1) AS avg_distance_m
FROM clustered
GROUP BY cluster_label
ORDER BY station_count DESC
LIMIT 10
""".strip(),
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 07.1 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        assert is_colab_enterprise({"VERTEX_PRODUCT": "COLAB_ENTERPRISE"}) is True
        assert maybe_authenticate_colab({"VERTEX_PRODUCT": "COLAB_ENTERPRISE"}) is False
        print("=== Lesson 07.1 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_geospatial_app_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_geospatial_app_steps(cfg)
    if args.sql_dry_run:
        from google.api_core.exceptions import NotFound

        print(f"=== Lesson 07.1 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(steps, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
            except NotFound:
                if idx > 1 and "solution_logistics_geo_clusters" in raw_sql:
                    print(
                        f"Step {idx} ({step_name}): skipped dry-run "
                        "(404 NotFound — depends on script-scoped view "
                        "`solution_logistics_geo_clusters` declared in Step 1)."
                    )
                    continue
                raise
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    maybe_authenticate_colab()
    print(f"=== Lesson 07.1 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    cluster_rows: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "create_solution_logistics_geo_clusters":
            record_resource(
                "bq_view",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_logistics_geo_clusters",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.1", "scope": "solution"},
            )
        elif step_name == "cluster_midtown_citibike_stations":
            cluster_rows = rows

    assert len(cluster_rows) >= 1, "Expected at least one Midtown CitiBike station cluster."
    print(f"Solution verified across {len(cluster_rows)} Midtown geospatial cluster(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
