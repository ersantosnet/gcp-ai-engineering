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
"""Lesson 01.3 demo: BigQuery Capacitor billing, RANGE SCD2, and Break-It #1 diagnostics."""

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
from lakehouse_lab.sql_guard import detect_cross_location_join, validate_sql_guardrails  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

LESSON_ID = "01.3"
LESSON_TITLE = "BigQuery Capacitor, Billing, RANGE SCD2 & Co-Location (Break-It #1)"
EXEC_TAG = "LIVE-CORE"
SQL_PATH = Path(__file__).resolve().parent / "demo.sql"

BROKEN_CROSS_LOCATION_SQL = (
    "SELECT g.order_id, t.trip_distance "
    "FROM `my-project-id.lakehouse_catalog.medallion.gold_orders` AS g "
    "INNER JOIN `biglake-public-nyc-taxi-iceberg.public_data.nyc_taxicab` AS t "
    "ON g.order_id = CAST(t.vendor_id AS STRING) "
    "LIMIT 10"
)

SAFE_REGIONAL_RANGE_SQL = """
WITH tier_history AS (
  SELECT 'CUST-00001' AS customer_id, 'PLUS' AS tier,
         RANGE(DATE '2025-01-01', DATE '2026-01-01') AS valid_period
  UNION ALL
  SELECT 'CUST-00001', 'ENTERPRISE', RANGE(DATE '2026-01-01', DATE '2026-12-31')
),
promo_window AS (
  SELECT 'PROMO-2026-H1' AS promo_id,
         RANGE(DATE '2025-10-01', DATE '2026-04-01') AS promo_period
)
SELECT
  h.customer_id,
  h.tier,
  p.promo_id,
  RANGE_START(RANGE_INTERSECT(h.valid_period, p.promo_period)) AS overlap_start,
  RANGE_END(RANGE_INTERSECT(h.valid_period, p.promo_period)) AS overlap_end
FROM tier_history AS h
INNER JOIN promo_window AS p
  ON RANGE_OVERLAPS(h.valid_period, p.promo_period)
ORDER BY overlap_start
"""


def run_break_it_1_analysis() -> dict[str, object]:
    """Compute deterministic Break-It #1A (cross-location) and #1B (high-churn PHYSICAL) findings."""
    gold_bill = physical_vs_logical_breakeven(
        logical_tb=100.0,
        compression_ratio=8.0,
        time_travel_ratio=0.05,
        fail_safe_ratio=0.05,
    )
    bronze_spike = physical_vs_logical_breakeven(
        logical_tb=100.0,
        compression_ratio=3.0,
        time_travel_ratio=1.50,
        fail_safe_ratio=1.50,
    )
    floor = bigquery_join_billing_floor(table_actual_bytes=[4_096, 16_384, 65_536, 15_728_640])
    cross_issues = detect_cross_location_join(
        BROKEN_CROSS_LOCATION_SQL,
        writable_location="us-central1",
    )
    guard_res = validate_sql_guardrails(
        BROKEN_CROSS_LOCATION_SQL,
        readonly=True,
        max_bytes_billed=DEFAULT_MAX_BYTES_BILLED,
        expected_location="us-central1",
    )
    return {
        "gold_billing": gold_bill,
        "bronze_spike": bronze_spike,
        "join_floor": floor,
        "cross_location_issues": cross_issues,
        "cross_location_blocked": not guard_res.ok,
    }


def run_live(cfg: LakehouseConfig) -> int:
    """Verify Break-It #1 locally and execute a guarded `RANGE_INTERSECT` query in `us-central1`."""
    diag = run_break_it_1_analysis()
    print(f"[Break-It #1A] Cross-location join blocked: {diag['cross_location_blocked']}")
    print(f"[Break-It #1B] High-churn Bronze model: {diag['bronze_spike']}")
    print(f"[Formula #5]   4-table join floor: {diag['join_floor']}")

    rows = execute_query_guarded(
        SAFE_REGIONAL_RANGE_SQL,
        cfg,
        readonly=True,
        max_bytes_billed=cfg.max_bytes_billed,
        location=cfg.bq_location,
    )
    print(f"[LIVE us-central1] RANGE_INTERSECT returned {len(rows)} overlapping SCD2 rows:")
    for row in rows:
        print(f"  {row}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.3 CLI."""
    diag = run_break_it_1_analysis()
    gold = diag["gold_billing"]
    spike = diag["bronze_spike"]
    floor = diag["join_floor"]
    assert isinstance(gold, dict) and isinstance(spike, dict) and isinstance(floor, dict)
    steps = (
        (
            "Formula #1 — Curated Gold (8x comp, 10% churn)",
            f"PHYSICAL=USD {gold['physical_monthly_usd']}/mo vs LOGICAL=USD {gold['logical_monthly_usd']}/mo "
            f"(r_be={gold['breakeven_compression_ratio']}x -> {gold['recommended_model']})",
        ),
        (
            "Break-It #1B — High-Churn Bronze Spike (3x comp, 300% TT+FS)",
            f"PHYSICAL=USD {spike['physical_monthly_usd']}/mo vs LOGICAL=USD {spike['logical_monthly_usd']}/mo "
            f"(r_be={spike['breakeven_compression_ratio']}x -> {spike['recommended_model']})",
        ),
        (
            "Formula #5 — 10 MiB/Table Join Billing Floor",
            f"4 tables actual={floor['actual_bytes']:,} B -> billed={floor['billed_bytes']:,} B "
            f"(overhead={floor['floor_overhead_bytes']:,} B)",
        ),
        (
            "Break-It #1A — Cross-Location US vs us-central1 Join Guard",
            f"blocked={diag['cross_location_blocked']} (caught before BigQuery job submission)",
        ),
        (
            "Validate Temporal RANGE SCD2 & Iceberg DML SQL (demo.sql)",
            "Verify RANGE_INTERSECT, RANGE_SESSIONIZE, GAP_FILL, and regional TABLE_STORAGE audit",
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
