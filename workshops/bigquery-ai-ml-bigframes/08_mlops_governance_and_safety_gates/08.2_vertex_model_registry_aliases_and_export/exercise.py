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
"""Lesson 08.2 Exercise: Vertex AI Registry Registration, Labeling & Portable Export.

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


def build_registry_export_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps to train, register in Vertex AI, label, evaluate, and export `solution_banking_credit_v1`.

    TODO:
      1. Train `solution_banking_credit_v1` (`LOGISTIC_REG`) with embedded `TRANSFORM(...)`
         and `model_registry = 'VERTEX_AI'`, `vertex_ai_model_version_aliases = ['challenger']`.
      2. Apply `ALTER MODEL` with governance labels (`vertical='banking'`, `stage='challenger'`).
      3. Evaluate with `ML.EVALUATE` and run `EXPORT MODEL` to
         `gs://${GCS_BUCKET}/exported_models/solution_banking_credit_v1`.
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 08.2): Implement build_registry_export_steps(cfg) for Vertex AI "
        "Model Registry registration, ALTER MODEL labeling, and EXPORT MODEL. "
        "See exercise.sql and solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 08.2 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 08.2 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_registry_export_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
