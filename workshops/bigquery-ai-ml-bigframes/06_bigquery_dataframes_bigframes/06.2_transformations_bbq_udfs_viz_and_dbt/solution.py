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
"""Lesson 06.2 Solution: Vectorized Telecom Risk Features with bbq.sql_scalar."""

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
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_06_2_telecom_features` AS
SELECT
  subscriber_id,
  UPPER(plan_tier) AS plan_tier_upper,
  SUBSTR(primary_tower_id, 5, 2) AS tower_region,
  tenure_months,
  dropped_call_rate,
  support_tickets_90d,
  monthly_charges_usd,
  ROUND(monthly_charges_usd * 12.0, 2) AS annual_value_usd,
  CASE
    WHEN dropped_call_rate >= 0.02 AND support_tickets_90d >= 3 THEN 'HIGH_RISK'
    WHEN dropped_call_rate >= 0.015 OR support_tickets_90d >= 4 THEN 'MEDIUM_RISK'
    ELSE 'LOW_RISK'
  END AS risk_band,
  churned
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
""".strip()


def build_telecom_feature_table(cfg: BqAiConfig) -> dict[str, Any]:
    """Run vectorized BigFrames + bbq.sql_scalar feature engineering and persist to BigQuery."""
    import bigframes
    import bigframes.bigquery as bbq
    import bigframes.pandas as bpd
    from bigframes import BigQueryOptions

    bpd.options.display.repr_mode = "deferred"
    session = bigframes.connect(
        BigQueryOptions(
            project=cfg.project_id,
            location=cfg.bq_location,
            ordering_mode="partial",
        )
    )
    try:
        df = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.telecom_churn_events")
        df["plan_tier_upper"] = df["plan_tier"].str.upper()
        df["tower_region"] = df["primary_tower_id"].str.slice(4, 6)
        df["annual_value_usd"] = df["monthly_charges_usd"] * 12.0
        df["risk_band"] = bbq.sql_scalar(
            "CASE WHEN {0} >= 0.02 AND {1} >= 3 THEN 'HIGH_RISK' "
            "WHEN {0} >= 0.015 OR {1} >= 4 THEN 'MEDIUM_RISK' ELSE 'LOW_RISK' END",
            [df["dropped_call_rate"], df["support_tickets_90d"]],
        )
        out_cols = [
            "subscriber_id",
            "plan_tier_upper",
            "tower_region",
            "tenure_months",
            "dropped_call_rate",
            "support_tickets_90d",
            "monthly_charges_usd",
            "annual_value_usd",
            "risk_band",
            "churned",
        ]
        dest_table = f"{cfg.project_id}.{cfg.bq_dataset}.solution_06_2_telecom_features"
        df[out_cols].to_gbq(dest_table, if_exists="replace")
        record_resource(
            "bq_table",
            dest_table,
            owner_tag=cfg.owner_tag,
            metadata={"lesson": "06.2", "scope": "solution"},
        )
        rollup = df.groupby(["tower_region", "risk_band"], as_index=False).agg(
            subscribers=("subscriber_id", "count"),
            annual_revenue_usd=("annual_value_usd", "sum"),
            observed_churn_rate=("churned", "mean"),
        )
        preview = rollup.peek(n=10)
        assert len(preview) > 0, "Expected non-empty risk-band rollup."
        return {
            "destination": dest_table,
            "rows": len(preview),
            "preview": preview,
        }
    finally:
        session.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 06.2 Reference Solution.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        rendered = render_sql_template(SOLUTION_SQL, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        assert guard.ok, f"Guardrail failure: {guard.errors}"
        print("=== Lesson 06.2 Solution Plan [guard=OK] ===")
        print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        est = dry_run_query(SOLUTION_SQL, cfg)
        print(
            f"Lesson 06.2 Solution dry-run · project={mask_identifier(cfg.project_id)} · "
            f"bytes={est.total_bytes_processed:,} · est_usd=${est.estimated_usd:.6f}"
        )
        return 0

    outcome = build_telecom_feature_table(cfg)
    print(f"Lesson 06.2 Solution OK · table={outcome['destination']} · rollup_rows={outcome['rows']}")
    print(outcome["preview"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
