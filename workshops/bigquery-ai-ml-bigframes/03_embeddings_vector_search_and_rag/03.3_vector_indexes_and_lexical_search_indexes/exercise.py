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
"""Lesson 03.3 Exercise Stub: Co-Located TREE_AH Vector Index + PATTERN_ANALYZER Search Index."""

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


def build_colocated_vector_and_lexical_indexes(cfg: BqAiConfig) -> dict[str, Any]:
    """TODO: Build co-located TREE_AH Vector Index (with STORING) and PATTERN_ANALYZER Search Index.

    Requirements:
      1. Materialize >= 5,000 embedded rows (e.g., 5,050 rows via `UNNEST(GENERATE_ARRAY(1, 5050))`
         joining `capital_markets_filings` with deterministic 8-dim unit vectors to satisfy
         BigQuery's 5,000-row minimum for `CREATE VECTOR INDEX` at zero LLM token cost).
      2. Create `TREE_AH` `VECTOR INDEX` with `STORING(ticker, section_name)` and `distance_type='COSINE'`.
      3. Create a `PATTERN_ANALYZER` `SEARCH INDEX` on the SAME table (using a single RE2 pattern string).
      4. Compare `TEXT_ANALYZE` tokens (`LOG_ANALYZER` vs `PATTERN_ANALYZER`) and inspect
         `INFORMATION_SCHEMA.VECTOR_INDEXES*`.
    """
    raise NotImplementedError(
        "TODO (Lesson 03.3): Implement `build_colocated_vector_and_lexical_indexes(cfg)` "
        "or inspect `solution.py`."
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.3 Exercise: Co-Located Vector and Search Indexes."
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
                    "lesson": "03.3_vector_indexes_and_lexical_search_indexes",
                    "mode": "exercise_plan",
                    "max_bytes_billed_floor": MIN_BYTES_BILLED,
                    "todos": [
                        "Create embedded table over `capital_markets_filings`.",
                        "Attach `TREE_AH` `VECTOR INDEX` with `STORING(ticker, section_name)`.",
                        "Attach co-located `PATTERN_ANALYZER` `SEARCH INDEX` (`IF NOT EXISTS`).",
                        "Inspect `TEXT_ANALYZE`, `SEARCH`, and `INFORMATION_SCHEMA.VECTOR_INDEXES*`.",
                    ],
                    "exercise_sql": rendered_sql,
                },
                indent=2,
            )
        )
        return 0

    build_colocated_vector_and_lexical_indexes(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
