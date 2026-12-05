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
"""Lesson 03.2 Demo: Autonomous Embeddings, CREATE AI INDEX & AI.SIMILARITY."""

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

STEP_SQL: tuple[tuple[str, str, bool], ...] = (
    (
        "create_autonomous_embed_table",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_filings_auto_emb` (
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
        "insert_autonomous_embed_rows",
        """
        INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_filings_auto_emb` (
          doc_id, ticker, filing_type, section_name, body_text
        )
        SELECT doc_id, ticker, filing_type, section_name, body_text
        FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
        """,
        True,
    ),
    (
        "materialize_separate_ai_index_table",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_bbc_ai_idx_corpus` AS
        SELECT article_id, category, title, article_excerpt
        FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
        WHERE category = 'business'
        LIMIT 100
        """,
        False,
    ),
    (
        "create_managed_ai_index",
        """
        CREATE AI INDEX IF NOT EXISTS demo_03_2_bbc_ai_idx
        ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_bbc_ai_idx_corpus`(title, article_excerpt)
        """,
        True,
    ),
    (
        "inspect_ai_indexes_metadata",
        """
        SELECT *
        FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.AI_INDEXES`
        LIMIT 20
        """,
        True,
    ),
    (
        "inspect_gc_background_jobs",
        """
        SELECT job_id, state, creation_time, total_slot_ms
        FROM `region-${BQ_LOCATION}`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
        WHERE STARTS_WITH(job_id, 'gc_')
          AND creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
        ORDER BY creation_time DESC
        LIMIT 20
        """,
        False,
    ),
    (
        "ga_ai_similarity_check",
        """
        SELECT
          doc_id,
          ticker,
          section_name,
          ROUND(
            AI.SIMILARITY(
              body_text,
              'Gross margin expansion, Adjusted EBITDA growth, and inference unit cost reduction'
            ),
            5
          ) AS similarity_score
        FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
        ORDER BY similarity_score DESC
        LIMIT 10
        """,
        False,
    ),
)


def run_break_it_mutual_exclusivity_check(cfg: BqAiConfig) -> dict[str, Any]:
    """Prove `bq_ai_lab.sql_guard` rejects conflicting AI INDEX + VECTOR INDEX / autonomous DDL."""
    conflict_vector_sql = render_sql_template(
        "CREATE VECTOR INDEX demo_conflict_v ON `${PROJECT_ID}.${BQ_DATASET}.shared_tbl`(emb) "
        "OPTIONS(index_type='IVF');\n"
        "CREATE AI INDEX demo_conflict_ai ON `${PROJECT_ID}.${BQ_DATASET}.shared_tbl`(body_text);",
        cfg,
    )
    res_vec = validate_sql_guardrails(conflict_vector_sql, location=cfg.bq_location)

    conflict_auto_sql = render_sql_template(
        "CREATE AI INDEX demo_conflict_auto ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_2_filings_auto_emb`(body_text);",
        cfg,
    )
    res_auto = validate_sql_guardrails(
        conflict_auto_sql,
        location=cfg.bq_location,
        existing_table_indexes={
            f"{cfg.bq_dataset}.demo_03_2_filings_auto_emb": {"autonomous_embedding"}
        },
    )
    return {
        "vector_plus_ai_index_blocked": not res_vec.ok,
        "vector_violation_codes": [v.code for v in res_vec.violations],
        "autonomous_plus_ai_index_blocked": not res_auto.ok,
        "autonomous_violation_codes": [v.code for v in res_auto.violations],
    }


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    """Render separate-table SQL statements and validate mutual-exclusivity guardrails offline."""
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
                "sql": rendered,
            }
        )
    return {
        "lesson": "03.2_autonomous_embeddings_and_ai_indexes",
        "vertical": "Capital Markets & Equity Research",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "capacity_rules": {
            "on_demand_max_rows": 1_000_000,
            "background_reservation_max_rows": 100_000_000,
            "background_job_prefix": "gc_",
            "supported_table_types": ["STANDARD_TABLE_ONLY"],
        },
        "break_it_mutual_exclusivity": run_break_it_mutual_exclusivity_check(cfg),
        "steps": steps,
    }


def run_sql_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    estimates: list[dict[str, Any]] = []
    for name, template, is_preview in STEP_SQL:
        try:
            est = dry_run_query(template.strip(), cfg)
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
    """Execute Lesson 03.2 live with graceful Preview fallback and GA AI.SIMILARITY verification."""
    summary: dict[str, Any] = {
        "lesson": "03.2_autonomous_embeddings_and_ai_indexes",
        "project_masked": cfg.masked_project_id,
        "break_it_mutual_exclusivity": run_break_it_mutual_exclusivity_check(cfg),
        "steps": [],
    }
    cap = max(cfg.max_bytes_billed, MIN_BYTES_BILLED)

    for name, template, is_preview in STEP_SQL:
        try:
            res = execute_query_guarded(template.strip(), cfg, max_bytes_billed=cap)
            rows = [dict(r) for r in res] if res is not None else []
            if name == "create_autonomous_embed_table":
                record_resource(
                    "bq_table",
                    f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_2_filings_auto_emb",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "03.2"},
                )
            elif name == "materialize_separate_ai_index_table":
                record_resource(
                    "bq_table",
                    f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_2_bbc_ai_idx_corpus",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "03.2"},
                )
            elif name == "create_managed_ai_index":
                record_resource(
                    "bq_ai_index",
                    f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_2_bbc_ai_idx_corpus:demo_03_2_bbc_ai_idx",
                    owner_tag=cfg.owner_tag,
                    metadata={"lesson": "03.2"},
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
                    "status": "preview_unavailable_fallback_to_ga",
                    "detail": f"{type(exc).__name__}: {str(exc)[:180]}",
                }
            )
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.2: Autonomous Embeddings, CREATE AI INDEX & AI.SIMILARITY."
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
        ok = all(s["guard_ok"] for s in plan["steps"]) and (
            plan["break_it_mutual_exclusivity"]["vector_plus_ai_index_blocked"]
            and plan["break_it_mutual_exclusivity"]["autonomous_plus_ai_index_blocked"]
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
