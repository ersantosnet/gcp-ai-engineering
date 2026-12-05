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
"""Lesson 09.1 Solution: Governed Data Agent Manifest & Verified @param KPI Queries.

Uses `solution_` prefixed BigQuery views so concurrent runs never collide with `demo_`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import MIN_BYTES_BILLED, BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_verified_data_agent_steps(
    cfg: BqAiConfig,
) -> list[tuple[str, str, dict[str, Any] | None, bool]]:
    """Return validated SQL steps backing a persistent BigQuery Data Agent."""
    del cfg
    return [
        (
            "create_solution_portfolio_view",
            """
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.solution_data_agent_portfolio_view` AS
SELECT
  ticket_id,
  customer_tier,
  product_area,
  arr_usd,
  CASE
    WHEN arr_usd >= 200000.0 THEN 'CRITICAL'
    WHEN arr_usd >= 100000.0 THEN 'ELEVATED'
    ELSE 'STANDARD'
  END AS arr_risk_segment,
  ticket_text
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
""".strip(),
            None,
            False,
        ),
        (
            "verified_param_arr_risk_rollup",
            """
SELECT
  customer_tier,
  arr_risk_segment,
  COUNT(*) AS ticket_count,
  ROUND(SUM(arr_usd), 2) AS total_impacted_arr_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_data_agent_portfolio_view`
WHERE customer_tier = @customer_tier
  AND arr_usd >= @min_arr_usd
GROUP BY customer_tier, arr_risk_segment
ORDER BY total_impacted_arr_usd DESC
LIMIT 10
""".strip(),
            {"customer_tier": "Enterprise", "min_arr_usd": 100000.0},
            True,
        ),
        (
            "seed_knowledge_catalog_glossary_columns",
            """
SELECT
  table_name,
  column_name,
  data_type,
  is_nullable
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.COLUMNS`
WHERE table_name IN ('support_tickets', 'sec_filings_parsed')
ORDER BY table_name, ordinal_position
LIMIT 20
""".strip(),
            None,
            True,
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 09.1 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        assert cfg.max_bytes_billed >= MIN_BYTES_BILLED
        print("=== Lesson 09.1 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql, params, readonly) in enumerate(
            build_verified_data_agent_steps(cfg), start=1
        ):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(
                rendered,
                location=cfg.bq_location,
                readonly_only=readonly,
            )
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [readonly={readonly}, params={params}] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_verified_data_agent_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 09.1 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        deferred_views = {"verified_param_arr_risk_rollup"}
        for idx, (step_name, raw_sql, params, readonly) in enumerate(steps, start=1):
            if step_name in deferred_views:
                print(
                    f"Step {idx} ({step_name}): deferred in --sql-dry-run until Step 1 "
                    "`solution_data_agent_portfolio_view` exists live."
                )
                continue
            est = dry_run_query(raw_sql, cfg, params=params, readonly_only=readonly)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    print(f"=== Lesson 09.1 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    rollup_rows: list[dict[str, Any]] = []
    for idx, (step_name, raw_sql, params, readonly) in enumerate(steps, start=1):
        res = execute_query_guarded(
            raw_sql,
            cfg,
            max_bytes_billed=cfg.max_bytes_billed,
            params=params,
            readonly_only=readonly,
        )
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "create_solution_portfolio_view":
            record_resource(
                "bq_view",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_data_agent_portfolio_view",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "09.1", "scope": "solution"},
            )
        elif step_name == "verified_param_arr_risk_rollup":
            rollup_rows = rows

    assert len(rollup_rows) >= 1, "Expected at least one Enterprise ARR risk segment."
    print(f"Solution verified across {len(rollup_rows)} ARR risk segment(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
