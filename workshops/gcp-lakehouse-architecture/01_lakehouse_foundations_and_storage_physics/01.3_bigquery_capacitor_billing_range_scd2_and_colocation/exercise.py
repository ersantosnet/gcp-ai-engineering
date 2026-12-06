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
"""Lesson 01.3 exercise: Audit dataset billing model (Formula #1) & block cross-location SQL."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))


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
    """Combine Formula #1, Formula #5, and Break-It #1A cross-location SQL checking.

    TODO:
    1. Call `physical_vs_logical_breakeven(...)` to get recommended model and monthly savings.
    2. Call `bigquery_join_billing_floor(table_actual_bytes=table_actual_bytes)`.
    3. Call `validate_sql_guardrails(sql, readonly=True, expected_location=writable_location)`.
    4. Return dict with keys `recommended_model`, `monthly_savings_usd`, `billed_bytes`,
       `sql_allowed`, and `violation_codes`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement audit_dataset_billing_and_sql() in Lesson 01.3 (see solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.3 exercise CLI."""
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 01.3 Exercise")
    parser.add_argument(
        "--print-plan",
        "--dry-run",
        dest="print_plan",
        action="store_true",
        help="Display exercise objectives without calling the unimplemented stub.",
    )
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Exercise 01.3: Storage Billing & Cross-Location SQL Auditor ===")
        print("  TODO 1: Implement audit_dataset_billing_and_sql() using lakehouse_lab helpers.")
        print("  TODO 2: Complete the RANGE_INTERSECT SCD2 overlap query in exercise.sql.")
        return 0

    report = audit_dataset_billing_and_sql(
        logical_tb=50.0,
        compression_ratio=3.2,
        time_travel_ratio=1.2,
        fail_safe_ratio=1.2,
        sql="SELECT 1",
    )
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
