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
"""Lesson 05.1 Demo: Zero-Shot TimesFM Univariate Forecasting & Anomaly Detection.

Supports:
  --print-plan   Offline SQL rendering, guardrail verification, and FinOps plan (no credentials).
  --sql-dry-run  Live BigQuery dry-run byte and cost estimation ($0 billed).
  (default)      Guarded live BigQuery execution (`maximum_bytes_billed >= 50 MiB`), with clean
                 GA `ARIMA_PLUS` fallback if Preview `TimesFM` quota/allowlist restricts execution.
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
        "timesfm_2_5_category_forecast",
        """
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd,
  ROUND(prediction_interval_lower_bound, 2) AS lower_95_usd,
  ROUND(prediction_interval_upper_bound, 2) AS upper_95_usd,
  confidence_level,
  ai_forecast_status
FROM AI.FORECAST(
  (
    SELECT sale_date, category_name, total_sales_usd
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    WHERE sale_date <= DATE('2024-05-31')
  ),
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  model => 'TimesFM 2.5',
  id_cols => ['category_name'],
  horizon => 14,
  confidence_level => 0.95,
  context_window => 256
)
ORDER BY category_name, forecast_timestamp
LIMIT 28
""".strip(),
    ),
    (
        "timesfm_2_5_chronological_evaluate",
        """
SELECT
  category_name,
  ROUND(mean_absolute_error, 2) AS mae_usd,
  ROUND(root_mean_squared_error, 2) AS rmse_usd,
  ROUND(mean_absolute_percentage_error, 4) AS mape,
  ROUND(symmetric_mean_absolute_percentage_error, 4) AS smape
FROM AI.EVALUATE(
  (
    SELECT sale_date, category_name, total_sales_usd
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    WHERE sale_date <= DATE('2024-05-31')
  ),
  (
    SELECT sale_date, category_name, total_sales_usd
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    WHERE sale_date > DATE('2024-05-31') AND sale_date <= DATE('2024-06-14')
  ),
  data_col => 'total_sales_usd',
  timestamp_col => 'sale_date',
  model => 'TimesFM 2.5',
  id_cols => ['category_name'],
  horizon => 14,
  context_window => 256
)
ORDER BY mae_usd ASC
""".strip(),
    ),
    (
        "timesfm_2_5_grid_anomalies",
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
  model => 'TimesFM 2.5',
  id_cols => ['substation_id'],
  anomaly_prob_threshold => 0.95
)
ORDER BY is_anomaly DESC, anomaly_probability DESC, time_series_timestamp
LIMIT 20
""".strip(),
    ),
)

GA_FALLBACK_TRAIN_SQL = """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_1_arima_fallback`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  time_series_id_col = 'category_name',
  holiday_region = 'US',
  forecast_limit_lower_bound = 0,
  auto_arima_max_order = 2,
  data_frequency = 'DAILY'
) AS
SELECT sale_date, category_name, total_sales_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-05-31')
""".strip()

GA_FALLBACK_FORECAST_SQL = """
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd,
  ROUND(prediction_interval_lower_bound, 2) AS lower_95_usd,
  ROUND(prediction_interval_upper_bound, 2) AS upper_95_usd
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_1_arima_fallback`,
  STRUCT(14 AS horizon, 0.95 AS confidence_level)
)
ORDER BY category_name, forecast_timestamp
LIMIT 28
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 05.1 Demo: Zero-Shot TimesFM Univariate Forecasting & Anomaly Detection."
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
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 05.1 Demo Plan (Offline Render & Guardrail Audit) ===")
    print(
        f"Project: {cfg.masked_project_id or 'my-project-id'} | "
        f"Dataset: {cfg.bq_dataset} ({cfg.bq_location}) | "
        f"Cap: {cfg.max_bytes_billed:,} B"
    )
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
    print(
        f"=== Lesson 05.1 SQL Dry-Run ($0 Billed) · project={mask_identifier(cfg.project_id)} ==="
    )
    total_bytes = 0
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        est = dry_run_query(raw_sql, cfg)
        total_bytes += est.total_bytes_processed
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
        )
    print(f"Total dry-run bytes across {len(DEMO_STEPS)} steps: {total_bytes:,}")
    return 0


BQML_MIN_BYTES_BILLED: int = 1_073_741_824  # 1 GiB cap covers BQML's ~508 MiB internal floor


def _run_ga_fallback(cfg: BqAiConfig, reason: Exception) -> None:
    bqml_cap = max(cfg.max_bytes_billed, BQML_MIN_BYTES_BILLED)
    print(f"[Preview fallback -> GA ARIMA_PLUS] TimesFM unavailable: {type(reason).__name__}: {reason}")
    execute_query_guarded(GA_FALLBACK_TRAIN_SQL, cfg, max_bytes_billed=bqml_cap)
    record_resource(
        "bq_model",
        f"{cfg.project_id}.{cfg.bq_dataset}.demo_05_1_arima_fallback",
        owner_tag=cfg.owner_tag,
        metadata={"lesson": "05.1", "fallback": "ARIMA_PLUS"},
    )
    rows = [
        dict(r)
        for r in execute_query_guarded(
            GA_FALLBACK_FORECAST_SQL, cfg, max_bytes_billed=bqml_cap
        )
    ]
    print(f"GA ARIMA_PLUS fallback returned {len(rows)} row(s):")
    for row in rows[:5]:
        print(" ", row)


def run_live(cfg: BqAiConfig) -> int:
    bqml_cap = max(cfg.max_bytes_billed, BQML_MIN_BYTES_BILLED)
    print(f"=== Lesson 05.1 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        try:
            result = execute_query_guarded(
                raw_sql,
                cfg,
                max_bytes_billed=bqml_cap,
            )
            rows = [dict(r) for r in result] if result is not None else []
            print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
            for row in rows[:5]:
                print(" ", row)
        except Exception as exc:
            if step_name == "timesfm_2_5_category_forecast":
                _run_ga_fallback(cfg, exc)
            else:
                print(
                    f"[Preview notice] Step {idx} ({step_name}) skipped on Preview quota/allowlist: "
                    f"{type(exc).__name__}: {exc}"
                )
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
