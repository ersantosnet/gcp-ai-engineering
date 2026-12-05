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
"""Lesson 05.1 Solution: Bottle-Volume TimesFM Forecast, WAPE Backtest & High-Precision Alerts.

Supports:
  --print-plan   Render SQL and validate guardrails offline (no GCP credentials required).
  --sql-dry-run  Run free live BigQuery dry-run byte estimation ($0 billed).
  (default)      Execute live with `maximum_bytes_billed >= 50 MiB` and GA `ARIMA_PLUS` fallback.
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
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_timesfm_exercise_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps for 7-day bottle demand forecasting, WAPE backtest, and 0.99 alerting."""
    _ = cfg
    return [
        (
            "solution_bottles_forecast",
            """
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 1) AS forecast_bottles,
  ROUND(prediction_interval_lower_bound, 1) AS lower_90_bottles,
  ROUND(prediction_interval_upper_bound, 1) AS upper_90_bottles,
  ai_forecast_status
FROM AI.FORECAST(
  (
    SELECT sale_date, category_name, CAST(total_bottles AS FLOAT64) AS total_bottles
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    WHERE sale_date <= DATE('2024-06-15')
  ),
  data_col => 'total_bottles',
  timestamp_col => 'sale_date',
  model => 'TimesFM 2.5',
  id_cols => ['category_name'],
  horizon => 7,
  confidence_level => 0.90,
  context_window => 128
)
ORDER BY category_name, forecast_timestamp
""".strip(),
        ),
        (
            "solution_bottles_wape_backtest",
            """
WITH fc AS (
  SELECT
    category_name,
    DATE(forecast_timestamp) AS sale_date,
    forecast_value
  FROM AI.FORECAST(
    (
      SELECT sale_date, category_name, CAST(total_bottles AS FLOAT64) AS total_bottles
      FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
      WHERE sale_date <= DATE('2024-06-15')
    ),
    data_col => 'total_bottles',
    timestamp_col => 'sale_date',
    model => 'TimesFM 2.5',
    id_cols => ['category_name'],
    horizon => 7,
    confidence_level => 0.90,
    context_window => 128
  )
),
actuals AS (
  SELECT sale_date, category_name, CAST(total_bottles AS FLOAT64) AS actual_bottles
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  WHERE sale_date > DATE('2024-06-15') AND sale_date <= DATE('2024-06-22')
)
SELECT
  fc.category_name,
  COUNT(*) AS evaluated_days,
  ROUND(
    SAFE_DIVIDE(SUM(ABS(actuals.actual_bottles - fc.forecast_value)), SUM(ABS(actuals.actual_bottles))),
    4
  ) AS wape
FROM fc
JOIN actuals
  USING (category_name, sale_date)
GROUP BY fc.category_name
ORDER BY wape ASC
""".strip(),
        ),
        (
            "solution_grid_anomalies_99",
            """
SELECT
  substation_id,
  time_series_timestamp,
  ROUND(time_series_data, 2) AS observed_load_mw,
  ROUND(lower_bound, 2) AS expected_lower_mw,
  ROUND(upper_bound, 2) AS expected_upper_mw,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_probability
FROM AI.DETECT_ANOMALIES(
  (
    SELECT ts, substation_id, load_mw
    FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    WHERE ts < TIMESTAMP('2026-01-03 00:00:00+00')
  ),
  (
    SELECT ts, substation_id, load_mw
    FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    WHERE ts >= TIMESTAMP('2026-01-03 00:00:00+00')
  ),
  data_col => 'load_mw',
  timestamp_col => 'ts',
  model => 'TimesFM 3.0',
  id_cols => ['substation_id'],
  anomaly_prob_threshold => 0.99
)
WHERE is_anomaly = TRUE
ORDER BY anomaly_probability DESC, time_series_timestamp
""".strip(),
        ),
    ]


SOLUTION_GA_FALLBACK_TRAIN = """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_1_arima_fallback`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_bottles',
  time_series_id_col = 'category_name',
  holiday_region = 'US',
  forecast_limit_lower_bound = 0,
  auto_arima_max_order = 2,
  data_frequency = 'DAILY'
) AS
SELECT sale_date, category_name, CAST(total_bottles AS FLOAT64) AS total_bottles
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-06-15')
""".strip()

SOLUTION_GA_FALLBACK_FORECAST = """
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 1) AS forecast_bottles
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_1_arima_fallback`,
  STRUCT(7 AS horizon, 0.90 AS confidence_level)
)
ORDER BY category_name, forecast_timestamp
LIMIT 28
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 05.1 Reference Solution.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        steps = build_timesfm_exercise_steps(cfg)
        assert len(steps) == 3
        print("=== Lesson 05.1 Solution Plan (Offline Render & Guardrail Audit) ===")
        for idx, (name, raw_sql) in enumerate(steps, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failed for {name}: {guard.errors}"
            print(f"\n--- Step {idx}: {name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_timesfm_exercise_steps(cfg)

    if args.sql_dry_run:
        print(f"=== Lesson 05.1 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (name, raw_sql) in enumerate(steps, start=1):
            est = dry_run_query(raw_sql, cfg)
            print(f"Step {idx} ({name}): bytes={est.total_bytes_processed:,} | est_usd=${est.estimated_usd:.6f}")
        return 0

    bqml_cap = max(cfg.max_bytes_billed, 1_073_741_824)  # 1 GiB cap covers BQML's ~508 MiB floor
    print(f"=== Lesson 05.1 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    for idx, (name, raw_sql) in enumerate(steps, start=1):
        try:
            rows = [
                dict(r)
                for r in execute_query_guarded(raw_sql, cfg, max_bytes_billed=bqml_cap)
            ]
            print(f"\nStep {idx} ({name}): returned {len(rows)} row(s)")
            if name == "solution_bottles_forecast":
                assert len(rows) > 0, "Expected non-empty bottle forecast rows."
            for row in rows[:5]:
                print(" ", row)
        except Exception as exc:
            if name == "solution_bottles_forecast":
                print(f"[Preview fallback -> GA ARIMA_PLUS] {type(exc).__name__}: {exc}")
                execute_query_guarded(
                    SOLUTION_GA_FALLBACK_TRAIN, cfg, max_bytes_billed=bqml_cap
                )
                record_resource(
                    "bq_model",
                    f"{cfg.project_id}.{cfg.bq_dataset}.solution_05_1_arima_fallback",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "05.1", "scope": "solution"},
                )
                fb_rows = [
                    dict(r)
                    for r in execute_query_guarded(
                        SOLUTION_GA_FALLBACK_FORECAST, cfg, max_bytes_billed=bqml_cap
                    )
                ]
                assert len(fb_rows) > 0
                print(f"GA ARIMA_PLUS fallback returned {len(fb_rows)} row(s).")
            else:
                print(f"[Preview notice] Step {idx} ({name}) skipped: {type(exc).__name__}: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
