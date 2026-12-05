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
"""Lesson 05.2 Demo: TimesFM 3.0 Single- & Multi-Series Multivariate Forecasting.

Supports:
  --print-plan   Offline SQL rendering, guardrail checks, and FinOps summary (no credentials).
  --sql-dry-run  Live BigQuery dry-run byte estimation ($0 billed).
  (default)      Guarded live execution (`maximum_bytes_billed >= 50 MiB`) with GA
                 `ARIMA_PLUS_XREG` fallback if Preview `TimesFM 3.0` is quota-restricted.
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
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "timesfm_3_0_single_substation",
        """
WITH single_series_grid AS (
  SELECT
    ts,
    load_mw,
    solar_mw,
    wind_mw,
    temp_c,
    CAST(IF(EXTRACT(HOUR FROM ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
  WHERE substation_id = 'SUB-NORTH-01'
  UNION ALL
  SELECT
    f_ts AS ts,
    CAST(NULL AS FLOAT64) AS load_mw,
    CAST(NULL AS FLOAT64) AS solar_mw,
    CAST(NULL AS FLOAT64) AS wind_mw,
    ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c,
    CAST(IF(EXTRACT(HOUR FROM f_ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
  FROM UNNEST(
    GENERATE_TIMESTAMP_ARRAY(
      TIMESTAMP('2026-01-06 00:00:00+00'),
      TIMESTAMP('2026-01-06 11:00:00+00'),
      INTERVAL 1 HOUR
    )
  ) AS f_ts
)
SELECT
  ts,
  ROUND(load_mw.value, 2) AS forecast_load_mw,
  ROUND(load_mw.prediction_interval_lower_bound, 2) AS load_lower_90,
  ROUND(load_mw.prediction_interval_upper_bound, 2) AS load_upper_90,
  ROUND(solar_mw.value, 2) AS forecast_solar_mw,
  time_series_type,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM single_series_grid),
  model => 'TimesFM 3.0',
  timestamp_col => 'ts',
  target_cols => ['load_mw', 'solar_mw'],
  past_covariate_cols => ['wind_mw'],
  future_covariate_cols => ['temp_c', 'is_peak_hour'],
  horizon => 12,
  confidence_level => 0.90
)
ORDER BY ts
""".strip(),
    ),
    (
        "timesfm_3_0_multi_substation",
        """
WITH multi_substation_grid AS (
  SELECT
    substation_id,
    ts,
    load_mw,
    solar_mw,
    wind_mw,
    temp_c,
    CAST(IF(EXTRACT(HOUR FROM ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
  UNION ALL
  SELECT
    s.substation_id,
    f_ts AS ts,
    CAST(NULL AS FLOAT64) AS load_mw,
    CAST(NULL AS FLOAT64) AS solar_mw,
    CAST(NULL AS FLOAT64) AS wind_mw,
    ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c,
    CAST(IF(EXTRACT(HOUR FROM f_ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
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
SELECT
  substation_id,
  ts,
  ROUND(load_mw.value, 2) AS forecast_load_mw,
  ROUND(solar_mw.value, 2) AS forecast_solar_mw,
  time_series_type,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM multi_substation_grid),
  model => 'TimesFM 3.0',
  timestamp_col => 'ts',
  target_cols => ['load_mw', 'solar_mw'],
  past_covariate_cols => ['wind_mw'],
  future_covariate_cols => ['temp_c', 'is_peak_hour'],
  id_cols => ['substation_id'],
  horizon => 12,
  confidence_level => 0.90
)
ORDER BY substation_id, ts
""".strip(),
    ),
    (
        "timesfm_3_0_daily_retail_generate_date_array",
        """
WITH retail_unified AS (
  SELECT
    category_name,
    sale_date,
    total_sales_usd,
    CAST(total_bottles AS FLOAT64) AS total_bottles,
    CAST(IF(EXTRACT(DAYOFWEEK FROM sale_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  WHERE sale_date <= DATE('2024-05-31')
  UNION ALL
  SELECT
    c.category_name,
    f_date AS sale_date,
    CAST(NULL AS FLOAT64) AS total_sales_usd,
    CAST(NULL AS FLOAT64) AS total_bottles,
    CAST(IF(EXTRACT(DAYOFWEEK FROM f_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend
  FROM (
    SELECT DISTINCT category_name
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  ) AS c
  CROSS JOIN UNNEST(
    GENERATE_DATE_ARRAY(DATE('2024-06-01'), DATE('2024-06-14'), INTERVAL 1 DAY)
  ) AS f_date
)
SELECT
  category_name,
  sale_date,
  ROUND(total_sales_usd.value, 2) AS forecast_sales_usd,
  ROUND(total_bottles.value, 1) AS forecast_bottles,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM retail_unified),
  model => 'TimesFM 3.0',
  timestamp_col => 'sale_date',
  target_cols => ['total_sales_usd', 'total_bottles'],
  future_covariate_cols => ['is_weekend'],
  id_cols => ['category_name'],
  horizon => 14,
  confidence_level => 0.90
)
ORDER BY category_name, sale_date
LIMIT 28
""".strip(),
    ),
)

GA_XREG_FALLBACK_TRAIN = """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_2_xreg_fallback`
OPTIONS (
  model_type = 'ARIMA_PLUS_XREG',
  time_series_timestamp_col = 'ts',
  time_series_data_col = 'load_mw',
  time_series_id_col = 'substation_id',
  auto_arima_max_order = 2
) AS
SELECT
  ts,
  substation_id,
  load_mw,
  temp_c,
  CAST(IF(EXTRACT(HOUR FROM ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
""".strip()

GA_XREG_FALLBACK_FORECAST = """
SELECT
  substation_id,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_load_mw,
  ROUND(prediction_interval_lower_bound, 2) AS lower_90,
  ROUND(prediction_interval_upper_bound, 2) AS upper_90
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_2_xreg_fallback`,
  STRUCT(12 AS horizon, 0.90 AS confidence_level),
  (
    SELECT
      s.substation_id,
      f_ts AS ts,
      ROUND(18.0 + 7.0 * SIN(2.0 * ACOS(-1) * (EXTRACT(HOUR FROM f_ts) - 8) / 24.0), 2) AS temp_c,
      CAST(IF(EXTRACT(HOUR FROM f_ts) BETWEEN 9 AND 19, 1, 0) AS FLOAT64) AS is_peak_hour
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
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 05.2 Demo: TimesFM 3.0 Multivariate Forecasting."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 05.2 Demo Plan (TimesFM 3.0 Multivariate Offline Render) ===")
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
    print(f"=== Lesson 05.2 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        est = dry_run_query(raw_sql, cfg)
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
        )
    return 0


BQML_MIN_BYTES_BILLED: int = 1_073_741_824  # 1 GiB cap covers BQML's ~508 MiB internal floor


def run_live(cfg: BqAiConfig) -> int:
    bqml_cap = max(cfg.max_bytes_billed, BQML_MIN_BYTES_BILLED)
    print(f"=== Lesson 05.2 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    fallback_ran = False
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        try:
            rows = [
                dict(r)
                for r in execute_query_guarded(raw_sql, cfg, max_bytes_billed=bqml_cap)
            ]
            print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
            for row in rows[:5]:
                print(" ", row)
        except Exception as exc:
            print(f"[Preview notice] Step {idx} ({step_name}): {type(exc).__name__}: {exc}")
            if not fallback_ran:
                fallback_ran = True
                print("Running GA ARIMA_PLUS_XREG multivariate fallback...")
                execute_query_guarded(
                    GA_XREG_FALLBACK_TRAIN, cfg, max_bytes_billed=bqml_cap
                )
                record_resource(
                    "bq_model",
                    f"{cfg.project_id}.{cfg.bq_dataset}.demo_05_2_xreg_fallback",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "05.2", "fallback": "ARIMA_PLUS_XREG"},
                )
                fb_rows = [
                    dict(r)
                    for r in execute_query_guarded(
                        GA_XREG_FALLBACK_FORECAST, cfg, max_bytes_billed=bqml_cap
                    )
                ]
                print(f"GA ARIMA_PLUS_XREG fallback returned {len(fb_rows)} row(s):")
                for row in fb_rows[:5]:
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
