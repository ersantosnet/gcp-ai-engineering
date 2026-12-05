#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 01.1 Demo: Connections, Remote Models & Canonical Model Routing.

Supports:
  --print-plan   Offline SQL rendering, guardrail validation, and model-routing plan (no credentials).
  --sql-dry-run  Live BigQuery dry-run byte and cost estimation ($0 billed).
  (default)      Guarded live BigQuery execution (`maximum_bytes_billed >= 50 MiB`).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import (  # noqa: E402
    CANONICAL_MODELS,
    BqAiConfig,
    mask_identifier,
    resolve_model_location,
)
from bq_ai_lab.datasets import build_billing_project_kwargs  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "explore_retail_catalog",
        """
SELECT
  product_id,
  brand,
  category,
  department,
  retail_price,
  rich_description
FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
WHERE retail_price >= 40.0
ORDER BY retail_price DESC
LIMIT 5
""".strip(),
    ),
    (
        "create_demo_gemini_flash_remote",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_gemini_flash_remote`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.8-flash'
)
""".strip(),
    ),
    (
        "create_demo_gemini_lite_remote",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_gemini_lite_remote`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.5-flash-lite'
)
""".strip(),
    ),
    (
        "audit_retail_dataset_tables",
        """
SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name IN ('v_ecommerce_products', 'retail_multilingual_reviews', 'support_tickets')
ORDER BY table_name
""".strip(),
    ),
    (
        "compare_default_and_explicit_connections",
        """
SELECT
  product_id,
  brand,
  AI.GENERATE(
    CONCAT('Write a concise 8-word storefront tagline for: ', rich_description),
    endpoint => 'gemini-3.8-flash',
    model_params => JSON '{"generation_config": {"temperature": 0.2, "max_output_tokens": 48}}'
  ).result AS default_conn_tagline,
  AI.GENERATE(
    CONCAT('Assign one 2-word merchandising theme for: ', rich_description),
    connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
    endpoint => 'gemini-3.5-flash-lite',
    model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 32}}'
  ).result AS explicit_conn_theme
FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
WHERE retail_price >= 40.0
LIMIT 5
""".strip(),
    ),
)

CREATED_MODELS: tuple[str, ...] = (
    "demo_gemini_flash_remote",
    "demo_gemini_lite_remote",
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 01.1 Demo: Connections, Remote Models & Model Routing."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--print-plan",
        action="store_true",
        help="Render SQL and verify guardrails offline without calling GCP APIs.",
    )
    mode.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run free BigQuery dry-run byte estimation on each SQL step.",
    )
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 01.1 Demo Plan (Offline Render & Guardrail Audit) ===")
    print(
        f"Project: {cfg.masked_project_id or 'my-project-id'} | "
        f"Dataset: {cfg.bq_dataset} ({cfg.bq_location}) | "
        f"Connection: {cfg.bq_connection} | Cap: {cfg.max_bytes_billed:,} B"
    )
    print("\nCanonical Model Routing Matrix:")
    for model_id in CANONICAL_MODELS:
        print(f"  - {model_id:28s} -> location={resolve_model_location(model_id)}")

    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)

    finops = estimate_workload_cost(
        bytes_scanned=10_485_760,
        tables_referenced=1,
        prompt_tokens=1_200,
        output_tokens=400,
        model=cfg.gemini_model,
    )
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(
        f"=== Lesson 01.1 SQL Dry-Run ($0 Billed) · project={mask_identifier(cfg.project_id)} ==="
    )
    total_bytes = 0
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        est = dry_run_query(raw_sql, cfg)
        total_bytes += est.total_bytes_processed
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
        )
    print(f"Total dry-run bytes across {len(DEMO_STEPS)} steps: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 01.1 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        result = execute_query_guarded(
            raw_sql,
            cfg,
            max_bytes_billed=cfg.max_bytes_billed,
        )
        rows = [dict(r) for r in result] if result is not None else []
        print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "create_demo_gemini_flash_remote":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_gemini_flash_remote",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "01.1", "endpoint": cfg.gemini_model},
            )
        elif step_name == "create_demo_gemini_lite_remote":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_gemini_lite_remote",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "01.1", "endpoint": cfg.gemini_lite_model},
            )

    from google.cloud import bigquery

    bq_client = bigquery.Client(**build_billing_project_kwargs(cfg))
    registered = [
        {
            "model_id": m.model_id,
            "model_type": m.model_type,
            "location": m.location,
            "created": str(m.created),
        }
        for m in bq_client.list_models(f"{cfg.project_id}.{cfg.bq_dataset}")
        if m.model_id in CREATED_MODELS
    ]
    print(f"\nModels API Audit (client.list_models): found {len(registered)} model(s)")
    for item in registered:
        print(" ", item)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        return run_print_plan(BqAiConfig.from_env())
    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        return run_dry_run(cfg)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
