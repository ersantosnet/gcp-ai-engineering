# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 01.3 solution: Dataset billing auditor (Formulas #1 & #5) + Break-It #1 remediation."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import DEFAULT_MAX_BYTES_BILLED, LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import (  # noqa: E402
    bigquery_join_billing_floor,
    physical_vs_logical_breakeven,
)
from lakehouse_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

LESSON_ID = "01.3"
LESSON_TITLE = "BigQuery Capacitor, Billing & RANGE SCD2 — Solution"
EXEC_TAG = "LIVE-CORE"
SQL_PATH = Path(__file__).resolve().parent / "solution.sql"


def audit_dataset_billing_and_sql(
    *,
    logical_tb: float,
    compression_ratio: float,
    time_travel_ratio: float,
    fail_safe_ratio: float,
    sql: str,
    writable_location: str = "us-central1",
    table_actual_bytes: Sequence[int] = (10_485_760,),
) -> dict[str, object]:
    """Audit BigQuery billing model, 10 MiB/table floor, and cross-location join safety."""
    bill = physical_vs_logical_breakeven(
        logical_tb=logical_tb,
        compression_ratio=compression_ratio,
        time_travel_ratio=time_travel_ratio,
        fail_safe_ratio=fail_safe_ratio,
    )
    floor = bigquery_join_billing_floor(table_actual_bytes=table_actual_bytes)
    guard = validate_sql_guardrails(
        sql,
        readonly=True,
        max_bytes_billed=DEFAULT_MAX_BYTES_BILLED,
        expected_location=writable_location,
    )
    savings = abs(float(bill["logical_monthly_usd"]) - float(bill["physical_monthly_usd"]))
    return {
        "recommended_model": str(bill["recommended_model"]),
        "breakeven_compression_ratio": float(bill["breakeven_compression_ratio"]),
        "monthly_savings_usd": round(savings, 2),
        "billed_bytes": int(floor["billed_bytes"]),
        "sql_allowed": guard.ok,
        "violation_codes": [v.code for v in guard.violations],
    }


def run_self_checks() -> tuple[dict[str, object], dict[str, object]]:
    """Verify Break-It #1A rejection, high-churn LOGICAL selection, and curated PHYSICAL choice."""
    bad_sql = (
        "SELECT o.order_id FROM `my-project-id.lakehouse_catalog.medallion.gold_orders` AS o "
        "JOIN `biglake-public-nyc-taxi-iceberg.public_data.nyc_taxicab` AS t "
        "ON o.order_id = CAST(t.vendor_id AS STRING)"
    )
    high_churn = audit_dataset_billing_and_sql(
        logical_tb=50.0,
        compression_ratio=3.2,
        time_travel_ratio=1.2,
        fail_safe_ratio=1.2,
        sql=bad_sql,
        table_actual_bytes=[2_048, 4_096, 8_192],
    )
    assert high_churn["recommended_model"] == "LOGICAL"
    assert high_churn["sql_allowed"] is False
    assert "CROSS_LOCATION_JOIN" in high_churn["violation_codes"]  # type: ignore[operator]
    assert high_churn["billed_bytes"] == 3 * 10_485_760

    curated = audit_dataset_billing_and_sql(
        logical_tb=50.0,
        compression_ratio=7.5,
        time_travel_ratio=0.05,
        fail_safe_ratio=0.05,
        sql="SELECT region, SUM(total_usd) FROM `my-project-id.lakehouse_gold.orders` GROUP BY region",
        table_actual_bytes=[15_728_640],
    )
    assert curated["recommended_model"] == "PHYSICAL"
    assert curated["sql_allowed"] is True
    return high_churn, curated


def run_live(cfg: LakehouseConfig) -> int:
    """Run deterministic self-checks and execute `solution.sql` in `us-central1`."""
    high_churn, curated = run_self_checks()
    print(f"[PASS] High-churn audit: {high_churn}")
    print(f"[PASS] Curated Gold audit: {curated}")
    sql_text = SQL_PATH.read_text(encoding="utf-8")
    rows = execute_query_guarded(
        sql_text,
        cfg,
        readonly=True,
        max_bytes_billed=cfg.max_bytes_billed,
        location=cfg.bq_location,
    )
    print(f"[LIVE us-central1] solution.sql returned {len(rows)} row(s).")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.3 solution CLI."""
    high_churn, curated = run_self_checks()
    steps = (
        (
            "Verify High-Churn Bronze Audit & Break-It #1A Block",
            f"model={high_churn['recommended_model']} | savings=USD {high_churn['monthly_savings_usd']}/mo "
            f"| sql_allowed={high_churn['sql_allowed']} ({high_churn['violation_codes']})",
        ),
        (
            "Verify Curated Gold PHYSICAL Audit",
            f"model={curated['recommended_model']} | savings=USD {curated['monthly_savings_usd']}/mo "
            f"| sql_allowed={curated['sql_allowed']}",
        ),
        (
            "Validate solution.sql (RANGE_INTERSECT SCD2)",
            "Static guardrail check on solution.sql",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=run_live,
        sql_path=SQL_PATH,
    )


if __name__ == "__main__":
    raise SystemExit(main())
