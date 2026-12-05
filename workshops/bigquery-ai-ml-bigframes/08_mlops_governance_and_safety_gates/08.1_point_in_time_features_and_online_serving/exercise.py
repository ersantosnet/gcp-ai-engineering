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
"""Lesson 08.1 Exercise: Point-in-Time Features & Reusable TRANSFORM_ONLY Model.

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


def build_pit_feature_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps for sparse-null backfilling (`ignore_feature_nulls => TRUE`) and `TRANSFORM_ONLY`.

    TODO:
      1. Create `solution_banking_features_hist` (`entity_id`, `feature_timestamp`, July baseline,
         August sparse NULL update, Oct future) and `solution_banking_apps` (`entity_id`, `time`
         set to `2026-08-10` — `time` is required by `ML.ENTITY_FEATURES_AT_TIME`).
      2. Run `ML.ENTITY_FEATURES_AT_TIME(..., num_rows => 1, ignore_feature_nulls => TRUE)`
         over `(SELECT entity_id, time FROM ...)` and join back on `entity_id` and
         `pit.feature_timestamp = apps.time` to attach `region` and `default_flag`.
      3. Create `solution_banking_transform_only` (`model_type = 'TRANSFORM_ONLY'`) using
         `ML.ROBUST_SCALER` and `ML.STANDARD_SCALER` (passing `max_bytes_billed=1_073_741_824`
         to clear BQML's internal billing floor), then verify via `ML.TRANSFORM`.
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 08.1): Implement build_pit_feature_steps(cfg) for point-in-time "
        "NULL backfill and TRANSFORM_ONLY preprocessing. See exercise.sql and solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 08.1 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 08.1 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_pit_feature_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
