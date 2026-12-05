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
"""Lesson 01.4 Demo: Token Budgeting (AI.COUNT_TOKENS), Distillation & AI FinOps."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import MIN_BYTES_BILLED, BqAiConfig, mask_identifier  # noqa: E402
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
        "preflight_ai_count_tokens",
        """
WITH token_audit AS (
  SELECT
    review_id,
    category,
    AI.COUNT_TOKENS(
      CONCAT('Classify defect type and urgency for retail review: ', review_text),
      endpoint => 'gemini-3.8-flash'
    ) AS token_info
  FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
  LIMIT 25
)
SELECT
  COUNT(*) AS audited_rows,
  SUM(token_info.result) AS total_prompt_tokens,
  ROUND(AVG(token_info.result), 1) AS avg_tokens_per_row,
  MAX(token_info.result) AS max_tokens_per_row
FROM token_audit
""".strip(),
    ),
    (
        "cte_deduplicated_ai_generate",
        """
WITH distinct_categories AS (
  SELECT DISTINCT
    department,
    category
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products`
  WHERE category IS NOT NULL
  ORDER BY department, category
  LIMIT 8
),
enriched_categories AS (
  SELECT
    department,
    category,
    AI.GENERATE(
      CONCAT('Provide a 6-word merchandising positioning tagline for ', department, ' - ', category),
      endpoint => 'gemini-3.5-flash-lite',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 32}}'
    ).result AS positioning_tagline
  FROM distinct_categories
)
SELECT
  p.product_id,
  p.brand,
  p.department,
  p.category,
  e.positioning_tagline
FROM `${PROJECT_ID}.${BQ_DATASET}.v_ecommerce_products` AS p
INNER JOIN enriched_categories AS e
  USING (department, category)
ORDER BY p.product_id
LIMIT 10
""".strip(),
    ),
    (
        "minimize_cost_with_embeddings",
        """
WITH templates AS (
  SELECT
    0 AS bucket,
    'Outerwear' AS expected_category,
    'Waterproof winter parka zipper broke after rainstorm' AS base_text,
    [0.95, 0.05, 0.05, 0.05, 0.85, 0.10, 0.15, 0.05] AS review_embedding
  UNION ALL
  SELECT
    1,
    'Footwear',
    'Running shoe sole separated during marathon training',
    [0.05, 0.95, 0.05, 0.05, 0.10, 0.85, 0.05, 0.15]
  UNION ALL
  SELECT
    2,
    'Electronics',
    'Bluetooth headphones battery stopped charging',
    [0.05, 0.05, 0.95, 0.05, 0.15, 0.10, 0.85, 0.05]
  UNION ALL
  SELECT
    3,
    'Home',
    'Ceramic pour-over kettle arrived intact and looks great',
    [0.05, 0.05, 0.05, 0.95, 0.05, 0.15, 0.10, 0.85]
),
scaled_reviews AS (
  SELECT
    idx AS review_id,
    t.expected_category,
    CONCAT(t.base_text, ' #', CAST(idx AS STRING)) AS review_text,
    t.review_embedding
  FROM UNNEST(GENERATE_ARRAY(1, 1700)) AS idx
  INNER JOIN templates AS t
    ON MOD(idx, 4) = t.bucket
),
distilled AS (
  SELECT
    review_id,
    expected_category,
    AI.CLASSIFY(
      ('Classify this retail product review into one category:', review_text),
      categories => ['Outerwear', 'Footwear', 'Electronics', 'Home'],
      embeddings => review_embedding,
      optimization_mode => 'MINIMIZE_COST'
    ) AS distilled_category
  FROM scaled_reviews
)
SELECT
  expected_category,
  distilled_category,
  COUNT(*) AS classified_rows
FROM distilled
GROUP BY expected_category, distilled_category
ORDER BY classified_rows DESC
LIMIT 10
""".strip(),
    ),
)

FALLBACK_STANDARD_CLASSIFY_SQL = """
SELECT
  review_id,
  category,
  AI.CLASSIFY(
    review_text,
    categories => ['Outerwear', 'Footwear', 'Electronics', 'Home'],
    endpoint => 'gemini-3.5-flash-lite'
  ) AS classified_category
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
ORDER BY review_id
LIMIT 6
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 01.4 Demo: Token Budgeting, Distillation & AI FinOps."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render FinOps plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 01.4 Demo Plan (Offline Render & FinOps Model) ===")
        print(f"Minimum billing cap floor: {MIN_BYTES_BILLED:,} B (50 MiB)")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)

        for label, model_name in (
            ("Flash-Lite (triage)", cfg.gemini_lite_model),
            ("Flash (balanced)", cfg.gemini_model),
            ("Argon (deep reasoning)", cfg.gemini_pro_model),
        ):
            est = estimate_workload_cost(
                bytes_scanned=18_500_000,
                tables_referenced=2,
                prompt_tokens=9_000_000,
                output_tokens=2_000_000,
                model=model_name,
            )
            print(f"\n50K-row FinOps Projection [{label}]: {est.format_summary()}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(f"=== Lesson 01.4 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            est = dry_run_query(raw_sql, cfg)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    print(f"=== Lesson 01.4 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    measured_tokens = 0
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        if step_name == "minimize_cost_with_embeddings":
            try:
                res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
            except Exception as exc:
                print(
                    f"\nStep {idx} ({step_name}): MINIMIZE_COST live diagnostic "
                    f"({str(exc)[:180]}); falling back to standard AI.CLASSIFY on 6 retail rows."
                )
                res = execute_query_guarded(
                    FALLBACK_STANDARD_CLASSIFY_SQL, cfg, max_bytes_billed=cfg.max_bytes_billed
                )
        else:
            res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"\nStep {idx} ({step_name}): {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "preflight_ai_count_tokens" and rows:
            measured_tokens = int(rows[0].get("total_prompt_tokens") or 0)

    live_est = estimate_workload_cost(
        bytes_scanned=MIN_BYTES_BILLED,
        tables_referenced=2,
        prompt_tokens=measured_tokens,
        output_tokens=max(100, measured_tokens // 3),
        model=cfg.gemini_model,
    )
    print(f"\nMeasured Live FinOps Summary: {live_est.format_summary()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
