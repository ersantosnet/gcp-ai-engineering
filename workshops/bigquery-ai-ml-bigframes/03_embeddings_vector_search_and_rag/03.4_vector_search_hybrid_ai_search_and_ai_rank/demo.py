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
"""Lesson 03.4 Demo: VECTOR_SEARCH, Hybrid AI.SEARCH & Two-Stage GA AI.RANK."""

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
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

ANALYST_QUERY = "What drove ACME Q4 gross margin expansion and Multimodal AI revenue growth?"

STEP_SQL: tuple[tuple[str, str, bool], ...] = (
    (
        "build_research_corpus_embeddings",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec` AS
        WITH bbc_slice AS (
          SELECT
            article_id AS doc_id,
            'MARKET' AS ticker,
            category AS section_name,
            CONCAT(title, ': ', SUBSTR(article_excerpt, 1, 500)) AS body_text
          FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
          WHERE category = 'business'
          LIMIT 35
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
        False,
    ),
    (
        "create_lexical_search_index",
        """
        CREATE SEARCH INDEX IF NOT EXISTS demo_03_4_lex_idx
        ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`(body_text)
        OPTIONS (analyzer = 'LOG_ANALYZER')
        """,
        False,
    ),
    (
        "exact_brute_force_baseline",
        """
        SELECT
          base.doc_id,
          base.ticker,
          base.section_name,
          ROUND(distance, 5) AS cosine_distance
        FROM VECTOR_SEARCH(
          TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`,
          'content_embedding',
          (
            SELECT AI.EMBED(@query_text, endpoint => 'text-embedding-005').result AS query_embedding
          ),
          top_k => 10,
          distance_type => 'COSINE',
          options => '{"use_brute_force": true}'
        )
        ORDER BY cosine_distance ASC
        LIMIT 10
        """,
        False,
    ),
    (
        "two_stage_hybrid_rrf_to_ai_rank",
        """
        WITH vector_hits AS (
          SELECT
            base.doc_id,
            base.ticker,
            base.section_name,
            base.body_text,
            distance,
            ROW_NUMBER() OVER (ORDER BY distance ASC) AS vec_rank
          FROM VECTOR_SEARCH(
            TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`,
            'content_embedding',
            (
              SELECT AI.EMBED(@query_text, endpoint => 'text-embedding-005').result AS query_embedding
            ),
            top_k => 50,
            distance_type => 'COSINE',
            options => '{"use_brute_force": true}'
          )
        ),
        lexical_hits AS (
          SELECT doc_id, ROW_NUMBER() OVER (ORDER BY doc_id ASC) AS lex_rank
          FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`
          WHERE SEARCH(body_text, 'ACME OR margin OR Multimodal')
        ),
        hybrid_candidates AS (
          SELECT
            v.doc_id,
            v.ticker,
            v.section_name,
            v.body_text,
            ROUND(
              (1.0 / (60 + v.vec_rank)) + IF(l.lex_rank IS NOT NULL, 1.0 / (60 + l.lex_rank), 0.0),
              6
            ) AS rrf_score
          FROM vector_hits AS v
          LEFT JOIN lexical_hits AS l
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
          (SELECT doc_id, ticker, section_name, body_text FROM hybrid_candidates LIMIT 50),
          'body_text',
          @query_text,
          model => 'semantic-ranker-default@latest',
          top_n => 5
        )
        ORDER BY rank ASC
        """,
        False,
    ),
    (
        "create_autonomous_table_for_ai_search",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_filings_auto_search` (
          doc_id STRING,
          ticker STRING,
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
        "populate_autonomous_search_table",
        """
        INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_filings_auto_search` (
          doc_id, ticker, section_name, body_text
        )
        SELECT doc_id, ticker, section_name, body_text
        FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
        """,
        True,
    ),
    (
        "preview_ai_search_over_autonomous_table",
        """
        SELECT base.doc_id, base.ticker, base.section_name, distance
        FROM AI.SEARCH(
          TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_filings_auto_search`,
          'body_text',
          'Cloud DLP PII redaction and Model Armor security risks',
          top_k => 5
        )
        ORDER BY distance ASC
        LIMIT 5
        """,
        True,
    ),
)


def run_break_it_unindexed_rerank_cost_check(cfg: BqAiConfig) -> dict[str, Any]:
    """Demonstrate sql_guard warning + cost blowup when AI.RANK lacks a <=50 candidate cap."""
    unbounded_sql = render_sql_template(
        "SELECT rank, score, doc_id FROM AI.RANK("
        "TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`, "
        "'body_text', 'Q4 margin drivers', model => 'semantic-ranker-default@latest', top_n => 5)",
        cfg,
    )
    guard = validate_sql_guardrails(unbounded_sql, location=cfg.bq_location)
    cost_capped = estimate_workload_cost(bytes_scanned=10 * 1024 * 1024, tables_referenced=1, rank_records=50)
    cost_full = estimate_workload_cost(bytes_scanned=10 * 1024 * 1024, tables_referenced=1, rank_records=50_000)
    return {
        "unbounded_rank_warned": len(guard.warnings) > 0,
        "warning_codes": [v.code for v in guard.violations],
        "rank_usd_top50": round(cost_capped.rank_usd, 6),
        "rank_usd_full_50k": round(cost_full.rank_usd, 6),
        "rerank_call_reduction_factor": 1000,
    }


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    steps: list[dict[str, Any]] = []
    for name, template, is_preview in STEP_SQL:
        rendered = render_sql_template(template.strip(), cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        steps.append(
            {
                "step": name,
                "launch_stage": "Preview" if is_preview else "GA",
                "guard_ok": guard.ok,
                "guard_errors": guard.errors,
                "guard_warnings": guard.warnings,
                "sql": rendered,
            }
        )
    return {
        "lesson": "03.4_vector_search_hybrid_ai_search_and_ai_rank",
        "vertical": "Capital Markets & Equity Research",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "ai_rank_contract": "AI.RANK((SELECT ... LIMIT 50), 'body_text', '<query>', model => 'semantic-ranker-default@latest', top_n => 5)",
        "break_it_unindexed_rerank": run_break_it_unindexed_rerank_cost_check(cfg),
        "steps": steps,
    }


def run_sql_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    estimates: list[dict[str, Any]] = []
    for name, template, is_preview in STEP_SQL:
        step_params = {"query_text": ANALYST_QUERY} if "@query_text" in template else None
        try:
            est = dry_run_query(template.strip(), cfg, params=step_params)
            estimates.append(
                {
                    "step": name,
                    "launch_stage": "Preview" if is_preview else "GA",
                    "status": "ok",
                    "total_bytes_processed": est.total_bytes_processed,
                    "estimated_usd": est.estimated_usd,
                }
            )
        except Exception as exc:  # noqa: BLE001
            estimates.append(
                {
                    "step": name,
                    "launch_stage": "Preview" if is_preview else "GA",
                    "status": "preview_or_ddl_dependency_skip",
                    "detail": f"{type(exc).__name__}: {str(exc)[:180]}",
                }
            )
    return estimates


def run_live(cfg: BqAiConfig) -> dict[str, Any]:
    cap = max(cfg.max_bytes_billed, MIN_BYTES_BILLED)
    summary: dict[str, Any] = {
        "lesson": "03.4_vector_search_hybrid_ai_search_and_ai_rank",
        "project_masked": cfg.masked_project_id,
        "break_it_unindexed_rerank": run_break_it_unindexed_rerank_cost_check(cfg),
        "steps": [],
    }
    for name, template, is_preview in STEP_SQL:
        step_params = {"query_text": ANALYST_QUERY} if "@query_text" in template else None
        try:
            res = execute_query_guarded(
                template.strip(), cfg, max_bytes_billed=cap, params=step_params
            )
            rows = [dict(r) for r in res] if res is not None else []
            if name == "build_research_corpus_embeddings":
                record_resource(
                    "bq_table",
                    f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_4_research_vec",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "03.4"},
                )
            elif name == "create_autonomous_table_for_ai_search":
                record_resource(
                    "bq_table",
                    f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_4_filings_auto_search",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "03.4"},
                )
            summary["steps"].append(
                {"step": name, "status": "ok", "row_count": len(rows), "sample": rows[:5]}
            )
        except Exception as exc:  # noqa: BLE001
            if not is_preview:
                raise
            summary["steps"].append(
                {
                    "step": name,
                    "status": "preview_unavailable_ga_vector_search_active",
                    "detail": f"{type(exc).__name__}: {str(exc)[:180]}",
                }
            )
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.4: VECTOR_SEARCH, Hybrid AI.SEARCH & Two-Stage GA AI.RANK."
    )
    parser.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    parser.add_argument("--sql-dry-run", action="store_true", help="Run free live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        plan = build_plan(cfg)
        print(json.dumps(plan, indent=2, default=str))
        ok = (
            all(s["guard_ok"] for s in plan["steps"])
            and plan["break_it_unindexed_rerank"]["unbounded_rank_warned"]
        )
        return 0 if ok else 1

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(json.dumps({"mode": "sql_dry_run", "estimates": run_sql_dry_run(cfg)}, indent=2))
        return 0

    print(json.dumps(run_live(cfg), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
