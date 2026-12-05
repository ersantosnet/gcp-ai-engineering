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
"""Lesson 03.4 Reference Solution: Two-Stage Hybrid Retrieval & Positional GA AI.RANK."""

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

COMPLIANCE_QUERY = (
    "Enterprise banking compliance requiring Cloud DLP PII redaction before Regional Model Armor"
)

SOLUTION_STEPS: tuple[tuple[str, str], ...] = (
    (
        "create_solution_corpus",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_4_corpus` AS
        WITH bbc_slice AS (
          SELECT
            article_id AS doc_id,
            'MARKET' AS ticker,
            category AS section_name,
            CONCAT(title, ': ', SUBSTR(article_excerpt, 1, 500)) AS body_text
          FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
          WHERE category = 'business'
          LIMIT 25
        ),
        combined AS (
          SELECT doc_id, ticker, section_name, body_text
          FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
          UNION ALL
          SELECT doc_id, ticker, section_name, body_text
          FROM bbc_slice
        )
        SELECT
          doc_id,
          ticker,
          section_name,
          body_text,
          AI.EMBED(body_text, endpoint => 'text-embedding-005').result AS content_embedding
        FROM combined
        """,
    ),
    (
        "two_stage_rrf_hybrid_and_ai_rank",
        """
        WITH vector_stage AS (
          SELECT
            base.doc_id,
            base.ticker,
            base.section_name,
            base.body_text,
            distance,
            ROW_NUMBER() OVER (ORDER BY distance ASC) AS vec_rank
          FROM VECTOR_SEARCH(
            TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_4_corpus`,
            'content_embedding',
            (
              SELECT AI.EMBED(@query_text, endpoint => 'text-embedding-005').result AS query_embedding
            ),
            top_k => 50,
            distance_type => 'COSINE',
            options => '{"use_brute_force": true}'
          )
        ),
        lexical_stage AS (
          SELECT doc_id, ROW_NUMBER() OVER (ORDER BY doc_id ASC) AS lex_rank
          FROM `${PROJECT_ID}.${BQ_DATASET}.solution_03_4_corpus`
          WHERE SEARCH(body_text, 'DLP OR Model Armor OR banking')
        ),
        fused_top50 AS (
          SELECT
            v.doc_id,
            v.ticker,
            v.section_name,
            v.body_text,
            (1.0 / (60 + v.vec_rank)) + IF(l.lex_rank IS NOT NULL, 1.0 / (60 + l.lex_rank), 0.0) AS rrf_score
          FROM vector_stage AS v
          LEFT JOIN lexical_stage AS l
            ON v.doc_id = l.doc_id
          ORDER BY rrf_score DESC
          LIMIT 50
        )
        SELECT
          rank,
          ROUND(score, 5) AS rerank_score,
          doc_id,
          ticker,
          section_name,
          body_text
        FROM AI.RANK(
          (SELECT doc_id, ticker, section_name, body_text FROM fused_top50 LIMIT 50),
          'body_text',
          @query_text,
          model => 'semantic-ranker-default@latest',
          top_n => 3
        )
        ORDER BY rank ASC
        """,
    ),
)


def build_two_stage_hybrid_reranker(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute Lesson 03.4 reference solution live and assert top-1 precision and guardrails."""
    unbounded_sql = render_sql_template(
        "SELECT * FROM AI.RANK("
        "TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_4_corpus`, 'body_text', @query_text)",
        cfg,
    )
    unbounded_check = validate_sql_guardrails(unbounded_sql, location=cfg.bq_location)
    assert unbounded_check.warnings, "sql_guard must warn on unbounded AI.RANK without LIMIT <= 50."

    cap = max(cfg.max_bytes_billed, MIN_BYTES_BILLED)
    outputs: dict[str, list[dict[str, Any]]] = {}
    for name, sql_tmpl in SOLUTION_STEPS:
        step_params = {"query_text": COMPLIANCE_QUERY} if "@query_text" in sql_tmpl else None
        res = execute_query_guarded(
            sql_tmpl.strip(), cfg, max_bytes_billed=cap, params=step_params
        )
        rows = [dict(r) for r in res] if res is not None else []
        outputs[name] = rows
        if name == "create_solution_corpus":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_03_4_corpus",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "03.4_solution"},
            )

    ranked = outputs["two_stage_rrf_hybrid_and_ai_rank"]
    assert 1 <= len(ranked) <= 3, f"Expected 1..3 reranked passages, got {len(ranked)}."
    assert ranked[0]["doc_id"] == "DOC-ACME-04", (
        f"Expected Governance & Safety Risks (DOC-ACME-04) at rank 1, got {ranked[0]['doc_id']}."
    )
    return {
        "lesson": "03.4_vector_search_hybrid_ai_search_and_ai_rank",
        "mode": "solution_live",
        "project_masked": cfg.masked_project_id,
        "top_3_reranked": ranked,
    }


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    steps = []
    for name, sql_tmpl in SOLUTION_STEPS:
        rendered = render_sql_template(sql_tmpl.strip(), cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        steps.append(
            {
                "step": name,
                "guard_ok": guard.ok,
                "guard_errors": guard.errors,
                "guard_warnings": guard.warnings,
                "sql": rendered,
            }
        )
    return {
        "lesson": "03.4_vector_search_hybrid_ai_search_and_ai_rank",
        "mode": "solution_print_plan",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "steps": steps,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 03.4 Reference Solution.")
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
        for name, sql_tmpl in SOLUTION_STEPS:
            step_params = {"query_text": COMPLIANCE_QUERY} if "@query_text" in sql_tmpl else None
            try:
                est = dry_run_query(sql_tmpl.strip(), cfg, params=step_params)
                estimates.append({"step": name, "status": "ok", "bytes": est.total_bytes_processed})
            except Exception as exc:  # noqa: BLE001
                estimates.append({"step": name, "status": "ddl_dependency_or_error", "detail": str(exc)[:180]})
        print(json.dumps({"mode": "sql_dry_run", "estimates": estimates}, indent=2))
        return 0

    print(json.dumps(build_two_stage_hybrid_reranker(cfg), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
