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
"""Lesson 05.3 Exercise: Bounded Speed-Up Hierarchical ARIMA_PLUS.

Complete `build_speedup_arima_steps(cfg)` below, then compare against `solution.py`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_speedup_arima_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return SQL steps training and evaluating `solution_05_3_speedup_arima`.

    TODO:
      1. Train `solution_05_3_speedup_arima` (`ARIMA_PLUS`) over `total_bottles` in
         `v_daily_category_sales` (`sale_date <= DATE('2024-06-15')`) with
         `hierarchical_time_series_cols = ['category_name']`, `holiday_region = 'US'`,
         `forecast_limit_lower_bound = 0`, `auto_arima_max_order = 2`, and
         `time_series_length_fraction = 0.8`.
      2. Forecast 7 days with `ML.FORECAST` and verify lower bounds are non-negative.
      3. Inspect `(p, d, q)` and `AIC` via `ML.ARIMA_EVALUATE`.
    """
    raise NotImplementedError(
        "TODO (Lesson 05.3): Implement build_speedup_arima_steps(cfg) to train and evaluate "
        "solution_05_3_speedup_arima with speed-up and non-negative bounds. See solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.3 Exercise Scaffold.")
    parser.add_argument("--print-plan", action="store_true", help="Print exercise plan offline.")
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 05.3 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_speedup_arima_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
