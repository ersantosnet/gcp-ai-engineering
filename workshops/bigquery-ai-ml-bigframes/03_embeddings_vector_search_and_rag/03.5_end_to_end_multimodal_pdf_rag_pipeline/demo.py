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
"""Lesson 03.5 Demo: End-to-End Multimodal 10-K PDF RAG with DLP -> Model Armor & NDCG Eval."""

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
from bq_ai_lab.safety import (  # noqa: E402
    MODEL_ARMOR_REP_ENDPOINT_TEMPLATE,
    screen_text_dlp_then_model_armor,
)
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

ANALYST_QUESTION = (
    "What were Acme FY2025 total revenue, gross margin expansion, and Q4 Multimodal AI revenue?"
)

PARSE_CHUNK_SQL = """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks` AS
WITH parsed_10k AS (
  SELECT
    OBJ.MAKE_REF(
      'gs://${GCS_BUCKET}/multimodal_samples/pdfs/sec_10k_acme_q4.pdf',
      '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
    ) AS ref,
    AI.PARSE_DOCUMENT(
      OBJ.MAKE_REF(
        'gs://${GCS_BUCKET}/multimodal_samples/pdfs/sec_10k_acme_q4.pdf',
        '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
      ),
      connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
      options => JSON '{"schema": "raw-docai"}'
    ) AS parsed_document
)
SELECT
  CONCAT('PDF-CHK-', CAST(chunk_id AS STRING)) AS chunk_id,
  'ACME' AS ticker,
  start_page,
  end_page,
  content,
  status
FROM AI.CHUNK_DOCUMENT(
  (SELECT ref, parsed_document FROM parsed_10k),
  chunk_size => 500
)
WHERE status = ''
  AND content IS NOT NULL
  AND LENGTH(TRIM(content)) > 0
"""

SEED_FALLBACK_CHUNKS_SQL = """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks` AS
SELECT chunk_id, ticker, start_page, end_page, content, '' AS status
FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`
"""

EMBED_CHUNKS_SQL = """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks_vec` AS
SELECT
  chunk_id,
  ticker,
  start_page,
  end_page,
  content,
  AI.EMBED(content, endpoint => 'text-embedding-005').result AS text_embedding,
  AI.EMBED(content, endpoint => 'gemini-embedding-2').result AS multimodal_embedding
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks`
"""

CREATE_INDEX_SQL = """
CREATE OR REPLACE VECTOR INDEX demo_03_5_10k_vec_idx
ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks_vec`(text_embedding)
STORING(ticker, start_page, end_page)
OPTIONS (index_type = 'IVF', distance_type = 'COSINE')
"""

STAGE1_STAGE2_RETRIEVAL_SQL = """
WITH stage1_candidates AS (
  SELECT
    base.chunk_id,
    base.ticker,
    base.start_page,
    base.end_page,
    base.content,
    distance
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks_vec`,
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
  (SELECT chunk_id, start_page, end_page, content FROM stage1_candidates LIMIT 50),
  'content',
  @question,
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC
"""

GROUNDED_SYNTHESIS_SQL = """
SELECT
  AI.GENERATE(
    @sanitized_prompt,
    endpoint => 'gemini-3.8-flash',
    output_schema => 'answer STRING, citations ARRAY<STRING>, grounded BOOL'
  ) AS rag_synthesis
"""


def recall_at_k(retrieved_ids: Sequence[str], relevant_ids: set[str], k: int = 5) -> float:
    """Compute Recall@k over an ordered list of retrieved chunk IDs."""
    if not relevant_ids or k <= 0:
        return 0.0
    hits = len(set(retrieved_ids[:k]) & relevant_ids)
    return round(hits / len(relevant_ids), 4)


def ndcg_at_k(relevance_grades: Sequence[int], k: int = 5) -> float:
    """Compute Normalized Discounted Cumulative Gain (NDCG@k) for graded relevance labels."""
    grades = np.asarray(list(relevance_grades[:k]), dtype=np.float64)
    if grades.size == 0:
        return 0.0
    discounts = np.log2(np.arange(2, grades.size + 2, dtype=np.float64))
    dcg = float(np.sum((2.0**grades - 1.0) / discounts))
    ideal_grades = np.sort(grades)[::-1]
    idcg = float(np.sum((2.0**ideal_grades - 1.0) / discounts))
    return round(dcg / idcg, 4) if idcg > 0.0 else 0.0


