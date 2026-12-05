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
"""Lesson 03.1 Reference Solution: Asymmetric Retrieval Embeddings & Metric Equivalence."""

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

SOLUTION_STEPS: tuple[tuple[str, str], ...] = (
    (
        "create_solution_embed_model",
        """
        CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_embed_model`
        REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
        OPTIONS (ENDPOINT = 'text-embedding-005')
        """,
    ),
    (
        "embed_bbc_business_docs",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_bbc_embeddings` AS
        SELECT
          article_id,
          category,
          title,
          content,
          embedding AS doc_embedding,
          ARRAY_LENGTH(embedding) AS embedding_dim
        FROM AI.GENERATE_EMBEDDING(
          MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_embed_model`,
          (
            SELECT
              article_id,
              category,
              title,
              CONCAT(title, ': ', SUBSTR(article_excerpt, 1, 600)) AS content
            FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
            WHERE category = 'business'
            LIMIT 25
          ),
          STRUCT('RETRIEVAL_DOCUMENT' AS task_type, 768 AS output_dimensionality)
        )
        WHERE status = ''
          AND ARRAY_LENGTH(embedding) = 768
        """,
    ),
    (
        "rank_by_all_distance_metrics",
        """
        WITH query_embedding AS (
          SELECT embedding AS q_emb
          FROM AI.GENERATE_EMBEDDING(
            MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_embed_model`,
            (
              SELECT 'Central bank interest rate outlook, inflation pressure, and corporate earnings growth' AS content
            ),
            STRUCT('RETRIEVAL_QUERY' AS task_type, 768 AS output_dimensionality)
          )
          WHERE status = ''
        )
        SELECT
          d.article_id,
          d.title,
          ROUND(ML.DISTANCE(q.q_emb, d.doc_embedding, 'COSINE'), 6) AS cosine_distance,
          ROUND(ML.DISTANCE(q.q_emb, d.doc_embedding, 'EUCLIDEAN'), 6) AS l2_distance,
          ROUND(ML.DISTANCE(q.q_emb, d.doc_embedding, 'MANHATTAN'), 6) AS manhattan_distance,
          RANK() OVER (ORDER BY ML.DISTANCE(q.q_emb, d.doc_embedding, 'COSINE') ASC) AS cosine_rank,
          RANK() OVER (ORDER BY ML.DISTANCE(q.q_emb, d.doc_embedding, 'EUCLIDEAN') ASC) AS l2_rank,
          RANK() OVER (ORDER BY ML.DISTANCE(q.q_emb, d.doc_embedding, 'MANHATTAN') ASC) AS manhattan_rank
        FROM `${PROJECT_ID}.${BQ_DATASET}.solution_03_1_bbc_embeddings` AS d
        CROSS JOIN query_embedding AS q
        ORDER BY cosine_distance ASC
        LIMIT 10
        """,
    ),
    (
        "verify_gemini_embedding_2",
        """
        SELECT
          doc_id,
          ticker,
          section_name,
          ARRAY_LENGTH(AI.EMBED(body_text, endpoint => 'gemini-embedding-2').result) AS gemini_embedding_2_dim
        FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
        ORDER BY doc_id ASC
        """,
    ),
)


def build_asymmetric_embedding_pipeline(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute the complete asymmetric embedding and metric-equivalence solution live."""
    model_fqn = f"{cfg.project_id}.{cfg.bq_dataset}.solution_03_1_embed_model"
    table_fqn = f"{cfg.project_id}.{cfg.bq_dataset}.solution_03_1_bbc_embeddings"
    step_outputs: dict[str, list[dict[str, Any]]] = {}

    for name, sql_tmpl in SOLUTION_STEPS:
        res = execute_query_guarded(
            sql_tmpl.strip(),
            cfg,
            max_bytes_billed=max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        )
        rows = [dict(r) for r in res] if res is not None else []
        step_outputs[name] = rows
        if name == "create_solution_embed_model":
            record_resource("bq_model", model_fqn, owner_tag=cfg.owner_tag, metadata={"lesson": "03.1_solution"})
        elif name == "embed_bbc_business_docs":
            record_resource("bq_table", table_fqn, owner_tag=cfg.owner_tag, metadata={"lesson": "03.1_solution"})

    ranked = step_outputs["rank_by_all_distance_metrics"]
    assert ranked, "Expected non-empty ranked business articles from ML.DISTANCE query."
    # On unit-normalized text-embedding-005 vectors, cosine and L2 rankings match on top hit.
    assert ranked[0]["cosine_rank"] == 1
    assert ranked[0]["l2_rank"] == 1

    unified_rows = step_outputs["verify_gemini_embedding_2"]
    assert unified_rows and all(int(r["gemini_embedding_2_dim"] or 0) > 0 for r in unified_rows)

    return {
        "lesson": "03.1_text_multimodal_and_open_embeddings",
        "mode": "solution_live",
        "project_masked": cfg.masked_project_id,
        "ranked_top_5": ranked[:5],
        "gemini_embedding_2_dims": [r["gemini_embedding_2_dim"] for r in unified_rows],
    }


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    steps: list[dict[str, Any]] = []
    for name, sql_tmpl in SOLUTION_STEPS:
        rendered = render_sql_template(sql_tmpl.strip(), cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        steps.append(
            {
                "step": name,
                "guard_ok": guard.ok,
                "guard_errors": guard.errors,
                "sql": rendered,
            }
        )
    return {
        "lesson": "03.1_text_multimodal_and_open_embeddings",
        "mode": "solution_print_plan",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "steps": steps,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 03.1 Reference Solution.")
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
            try:
                est = dry_run_query(sql_tmpl.strip(), cfg)
                estimates.append({"step": name, "status": "ok", "bytes": est.total_bytes_processed})
            except Exception as exc:  # noqa: BLE001
                estimates.append({"step": name, "status": "ddl_dependency_or_error", "detail": str(exc)[:180]})
        print(json.dumps({"mode": "sql_dry_run", "estimates": estimates}, indent=2))
        return 0

    result = build_asymmetric_embedding_pipeline(cfg)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
