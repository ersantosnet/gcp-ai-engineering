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
"""Lesson 01.3 Demo: Managed AI Operators & GoogleSQL Pipe Syntax (|>)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "inline_ai_translate_ga",
        """
SELECT
  review_id,
  category,
  language_code,
  review_text,
  IF(
    language_code = 'en',
    review_text,
    AI.TRANSLATE(review_text, target_language => 'en')
  ) AS review_en
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
ORDER BY review_id
LIMIT 6
""".strip(),
    ),
    (
        "single_struct_if_classify_score",
        """
SELECT
  review_id,
  category,
  star_rating,
  order_value_usd,
  AI.CLASSIFY(
    review_text,
    categories => [
      STRUCT('sizing' AS category, 'Fit, dimensions, runs tight or loose' AS description),
      STRUCT('quality' AS category, 'Broken part, frayed material, firmware failure' AS description),
      STRUCT('packaging' AS category, 'Missing accessory or damaged box' AS description),
      STRUCT('positive' AS category, 'Satisfied customer praise with no complaint' AS description)
    ],
    endpoint => 'gemini-3.5-flash-lite'
  ) AS review_theme,
  AI.SCORE(
    ('Rate refund escalation urgency from 1 (happy customer) to 5 (immediate refund risk):', review_text),
    endpoint => 'gemini-3.5-flash-lite'
  ) AS urgency_score
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
WHERE AI.IF(
  ('Does this review report a product defect, fit issue, or missing item?', review_text),
  endpoint => 'gemini-3.5-flash-lite'
)
ORDER BY urgency_score DESC
LIMIT 10
""".strip(),
    ),
    (
        "pipe_syntax_translate_classify_agg",
        """
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
|> WHERE review_text IS NOT NULL
|> EXTEND IF(
     language_code = 'en',
     review_text,
     AI.TRANSLATE(review_text, target_language => 'en')
   ) AS review_en
|> EXTEND AI.CLASSIFY(
     review_en,
     categories => ['sizing', 'quality', 'packaging', 'positive'],
     endpoint => 'gemini-3.5-flash-lite'
   ) AS complaint_topic
|> EXTEND AI.SCORE(
     ('Score operational urgency from 1.0 (low) to 10.0 (critical):', review_en),
     endpoint => 'gemini-3.5-flash-lite'
   ) AS urgency_score
|> AGGREGATE
     COUNT(*) AS review_count,
     ROUND(AVG(urgency_score), 2) AS avg_urgency,
     ROUND(SUM(order_value_usd), 2) AS impacted_gmv_usd,
     AI.AGG(
       review_en,
       'Summarize customer themes and one merchandising action in 2 concise sentences.',
       endpoint => 'gemini-3.8-flash'
     ) AS executive_brief
   GROUP BY complaint_topic
|> ORDER BY avg_urgency DESC
|> LIMIT 10
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 01.3 Demo: Managed AI Operators & Pipe Syntax."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 01.3 Demo Plan (Offline Render & Guardrail Audit) ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail failure in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK, warnings={len(guard.warnings)}] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        print(f"=== Lesson 01.3 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
            est = dry_run_query(raw_sql, cfg)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    print(f"=== Lesson 01.3 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"\nStep {idx} ({step_name}): {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
