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
"""Lesson 02.4 Exercise: Persistent Python UDF & Cloud AI Service Integration."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_python_udf_and_cloud_ai_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps for a persistent `LANGUAGE python` UDF and `CLOUD_AI_TRANSLATE_V3` model.

    TODO:
      1. Define persistent dataset-scoped `CREATE OR REPLACE FUNCTION` for `${PROJECT_ID}.${BQ_DATASET}.solution_normalize_claim`
         with `LANGUAGE python`, `runtime_version = 'python-3.11'`, and `entry_point = 'normalize_claim'`
         (NEVER `CREATE TEMP FUNCTION`).
      2. Invoke `solution_normalize_claim(policy_id, claim_id)` on `insurance_claims_metadata`.
      3. Register `solution_cloud_translate_model` (`CLOUD_AI_TRANSLATE_V3`) and run `ML.TRANSLATE`.
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 02.4): Implement build_python_udf_and_cloud_ai_steps(cfg) with a "
        "persistent dataset-scoped LANGUAGE python UDF and CLOUD_AI_TRANSLATE_V3 model. "
        "See exercise.sql and solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.4 Exercise Scaffold.")
    parser.add_argument("--print-plan", action="store_true", help="Print exercise.sql offline.")
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 02.4 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_python_udf_and_cloud_ai_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
