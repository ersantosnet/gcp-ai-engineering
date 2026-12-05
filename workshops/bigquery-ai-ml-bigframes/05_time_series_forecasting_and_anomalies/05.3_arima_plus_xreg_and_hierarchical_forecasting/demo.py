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
"""Lesson 05.3 Demo: ARIMA_PLUS (Hierarchical, Holidays, Speed-Up) & ARIMA_PLUS_XREG."""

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
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "train_demo_hierarchical_arima",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_hierarchical_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  time_series_id_col = ['category_name'],
  hierarchical_time_series_cols = ['category_name'],
  holiday_region = 'US',
  forecast_limit_lower_bound = 0,
  auto_arima_max_order = 2,
  time_series_length_fraction = 0.75,
  min_time_series_length = 30
) AS
SELECT sale_date, category_name, total_sales_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-05-31')
""".strip(),
    ),
    (
        "forecast_hierarchical_rollup",
        """
SELECT
  IFNULL(category_name, 'ALL_CATEGORIES_RECONCILED') AS hierarchy_level,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd,
  ROUND(prediction_interval_lower_bound, 2) AS lower_95_usd,
  ROUND(prediction_interval_upper_bound, 2) AS upper_95_usd
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_hierarchical_arima`,
  STRUCT(14 AS horizon, 0.95 AS confidence_level)
)
ORDER BY forecast_timestamp, hierarchy_level
LIMIT 25
""".strip(),
    ),
    (
        "evaluate_arima_orders_and_aic",
        """
SELECT
  IFNULL(category_name, 'ALL_CATEGORIES_RECONCILED') AS hierarchy_level,
  non_seasonal_p,
  non_seasonal_d,
  non_seasonal_q,
  ROUND(AIC, 2) AS aic,
  ROUND(variance, 2) AS variance
FROM ML.ARIMA_EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_hierarchical_arima`,
  STRUCT(FALSE AS show_all_candidate_models)
)
ORDER BY aic ASC
""".strip(),
    ),
    (
        "inspect_us_holiday_info",
        """
SELECT region, holiday_name, primary_date, preholiday_days, postholiday_days
FROM ML.HOLIDAY_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_hierarchical_arima`)
ORDER BY primary_date
LIMIT 15
""".strip(),
    ),
    (
        "train_demo_grid_xreg",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_grid_xreg`
OPTIONS (
  model_type = 'ARIMA_PLUS_XREG',
  time_series_timestamp_col = 'ts',
  time_series_data_col = 'load_mw',
  time_series_id_col = 'substation_id',
  auto_arima_max_order = 2
) AS
SELECT ts, substation_id, load_mw, temp_c, solar_mw, wind_mw
FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
""".strip(),
    ),
    (
        "inspect_xreg_coefficients",
        """
SELECT
  substation_id,
  ar_coefficients,
  ma_coefficients,
  ROUND(intercept_or_drift, 4) AS intercept_or_drift,
  processed_input,
  weight
FROM ML.ARIMA_COEFFICIENTS(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_grid_xreg`)
ORDER BY substation_id, processed_input
""".strip(),
    ),
    (
        "forecast_grid_xreg_12h",
        """
SELECT
  substation_id,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_load_mw,
  ROUND(prediction_interval_lower_bound, 2) AS lower_90_mw,
  ROUND(prediction_interval_upper_bound, 2) AS upper_90_mw
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_3_grid_xreg`,
  STRUCT(12 AS horizon, 0.90 AS confidence_level),
  (
    SELECT
      s.substation_id,
      f_ts AS ts,
      ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c,
      ROUND(
        IF(
          EXTRACT(HOUR FROM f_ts) BETWEEN 6 AND 18,
          32.0 * SIN(ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 6) / 12.0),
          0.0
        ),
        2
      ) AS solar_mw,
      ROUND(14.0 + 5.0 * COS(EXTRACT(HOUR FROM f_ts) / 8.0), 2) AS wind_mw
    FROM (
      SELECT DISTINCT substation_id
      FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    ) AS s
    CROSS JOIN UNNEST(
      GENERATE_TIMESTAMP_ARRAY(
        TIMESTAMP('2026-01-06 00:00:00+00'),
        TIMESTAMP('2026-01-06 11:00:00+00'),
        INTERVAL 1 HOUR
      )
    ) AS f_ts
  )
)
ORDER BY substation_id, forecast_timestamp
""".strip(),
    ),
)

MODEL_BY_STEP: dict[str, str] = {
    "train_demo_hierarchical_arima": "demo_05_3_hierarchical_arima",
    "train_demo_grid_xreg": "demo_05_3_grid_xreg",
}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 05.3 Demo: ARIMA_PLUS & ARIMA_PLUS_XREG Hierarchical Forecasting."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 05.3 Demo Plan (ARIMA_PLUS & ARIMA_PLUS_XREG Offline Render) ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)
    finops = estimate_workload_cost(bytes_scanned=20_971_520, tables_referenced=2)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 05.3 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        try:
            est = dry_run_query(raw_sql, cfg)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        except Exception as exc:
            print(f"Step {idx} ({step_name}) dry-run note (DDL dependency): {type(exc).__name__}")
    return 0


BQML_MIN_BYTES_BILLED: int = 1_073_741_824  # 1 GiB cap covers BQML's ~508 MiB internal floor


def run_live(cfg: BqAiConfig) -> int:
    bqml_cap = max(cfg.max_bytes_billed, BQML_MIN_BYTES_BILLED)
    print(f"=== Lesson 05.3 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        result = execute_query_guarded(raw_sql, cfg, max_bytes_billed=bqml_cap)
        if step_name in MODEL_BY_STEP:
            model_name = MODEL_BY_STEP[step_name]
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.{model_name}",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "05.3", "scope": "demo"},
            )
        rows = [dict(r) for r in result] if result is not None else []
        print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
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
