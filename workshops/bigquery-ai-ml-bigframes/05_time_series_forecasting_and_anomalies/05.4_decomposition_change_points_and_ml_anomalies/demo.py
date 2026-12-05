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
"""Lesson 05.4 Demo: Decomposition, Structural Change Points & ML vs. AI Anomalies."""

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
        "zero_ddl_ml_trend",
        """
SELECT *
FROM ML.TREND(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`,
  data_col => 'load_mw',
  timestamp_col => 'ts',
  id_cols => ['substation_id']
)
ORDER BY substation_id, ts
LIMIT 20
""".strip(),
    ),
    (
        "zero_ddl_ml_seasonality",
        """
SELECT *
FROM ML.SEASONALITY(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`,
  data_col => 'load_mw',
  timestamp_col => 'ts',
  id_cols => ['substation_id']
)
ORDER BY substation_id, ts
LIMIT 20
""".strip(),
    ),
    (
        "verified_ml_detect_change_points",
        """
WITH regime_shift_grid AS (
  SELECT
    ts,
    substation_id,
    load_mw + IF(substation_id = 'SUB-SOUTH-02' AND ts >= TIMESTAMP('2026-01-03 12:00:00+00'), 35.0, 0.0) AS load_mw_shifted
  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
)
SELECT *
FROM ML.DETECT_CHANGE_POINTS(
  (SELECT ts, substation_id, load_mw_shifted FROM regime_shift_grid),
  data_col => 'load_mw_shifted',
  timestamp_col => 'ts',
  id_cols => ['substation_id']
)
ORDER BY substation_id, begin_timestamp
LIMIT 20
""".strip(),
    ),
    (
        "train_demo_grid_arima",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_4_grid_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'ts',
  time_series_data_col = 'load_mw',
  time_series_id_col = 'substation_id',
  auto_arima_max_order = 2,
  decompose_time_series = TRUE
) AS
SELECT ts, substation_id, load_mw
FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
""".strip(),
    ),
    (
        "explain_forecast_decomposition",
        """
SELECT
  substation_id,
  time_series_timestamp,
  time_series_type,
  ROUND(time_series_data, 2) AS load_mw,
  ROUND(trend, 2) AS trend_component,
  ROUND(seasonal_period_daily, 2) AS daily_seasonality,
  ROUND(spikes_and_dips, 2) AS spikes_and_dips,
  ROUND(step_changes, 2) AS step_changes
FROM ML.EXPLAIN_FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_4_grid_arima`,
  STRUCT(12 AS horizon, 0.95 AS confidence_level)
)
WHERE substation_id = 'SUB-NORTH-01'
ORDER BY time_series_timestamp DESC
LIMIT 20
""".strip(),
    ),
    (
        "ga_ml_detect_anomalies",
        """
SELECT
  substation_id,
  ts,
  ROUND(load_mw, 2) AS observed_load_mw,
  ROUND(lower_bound, 2) AS expected_lower_mw,
  ROUND(upper_bound, 2) AS expected_upper_mw,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_probability
FROM ML.DETECT_ANOMALIES(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_4_grid_arima`,
  STRUCT(0.95 AS anomaly_prob_threshold)
)
WHERE is_anomaly = TRUE
ORDER BY anomaly_probability DESC, ts
""".strip(),
    ),
    (
        "timesfm_3_0_ai_detect_anomalies",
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
  anomaly_prob_threshold => 0.95
)
WHERE is_anomaly = TRUE
ORDER BY anomaly_probability DESC, time_series_timestamp
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 05.4 Demo: Decomposition, Change Points & ML vs. AI Anomalies."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 05.4 Demo Plan (Decomposition & Change-Point Offline Render) ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)
    finops = estimate_workload_cost(bytes_scanned=10_485_760, tables_referenced=1)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 05.4 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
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
    print(f"=== Lesson 05.4 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        try:
            result = execute_query_guarded(raw_sql, cfg, max_bytes_billed=bqml_cap)
            if step_name == "train_demo_grid_arima":
                record_resource(
                    "bq_model",
                    f"{cfg.project_id}.{cfg.bq_dataset}.demo_05_4_grid_arima",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "05.4", "scope": "demo"},
                )
            rows = [dict(r) for r in result] if result is not None else []
            print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
            for row in rows[:5]:
                print(" ", row)
        except Exception as exc:
            if step_name == "timesfm_3_0_ai_detect_anomalies":
                print(
                    f"[Preview notice] Step {idx} ({step_name}) skipped (GA ML.DETECT_ANOMALIES "
                    f"already completed above): {type(exc).__name__}: {exc}"
                )
            else:
                raise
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
