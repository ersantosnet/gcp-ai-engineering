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
"""Lesson 05.3 Solution: Bounded Speed-Up Hierarchical ARIMA_PLUS & Diagnostics."""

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


def build_speedup_arima_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps for bounded, speed-tuned hierarchical ARIMA_PLUS."""
    _ = cfg
    return [
        (
            "train_solution_speedup_arima",
            """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_3_speedup_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_bottles',
  time_series_id_col = ['category_name'],
  hierarchical_time_series_cols = ['category_name'],
  holiday_region = 'US',
  forecast_limit_lower_bound = 0,
  auto_arima_max_order = 2,
  time_series_length_fraction = 0.8,
  min_time_series_length = 30
) AS
SELECT
  sale_date,
  category_name,
  CAST(total_bottles AS FLOAT64) AS total_bottles
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-06-15')
""".strip(),
        ),
        (
            "forecast_solution_speedup_arima",
            """
SELECT
  IFNULL(category_name, 'ALL_CATEGORIES_RECONCILED') AS hierarchy_level,
  forecast_timestamp,
  ROUND(forecast_value, 1) AS forecast_bottles,
  ROUND(prediction_interval_lower_bound, 1) AS lower_90_bottles,
  ROUND(prediction_interval_upper_bound, 1) AS upper_90_bottles
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_3_speedup_arima`,
  STRUCT(7 AS horizon, 0.90 AS confidence_level)
)
ORDER BY forecast_timestamp, hierarchy_level
""".strip(),
        ),
        (
            "evaluate_solution_speedup_arima",
            """
SELECT
  IFNULL(category_name, 'ALL_CATEGORIES_RECONCILED') AS hierarchy_level,
  non_seasonal_p,
  non_seasonal_d,
  non_seasonal_q,
  ROUND(AIC, 2) AS aic,
  ROUND(variance, 2) AS variance
FROM ML.ARIMA_EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_3_speedup_arima`,
  STRUCT(FALSE AS show_all_candidate_models)
)
ORDER BY aic ASC
""".strip(),
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 05.3 Reference Solution.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        steps = build_speedup_arima_steps(cfg)
        assert len(steps) == 3
        print("=== Lesson 05.3 Solution Plan ===")
        for idx, (name, raw_sql) in enumerate(steps, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {name}: {guard.errors}"
            print(f"\n--- Step {idx}: {name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_speedup_arima_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 05.3 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (name, raw_sql) in enumerate(steps, start=1):
            try:
                est = dry_run_query(raw_sql, cfg)
                print(f"Step {idx} ({name}): bytes={est.total_bytes_processed:,} | est_usd=${est.estimated_usd:.6f}")
            except Exception as exc:
                print(f"Step {idx} ({name}) dry-run note (DDL dependency): {type(exc).__name__}")
        return 0

    bqml_cap = max(cfg.max_bytes_billed, 1_073_741_824)  # 1 GiB cap covers BQML's ~508 MiB floor
    print(f"=== Lesson 05.3 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    for idx, (name, raw_sql) in enumerate(steps, start=1):
        result = execute_query_guarded(raw_sql, cfg, max_bytes_billed=bqml_cap)
        if name == "train_solution_speedup_arima":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_05_3_speedup_arima",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "05.3", "scope": "solution"},
            )
        rows = [dict(r) for r in result] if result is not None else []
        print(f"\nStep {idx} ({name}): returned {len(rows)} row(s)")
        if name == "forecast_solution_speedup_arima":
            assert len(rows) > 0
            assert all(float(r["lower_90_bottles"]) >= 0.0 for r in rows), (
                "Found negative lower bound despite forecast_limit_lower_bound = 0"
            )
            assert any(r["hierarchy_level"] == "ALL_CATEGORIES_RECONCILED" for r in rows), (
                "Expected reconciled parent roll-up row."
            )
        for row in rows[:5]:
            print(" ", row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
