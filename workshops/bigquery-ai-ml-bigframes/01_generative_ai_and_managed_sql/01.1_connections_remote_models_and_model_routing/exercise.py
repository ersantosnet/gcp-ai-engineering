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
"""Lesson 01.1 Exercise: Governed Model Routing for Retail Support & Catalogs.

Complete the TODO functions below, then compare against `solution.py`.
Run `--print-plan` to inspect the exercise scaffold offline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, resolve_model_location  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_routed_model_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps registering `solution_retail_router_lite` and routing support tickets.

    TODO:
      1. Add a `CREATE OR REPLACE MODEL` step for `solution_retail_router_lite`
         using `REMOTE WITH CONNECTION` `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
         and `OPTIONS (endpoint = 'gemini-3.5-flash-lite')`.
      2. Route high-ARR tickets (`arr_usd >= 150000`) to `gemini-4-argon` and standard
         tickets to `gemini-3.5-flash-lite` via `AI.GENERATE` WITHOUT `connection_id => 'DEFAULT'`.
      3. Return a non-empty list of `(step_name, sql_template)` tuples.
    """
    raise NotImplementedError(
        "TODO (Lesson 01.1): Implement build_routed_model_steps(cfg) to register "
        "solution_retail_router_lite and route support_tickets by ARR tier. "
        "See exercise.sql and solution.py for guidance."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.1 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 01.1 Exercise Plan ===")
        print(
            f"Hint: gemini-3.5-flash-lite -> {resolve_model_location('gemini-3.5-flash-lite')}, "
            f"gemini-4-argon -> {resolve_model_location('gemini-4-argon')}, "
            f"gemini-3.8-live -> {resolve_model_location('gemini-3.8-live')}"
        )
        print(render_sql_template(sql_text, cfg))
        return 0

    build_routed_model_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