def run_break_it_docai_guards(cfg: BqAiConfig) -> dict[str, Any]:
    """Prove `sql_guard` rejects `layout-v1` -> `AI.CHUNK_DOCUMENT` and unsupported regions."""
    bad_layout_sql = (
        "SELECT * FROM AI.CHUNK_DOCUMENT(("
        "SELECT ref, AI.PARSE_DOCUMENT(ref, "
        "connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}', "
        "options => JSON '{\"schema\": \"layout-v1\"}') AS parsed_document "
        "FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects`"
        "))"
    )
    res_layout = validate_sql_guardrails(render_sql_template(bad_layout_sql, cfg), location=cfg.bq_location)
    res_region = validate_sql_guardrails(
        render_sql_template(PARSE_CHUNK_SQL, cfg),
        location="europe-west2",
    )
    return {
        "layout_v1_chunk_blocked": not res_layout.ok,
        "europe_west2_blocked": not res_region.ok,
    }


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    named_steps = [
        ("parse_and_chunk_10k_pdf", PARSE_CHUNK_SQL),
        ("embed_10k_chunks", EMBED_CHUNKS_SQL),
        ("create_10k_vector_index", CREATE_INDEX_SQL),
        ("two_stage_vector_search_and_ai_rank", STAGE1_STAGE2_RETRIEVAL_SQL),
        ("grounded_ai_generate_with_citations", GROUNDED_SYNTHESIS_SQL),
    ]
    rendered_steps: list[dict[str, Any]] = []
    for name, sql_tmpl in named_steps:
        rendered = render_sql_template(sql_tmpl.strip(), cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        rendered_steps.append(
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
        "vertical": "Capital Markets & Equity Research",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "safety_gate": {
            "order": ["1. Cloud DLP v2 deidentify_content", "2. Regional Model Armor sanitize"],
            "model_armor_rep_endpoint": MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(
                region=cfg.resource_region
            ),
            "dlp_template_id": cfg.dlp_template_id,
            "model_armor_template_id": cfg.model_armor_template_id,
        },
        "eval_formula_check": {
            "stage1_ndcg_at_5": ndcg_at_k([1, 0, 3, 2, 0], k=5),
            "stage2_ndcg_at_5": ndcg_at_k([3, 2, 1, 0, 0], k=5),
        },
        "break_it_docai_guards": run_break_it_docai_guards(cfg),
        "steps": rendered_steps,
    }


def run_sql_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    checks = [
        ("parse_and_chunk_10k_pdf", PARSE_CHUNK_SQL),
        ("embed_10k_chunks", EMBED_CHUNKS_SQL),
        ("create_10k_vector_index", CREATE_INDEX_SQL),
        ("two_stage_vector_search_and_ai_rank", STAGE1_STAGE2_RETRIEVAL_SQL),
    ]
    out: list[dict[str, Any]] = []
    for name, sql_tmpl in checks:
        step_params = {"question": ANALYST_QUESTION} if "@question" in sql_tmpl else None
        try:
            est = dry_run_query(sql_tmpl.strip(), cfg, params=step_params)
            out.append({"step": name, "status": "ok", "bytes": est.total_bytes_processed})
        except Exception as exc:  # noqa: BLE001
            out.append({"step": name, "status": "ddl_dependency_or_error", "detail": str(exc)[:180]})
    return out


def run_live(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute end-to-end 10-K PDF RAG live with mandatory Cloud DLP v2 -> Regional Model Armor."""
    cap = max(cfg.max_bytes_billed, MIN_BYTES_BILLED)
    parse_source = "ai_parse_document_raw_docai"
    try:
        execute_query_guarded(PARSE_CHUNK_SQL.strip(), cfg, max_bytes_billed=cap)
    except Exception:  # noqa: BLE001
        parse_source = "sec_filings_parsed_fallback"
        execute_query_guarded(SEED_FALLBACK_CHUNKS_SQL.strip(), cfg, max_bytes_billed=cap)

    record_resource(
        "bq_table",
        f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_5_10k_chunks",
        owner_tag=cfg.owner_tag,
        metadata={"lesson": "03.5", "parse_source": parse_source},
    )

    execute_query_guarded(EMBED_CHUNKS_SQL.strip(), cfg, max_bytes_billed=cap)
    record_resource(
        "bq_table",
        f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_5_10k_chunks_vec",
        owner_tag=cfg.owner_tag,
        metadata={"lesson": "03.5"},
    )
    # BigQuery requires >= 5,000 rows for IVF CREATE VECTOR INDEX (verified in Lesson 03.3);
    # single-filing 10-K chunk tables use exact VECTOR_SEARCH (use_brute_force: true) directly.
    count_rows = list(
        execute_query_guarded(
            "SELECT COUNT(*) AS n FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks_vec`",
            cfg,
            max_bytes_billed=cap,
        )
    )
    if count_rows and int(dict(count_rows[0]).get("n", 0)) >= 5000:
        execute_query_guarded(CREATE_INDEX_SQL.strip(), cfg, max_bytes_billed=cap)

    ranked_iter = execute_query_guarded(
        STAGE1_STAGE2_RETRIEVAL_SQL.strip(),
        cfg,
        max_bytes_billed=cap,
        params={"question": ANALYST_QUESTION},
    )
    ranked_rows = [dict(r) for r in ranked_iter] if ranked_iter is not None else []
    assert ranked_rows, "Expected reranked 10-K chunks from VECTOR_SEARCH -> AI.RANK."

    cited_context = "\n\n".join(
        f"[{r['chunk_id']} | p.{r['start_page']}-{r['end_page']}] {r['content']}"
        for r in ranked_rows
    )
    raw_prompt = (
        "You are an institutional equity research analyst. Answer strictly from the cited 10-K "
        "excerpts below and include chunk_id and page citations.\n\n"
        f"Question: {ANALYST_QUESTION}\n\n"
        f"Excerpts:\n{cited_context}"
    )

    # Mandatory Step A -> Step B: Cloud DLP v2 STRICTLY BEFORE Regional Model Armor
    prompt_verdict = screen_text_dlp_then_model_armor(raw_prompt, cfg, direction="prompt")
    assert len(prompt_verdict.audit_trace) == 2
    assert prompt_verdict.audit_trace[0]["stage"] == "dlp_deidentify"
    assert prompt_verdict.audit_trace[1]["stage"] == "model_armor"

    synthesis_row: dict[str, Any] = {}
    response_verdict_summary: dict[str, Any] = {"skipped": True}
    if prompt_verdict.allowed:
        gen_iter = execute_query_guarded(
            GROUNDED_SYNTHESIS_SQL.strip(),
            cfg,
            max_bytes_billed=cap,
            params={"sanitized_prompt": prompt_verdict.redacted_text},
        )
        gen_rows = [dict(r) for r in gen_iter] if gen_iter is not None else []
        synthesis_row = gen_rows[0] if gen_rows else {}
        resp_verdict = screen_text_dlp_then_model_armor(
            synthesis_row,
            cfg,
            direction="response",
        )
        response_verdict_summary = {
            "allowed": resp_verdict.allowed,
            "stage": resp_verdict.stage,
            "dlp_findings_count": resp_verdict.dlp_findings_count,
            "model_armor_verdict": resp_verdict.model_armor_verdict,
        }

    # Compute deterministic retrieval metrics on returned reranked passages
    retrieved_ids = [str(r["chunk_id"]) for r in ranked_rows]
    relevance_grades = [
        3
        if ("2,224.2" in str(r["content"]) or "75.8%" in str(r["content"]))
        else (2 if ("206.8" in str(r["content"]) or "Multimodal AI" in str(r["content"])) else 1)
        for r in ranked_rows
    ]
    relevant_set = {
        str(r["chunk_id"])
        for r, grade in zip(ranked_rows, relevance_grades, strict=True)
        if grade >= 2
    }

    return {
        "lesson": "03.5_end_to_end_multimodal_pdf_rag_pipeline",
        "project_masked": cfg.masked_project_id,
        "parse_source": parse_source,
        "top_k_reranked_count": len(ranked_rows),
        "prompt_safety_gate": {
            "allowed": prompt_verdict.allowed,
            "stage": prompt_verdict.stage,
            "dlp_findings_count": prompt_verdict.dlp_findings_count,
            "model_armor_verdict": prompt_verdict.model_armor_verdict,
            "audit_order": [step["stage"] for step in prompt_verdict.audit_trace],
        },
        "response_safety_gate": response_verdict_summary,
        "retrieval_metrics": {
            "recall_at_5": recall_at_k(retrieved_ids, relevant_set, k=5),
            "ndcg_at_5": ndcg_at_k(relevance_grades, k=5),
        },
        "synthesis": synthesis_row,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.5: End-to-End Multimodal 10-K PDF RAG with DLP -> Model Armor."
    )
    parser.add_argument("--print-plan", action="store_true", help="Render pipeline plan offline.")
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
            and plan["break_it_docai_guards"]["layout_v1_chunk_blocked"]
            and plan["break_it_docai_guards"]["europe_west2_blocked"]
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
