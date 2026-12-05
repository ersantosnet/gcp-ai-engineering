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
"""Lesson 05.1 Exercise: Bottle-Volume TimesFM Forecast & High-Precision Grid Alerting.

Complete the TODO function below, then compare against `solution.py`.
Run `--print-plan` to inspect the exercise scaffold offline.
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


def build_timesfm_exercise_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return SQL steps for bottle-volume forecasting, WAPE backtest, and 0.99 anomaly screening.

    TODO:
      1. Build an `AI.FORECAST` query over `total_bottles` in
         `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales` using `model => 'TimesFM 2.5'`,
         cutoff `sale_date <= DATE('2024-06-15')`, `horizon => 7`, `confidence_level => 0.90`,
         and `context_window => 128`.
      2. Build a chronological 7-day WAPE backtest joining forecasts against
         `sale_date BETWEEN DATE('2024-06-16') AND DATE('2024-06-22')`.
      3. Build an `AI.DETECT_ANOMALIES` query on `energy_iot_grid_telemetry` using
         `model => 'TimesFM 3.0'` and `anomaly_prob_threshold => 0.99`.
    """
    raise NotImplementedError(
        "TODO (Lesson 05.1): Implement build_timesfm_exercise_steps(cfg) to forecast "
        "total_bottles with TimesFM 2.5, evaluate WAPE chronologically, and screen grid anomalies "
        "at anomaly_prob_threshold => 0.99. See exercise.sql and solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.1 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 05.1 Exercise Plan ===")
        print(
            f"Target dataset: {cfg.bq_dataset} ({cfg.bq_location}) | "
            f"Billing cap: {cfg.max_bytes_billed:,} B"
        )
        print(render_sql_template(sql_text, cfg))
        return 0

    build_timesfm_exercise_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
