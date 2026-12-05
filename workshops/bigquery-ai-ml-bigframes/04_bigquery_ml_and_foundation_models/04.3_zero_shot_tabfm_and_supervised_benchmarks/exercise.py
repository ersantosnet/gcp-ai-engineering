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
"""Lesson 04.3 Exercise Stub: Clinical Readmissions TabFM 1.1 vs. Boosted Tree Benchmark."""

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
LESSON_ID = "04.3"


def build_tabfm_benchmark_sql(cfg: BqAiConfig, *, n_ensembles: int = 4) -> str:
    """Return rendered SQL benchmarking TabFM 1.1 (BOOL label) vs. BOOSTED_TREE_CLASSIFIER."""
    raise NotImplementedError(
        "TODO(04.3): Cast readmitted_30d = 1 AS is_readmitted (BOOL), run AI.EVALUATE and "
        "AI.PREDICT with n_ensembles in [1, 32], and compare against BOOSTED_TREE_CLASSIFIER."
    )


def run_exercise(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute the healthcare TabFM 1.1 benchmark with GA fallback."""
    _ = build_tabfm_benchmark_sql(cfg)
    raise NotImplementedError(
        "TODO(04.3): Execute TabFM 1.1 with GA BOOSTED_TREE_CLASSIFIER fallback and return AUC."
    )


def build_offline_plan(cfg: BqAiConfig) -> dict[str, Any]:
    return {
        "lesson": LESSON_ID,
        "role": "exercise",
        "status": "todo_stub",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "dataset": cfg.bq_dataset,
        "tasks": [
            "Cast integer label readmitted_30d to BOOL is_readmitted for classification.",
            "Validate cohort stays inside TabFM 1.1 caps (<=128 cols, <=80k rows, <=10 classes).",
            "Benchmark AI.EVALUATE(n_ensembles => 4) head-to-head against GA BOOSTED_TREE_CLASSIFIER.",
            "Implement clean GA fallback if Preview quota/allowlist rejects TabFM 1.1.",
        ],
        "starter_sql_preview": render_sql_template(SQL_FILE.read_text(encoding="utf-8"), cfg)[:450],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.3 Exercise: TabFM 1.1 Benchmark")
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
