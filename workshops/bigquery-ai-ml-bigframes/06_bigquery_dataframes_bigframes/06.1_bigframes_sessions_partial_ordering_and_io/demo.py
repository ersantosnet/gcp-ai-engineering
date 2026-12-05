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
"""Lesson 06.1 Demo: BigFrames Sessions, Partial Ordering & Lazy Warehouse I/O.

Supports:
  --print-plan   Offline BigQueryOptions check, SQL render, and guardrail audit (no credentials).
  --sql-dry-run  Live BigQuery dry-run byte estimation ($0 billed).
  (default)      Live BigFrames `2.54.0` session with `ordering_mode="partial"`,
                 `repr_mode="deferred"`, `.sql` inspection, and bounded `.peek(10)`.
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
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    render_sql_template,
)

DEMO_SQL_BASELINE: tuple[tuple[str, str], ...] = (
    (
        "citibike_daily_rider_summary",
        """
SELECT
  rider_type,
  COUNT(*) AS active_days,
  SUM(trip_count) AS total_trips,
  ROUND(AVG(avg_trip_minutes), 2) AS mean_trip_minutes
FROM `${PROJECT_ID}.${BQ_DATASET}.v_citibike_daily_trips`
WHERE rider_type IS NOT NULL
GROUP BY rider_type
ORDER BY total_trips DESC
""".strip(),
    ),
    (
        "telecom_plan_tier_summary",
        """
SELECT
  plan_tier,
  COUNT(*) AS subscribers,
  ROUND(AVG(dropped_call_rate), 4) AS avg_dropped_call_rate,
  ROUND(AVG(monthly_charges_usd), 2) AS avg_monthly_charges_usd,
  ROUND(AVG(CAST(churned AS FLOAT64)), 4) AS churn_rate
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
GROUP BY plan_tier
ORDER BY churn_rate DESC
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 06.1 Demo: BigFrames Sessions, Partial Ordering & I/O."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    import bigframes
    from bigframes import BigQueryOptions

    opts = BigQueryOptions(
        project=cfg.project_id if cfg.is_valid_project else "my-project-id",
        location=cfg.bq_location,
        ordering_mode="partial",
    )
    print(f"=== Lesson 06.1 Demo Plan (bigframes=={bigframes.__version__} Offline Audit) ===")
    print(
        f"BigQueryOptions verified (top-level import) | location={opts.location} | "
        f"ordering_mode={opts.ordering_mode} | repr_mode='deferred' | "
        f"billing_cap={cfg.max_bytes_billed:,} B"
    )
    for idx, (step_name, raw_sql) in enumerate(DEMO_SQL_BASELINE, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location, readonly_only=True)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Baseline Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)
    finops = estimate_workload_cost(bytes_scanned=20_971_520, tables_referenced=2)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 06.1 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_SQL_BASELINE, start=1):
        est = dry_run_query(raw_sql, cfg, readonly_only=True)
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
        )
    return 0


def run_live(cfg: BqAiConfig) -> int:
    import bigframes
    import bigframes.pandas as bpd
    from bigframes import BigQueryOptions

    print(f"=== Lesson 06.1 Live BigFrames Run · project={mask_identifier(cfg.project_id)} ===")
    bpd.options.display.repr_mode = "deferred"
    opts = BigQueryOptions(
        project=cfg.project_id,
        location=cfg.bq_location,
        ordering_mode="partial",
    )
    session = bigframes.connect(opts)
    try:
        # 1. Read urban mobility summary lazily in partial ordering mode
        trips = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.v_citibike_daily_trips")
        rider_summary = (
            trips[trips["rider_type"].notna()]
            .groupby("rider_type", as_index=False)
            .agg(
                active_days=("trip_date", "count"),
                total_trips=("trip_count", "sum"),
                mean_trip_minutes=("avg_trip_minutes", "mean"),
            )
        )
        print("\nCompiled BigFrames SQL (partial ordering, first 400 chars):")
        print(rider_summary.sql[:400])
        print("\nArrow-backed dtypes:")
        print(rider_summary.dtypes)
        print("\nBounded .peek(10) urban mobility summary:")
        print(rider_summary.peek(n=10))

        # 2. Telecom churn tier aggregation persisted to a demo_ table
        telecom = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.telecom_churn_events")
        tier_df = telecom.groupby("plan_tier", as_index=False).agg(
            subscribers=("subscriber_id", "count"),
            avg_dropped_call_rate=("dropped_call_rate", "mean"),
            avg_monthly_charges_usd=("monthly_charges_usd", "mean"),
            churn_rate=("churned", "mean"),
        )
        dest_table = f"{cfg.project_id}.{cfg.bq_dataset}.demo_06_1_plan_summary"
        tier_df.to_gbq(dest_table, if_exists="replace")
        record_resource(
            "bq_table",
            dest_table,
            owner_tag=cfg.owner_tag,
            metadata={"lesson": "06.1", "scope": "demo"},
        )
        print("\nBounded .peek(10) telecom plan-tier summary:")
        print(tier_df.peek(n=10))
    finally:
        session.close()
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
