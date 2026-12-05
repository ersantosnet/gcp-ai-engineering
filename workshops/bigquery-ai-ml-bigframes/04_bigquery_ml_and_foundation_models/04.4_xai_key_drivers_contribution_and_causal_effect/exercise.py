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
"""Lesson 04.4 Exercise Stub: Healthcare Segment Attribution & Causal Impact."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402

SQL_FILE = LESSON_DIR / "exercise.sql"
LESSON_ID = "04.4"


def build_attribution_sql(cfg: BqAiConfig) -> str:
    """Return rendered SQL for AI.KEY_DRIVERS, CONTRIBUTION_ANALYSIS sum_ratio, and AI.CAUSAL_EFFECT."""
    raise NotImplementedError(
        "TODO(04.4): Implement AI.KEY_DRIVERS (using interest_label_col), "
        "CONTRIBUTION_ANALYSIS sum_ratio + ML.GET_INSIGHTS, and AI.CAUSAL_EFFECT "
        "(using intervention_timestamp => TIMESTAMP '...')."
    )


def run_exercise(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute healthcare attribution and causal lift analysis."""
    _ = build_attribution_sql(cfg)
    raise NotImplementedError(
        "TODO(04.4): Execute queries with execute_query_guarded() and verify ranked insights."
    )


def build_offline_plan(cfg: BqAiConfig) -> dict[str, Any]:
    return {
        "lesson": LESSON_ID,
        "role": "exercise",
        "status": "todo_stub",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "dataset": cfg.bq_dataset,
        "tasks": [
            "Run AI.KEY_DRIVERS with interest_label_col (NOT is_test_col) over age_band and department.",
            "Train CONTRIBUTION_ANALYSIS with sum_ratio metric SUM(readmitted_float)/SUM(encounter_unit).",
            "Query ML.GET_INSIGHTS (contributors, metric_test, metric_control, metric_test_over_metric_control) ordered by ABS(metric_test - metric_control) DESC.",
            "Run AI.CAUSAL_EFFECT with intervention_timestamp => TIMESTAMP '2026-03-01 00:00:00+00'.",
        ],
        "starter_sql_preview": render_sql_template(SQL_FILE.read_text(encoding="utf-8"), cfg)[:450],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.4 Exercise: XAI, Drivers & Causal Effect")
    parser.add_argument("--print-plan", action="store_true", help="Print exercise plan offline.")
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        print(json.dumps(build_offline_plan(cfg), indent=2))
        return 0
    run_exercise(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
