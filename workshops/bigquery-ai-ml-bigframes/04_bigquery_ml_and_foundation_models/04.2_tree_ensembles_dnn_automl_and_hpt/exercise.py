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
"""Lesson 04.2 Exercise Stub: Clinical Readmission HPT & Cost-Sensitive Thresholding."""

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
LESSON_ID = "04.2"


def build_clinical_hpt_sql(cfg: BqAiConfig) -> str:
    """Return rendered SQL for Vizier HPT over `healthcare_readmissions`."""
    raise NotImplementedError(
        "TODO(04.2): Implement BOOSTED_TREE_CLASSIFIER with inline TRANSFORM "
        "(ML.FEATURE_CROSS(STRUCT(age_band, department))), NUM_TRIALS=2, "
        "HPARAM_RANGE(0.05, 0.25), HPARAM_CANDIDATES([3, 5]), and ML.CONFUSION_MATRIX(threshold=0.30)."
    )


def run_exercise(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute clinical HPT model and verify ML.TRIAL_INFO and thresholded recall."""
    _ = build_clinical_hpt_sql(cfg)
    raise NotImplementedError(
        "TODO(04.2): Run execute_query_guarded() and assert >= 1 optimal Vizier trial."
    )


def build_offline_plan(cfg: BqAiConfig) -> dict[str, Any]:
    return {
        "lesson": LESSON_ID,
        "role": "exercise",
        "status": "todo_stub",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "dataset": cfg.bq_dataset,
        "tasks": [
            "Train BOOSTED_TREE_CLASSIFIER on healthcare_readmissions (seq <= 80) with NUM_TRIALS = 2.",
            "Include ML.FEATURE_CROSS(STRUCT(age_band, department)) inside TRANSFORM(...).",
            "Query ML.TRIAL_INFO to identify the optimal Vizier trial.",
            "Evaluate on seq > 80 via ML.ROC_CURVE and ML.CONFUSION_MATRIX at threshold 0.30.",
        ],
        "starter_sql_preview": render_sql_template(SQL_FILE.read_text(encoding="utf-8"), cfg)[:450],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.2 Exercise: Clinical HPT & Thresholds")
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
