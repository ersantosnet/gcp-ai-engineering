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
"""Lesson 09.1 Demo: Conversational Analytics, Data Agents & BigQuery Studio AI.

Supports:
  --print-plan   Offline Data Agent 3-tier context manifest, A2A spec, and SQL guardrail check.
  --sql-dry-run  Live BigQuery dry-run byte estimation ($0 billed) over curated views & @param SQL.
  (default)      Guarded live BigQuery execution (`maximum_bytes_billed >= 50 MiB`).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import MIN_BYTES_BILLED, BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

VERIFIED_PARAM_SQL = """
SELECT
  ticket_id,
  customer_tier,
  product_area,
  arr_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
WHERE customer_tier = @customer_tier
  AND arr_usd >= @min_arr_usd
ORDER BY arr_usd DESC
LIMIT 10
""".strip()

DEMO_STEPS: tuple[tuple[str, str, dict[str, Any] | None, bool], ...] = (
    (
        "create_demo_kpi_semantic_view",
        """
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.demo_enterprise_kpi_semantic_view` AS
SELECT
  ticket_id,
  customer_tier,
  product_area,
  arr_usd,
  CASE
    WHEN arr_usd >= 150000.0 THEN 'strategic_tier'
    WHEN arr_usd >= 50000.0 THEN 'mid_market_tier'
    ELSE 'growth_tier'
  END AS arr_band,
  ticket_text
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
""".strip(),
        None,
        False,
    ),
    (
        "verified_param_support_arr",
        VERIFIED_PARAM_SQL,
        {"customer_tier": "Enterprise", "min_arr_usd": 150000.0},
        True,
    ),
    (
        "retail_margin_data_canvas_query",
        """
SELECT
  department,
  category,
  COUNT(*) AS sku_count,
  ROUND(AVG(retail_price), 2) AS avg_retail_price_usd,
  ROUND(AVG(SAFE_DIVIDE(retail_price - cost, retail_price)) * 100.0, 2) AS avg_gross_margin_pct
FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
WHERE retail_price > 0
GROUP BY department, category
ORDER BY sku_count DESC
LIMIT 10
""".strip(),
        None,
        True,
    ),
    (
        "dataset_insights_table_inventory",
        """
SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name IN (
  'support_tickets',
  'v_ecommerce_products',
  'sec_filings_parsed',
  'energy_iot_grid_telemetry',
  'agent_events'
)
ORDER BY table_name
""".strip(),
        None,
        True,
    ),
)


def build_data_agent_manifest(cfg: BqAiConfig) -> dict[str, Any]:
    """Build a 3-tier priority BigQuery Data Agent + A2A export configuration."""
    return {
        "agent_name": "enterprise_cross_industry_data_agent",
        "location": cfg.bq_location,
        "dataset": cfg.bq_dataset,
        "maximum_bytes_billed": max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        "context_priority_order": [
            "1_verified_parameterized_queries",
            "2_knowledge_catalog_glossaries",
            "3_agent_instructions",
        ],
        "verified_queries": [
            {
                "id": "vq_enterprise_arr_risk",
                "intent": "List open high-ARR support tickets by customer tier",
                "parameters": {"customer_tier": "STRING", "min_arr_usd": "FLOAT64"},
                "sql": render_sql_template(VERIFIED_PARAM_SQL, cfg),
            }
        ],
        "glossaries": [
            {
                "term": "Impacted ARR",
                "source": "dataplex_knowledge_catalog",
                "expression": "SUM(arr_usd) over open support_tickets rows",
            },
            {
                "term": "Gross Margin Pct",
                "source": "dataplex_knowledge_catalog",
                "expression": "AVG(SAFE_DIVIDE(retail_price - cost, retail_price)) * 100",
            },
        ],
        "instructions": (
            "Prefer verified parameterized queries first. Express revenue in USD, "
            "always cap result rows to <= 25, and cite the source view name."
        ),
        "a2a_export": {
            "protocol": "A2A",
            "registration_target": "Gemini Enterprise Agent Gallery",
            "capabilities": ["verified_sql", "data_canvas_charts", "table_insights"],
        },
        "data_engineering_agent_guidelines": {
            "workspace_file": "GEMINI.MD",
            "pipeline_format": "Dataform .sqlx",
            "naming_convention": "Prefix demo views with demo_ and solution views with solution_",
        },
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 09.1 Demo: Conversational Analytics, Data Agents & Studio AI."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--print-plan",
        action="store_true",
        help="Render Data Agent manifest and validate SQL offline without GCP credentials.",
    )
    mode.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run free live BigQuery dry-run byte estimation on every SQL step.",
    )
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 09.1 Demo Plan (Offline Render & Data Agent Audit) ===")
    manifest = build_data_agent_manifest(cfg)
    print(json.dumps(manifest, indent=2))
    for idx, (step_name, raw_sql, _params, readonly) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(
            rendered,
            location=cfg.bq_location,
            readonly_only=readonly,
        )
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [readonly={readonly}, guard=OK] ---")
        print(rendered)
    finops = estimate_workload_cost(bytes_scanned=10_485_760, tables_referenced=2)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(
        f"=== Lesson 09.1 SQL Dry-Run ($0 Billed) · project={mask_identifier(cfg.project_id)} ==="
    )
    total_bytes = 0
    for idx, (step_name, raw_sql, params, readonly) in enumerate(DEMO_STEPS, start=1):
        est = dry_run_query(raw_sql, cfg, params=params, readonly_only=readonly)
        total_bytes += est.total_bytes_processed
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
        )
    print(f"Total dry-run bytes across {len(DEMO_STEPS)} steps: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 09.1 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    manifest = build_data_agent_manifest(cfg)
    print(
        f"Data Agent '{manifest['agent_name']}' | byte_cap={manifest['maximum_bytes_billed']:,} B | "
        f"priority={manifest['context_priority_order']}"
    )
    for idx, (step_name, raw_sql, params, readonly) in enumerate(DEMO_STEPS, start=1):
        result = execute_query_guarded(
            raw_sql,
            cfg,
            max_bytes_billed=cfg.max_bytes_billed,
            params=params,
            readonly_only=readonly,
        )
        rows = [dict(r) for r in result] if result is not None else []
        print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "create_demo_kpi_semantic_view":
            record_resource(
                "bq_view",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_enterprise_kpi_semantic_view",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "09.1", "scope": "demo"},
            )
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
