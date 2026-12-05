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
"""Lesson 03.5 Reference Solution: End-to-End Safety-Gated Multimodal 10-K RAG & NDCG Eval."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import MIN_BYTES_BILLED, BqAiConfig  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.safety import screen_text_dlp_then_model_armor  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEFAULT_QUESTION = (
    "What are Acme FY2025 gross margin gains, inference unit cost savings, and banking DLP safety rules?"
)

SOLUTION_EMBED_SQL = """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_5_10k_vec` AS
SELECT
  chunk_id,
  ticker,
  section_name,
  start_page,
  end_page,
  content,
  AI.EMBED(content, endpoint => 'text-embedding-005').result AS text_embedding,
  AI.EMBED(content, endpoint => 'gemini-embedding-2').result AS multimodal_embedding
FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`
"""

SOLUTION_RETRIEVE_SQL = """
WITH stage1 AS (
  SELECT
    base.chunk_id,
    base.ticker,
    base.section_name,
    base.start_page,
    base.end_page,
    base.content,
    distance
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_5_10k_vec`,
    'text_embedding',
    (
      SELECT AI.EMBED(@question, endpoint => 'text-embedding-005').result AS query_embedding
    ),
    top_k => 50,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
  LIMIT 50
)
SELECT
  rank,
  ROUND(score, 5) AS rerank_score,
  chunk_id,
  start_page,
  end_page,
  content
FROM AI.RANK(
  (SELECT chunk_id, start_page, end_page, content FROM stage1 LIMIT 50),
  'content',
  @question,
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC
"""

SOLUTION_GENERATE_SQL = """
SELECT
  AI.GENERATE(
    @sanitized_prompt,
    endpoint => 'gemini-3.8-flash',
    output_schema => 'answer STRING, citations ARRAY<STRING>, confidence FLOAT64'
  ) AS grounded_brief
"""


def compute_recall_and_ndcg(
    retrieved_ids: Sequence[str],
    relevance_map: dict[str, int],
    k: int = 5,
) -> dict[str, float]:
    """Compute Recall@k and NDCG@k deterministically from a graded relevance map."""
    top_ids = list(retrieved_ids[:k])
    relevant_ids = {doc_id for doc_id, grade in relevance_map.items() if grade >= 2}
    recall = len(set(top_ids) & relevant_ids) / len(relevant_ids) if relevant_ids else 0.0

    grades = np.asarray([relevance_map.get(doc_id, 0) for doc_id in top_ids], dtype=np.float64)
    ideal = np.asarray(sorted(relevance_map.values(), reverse=True)[:k], dtype=np.float64)
    if grades.size == 0 or ideal.size == 0:
        return {"recall_at_k": round(recall, 4), "ndcg_at_k": 0.0}
    disc_actual = np.log2(np.arange(2, grades.size + 2, dtype=np.float64))
    disc_ideal = np.log2(np.arange(2, ideal.size + 2, dtype=np.float64))
    dcg = float(np.sum((2.0**grades - 1.0) / disc_actual))
    idcg = float(np.sum((2.0**ideal - 1.0) / disc_ideal))
    ndcg = (dcg / idcg) if idcg > 0.0 else 0.0
    return {"recall_at_k": round(recall, 4), "ndcg_at_k": round(ndcg, 4)}


def run_safety_gated_10k_rag(question: str, cfg: BqAiConfig) -> dict[str, Any]:
    """Execute Lesson 03.5 solution live with strict DLP-before-Model-Armor & NDCG assertions."""
    cap = max(cfg.max_bytes_billed, MIN_BYTES_BILLED)
    execute_query_guarded(SOLUTION_EMBED_SQL.strip(), cfg, max_bytes_billed=cap)
    record_resource(
        "bq_table",
        f"{cfg.project_id}.{cfg.bq_dataset}.solution_03_5_10k_vec",
        owner_tag=cfg.owner_tag,
        metadata={"lesson": "03.5_solution"},
    )

    reranked_iter = execute_query_guarded(
        SOLUTION_RETRIEVE_SQL.strip(),
        cfg,
        max_bytes_billed=cap,
        params={"question": question},
    )
    reranked = [dict(r) for r in reranked_iter] if reranked_iter is not None else []
    assert reranked, "Expected non-empty reranked passages from VECTOR_SEARCH -> AI.RANK."

    context_text = "\n\n".join(
        f"[{r['chunk_id']} | p.{r['start_page']}-{r['end_page']}] {r['content']}"
        for r in reranked
    )
    prompt_payload = (
        "Synthesize an equity research brief strictly grounded in these cited 10-K excerpts. "
        "Include chunk_id and page citations.\n\n"
        f"Question: {question}\n\n{context_text}"
    )

    prompt_verdict = screen_text_dlp_then_model_armor(prompt_payload, cfg, direction="prompt")
    assert [step["stage"] for step in prompt_verdict.audit_trace] == [
        "dlp_deidentify",
        "model_armor",
    ], "Safety gate MUST run Cloud DLP v2 strictly before Regional Model Armor."

    grounded_brief: dict[str, Any] = {}
    response_verdict_out: dict[str, Any] = {"skipped": True}
    if prompt_verdict.allowed:
        gen_iter = execute_query_guarded(
            SOLUTION_GENERATE_SQL.strip(),
            cfg,
            max_bytes_billed=cap,
            params={"sanitized_prompt": prompt_verdict.redacted_text},
        )
        gen_rows = [dict(r) for r in gen_iter] if gen_iter is not None else []
        grounded_brief = gen_rows[0] if gen_rows else {}
        resp_verdict = screen_text_dlp_then_model_armor(grounded_brief, cfg, direction="response")
        assert [step["stage"] for step in resp_verdict.audit_trace] == [
            "dlp_deidentify",
            "model_armor",
        ]
        response_verdict_out = {
            "allowed": resp_verdict.allowed,
            "stage": resp_verdict.stage,
            "dlp_findings_count": resp_verdict.dlp_findings_count,
            "model_armor_verdict": resp_verdict.model_armor_verdict,
        }

    relevance_map = {
        "DOC-ACME-01": 3,
        "DOC-ACME-03": 3,
        "DOC-ACME-04": 3,
        "DOC-ACME-02": 1,
        "DOC-ACME-05": 1,
    }
    metrics = compute_recall_and_ndcg([str(r["chunk_id"]) for r in reranked], relevance_map, k=5)
    assert metrics["recall_at_k"] >= 0.66, f"Expected Recall@5 >= 0.66, got {metrics['recall_at_k']}."
    assert metrics["ndcg_at_k"] >= 0.70, f"Expected NDCG@5 >= 0.70, got {metrics['ndcg_at_k']}."

    return {
        "lesson": "03.5_end_to_end_multimodal_pdf_rag_pipeline",
        "mode": "solution_live",
        "project_masked": cfg.masked_project_id,
        "safety_order_verified": [step["stage"] for step in prompt_verdict.audit_trace],
        "prompt_allowed": prompt_verdict.allowed,
        "response_safety": response_verdict_out,
        "metrics": metrics,
        "grounded_brief": grounded_brief,
    }


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    named_steps = [
        ("solution_embed_10k_chunks", SOLUTION_EMBED_SQL),
        ("solution_two_stage_retrieve_and_rank", SOLUTION_RETRIEVE_SQL),
        ("solution_grounded_ai_generate", SOLUTION_GENERATE_SQL),
    ]
    steps = []
    for name, sql_tmpl in named_steps:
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
        "lesson": "03.5_end_to_end_multimodal_pdf_rag_pipeline",
        "mode": "solution_print_plan",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "sample_eval_lift": compute_recall_and_ndcg(
            ["DOC-ACME-01", "DOC-ACME-03", "DOC-ACME-04", "DOC-ACME-02", "DOC-ACME-05"],
            {"DOC-ACME-01": 3, "DOC-ACME-03": 3, "DOC-ACME-04": 3, "DOC-ACME-02": 1, "DOC-ACME-05": 1},
            k=5,
        ),
        "steps": steps,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 03.5 Reference Solution.")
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
        for name, sql_tmpl in (
            ("solution_embed_10k_chunks", SOLUTION_EMBED_SQL),
            ("solution_two_stage_retrieve_and_rank", SOLUTION_RETRIEVE_SQL),
        ):
            try:
                est = dry_run_query(
                    sql_tmpl.strip(),
                    cfg,
                    params={"question": DEFAULT_QUESTION} if "@question" in sql_tmpl else None,
                )
                estimates.append({"step": name, "status": "ok", "bytes": est.total_bytes_processed})
            except Exception as exc:  # noqa: BLE001
                estimates.append({"step": name, "status": "ddl_dependency_or_error", "detail": str(exc)[:180]})
        print(json.dumps({"mode": "sql_dry_run", "estimates": estimates}, indent=2))
        return 0

    print(json.dumps(run_safety_gated_10k_rag(DEFAULT_QUESTION, cfg), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
