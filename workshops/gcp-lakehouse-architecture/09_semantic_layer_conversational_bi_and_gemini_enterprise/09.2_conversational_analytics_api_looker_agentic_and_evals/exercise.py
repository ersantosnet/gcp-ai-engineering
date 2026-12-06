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
"""Lesson 09.2 Exercise [LIVE-CORE, Break-It #15a]: Semantic SQL guard & eval suite scorer."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

EXEC_TAG = "LIVE-CORE"


def guard_conversational_sql(
    sql: str,
    *,
    required_join_column: str,
    required_tokens: Sequence[str],
    max_bytes_billed: int,
    writable_location: str = "us-central1",
) -> tuple[bool, list[str]]:
    """Remediate Break-It #15a by validating safety, billing floor, and metric semantics.

    TODO:
      1. Run `lakehouse_lab.sql_guard.validate_sql_guardrails(sql, readonly=True, max_bytes_billed=...)`.
      2. Run `lakehouse_lab.sql_guard.detect_cross_location_join(sql, writable_location=...)`.
      3. Reject any `ON a.region = b.region` fan-out join and require `required_join_column`
         plus every token in `required_tokens` (case-insensitive).
      4. Return `(len(violations) == 0, violations)`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement guard_conversational_sql() for Lesson 09.2 (Break-It #15a)."
    )


def score_eval_suite(
    cases: Sequence[Mapping[str, Any]],
    *,
    rel_tol: float = 1e-4,
    min_wilson_lower: float = 0.80,
) -> dict[str, Any]:
    """Score Conversational BI execution accuracy, faithfulness, and 95% Wilson lower bound.

    TODO:
      1. For each case with `expected_value`, `actual_value`, and `contract_ok`, count a pass
         only when `contract_ok` is True AND `math.isclose(actual, expected, rel_tol=rel_tol)`.
      2. Compute `execution_accuracy`, `faithfulness_rate`, `wilson_lower_95`, and `release_ready`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement score_eval_suite() for Lesson 09.2."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 09.2 Exercise (Break-It #15a)")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 09.2 Exercise Plan (Break-It #15a) ===")
        print("  1. TODO: Implement guard_conversational_sql() combining sql_guard + contract rules.")
        print("  2. TODO: Implement score_eval_suite() computing execution accuracy & Wilson CI.")
        print("  3. TODO: Fix exercise.sql join key, COMPLETED filter, and refund deduction.")
        return 0

    guard_conversational_sql(
        "SELECT SUM(total_usd) FROM `acme.lakehouse_bronze.orders_raw`",
        required_join_column="customer_id",
        required_tokens=("COMPLETED", "refund_usd"),
        max_bytes_billed=104_857_600,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
