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
"""Lesson 03.5 Exercise Stub: Safety-Gated End-to-End 10-K Multimodal RAG & NDCG Evaluation."""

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


def run_safety_gated_10k_rag(question: str, cfg: BqAiConfig) -> dict[str, Any]:
    """TODO: Orchestrate end-to-end multimodal 10-K PDF RAG with mandatory safety ordering.

    Requirements:
      1. Parse & chunk `sec_10k_acme_q4.pdf` using `AI.PARSE_DOCUMENT(..., connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}', options => JSON '{"schema": "raw-docai"}')`
         -> `AI.CHUNK_DOCUMENT` (or seeded `sec_filings_parsed` fallback).
      2. Embed chunks (`text-embedding-005` & `gemini-embedding-2`) and retrieve via
         `VECTOR_SEARCH(top_k => 50)` -> positional GA `AI.RANK(top_n => 5)`.
      3. Screen `question` + retrieved passages via `bq_ai_lab.safety.screen_text_dlp_then_model_armor`
         (Cloud DLP v2 strictly BEFORE Regional Model Armor).
      4. Call grounded `AI.GENERATE` (`gemini-3.8-flash`) with citation `output_schema`, screen response,
         and report `Recall@5` and `NDCG@5`.
    """
    raise NotImplementedError(
        "TODO (Lesson 03.5): Implement `run_safety_gated_10k_rag(question, cfg)` "
        "with DLP-before-Model-Armor and NDCG@5 evaluation, or inspect `solution.py`."
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.5 Exercise: Safety-Gated Multimodal 10-K PDF RAG."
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
                    "lesson": "03.5_end_to_end_multimodal_pdf_rag_pipeline",
                    "mode": "exercise_plan",
                    "max_bytes_billed_floor": MIN_BYTES_BILLED,
                    "todos": [
                        "Parse `sec_10k_acme_q4.pdf` (`raw-docai`) into `AI.CHUNK_DOCUMENT`.",
                        "Run `VECTOR_SEARCH(top_k => 50)` -> positional GA `AI.RANK(top_n => 5)`.",
                        "Enforce Cloud DLP v2 strictly BEFORE Regional Model Armor via `bq_ai_lab.safety`.",
                        "Synthesize cited answer via `AI.GENERATE` and compute `Recall@5` & `NDCG@5`.",
                    ],
                    "exercise_sql": rendered_sql,
                },
                indent=2,
            )
        )
        return 0

    run_safety_gated_10k_rag(
        "What are Acme FY2025 gross margin gains and banking DLP safety rules?",
        cfg,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
