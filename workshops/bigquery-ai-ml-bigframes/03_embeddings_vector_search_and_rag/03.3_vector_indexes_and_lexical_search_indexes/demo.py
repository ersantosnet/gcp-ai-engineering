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
"""Lesson 03.3 Demo: Vector Indexes (IVF & TREE_AH) & Lexical Search Indexes."""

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

STEP_SQL: tuple[tuple[str, str], ...] = (
    (
        "create_embedded_filings_ivf_table",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf` AS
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
            ELSE FORMAT('DOC-SYN-%05d', seq_id)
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
        "create_ivf_vector_index_with_storing",
        """
        CREATE OR REPLACE VECTOR INDEX demo_03_3_ivf_idx
        ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`(content_embedding)
        STORING(ticker, section_name)
        OPTIONS (index_type = 'IVF', distance_type = 'COSINE')
        """,
    ),
    (
        "create_colocated_lexical_search_index",
        """
        CREATE SEARCH INDEX IF NOT EXISTS demo_03_3_lex_idx
        ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`(body_text)
        OPTIONS (analyzer = 'LOG_ANALYZER')
        """,
    ),
    (
        "create_tree_ah_table",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_tree_ah` AS
        SELECT doc_id, ticker, filing_type, section_name, body_text, content_embedding
        FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`
        """,
    ),
    (
        "create_tree_ah_vector_index",
        """
        CREATE OR REPLACE VECTOR INDEX demo_03_3_tree_ah_idx
        ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_tree_ah`(content_embedding)
        STORING(ticker, filing_type)
        OPTIONS (index_type = 'TREE_AH', distance_type = 'COSINE')
        """,
    ),
    (
        "debug_text_analyze_tokenizers",
        """
        SELECT
          doc_id,
          ticker,
          TEXT_ANALYZE(body_text, analyzer => 'LOG_ANALYZER') AS log_tokens,
          TEXT_ANALYZE(
            body_text,
            analyzer => 'PATTERN_ANALYZER',
            analyzer_options => '{"patterns": ["[A-Z]{2,6}|[0-9]+%"]}'
          ) AS pattern_tokens,
          TEXT_ANALYZE(doc_id, analyzer => 'NO_OP_ANALYZER') AS exact_id_token
        FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`
        ORDER BY doc_id ASC
        LIMIT 5
        """,
    ),
    (
        "lexical_search_probe",
        """
        SELECT doc_id, ticker, section_name, body_text
        FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_3_filings_ivf`
        WHERE SEARCH(body_text, 'gross margin')
        ORDER BY doc_id ASC
        LIMIT 10
        """,
    ),
    (
        "inspect_vector_index_health",
        """
        SELECT *
        FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEXES`
        LIMIT 20
        """,
    ),
)


def compute_probe_speedup_table() -> list[dict[str, float]]:
    """Compute approximate ANN scan fractions and speedup factors for intuition reporting."""
    return [
        {
            "fraction_lists_to_search": frac,
            "approx_speedup_x": round(1.0 / frac, 1),
            "scanned_rows_per_10m": int(round(10_000_000 * frac)),
        }
        for frac in (0.01, 0.05, 0.10, 0.25, 1.00)
    ]


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    steps: list[dict[str, Any]] = []
    for name, template in STEP_SQL:
        rendered = render_sql_template(template.strip(), cfg)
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
        "vertical": "Capital Markets & Equity Research",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "probe_speedup_intuition": compute_probe_speedup_table(),
        "steps": steps,
    }


def run_sql_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    estimates: list[dict[str, Any]] = []
    for name, template in STEP_SQL:
        try:
            est = dry_run_query(template.strip(), cfg)
            estimates.append(
                {
                    "step": name,
                    "status": "ok",
                    "total_bytes_processed": est.total_bytes_processed,
                    "estimated_usd": est.estimated_usd,
                }
            )
        except Exception as exc:  # noqa: BLE001
            estimates.append(
                {
                    "step": name,
                    "status": "ddl_dependency_or_error",
                    "detail": f"{type(exc).__name__}: {str(exc)[:180]}",
                }
            )
    return estimates


def run_live(cfg: BqAiConfig) -> dict[str, Any]:
    cap = max(cfg.max_bytes_billed, MIN_BYTES_BILLED)
    results: dict[str, Any] = {
        "lesson": "03.3_vector_indexes_and_lexical_search_indexes",
        "project_masked": cfg.masked_project_id,
        "steps": [],
    }
    for name, template in STEP_SQL:
        res = execute_query_guarded(template.strip(), cfg, max_bytes_billed=cap)
        rows = [dict(r) for r in res] if res is not None else []
        if name == "create_embedded_filings_ivf_table":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_3_filings_ivf",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "03.3"},
            )
        elif name == "create_tree_ah_table":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_3_filings_tree_ah",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "03.3"},
            )
        results["steps"].append({"step": name, "row_count": len(rows), "sample": rows[:5]})
    return results


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.3: Vector Indexes (IVF & TREE_AH) & Lexical Search Indexes."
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
        return 0 if all(s["guard_ok"] for s in plan["steps"]) else 1

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(json.dumps({"mode": "sql_dry_run", "estimates": run_sql_dry_run(cfg)}, indent=2))
        return 0

    print(json.dumps(run_live(cfg), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
