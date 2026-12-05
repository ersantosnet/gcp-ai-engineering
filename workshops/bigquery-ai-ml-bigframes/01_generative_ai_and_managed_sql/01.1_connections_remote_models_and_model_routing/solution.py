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
"""Lesson 01.1 Solution: Governed Model Routing for Retail Support & Catalogs.

Uses `solution_` prefixed BigQuery models so concurrent runs never collide with `demo_`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier, resolve_model_location  # noqa: E402
from bq_ai_lab.datasets import build_billing_project_kwargs  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_routed_model_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL steps for tiered remote model registration and ARR routing."""
    del cfg
    return [
        (
            "create_solution_retail_router_lite",
            """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_retail_router_lite`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-3.5-flash-lite'
)
""".strip(),
        ),
        (
            "create_solution_retail_router_pro",
            """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_retail_router_pro`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  endpoint = 'gemini-4-argon'
)
""".strip(),
        ),
        (
            "audit_support_tickets_catalog",
            """
SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name = 'support_tickets'
ORDER BY table_name
""".strip(),
        ),
        (
            "tiered_support_ticket_routing",
            """
WITH high_arr AS (
  SELECT
    ticket_id,
    customer_tier,
    arr_usd,
    'gemini-4-argon' AS routed_model,
    AI.GENERATE(
      CONCAT('Write a 1-sentence executive mitigation plan for this Enterprise ticket: ', ticket_text),
      connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
      endpoint => 'gemini-4-argon',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 96}}'
    ).result AS mitigation_brief
  FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
  WHERE arr_usd >= 150000.0
),
standard_arr AS (
  SELECT
    ticket_id,
    customer_tier,
    arr_usd,
    'gemini-3.5-flash-lite' AS routed_model,
    AI.GENERATE(
      CONCAT('Write a 1-sentence support triage note for this ticket: ', ticket_text),
      endpoint => 'gemini-3.5-flash-lite',
      model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 64}}'
    ).result AS mitigation_brief
  FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
  WHERE arr_usd < 150000.0
)
SELECT * FROM high_arr
UNION ALL
SELECT * FROM standard_arr
ORDER BY arr_usd DESC
LIMIT 10
""".strip(),
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 01.1 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        assert resolve_model_location("gemini-3.5-flash-lite") == "global"
        assert resolve_model_location("gemini-4-argon") == "global"
        assert resolve_model_location("gemini-3.8-live") == "us-central1"
        print("=== Lesson 01.1 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_routed_model_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_routed_model_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 01.1 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(steps, start=1):
            est = dry_run_query(raw_sql, cfg)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    print(f"=== Lesson 01.1 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    final_rows: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "create_solution_retail_router_lite":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_retail_router_lite",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "01.1", "scope": "solution"},
            )
        elif step_name == "create_solution_retail_router_pro":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_retail_router_pro",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "01.1", "scope": "solution"},
            )
        elif step_name == "tiered_support_ticket_routing":
            final_rows = rows

    from google.cloud import bigquery

    bq_client = bigquery.Client(**build_billing_project_kwargs(cfg))
    expected_models = {"solution_retail_router_lite", "solution_retail_router_pro"}
    found_models = {
        m.model_id
        for m in bq_client.list_models(f"{cfg.project_id}.{cfg.bq_dataset}")
        if m.model_id in expected_models
    }
    assert found_models == expected_models, (
        f"Expected registered remote models {sorted(expected_models)}, found {sorted(found_models)}"
    )
    assert len(final_rows) >= 1, "Expected at least one routed support ticket row."
    models_used = {str(r["routed_model"]) for r in final_rows}
    assert "gemini-4-argon" in models_used or "gemini-3.5-flash-lite" in models_used
    print(f"Solution verified across {len(final_rows)} routed tickets: {sorted(models_used)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
