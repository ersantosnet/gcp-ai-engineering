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
"""Lesson 01.2 Exercise: Structured Defect Extraction from Retail Reviews."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_structured_extraction_sql(cfg: BqAiConfig) -> str:
    """Build an `AI.GENERATE` query with `output_schema` and `.status` inspection over reviews.

    TODO:
      1. Define `output_schema => 'issue_type STRING, refund_requested BOOL, severity_score INT64, action_summary STRING'`.
      2. Configure `model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 160}}'`.
      3. Unpack every schema field plus `.status` (note: `max_error_ratio` applies to managed
         operators `AI.IF`/`AI.CLASSIFY`/`AI.SCORE`/`AI.AGG`, not `AI.GENERATE`).
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 01.2): Implement build_structured_extraction_sql(cfg) using "
        "AI.GENERATE with constrained output_schema and per-row status auditing. "
        "Compare with exercise.sql and solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.2 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Render exercise.sql scaffold offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 01.2 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_structured_extraction_sql(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
