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
"""Lesson 03.2 Reference Solution: Separate Autonomous Embeddings, AI Index & AI.SIMILARITY."""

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
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

SOLUTION_STEPS: tuple[tuple[str, str, bool], ...] = (
    (
        "create_solution_auto_emb_table",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_2_filings_auto` (
          doc_id STRING,
          ticker STRING,
          filing_type STRING,
          section_name STRING,
          body_text STRING,
          body_embedding STRUCT<result ARRAY<FLOAT64>, status STRING>
            GENERATED ALWAYS AS (
              AI.EMBED(
                body_text,
                connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
                endpoint => 'text-embedding-005'
              )
            ) STORED OPTIONS (asynchronous = TRUE)
        )
        """,
        True,
    ),
    (
        "insert_solution_auto_emb_rows",
        """
        INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.solution_03_2_filings_auto` (
          doc_id, ticker, filing_type, section_name, body_text
        )
        SELECT doc_id, ticker, filing_type, section_name, body_text
        FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
        """,
        True,
    ),
    (
        "create_solution_ai_index_corpus",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_2_news_ai_idx` AS
        SELECT article_id, category, title, article_excerpt
        FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
        WHERE category IN ('business', 'tech')
        LIMIT 80
        """,
        False,
    ),
    (
        "create_solution_auto_columns_ai_index",
        """
        CREATE AI INDEX IF NOT EXISTS solution_03_2_news_auto_idx
        ON `${PROJECT_ID}.${BQ_DATASET}.solution_03_2_news_ai_idx`(AUTO COLUMNS)
        """,
        True,
    ),
    (
        "pairwise_ai_similarity_dedup",
        """
        SELECT
          a.doc_id AS left_doc,
          b.doc_id AS right_doc,
          a.section_name AS left_section,
          b.section_name AS right_section,
          ROUND(AI.SIMILARITY(a.body_text, b.body_text), 5) AS pairwise_similarity
        FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings` AS a
        JOIN `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings` AS b
          ON a.doc_id < b.doc_id
        ORDER BY pairwise_similarity DESC
        LIMIT 10
        """,
        False,
    ),
)


def build_managed_indexing_and_dedup(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute Lesson 03.2 reference solution with mutual-exclusivity and similarity assertions."""
    conflict_guard = validate_sql_guardrails(
        f"CREATE VECTOR INDEX v_bad ON `{cfg.bq_dataset}.shared`(emb) OPTIONS(index_type='IVF');\n"
        f"CREATE AI INDEX ai_bad ON `{cfg.bq_dataset}.shared`(body_text);",
        location=cfg.bq_location,
    )
    assert not conflict_guard.ok, "sql_guard must block conflicting VECTOR INDEX + AI INDEX DDL."

    cap = max(cfg.max_bytes_billed, MIN_BYTES_BILLED)
    outputs: dict[str, Any] = {}
    for name, sql_tmpl, is_preview in SOLUTION_STEPS:
        try:
            res = execute_query_guarded(sql_tmpl.strip(), cfg, max_bytes_billed=cap)
            rows = [dict(r) for r in res] if res is not None else []
            outputs[name] = {"status": "ok", "rows": rows}
            if name == "create_solution_auto_emb_table":
                record_resource(
                    "bq_table",
                    f"{cfg.project_id}.{cfg.bq_dataset}.solution_03_2_filings_auto",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "03.2_solution"},
                )
            elif name == "create_solution_ai_index_corpus":
                record_resource(
                    "bq_table",
                    f"{cfg.project_id}.{cfg.bq_dataset}.solution_03_2_news_ai_idx",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "03.2_solution"},
                )
            elif name == "create_solution_auto_columns_ai_index":
                record_resource(
                    "bq_ai_index",
                    f"{cfg.project_id}.{cfg.bq_dataset}.solution_03_2_news_ai_idx:solution_03_2_news_auto_idx",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "03.2_solution"},
                )
        except Exception as exc:  # noqa: BLE001
            if not is_preview:
                raise
            outputs[name] = {"status": "preview_skip", "detail": str(exc)[:180]}

    sim_rows = outputs["pairwise_ai_similarity_dedup"]["rows"]
    assert sim_rows, "Expected pairwise AI.SIMILARITY rows over capital_markets_filings."
    assert all(-1.0 <= float(r["pairwise_similarity"]) <= 1.0001 for r in sim_rows)

    return {
        "lesson": "03.2_autonomous_embeddings_and_ai_indexes",
        "mode": "solution_live",
        "project_masked": cfg.masked_project_id,
        "mutual_exclusivity_enforced": True,
        "top_similar_pairs": sim_rows[:5],
    }


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    steps = []
    for name, sql_tmpl, is_preview in SOLUTION_STEPS:
        rendered = render_sql_template(sql_tmpl.strip(), cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        steps.append(
            {
                "step": name,
                "launch_stage": "Preview" if is_preview else "GA",
                "guard_ok": guard.ok,
                "guard_errors": guard.errors,
                "sql": rendered,
            }
        )
    return {
        "lesson": "03.2_autonomous_embeddings_and_ai_indexes",
        "mode": "solution_print_plan",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "steps": steps,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 03.2 Reference Solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print rendered SQL plan offline.")
    parser.add_argument("--sql-dry-run", action="store_true", help="Run free live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        plan = build_plan(cfg)
        print(json.dumps(plan, indent=2))
        return 0 if all(s["guard_ok"] for s in plan["steps"]) else 1

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        estimates = []
        for name, sql_tmpl, _ in SOLUTION_STEPS:
            try:
                est = dry_run_query(sql_tmpl.strip(), cfg)
                estimates.append({"step": name, "status": "ok", "bytes": est.total_bytes_processed})
            except Exception as exc:  # noqa: BLE001
                estimates.append({"step": name, "status": "skip_or_ddl_dep", "detail": str(exc)[:180]})
        print(json.dumps({"mode": "sql_dry_run", "estimates": estimates}, indent=2))
        return 0

    print(json.dumps(build_managed_indexing_and_dedup(cfg), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
