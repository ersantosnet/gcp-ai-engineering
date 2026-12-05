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
"""Lesson 03.1 Exercise Stub: Asymmetric Retrieval Embeddings & Metric Comparison."""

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


def build_asymmetric_embedding_pipeline(cfg: BqAiConfig) -> dict[str, Any]:
    """TODO: Build and execute asymmetric RETRIEVAL_DOCUMENT / RETRIEVAL_QUERY SQL.

    Requirements:
      1. Register a remote embedding model over `text-embedding-005` using
         `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}` (omit `connection_id` or pass an explicit connection; never pass `'DEFAULT'`).
      2. Generate 768-d `RETRIEVAL_DOCUMENT` embeddings over `v_bbc_articles` (`category = 'business'`,
         filtering `status = ''`).
      3. Encode an analyst query with `RETRIEVAL_QUERY` and compare `ML.DISTANCE` across
         `'COSINE'`, `'EUCLIDEAN'`, and `'MANHATTAN'` under `maximum_bytes_billed >= 50 MiB`
         (noting `'DOT_PRODUCT'` applies to `VECTOR_SEARCH` / `CREATE VECTOR INDEX`).
    """
    raise NotImplementedError(
        "TODO (Lesson 03.1): Implement `build_asymmetric_embedding_pipeline(cfg)` "
        "using `AI.GENERATE_EMBEDDING` and `ML.DISTANCE`, or inspect `solution.py`."
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.1 Exercise: Asymmetric Embeddings & Distance Metrics."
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
        plan = {
            "lesson": "03.1_text_multimodal_and_open_embeddings",
            "mode": "exercise_plan",
            "max_bytes_billed_floor": MIN_BYTES_BILLED,
            "todos": [
                "Register remote `text-embedding-005` model with explicit Cloud Resource Connection.",
                "Embed 25 business articles using `RETRIEVAL_DOCUMENT` task_type and filter `status = ''`.",
                "Compare `COSINE`, `EUCLIDEAN`, and `MANHATTAN` rankings via `ML.DISTANCE`.",
            ],
            "exercise_sql": rendered_sql,
        }
        print(json.dumps(plan, indent=2))
        return 0

    build_asymmetric_embedding_pipeline(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
