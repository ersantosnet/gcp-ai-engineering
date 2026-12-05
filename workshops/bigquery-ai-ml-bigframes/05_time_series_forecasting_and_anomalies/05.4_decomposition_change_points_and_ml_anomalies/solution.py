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
"""Lesson 05.4 Solution: Change Points, Decomposition & Retail Demand Anomalies."""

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
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_diagnostics_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps for verified change-point detection, decomposition, and anomaly scoring."""
    _ = cfg
    return [
        (
            "solution_change_points_sales",
            """
SELECT *
FROM ML.DETECT_CHANGE_POINTS(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`,
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  id_cols => ['category_name']
)
ORDER BY category_name, begin_timestamp
LIMIT 25
""".strip(),
        ),
        (
            "train_solution_sales_arima",
            """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_4_sales_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  time_series_id_col = 'category_name',
  holiday_region = 'US',
  auto_arima_max_order = 2,
  decompose_time_series = TRUE
) AS
SELECT sale_date, category_name, total_sales_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
""".strip(),
        ),
        (
            "explain_solution_sales_forecast",
            """
SELECT
  category_name,
  time_series_timestamp,
  time_series_type,
  ROUND(time_series_data, 2) AS sales_usd,
  ROUND(trend, 2) AS trend_component,
  ROUND(seasonal_period_weekly, 2) AS weekly_seasonality,
  ROUND(holiday_effect, 2) AS holiday_lift,
  ROUND(spikes_and_dips, 2) AS spikes_and_dips,
  ROUND(step_changes, 2) AS step_changes
FROM ML.EXPLAIN_FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_4_sales_arima`,
  STRUCT(14 AS horizon, 0.95 AS confidence_level)
)
WHERE category_name = 'AMERICAN VODKAS'
ORDER BY time_series_timestamp DESC
LIMIT 20
""".strip(),
        ),
        (
            "detect_solution_sales_anomalies",
            """
SELECT
  category_name,
  sale_date,
  ROUND(total_sales_usd, 2) AS actual_sales_usd,
  ROUND(lower_bound, 2) AS expected_lower_usd,
  ROUND(upper_bound, 2) AS expected_upper_usd,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_probability
FROM ML.DETECT_ANOMALIES(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_4_sales_arima`,
  STRUCT(0.98 AS anomaly_prob_threshold)
)
WHERE is_anomaly = TRUE
ORDER BY anomaly_probability DESC, sale_date
LIMIT 15
""".strip(),
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 05.4 Reference Solution.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        steps = build_diagnostics_steps(cfg)
        assert len(steps) == 4
        print("=== Lesson 05.4 Solution Plan ===")
        for idx, (name, raw_sql) in enumerate(steps, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {name}: {guard.errors}"
            if name == "solution_change_points_sales":
                assert "data_col =>" in rendered and "timestamp_col =>" in rendered
            print(f"\n--- Step {idx}: {name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_diagnostics_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 05.4 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (name, raw_sql) in enumerate(steps, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
                print(f"Step {idx} ({name}): bytes={est.total_bytes_processed:,} | est_usd=${est.estimated_usd:.6f}")
            except Exception as exc:
                print(f"Step {idx} ({name}) dry-run note (DDL dependency): {type(exc).__name__}")
        return 0

    bqml_cap = max(cfg.max_bytes_billed, 1_073_741_824)  # 1 GiB cap covers BQML's ~508 MiB floor
    print(f"=== Lesson 05.4 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    for idx, (name, raw_sql) in enumerate(steps, start=1):
        result = execute_query_guarded(raw_sql, cfg, max_bytes_billed=bqml_cap)
        if name == "train_solution_sales_arima":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_05_4_sales_arima",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "05.4", "scope": "solution"},
            )
        rows = [dict(r) for r in result] if result is not None else []
        print(f"\nStep {idx} ({name}): returned {len(rows)} row(s)")
        if name == "explain_solution_sales_forecast":
            assert len(rows) > 0
        for row in rows[:5]:
            print(" ", row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
