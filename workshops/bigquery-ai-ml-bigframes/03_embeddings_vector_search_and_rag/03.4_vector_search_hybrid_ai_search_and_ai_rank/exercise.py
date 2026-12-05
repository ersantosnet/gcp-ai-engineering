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
"""Lesson 03.4 Exercise Stub: Two-Stage Hybrid Retrieval & Positional GA AI.RANK."""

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


def build_two_stage_hybrid_reranker(cfg: BqAiConfig) -> dict[str, Any]:
    """TODO: Build Stage 1 RRF hybrid search (<= 50 rows) feeding Stage 2 positional GA AI.RANK.

    Requirements:
      1. Retrieve top-50 candidates via `VECTOR_SEARCH` fused with lexical `SEARCH` (RRF).
      2. Rerank the bounded candidate subquery with positional GA `AI.RANK`:
         `FROM AI.RANK((SELECT ... LIMIT 50), 'body_text', '<query>', model => 'semantic-ranker-default@latest', top_n => 3)`
      3. Verify `validate_sql_guardrails` warns on an unbounded `AI.RANK` missing `LIMIT <= 50`.
    """
    raise NotImplementedError(
        "TODO (Lesson 03.4): Implement `build_two_stage_hybrid_reranker(cfg)` "
        "using `VECTOR_SEARCH` + `SEARCH` + positional `AI.RANK`, or inspect `solution.py`."
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.4 Exercise: Two-Stage Hybrid Retrieval & AI.RANK."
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
                    "lesson": "03.4_vector_search_hybrid_ai_search_and_ai_rank",
                    "mode": "exercise_plan",
                    "max_bytes_billed_floor": MIN_BYTES_BILLED,
                    "todos": [
                        "Embed capital markets filings + BBC business slice into a dedicated corpus table.",
                        "Fuse `VECTOR_SEARCH(..., top_k => 50)` + `SEARCH(...)` using RRF capped at `LIMIT 50`.",
                        "Invoke positional GA `AI.RANK(..., 'body_text', '<query>', model => 'semantic-ranker-default@latest', top_n => 3)`.",
                    ],
                    "exercise_sql": rendered_sql,
                },
                indent=2,
            )
        )
        return 0

    build_two_stage_hybrid_reranker(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
