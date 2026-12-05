#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 03.2 Exercise Stub: Separate Autonomous Embeddings, AI Index & AI.SIMILARITY."""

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

from bq_ai_lab.config import MIN_BYTES_BILLED, BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402

EXERCISE_SQL_PATH = LESSON_DIR / "exercise.sql"


def build_managed_indexing_and_dedup(cfg: BqAiConfig) -> dict[str, Any]:
    """TODO: Implement separate autonomous-embedding and AI-index tables plus AI.SIMILARITY dedup.

    Requirements:
      1. Create an autonomous-embedding table (`GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)`).
      2. Create a SEPARATE standard table with `CREATE AI INDEX ... (AUTO COLUMNS)`.
      3. Verify `validate_sql_guardrails` blocks combining `CREATE AI INDEX` and `CREATE VECTOR INDEX`
         on the same table (`AI_INDEX_MUTUAL_EXCLUSION`).
      4. Score pairwise section overlap across `capital_markets_filings` using GA `AI.SIMILARITY`.
    """
    raise NotImplementedError(
        "TODO (Lesson 03.2): Implement `build_managed_indexing_and_dedup(cfg)` "
        "or compare against `solution.py`."
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.2 Exercise: Autonomous Embeddings & Managed AI Indexes."
    )
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and rendered `exercise.sql` scaffold offline.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        rendered_sql = render_sql_template(EXERCISE_SQL_PATH.read_text(encoding="utf-8"), cfg)
        print(
            json.dumps(
                {
                    "lesson": "03.2_autonomous_embeddings_and_ai_indexes",
                    "mode": "exercise_plan",
                    "max_bytes_billed_floor": MIN_BYTES_BILLED,
                    "todos": [
                        "Provision an autonomous-embedding table with explicit INSERT column list.",
                        "Provision a separate standard table for `CREATE AI INDEX ... (AUTO COLUMNS)`.",
                        "Query `INFORMATION_SCHEMA.AI_INDEXES` and `STARTS_WITH(job_id, 'gc_')`.",
                        "Compute pairwise semantic overlap via `AI.SIMILARITY`.",
                    ],
                    "exercise_sql": rendered_sql,
                },
                indent=2,
            )
        )
        return 0

    build_managed_indexing_and_dedup(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
