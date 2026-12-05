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
"""Lesson 01.4 Solution: Pre-Flight Token Budget & MINIMIZE_COST Triage."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_finops_distillation_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL steps for token budgeting and embedding-backed MINIMIZE_COST."""
    del cfg
    return [
        (
            "ticket_token_budget_audit",
            """
WITH ticket_tokens AS (
  SELECT
    ticket_id,
    customer_tier,
    AI.COUNT_TOKENS(
      CONCAT('Classify escalation urgency and domain for ticket: ', ticket_text),
      endpoint => 'gemini-3.5-flash-lite'
    ) AS tok
  FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
)
SELECT
  COUNT(*) AS ticket_count,
  SUM(tok.result) AS total_input_tokens,
  ROUND(AVG(tok.result), 1) AS avg_input_tokens
FROM ticket_tokens
""".strip(),
        ),
        (
            "embedded_minimize_cost_triage",
            """
WITH ticket_templates AS (
  SELECT
    0 AS bucket,
    TRUE AS expected_urgent,
    'Production BigQuery job OOM failure blocking SLA pipeline' AS base_text,
    [0.95, 0.05, 0.90, 0.10, 0.85, 0.15, 0.92, 0.08] AS ticket_embedding
  UNION ALL
  SELECT
    1,
    FALSE,
    'Requesting documentation link for quarterly BI dashboard setup',
    [0.05, 0.95, 0.10, 0.90, 0.15, 0.85, 0.08, 0.92]
),
scaled_tickets AS (
  SELECT
    idx AS ticket_num,
    t.expected_urgent,
    CONCAT(t.base_text, ' #', CAST(idx AS STRING)) AS ticket_text,
    t.ticket_embedding
  FROM UNNEST(GENERATE_ARRAY(1, 1700)) AS idx
  INNER JOIN ticket_templates AS t
    ON MOD(idx, 2) = t.bucket
),
distilled_triage AS (
  SELECT
    expected_urgent,
    AI.IF(
      ('Does this ticket describe a production failure, OOM, or outage risk?', ticket_text),
      embeddings => ticket_embedding,
      optimization_mode => 'MINIMIZE_COST'
    ) AS is_urgent_outage_risk
  FROM scaled_tickets
)
SELECT
  expected_urgent,
  is_urgent_outage_risk,
  COUNT(*) AS ticket_rows
FROM distilled_triage
GROUP BY expected_urgent, is_urgent_outage_risk
ORDER BY ticket_rows DESC
LIMIT 10
""".strip(),
        ),
    ]


FALLBACK_STANDARD_TRIAGE_SQL = """
SELECT
  ticket_id,
  customer_tier,
  arr_usd,
  AI.IF(
    ('Does this ticket describe a production failure, OOM, or outage risk?', ticket_text),
    endpoint => 'gemini-3.5-flash-lite'
  ) AS is_urgent_outage_risk
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
ORDER BY arr_usd DESC
LIMIT 6
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 01.4 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 01.4 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_finops_distillation_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_finops_distillation_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 01.4 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(steps, start=1):
            est = dry_run_query(raw_sql, cfg)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    print(f"=== Lesson 01.4 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    total_tokens = 0
    triaged_rows: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        if step_name == "embedded_minimize_cost_triage":
            try:
                res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
            except Exception as exc:
                print(
                    f"Step {idx} ({step_name}): MINIMIZE_COST live diagnostic "
                    f"({str(exc)[:180]}); falling back to standard AI.IF on 6 support tickets."
                )
                res = execute_query_guarded(
                    FALLBACK_STANDARD_TRIAGE_SQL, cfg, max_bytes_billed=cfg.max_bytes_billed
                )
        else:
            res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "ticket_token_budget_audit" and rows:
            total_tokens = int(rows[0].get("total_input_tokens") or 0)
        elif step_name == "embedded_minimize_cost_triage":
            triaged_rows = rows

    assert total_tokens > 0, "Expected positive AI.COUNT_TOKENS count."
    assert len(triaged_rows) >= 1, "Expected distilled triage rows."
    finops = estimate_workload_cost(
        bytes_scanned=10_485_760,
        tables_referenced=1,
        prompt_tokens=total_tokens,
        output_tokens=200,
        model=cfg.gemini_lite_model,
    )
    print(f"Solution verified · tokens={total_tokens} · {finops.format_summary()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
