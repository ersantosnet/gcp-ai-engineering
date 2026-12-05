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
"""Lesson 08.3 Exercise: Skew, Drift, TFDV Validation & Fail-Closed Index Health.

Complete the TODO functions below, then compare against `solution.py`.
Run `--print-plan` to inspect the exercise scaffold offline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_drift_monitoring_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps creating `solution_banking_drift_window`, running `ML.VALIDATE_DATA_DRIFT`, and `ML.TFDV_VALIDATE`.

    TODO:
      1. Create `solution_banking_drift_window` with shifted `debt_to_income` (+0.28) and `region` (`'west'` majority).
      2. Run `ML.VALIDATE_DATA_DRIFT` with `STRUCT(0.15 AS categorical_default_threshold, 0.15 AS numerical_default_threshold)`
         and filter `WHERE is_anomaly = TRUE`.
      3. Run `ML.TFDV_DESCRIBE` + `ML.TFDV_VALIDATE` comparing baseline vs. shifted profiles.
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 08.3): Implement build_drift_monitoring_steps(cfg) and "
        "check_catalog_fail_closed(table_name, cfg). See exercise.sql and solution.py."
    )


def check_catalog_fail_closed(table_name: str, cfg: BqAiConfig) -> dict[str, Any]:
    """Verify table presence via Dataplex Knowledge Catalog with bounded retry and fail-closed INFORMATION_SCHEMA check.

    TODO:
      Query `dataplex_v1.CatalogServiceClient().lookup_entry(...)` with bounded backoff on
      transient errors, then fail-closed via parameterized `INFORMATION_SCHEMA.TABLES` query.
    """
    del table_name, cfg
    raise NotImplementedError(
        "TODO (Lesson 08.3): Implement check_catalog_fail_closed(table_name, cfg) "
        "using dataplex_v1 retry and INFORMATION_SCHEMA fail-closed fallback."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 08.3 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 08.3 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_drift_monitoring_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
