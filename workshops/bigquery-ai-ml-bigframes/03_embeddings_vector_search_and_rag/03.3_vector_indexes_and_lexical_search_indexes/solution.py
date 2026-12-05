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
"""Lesson 03.3 Reference Solution: Co-Located TREE_AH Vector Index + PATTERN_ANALYZER Search Index."""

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
        "create_solution_embedded_table",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_3_research_indexed` AS
        WITH seeded AS (
          SELECT
            ROW_NUMBER() OVER (ORDER BY doc_id) - 1 AS slot_idx,
            COUNT(*) OVER () AS n_seed,
            doc_id AS base_doc_id,
            ticker AS base_ticker,
            filing_type,
            section_name,
            body_text
          FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
        )
        SELECT
          CASE
            WHEN seq_id <= s.n_seed THEN s.base_doc_id
            ELSE FORMAT('DOC-SOL-%05d', seq_id)
          END AS doc_id,
          CASE
            WHEN seq_id <= s.n_seed THEN s.base_ticker
            ELSE ['ACME', 'VRTX', 'CLD9', 'FINX', 'QANT'][OFFSET(MOD(seq_id, 5))]
          END AS ticker,
          s.filing_type,
          s.section_name,
          CASE
            WHEN seq_id <= s.n_seed THEN s.body_text
            ELSE CONCAT(
              ['ACME', 'VRTX', 'CLD9', 'FINX', 'QANT'][OFFSET(MOD(seq_id, 5))],
              ' Q4 filing note #',
              CAST(seq_id AS STRING),
              ': ',
              s.body_text
            )
          END AS body_text,
          [
            COS(seq_id * 0.13) / 2.0,
            SIN(seq_id * 0.13) / 2.0,
            COS(seq_id * 0.29) / 2.0,
            SIN(seq_id * 0.29) / 2.0,
            COS(seq_id * 0.47) / 2.0,
            SIN(seq_id * 0.47) / 2.0,
            COS(seq_id * 0.71) / 2.0,
            SIN(seq_id * 0.71) / 2.0
          ] AS content_embedding
        FROM UNNEST(GENERATE_ARRAY(1, 5050)) AS seq_id
        JOIN seeded AS s
          ON MOD(seq_id - 1, s.n_seed) = s.slot_idx
        """,
    ),
    (
        "create_solution_tree_ah_index",
        """
        CREATE OR REPLACE VECTOR INDEX solution_03_3_tree_ah_idx
        ON `${PROJECT_ID}.${BQ_DATASET}.solution_03_3_research_indexed`(content_embedding)
        STORING(ticker, section_name)
        OPTIONS (index_type = 'TREE_AH', distance_type = 'COSINE')
        """,
    ),
    (
        "create_solution_pattern_search_index",
        """
        CREATE SEARCH INDEX IF NOT EXISTS solution_03_3_pattern_lex_idx
        ON `${PROJECT_ID}.${BQ_DATASET}.solution_03_3_research_indexed`(body_text)
        OPTIONS (
          analyzer = 'PATTERN_ANALYZER',
          analyzer_options = '{"patterns": ["[A-Z]{2,6}|[0-9]+%|[A-Za-z0-9_-]{3,}"]}'
        )
        """,
    ),
    (
        "verify_text_analyze_and_search",
        """
        SELECT
          doc_id,
          ticker,
          ARRAY_LENGTH(TEXT_ANALYZE(body_text, analyzer => 'LOG_ANALYZER')) AS log_token_count,
          TEXT_ANALYZE(
            body_text,
            analyzer => 'PATTERN_ANALYZER',
            analyzer_options => '{"patterns": ["[A-Z]{2,6}|[0-9]+%"]}'
          ) AS financial_pattern_tokens,
          SEARCH(body_text, 'ACME OR EBITDA OR DLP') AS matched_exact_terms
        FROM `${PROJECT_ID}.${BQ_DATASET}.solution_03_3_research_indexed`
        ORDER BY doc_id ASC
        LIMIT 10
        """,
    ),
    (
        "audit_vector_index_metadata",
        """
        SELECT *
        FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEXES`
        WHERE table_name = 'solution_03_3_research_indexed'
        LIMIT 10
        """,
    ),
)


def build_colocated_vector_and_lexical_indexes(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute Lesson 03.3 solution live and assert tokenizer & index metadata outputs."""
    cap = max(cfg.max_bytes_billed, MIN_BYTES_BILLED)
    outputs: dict[str, list[dict[str, Any]]] = {}
    for name, sql_tmpl in SOLUTION_STEPS:
        res = execute_query_guarded(sql_tmpl.strip(), cfg, max_bytes_billed=cap)
        rows = [dict(r) for r in res] if res is not None else []
        outputs[name] = rows
        if name == "create_solution_embedded_table":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_03_3_research_indexed",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "03.3_solution"},
            )

    tok_rows = outputs["verify_text_analyze_and_search"]
    assert tok_rows, "Expected TEXT_ANALYZE and SEARCH verification rows."
    assert all(int(r["log_token_count"]) > 0 for r in tok_rows)
    assert any(bool(r["matched_exact_terms"]) for r in tok_rows)

    return {
        "lesson": "03.3_vector_indexes_and_lexical_search_indexes",
        "mode": "solution_live",
        "project_masked": cfg.masked_project_id,
        "tokenization_sample": tok_rows[:5],
        "vector_index_metadata": outputs["audit_vector_index_metadata"],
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
                "sql": rendered,
            }
        )
    return {
        "lesson": "03.3_vector_indexes_and_lexical_search_indexes",
        "mode": "solution_print_plan",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "steps": steps,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 03.3 Reference Solution.")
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

    print(json.dumps(build_colocated_vector_and_lexical_indexes(cfg), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
