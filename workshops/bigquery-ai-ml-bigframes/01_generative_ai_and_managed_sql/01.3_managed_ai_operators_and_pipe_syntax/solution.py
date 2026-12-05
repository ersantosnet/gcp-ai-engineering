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
"""Lesson 01.3 Solution: Pipe-Syntax Escalation Triage Over Support Tickets."""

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


def build_pipe_triage_sql(cfg: BqAiConfig) -> str:
    """Return validated GoogleSQL pipe query combining managed AI operators."""
    del cfg
    return """
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
|> WHERE arr_usd >= 25000.0
|> EXTEND AI.CLASSIFY(
     ticket_text,
     categories => [
       'Vector & Search',
       'Forecasting',
       'BigFrames & Memory',
       'FinOps & Governance'
     ],
     endpoint => 'gemini-3.5-flash-lite'
   ) AS routing_queue
|> EXTEND AI.SCORE(
     ('Score SLA breach risk from 1.0 (low) to 10.0 (critical outage):', ticket_text),
     endpoint => 'gemini-3.5-flash-lite'
   ) AS sla_risk_score
|> WHERE AI.IF(
     ('Does this support ticket require engineering remediation or architectural guidance?', ticket_text),
     endpoint => 'gemini-3.5-flash-lite'
   )
|> AGGREGATE
     COUNT(*) AS ticket_count,
     ROUND(SUM(arr_usd), 2) AS total_arr_usd,
     ROUND(AVG(sla_risk_score), 2) AS avg_sla_risk,
     AI.AGG(
       ticket_text,
       'Provide a 2-sentence engineering escalation brief for the on-call lead.',
       endpoint => 'gemini-3.8-flash'
     ) AS escalation_brief
   GROUP BY routing_queue
|> ORDER BY total_arr_usd DESC
|> LIMIT 10
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 01.3 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        rendered = render_sql_template(build_pipe_triage_sql(cfg), cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        assert guard.ok, f"Guardrail violation: {guard.errors}"
        print("=== Lesson 01.3 Solution Plan (Offline) ===")
        print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    sql = build_pipe_triage_sql(cfg)
    if args.sql_dry_run:
        est = dry_run_query(sql, cfg)
        print(
            f"=== Lesson 01.3 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===\n"
            f"bytes={est.total_bytes_processed:,} | floor={est.billed_bytes_floor:,} | "
            f"est_usd=${est.estimated_usd:.6f}"
        )
        return 0

    print(f"=== Lesson 01.3 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    res = execute_query_guarded(sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
    rows = [dict(r) for r in res] if res is not None else []
    assert len(rows) >= 1, "Expected at least one aggregated escalation queue."
    assert all("routing_queue" in r and "escalation_brief" in r for r in rows)
    for row in rows[:5]:
        print(" ", row)
    print(f"Solution verified across {len(rows)} escalation queue(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
