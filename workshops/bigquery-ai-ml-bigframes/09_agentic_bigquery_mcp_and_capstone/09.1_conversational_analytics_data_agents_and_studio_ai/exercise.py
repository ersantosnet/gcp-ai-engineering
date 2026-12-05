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
"""Lesson 09.1 Exercise: Governed Data Agent Manifest & Verified @param KPI Query.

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

from bq_ai_lab.config import MIN_BYTES_BILLED, BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_verified_data_agent_steps(cfg: BqAiConfig) -> list[tuple[str, str, dict[str, Any] | None, bool]]:
    """Return SQL steps defining `solution_data_agent_portfolio_view` and verified @param queries.

    TODO:
      1. Define `CREATE OR REPLACE VIEW ${PROJECT_ID}.${BQ_DATASET}.solution_data_agent_portfolio_view`
         adding `arr_risk_segment` ('CRITICAL', 'ELEVATED', 'STANDARD').
      2. Add a Priority 1 Verified Query filtering by `@customer_tier` and `@min_arr_usd`
         with `readonly_only=True` and `LIMIT 10`.
      3. Add an `INFORMATION_SCHEMA.COLUMNS` profiling step for Knowledge Catalog glossaries.
    """
    raise NotImplementedError(
        "TODO (Lesson 09.1): Implement build_verified_data_agent_steps(cfg) to create "
        "solution_data_agent_portfolio_view and a verified parameterized KPI query. "
        "See exercise.sql and solution.py for guidance."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 09.1 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 09.1 Exercise Plan ===")
        print(f"Minimum bytes billed floor: {MIN_BYTES_BILLED:,} B (50 MiB)")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_verified_data_agent_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
