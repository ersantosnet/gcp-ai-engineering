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
"""Lesson 03.1 Demo: Text, Multimodal & Open-Model Embeddings in BigQuery."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import MIN_BYTES_BILLED, BqAiConfig  # noqa: E402
from bq_ai_lab.datasets import resolve_dataset_spec  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_SQL_PATH = LESSON_DIR / "demo.sql"

STEP_SQL: tuple[tuple[str, str], ...] = (
    (
        "create_filings_embeddings",
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_filings_embeddings` AS
        WITH embedded AS (
          SELECT
            doc_id,
            ticker,
            filing_type,
            section_name,
            body_text,
            AI.EMBED(body_text, endpoint => 'text-embedding-005') AS text_emb,
            AI.EMBED(body_text, endpoint => 'gemini-embedding-2') AS unified_emb
          FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
        )
        SELECT
          doc_id,
          ticker,
          filing_type,
          section_name,
          body_text,
          text_emb.result AS text_embedding_005,
          ARRAY_LENGTH(text_emb.result) AS text_dim,
          unified_emb.result AS gemini_embedding_2,
          ARRAY_LENGTH(unified_emb.result) AS unified_dim
        FROM embedded
        WHERE text_emb.status = ''
          AND unified_emb.status = ''
        """,
    ),
    (
        "create_remote_embed_model",
        """
        CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_text_embed_model`
        REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
        OPTIONS (ENDPOINT = 'text-embedding-005')
        """,
    ),
    (
        "ai_generate_embedding_bbc",
        """
        SELECT
          article_id,
          category,
          title,
          ARRAY_LENGTH(embedding) AS embedding_dim,
          status
        FROM AI.GENERATE_EMBEDDING(
          MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_text_embed_model`,
          (
            SELECT
              article_id,
              category,
              title,
              CONCAT(title, ': ', SUBSTR(article_excerpt, 1, 500)) AS content
            FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
            WHERE category = 'business'
            LIMIT 10
          ),
          STRUCT('RETRIEVAL_DOCUMENT' AS task_type, 768 AS output_dimensionality)
        )
        WHERE status = ''
        LIMIT 10
        """,
    ),
    (
        "compare_ml_distance_metrics",
        """
        WITH query_vec AS (
          SELECT
            AI.EMBED(
              'Gross margin expansion, Adjusted EBITDA growth, and lower inference unit costs',
              endpoint => 'text-embedding-005'
            ).result AS q_emb
        )
        SELECT
          f.doc_id,
          f.section_name,
          ROUND(ML.DISTANCE(q.q_emb, f.text_embedding_005, 'COSINE'), 5) AS cosine_distance,
          ROUND(ML.DISTANCE(q.q_emb, f.text_embedding_005, 'EUCLIDEAN'), 5) AS l2_distance,
          ROUND(ML.DISTANCE(q.q_emb, f.text_embedding_005, 'MANHATTAN'), 5) AS manhattan_distance
        FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_filings_embeddings` AS f
        CROSS JOIN query_vec AS q
        ORDER BY cosine_distance ASC
        LIMIT 10
        """,
    ),
)


