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
"""Lesson 01.2 Demo: AI.GENERATE, Typed Scalars & Structured Outputs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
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
        "ai_generate_structured_catalog",
        """
WITH enriched_catalog AS (
  SELECT
    product_id,
    brand,
    category,
    retail_price,
    AI.GENERATE(
      CONCAT('Extract merchandising attributes for this retail item: ', rich_description),
      endpoint => 'gemini-3.8-flash',
      output_schema => 'primary_material STRING, target_season STRING, has_eco_claim BOOL, quality_tier STRING',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 160}}'
    ) AS enriched
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
  WHERE retail_price >= 30.0
  LIMIT 5
)
SELECT
  product_id,
  brand,
  category,
  retail_price,
  enriched.primary_material,
  enriched.target_season,
  enriched.has_eco_claim,
  enriched.quality_tier,
  enriched.status
FROM enriched_catalog
""".strip(),
    ),
    (
        "typed_scalar_generators",
        """
SELECT
  review_id,
  category,
  star_rating,
  AI.GENERATE_BOOL(
    CONCAT('Does this customer review mention a hardware or quality defect? ', review_text),
    endpoint => 'gemini-3.5-flash-lite'
  ).result AS mentions_defect,
  AI.GENERATE_INT(
    CONCAT('Assign an operational urgency integer from 1 (low) to 5 (critical): ', review_text),
    endpoint => 'gemini-3.5-flash-lite'
  ).result AS urgency_1_to_5,
  AI.GENERATE_DOUBLE(
    CONCAT('Estimate return probability between 0.0 and 1.0 for this review: ', review_text),
    endpoint => 'gemini-3.5-flash-lite'
  ).result AS return_probability
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
LIMIT 6
""".strip(),
    ),
    (
        "create_demo_gemini_table_model",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_gemini_table_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.8-flash'
)
""".strip(),
    ),
    (
        "ai_generate_table_merchandising",
        """
SELECT
  product_id,
  brand,
  seo_headline,
  target_audience,
  suggested_margin_band,
  status
FROM AI.GENERATE_TABLE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_gemini_table_model`,
  (
    SELECT
      product_id,
      brand,
      CONCAT('Produce merchandising metadata for: ', rich_description) AS prompt
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
    WHERE retail_price >= 50.0
    LIMIT 5
  ),
  STRUCT(
    'seo_headline STRING, target_audience STRING, suggested_margin_band STRING' AS output_schema,
    0.1 AS temperature,
    160 AS max_output_tokens
  )
)
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 01.2 Demo: AI.GENERATE, Typed Scalars & Structured Outputs."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 01.2 Demo Plan (Offline Render & Guardrail Audit) ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        est = estimate_workload_cost(
            bytes_scanned=10_485_760,
            tables_referenced=2,
            prompt_tokens=2_400,
            output_tokens=800,
            model=cfg.gemini_model,
        )
        print(f"\nReference FinOps Estimate: {est.format_summary()}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(f"=== Lesson 01.2 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            try:
                q_est = dry_run_query(raw_sql, cfg)
                print(
                    f"Step {idx} ({step_name}): bytes={q_est.total_bytes_processed:,} | "
                    f"est_usd=${q_est.estimated_usd:.6f}"
                )
            except Exception as exc:
                if "Not found" in str(exc) and "demo_gemini_table_model" in raw_sql:
                    print(f"Step {idx} ({step_name}): skipped dry-run (depends on DDL step 3)")
                else:
                    raise
        return 0

    print(f"=== Lesson 01.2 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"\nStep {idx} ({step_name}): {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "create_demo_gemini_table_model":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_gemini_table_model",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "01.2", "endpoint": cfg.gemini_model},
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
