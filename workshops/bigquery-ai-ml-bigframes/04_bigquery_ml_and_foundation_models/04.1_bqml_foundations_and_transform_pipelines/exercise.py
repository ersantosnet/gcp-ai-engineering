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
"""Lesson 04.1 Exercise Stub: Leakage-Free LINEAR_REG Loan-Sizing Model.

Complete `build_loan_sizing_sql()` and `run_exercise()` to:
1. Profile `fintech_credit_applications` (`seq <= 96`) via `ML.DESCRIBE_DATA`.
2. Train `exercise_credit_loan_linear_glm` (`model_type = 'LINEAR_REG'`) with
   inline `TRANSFORM(...)` (`ML.IMPUTER`, `ML.ROBUST_SCALER`, `ML.STANDARD_SCALER`)
   and `calculate_p_values = TRUE`.
3. Inspect `ML.ADVANCED_WEIGHTS` and evaluate RMSE on holdout rows (`seq > 96`).
"""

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
LESSON_ID = "04.1"


def build_loan_sizing_sql(cfg: BqAiConfig) -> str:
    """Return rendered SQL for the leakage-free LINEAR_REG loan-sizing challenge."""
    raise NotImplementedError(
        "TODO(04.1): Implement CREATE OR REPLACE MODEL with inline TRANSFORM(...) "
        "(ML.IMPUTER, ML.ROBUST_SCALER, ML.STANDARD_SCALER), model_type='LINEAR_REG', "
        "calculate_p_values=TRUE, category_encoding_method='DUMMY_ENCODING', l1_reg=0, l2_reg=0."
    )


def run_exercise(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute the completed LINEAR_REG model and assert RMSE + p-value outputs."""
    _ = build_loan_sizing_sql(cfg)
    raise NotImplementedError(
        "TODO(04.1): Execute the rendered SQL with execute_query_guarded() and verify "
        "ML.ADVANCED_WEIGHTS and holdout ML.EVALUATE metrics."
    )


def build_offline_plan(cfg: BqAiConfig) -> dict[str, Any]:
    """Print the starter SQL template and exercise requirements offline."""
    starter_sql = render_sql_template(SQL_FILE.read_text(encoding="utf-8"), cfg)
    return {
        "lesson": LESSON_ID,
        "role": "exercise",
        "status": "todo_stub",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "dataset": cfg.bq_dataset,
        "tasks": [
            "Profile training split (seq <= 96) via ML.DESCRIBE_DATA.",
            "Train LINEAR_REG predicting loan_amount_usd with inline TRANSFORM (no nested OVER).",
            "Enable calculate_p_values=TRUE with DUMMY_ENCODING and l1_reg=0, l2_reg=0.",
            "Inspect ML.ADVANCED_WEIGHTS and evaluate RMSE/R2 on seq > 96.",
        ],
        "starter_sql_preview": starter_sql[:500],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.1 Exercise: LINEAR_REG + TRANSFORM")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Inspect exercise requirements and starter SQL offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        print(json.dumps(build_offline_plan(cfg), indent=2))
        return 0
    run_exercise(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
