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
"""Lesson 06.2 Exercise: Vectorized Telecom Risk Features with bbq.sql_scalar."""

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


def build_telecom_feature_table(cfg: BqAiConfig) -> dict[str, Any]:
    """Engineer vectorized `tower_region`, `annual_value_usd`, and `risk_band` features.

    TODO:
      1. Connect a partial-ordering BigFrames session via `from bigframes import BigQueryOptions`.
      2. Read `{cfg.project_id}.{cfg.bq_dataset}.telecom_churn_events`.
      3. Add `plan_tier_upper` (`.str.upper()`), `tower_region` (`.str.slice(4, 6)`),
         `annual_value_usd` (`monthly_charges_usd * 12.0`), and `risk_band` using
         `bbq.sql_scalar(..., [df["dropped_call_rate"], df["support_tickets_90d"]])`.
      4. Persist to `{cfg.project_id}.{cfg.bq_dataset}.solution_06_2_telecom_features`,
         record in `bq_ai_lab.ledger`, and return a bounded `.peek(10)` summary dict.
    """
    raise NotImplementedError(
        "TODO (Lesson 06.2): Implement build_telecom_feature_table(cfg) using vectorized .str "
        "and bbq.sql_scalar pushdowns. See exercise.sql and solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 06.2 Exercise Scaffold.")
    parser.add_argument("--print-plan", action="store_true", help="Print exercise plan offline.")
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 06.2 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_telecom_feature_table(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
