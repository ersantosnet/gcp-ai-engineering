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
"""Lesson 06.1 Solution: Partial-Ordering BigFrames Tower Health Summary."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import dry_run_query, render_sql_template  # noqa: E402

SOLUTION_SQL = """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_06_1_tower_summary` AS
SELECT
  primary_tower_id,
  plan_tier,
  COUNT(*) AS subscribers,
  ROUND(AVG(dropped_call_rate), 4) AS avg_dropped_call_rate,
  ROUND(AVG(CAST(support_tickets_90d AS FLOAT64)), 2) AS avg_support_tickets_90d,
  ROUND(AVG(CAST(churned AS FLOAT64)), 4) AS churn_rate
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
GROUP BY primary_tower_id, plan_tier
""".strip()


def build_tower_summary_pipeline(cfg: BqAiConfig) -> dict[str, Any]:
    """Run partial-ordering BigFrames aggregation and persist `solution_06_1_tower_summary`."""
    import bigframes
    import bigframes.pandas as bpd
    from bigframes import BigQueryOptions

    bpd.options.display.repr_mode = "deferred"
    opts = BigQueryOptions(
        project=cfg.project_id,
        location=cfg.bq_location,
        ordering_mode="partial",
    )
    session = bigframes.connect(opts)
    try:
        df = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.telecom_churn_events")
        summary = df.groupby(["primary_tower_id", "plan_tier"], as_index=False).agg(
            subscribers=("subscriber_id", "count"),
            avg_dropped_call_rate=("dropped_call_rate", "mean"),
            avg_support_tickets_90d=("support_tickets_90d", "mean"),
            churn_rate=("churned", "mean"),
        )
        compiled_sql = summary.sql
        dest_table = f"{cfg.project_id}.{cfg.bq_dataset}.solution_06_1_tower_summary"
        summary.to_gbq(dest_table, if_exists="replace")
        record_resource(
            "bq_table",
            dest_table,
            owner_tag=cfg.owner_tag,
            metadata={"lesson": "06.1", "scope": "solution"},
        )
        preview = summary.peek(n=10)
        assert len(preview) > 0, "Expected non-empty tower health summary."
        return {
            "ordering_mode": opts.ordering_mode,
            "destination": dest_table,
            "compiled_sql_len": len(compiled_sql),
            "preview_rows": len(preview),
            "preview": preview,
        }
    finally:
        session.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 06.1 Reference Solution.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Validate plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        from bigframes import BigQueryOptions

        cfg = BqAiConfig.from_env()
        opts = BigQueryOptions(
            project=cfg.project_id if cfg.is_valid_project else "my-project-id",
            location=cfg.bq_location,
            ordering_mode="partial",
        )
        assert opts.ordering_mode == "partial"
        rendered = render_sql_template(SOLUTION_SQL, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        assert guard.ok, f"Guardrail failure: {guard.errors}"
        print("=== Lesson 06.1 Solution Plan [ordering_mode=partial, guard=OK] ===")
        print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        est = dry_run_query(SOLUTION_SQL, cfg)
        print(
            f"Lesson 06.1 Solution dry-run · project={mask_identifier(cfg.project_id)} · "
            f"bytes={est.total_bytes_processed:,} · est_usd=${est.estimated_usd:.6f}"
        )
        return 0

    outcome = build_tower_summary_pipeline(cfg)
    print(
        f"Lesson 06.1 Solution OK · ordering_mode={outcome['ordering_mode']} · "
        f"rows={outcome['preview_rows']} · compiled_sql_chars={outcome['compiled_sql_len']}"
    )
    print(outcome["preview"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
