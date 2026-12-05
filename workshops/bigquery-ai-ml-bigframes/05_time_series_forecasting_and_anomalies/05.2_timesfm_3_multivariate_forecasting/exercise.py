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
"""Lesson 05.2 Exercise: Multi-Category TimesFM 3.0 Forecast with Past & Future Covariates.

Complete `build_multivariate_forecast_sql(cfg)` below, then compare against `solution.py`.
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


def build_multivariate_forecast_sql(cfg: BqAiConfig) -> str:
    """Return a TimesFM 3.0 multivariate SQL query over `v_daily_category_sales`.

    TODO:
      1. Combine historical rows (`sale_date <= DATE('2024-06-15')`) with 7 future dates
         from `GENERATE_DATE_ARRAY(DATE('2024-06-16'), DATE('2024-06-22'), INTERVAL 1 DAY)`.
      2. Set `total_sales_usd`, `total_bottles`, and past covariate `usd_per_bottle` to
         `CAST(NULL AS FLOAT64)` on future horizon rows while populating `is_weekend`
         and `is_friday` (`FLOAT64`) future covariates.
      3. Invoke `AI.FORECAST(..., model => 'TimesFM 3.0', target_cols => ['total_sales_usd',
         'total_bottles'], past_covariate_cols => ['usd_per_bottle'],
         future_covariate_cols => ['is_weekend', 'is_friday'], id_cols => ['category_name'],
         horizon => 7, confidence_level => 0.90)` and unpack nested `RECORD` fields.
    """
    raise NotImplementedError(
        "TODO (Lesson 05.2): Implement build_multivariate_forecast_sql(cfg) with a unified "
        "NULL-future-target TimesFM 3.0 query. See exercise.sql and solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.2 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 05.2 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_multivariate_forecast_sql(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
