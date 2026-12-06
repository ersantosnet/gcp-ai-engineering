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
"""Lesson 08.1 [LIVE-CORE] — Exercise Stub (Composite Hash & Duplicate-Safe Parity Gate)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag  # noqa: E402

LESSON_ID = "08.1"
EXEC_TAG: ExecTag = "LIVE-CORE"


def evaluate_table_parity(
    source_rows: Sequence[Mapping[str, Any]],
    target_rows: Sequence[Mapping[str, Any]],
    *,
    pk_column: str,
    columns: Sequence[str],
    amount_column: str,
    max_amount_delta: Decimal = Decimal("0.00"),
) -> dict[str, Any]:
    """Compare source and target row batches using duplicate-safe composite parity checks.

    TODO:
    1. Verify schema/column presence across non-empty row sets and compute
       `row_count`, `distinct_pk_count`, exact `Decimal` `sum_amount`, `xor_hash`,
       and `sum_hash` for both `source_rows` and `target_rows`.
    2. Detect duplicate-row XOR cancellation (where `xor_hash` matches even though
       `row_count` or `sum_hash` differs) and record a finding code `"DUPLICATE_XOR_TRAP"`.
    3. Verify `abs(source_sum - target_sum) <= max_amount_delta`.
    4. Return a dict containing `passed: bool`, `findings: list[str]`, `usd_delta: Decimal`,
       `source_signature`, and `target_signature`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement evaluate_table_parity() in 08.1/exercise.py "
        "(compare against 08.1/solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO scaffold under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan ===")
        print("  1. Compute canonical row digests + COUNT, DISTINCT PK, Decimal SUM, BIT_XOR, SUM(hash).")
        print("  2. Flag DUPLICATE_XOR_TRAP when XOR matches but row count or SUM(hash) diverges.")
        print("  3. Enforce abs(usd_delta) <= max_amount_delta and return structured verdict.")
        return 0

    evaluate_table_parity(
        [],
        [],
        pk_column="order_id",
        columns=("order_id", "total_usd"),
        amount_column="total_usd",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
