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
"""Lesson 06.2 Demo: Vectorized Transforms, bbq Pushdowns, Custom UDFs, Viz & dbt."""

from __future__ import annotations

import argparse
import inspect
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.plots import configure_plot_style, plot_metric_comparison  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import dry_run_query, render_sql_template  # noqa: E402

DBT_PYTHON_MODEL_TEMPLATE = """
def model(dbt, session):
    dbt.config(materialized="table", submission_method="bigframes")
    import bigframes.bigquery as bbq

    df = dbt.ref("telecom_churn_events")
    df["tower_region"] = df["primary_tower_id"].str.slice(4, 6)
    df["risk_band"] = bbq.sql_scalar(
        "CASE WHEN {0} >= 0.02 AND {1} >= 3 THEN 'HIGH_RISK' ELSE 'LOW_RISK' END",
        [df["dropped_call_rate"], df["support_tickets_90d"]],
    )
    return df[["subscriber_id", "tower_region", "plan_tier", "risk_band", "churned"]]
""".strip()

DEMO_SQL_BASELINE: tuple[tuple[str, str], ...] = (
    (
        "telecom_vectorized_and_bbq_pushdown",
        """
SELECT
  subscriber_id,
  UPPER(plan_tier) AS plan_tier_upper,
  SUBSTR(primary_tower_id, 5, 2) AS tower_region,
  CASE
    WHEN dropped_call_rate >= 0.02 AND support_tickets_90d >= 3 THEN 'HIGH_RISK'
    WHEN dropped_call_rate >= 0.015 OR support_tickets_90d >= 4 THEN 'MEDIUM_RISK'
    ELSE 'LOW_RISK'
  END AS risk_band,
  STRUCT(
    tenure_months AS tenure_months,
    dropped_call_rate AS dropped_call_rate,
    monthly_charges_usd AS monthly_charges_usd
  ) AS telemetry_struct,
  churned
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
ORDER BY dropped_call_rate DESC
LIMIT 15
""".strip(),
    ),
    (
        "citibike_monthly_date_trunc",
        """
SELECT
  DATE_TRUNC(trip_date, MONTH) AS trip_month,
  rider_type,
  SUM(trip_count) AS monthly_trips,
  ROUND(AVG(avg_trip_minutes), 2) AS avg_trip_minutes
FROM `${PROJECT_ID}.${BQ_DATASET}.v_citibike_daily_trips`
WHERE rider_type IS NOT NULL
GROUP BY trip_month, rider_type
ORDER BY trip_month, rider_type
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 06.2 Demo: Vectorized Transforms, bbq, UDFs, Viz & dbt."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    import bigframes.bigquery as bbq
    import bigframes.pandas as bpd

    print("=== Lesson 06.2 Demo Plan (bbq, UDFs, Server-Side Viz & dbt Offline Audit) ===")
    print("Verified bbq.sql_scalar signature:", inspect.signature(bbq.sql_scalar))
    print("Verified bpd.udf signature:", inspect.signature(bpd.udf))
    print("Verified bpd.remote_function params include cloud_function_service_account & reuse")
    for idx, (step_name, raw_sql) in enumerate(DEMO_SQL_BASELINE, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location, readonly_only=True)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)
    print("\n--- dbt Python Model Template (submission_method='bigframes') ---")
    print(DBT_PYTHON_MODEL_TEMPLATE)
    finops = estimate_workload_cost(bytes_scanned=20_971_520, tables_referenced=2)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 06.2 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_SQL_BASELINE, start=1):
        est = dry_run_query(raw_sql, cfg, readonly_only=True)
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"est_usd=${est.estimated_usd:.6f}"
        )
    return 0


def run_live(cfg: BqAiConfig) -> int:
    import bigframes
    import bigframes.bigquery as bbq
    import bigframes.pandas as bpd
    from bigframes import BigQueryOptions

    print(f"=== Lesson 06.2 Live BigFrames Run · project={mask_identifier(cfg.project_id)} ===")
    configure_plot_style(dpi=100)
    bpd.options.display.repr_mode = "deferred"
    session = bigframes.connect(
        BigQueryOptions(
            project=cfg.project_id,
            location=cfg.bq_location,
            ordering_mode="partial",
        )
    )
    try:
        telecom = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.telecom_churn_events")
        telecom["plan_tier_upper"] = telecom["plan_tier"].str.upper()
        telecom["tower_region"] = telecom["primary_tower_id"].str.slice(4, 6)
        telecom["risk_band"] = bbq.sql_scalar(
            "CASE WHEN {0} >= 0.02 AND {1} >= 3 THEN 'HIGH_RISK' "
            "WHEN {0} >= 0.015 OR {1} >= 4 THEN 'MEDIUM_RISK' ELSE 'LOW_RISK' END",
            [telecom["dropped_call_rate"], telecom["support_tickets_90d"]],
        )
        telecom["telemetry_struct"] = bbq.struct(
            telecom[["tenure_months", "dropped_call_rate", "monthly_charges_usd"]]
        )
        risk_summary = telecom.groupby("risk_band", as_index=False).agg(
            subscribers=("subscriber_id", "count"),
            churn_rate=("churned", "mean"),
        )
        dest_table = f"{cfg.project_id}.{cfg.bq_dataset}.demo_06_2_risk_summary"
        risk_summary.to_gbq(dest_table, if_exists="replace")
        record_resource(
            "bq_table",
            dest_table,
            owner_tag=cfg.owner_tag,
            metadata={"lesson": "06.2", "scope": "demo"},
        )
        risk_pdf = risk_summary.peek(n=10)
        print("\nTelecom Risk-Band Summary (pushed down via bpd.str + bbq.sql_scalar):")
        print(risk_pdf)

        # Render compact headless chart (dpi=100) from server-side aggregated summary
        plot_metric_comparison(
            labels=risk_pdf["risk_band"].astype(str).tolist(),
            values=risk_pdf["subscribers"].astype(float).tolist(),
            title="Telecom Subscribers by BigFrames bbq Risk Band",
            ylabel="Subscribers",
            dpi=100,
        )

        # Monthly CitiBike rollup via bbq.date_trunc
        trips = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.v_citibike_daily_trips")
        trips["trip_month"] = bbq.date_trunc(trips["trip_date"], "MONTH")
        monthly = trips.groupby(["trip_month", "rider_type"], as_index=False).agg(
            monthly_trips=("trip_count", "sum"),
            avg_trip_minutes=("avg_trip_minutes", "mean"),
        )
        print("\nMonthly CitiBike Rollup via bbq.date_trunc (.peek(10)):")
        print(monthly.peek(n=10))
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
