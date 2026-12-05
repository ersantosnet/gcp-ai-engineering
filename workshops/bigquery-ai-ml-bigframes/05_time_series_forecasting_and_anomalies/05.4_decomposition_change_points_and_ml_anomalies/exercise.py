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
"""Lesson 05.4 Exercise: Change Points, Decomposition & Retail Demand Anomalies."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_diagnostics_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return SQL steps for change-point audit, ARIMA decomposition, and 0.98 anomaly detection.

    TODO:
      1. Call `ML.DETECT_CHANGE_POINTS` on `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
         using empirically verified `data_col => 'total_sales_usd'`,
         `timestamp_col => 'sale_date'`, and `id_cols => ['category_name']`.
      2. Train `${PROJECT_ID}.${BQ_DATASET}.solution_05_4_sales_arima` with
         `decompose_time_series = TRUE` and `holiday_region = 'US'`.
      3. Inspect decomposition with `ML.EXPLAIN_FORECAST` and detect anomalies via
         `ML.DETECT_ANOMALIES(..., STRUCT(0.98 AS anomaly_prob_threshold))`.
    """
    raise NotImplementedError(
        "TODO (Lesson 05.4): Implement build_diagnostics_steps(cfg) using ML.DETECT_CHANGE_POINTS "
        "(data_col / timestamp_col), ML.EXPLAIN_FORECAST, and ML.DETECT_ANOMALIES. See solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.4 Exercise Scaffold.")
    parser.add_argument("--print-plan", action="store_true", help="Print exercise plan offline.")
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 05.4 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_diagnostics_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