def verify_unit_norm_metric_identity() -> dict[str, float]:
    """Demonstrate mathematically that L2^2 == 2 * cosine_distance on unit-normalized vectors."""
    q = np.array([0.8, 0.6], dtype=np.float64)
    v = np.array([0.6, 0.8], dtype=np.float64)
    cos_dist = 1.0 - float(np.dot(q, v) / (np.linalg.norm(q) * np.linalg.norm(v)))
    l2_sq = float(np.sum((q - v) ** 2))
    return {
        "cosine_distance": round(cos_dist, 6),
        "squared_l2_distance": round(l2_sq, 6),
        "two_times_cosine": round(2.0 * cos_dist, 6),
    }


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    """Render SQL templates and validate every statement against `bq_ai_lab.sql_guard`."""
    dataset_spec = resolve_dataset_spec("capital_markets")
    rendered_steps: list[dict[str, Any]] = []
    for name, template in STEP_SQL:
        rendered = render_sql_template(template.strip(), cfg)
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
    break_it_sql = "".join(
        (
            "SELECT AI.EMBED(body_text, ",
            "connection_id ",
            "=> 'DEFAULT') FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`",
        )
    )
    break_it_guard = validate_sql_guardrails(
        break_it_sql,
        location=cfg.bq_location,
    )
    return {
        "lesson": "03.1_text_multimodal_and_open_embeddings",
        "vertical": "Capital Markets & Equity Research",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "bq_location": cfg.bq_location,
        "dataset": cfg.bq_dataset,
        "primary_public_dataset": dataset_spec.fqn,
        "max_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "models": {
            "unified_multimodal": cfg.embedding_model,
            "text_retrieval": cfg.text_embedding_model,
            "visual_multimodal": cfg.multimodal_embedding_model,
            "open_maas_reference": "embeddinggemma-300m",
        },
        "metric_identity_check": verify_unit_norm_metric_identity(),
        "break_it_default_conn_blocked": not break_it_guard.ok,
        "steps": rendered_steps,
    }


def run_sql_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    """Run free BigQuery dry-run estimates across Lesson 03.1 statements."""
    estimates: list[dict[str, Any]] = []
    for name, template in STEP_SQL:
        try:
            est = dry_run_query(template.strip(), cfg)
            estimates.append(
                {
                    "step": name,
                    "status": "ok",
                    "total_bytes_processed": est.total_bytes_processed,
                    "billed_bytes_floor": est.billed_bytes_floor,
                    "estimated_usd": est.estimated_usd,
                    "schema_fields": est.schema_fields,
                }
            )
        except Exception as exc:  # noqa: BLE001
            estimates.append(
                {
                    "step": name,
                    "status": "ddl_dependency_or_error",
                    "detail": f"{type(exc).__name__}: {str(exc)[:200]}",
                }
            )
    return estimates


def run_live(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute Lesson 03.1 live against BigQuery with >=50 MiB billing cap and ledger tracking."""
    results: dict[str, Any] = {
        "lesson": "03.1_text_multimodal_and_open_embeddings",
        "project_masked": cfg.masked_project_id,
        "steps": [],
    }
    table_fqn = f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_1_filings_embeddings"
    model_fqn = f"{cfg.project_id}.{cfg.bq_dataset}.demo_03_1_text_embed_model"

    for name, template in STEP_SQL:
        rows_iter = execute_query_guarded(
            template.strip(),
            cfg,
            max_bytes_billed=max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        )
        rows = [dict(r) for r in rows_iter] if rows_iter is not None else []
        if name == "create_filings_embeddings":
            record_resource("bq_table", table_fqn, owner_tag=cfg.owner_tag, metadata={"lesson": "03.1"})
        elif name == "create_remote_embed_model":
            record_resource("bq_model", model_fqn, owner_tag=cfg.owner_tag, metadata={"lesson": "03.1"})
        results["steps"].append({"step": name, "row_count": len(rows), "sample": rows[:5]})

    cost = estimate_workload_cost(bytes_scanned=10 * 1024 * 1024, tables_referenced=2)
    results["estimated_scan_usd"] = round(cost.bq_scan_usd, 6)
    return results


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 03.1: Text, Multimodal & Open-Model Embeddings in BigQuery."
    )
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Render SQL templates and run local guardrail checks offline (0 GCP spend).",
    )
    parser.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run free live BigQuery dry-run byte and cost estimates.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        plan = build_plan(cfg)
        print(json.dumps(plan, indent=2, default=str))
        return 0 if all(step["guard_ok"] for step in plan["steps"]) else 1

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        summary = {
            "mode": "sql_dry_run",
            "project_masked": cfg.masked_project_id,
            "estimates": run_sql_dry_run(cfg),
        }
        print(json.dumps(summary, indent=2, default=str))
        return 0

    output = run_live(cfg)
    print(json.dumps(output, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
