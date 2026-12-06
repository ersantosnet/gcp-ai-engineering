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
"""Lesson 08.1 [LIVE-CORE] — Reference Solution (Duplicate-Safe Composite Parity Gate)."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import MIN_BYTES_BILLED, LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402


def _load_sibling_demo() -> Any:
    mod_name = "lakehouse_lesson_08_1_demo"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, LESSON_DIR / "demo.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


compute_composite_parity_signature = _load_sibling_demo().compute_composite_parity_signature

LESSON_ID = "08.1"
LESSON_TITLE = "Solution — Duplicate-Safe Composite Migration Parity Gate"
EXEC_TAG: ExecTag = "LIVE-CORE"
SQL_PATH = LESSON_DIR / "solution.sql"


def evaluate_table_parity(
    source_rows: Sequence[Mapping[str, Any]],
    target_rows: Sequence[Mapping[str, Any]],
    *,
    pk_column: str,
    columns: Sequence[str],
    amount_column: str,
    max_amount_delta: Decimal = Decimal("0.00"),
) -> dict[str, Any]:
    """Compare source and target row batches using duplicate-safe composite parity checks."""
    if max_amount_delta < Decimal("0"):
        raise ValueError("max_amount_delta must be non-negative.")

    findings: list[str] = []
    required = set(columns) | {pk_column, amount_column}
    if source_rows:
        missing_src = sorted(required - set(source_rows[0].keys()))
        if missing_src:
            findings.append(f"SOURCE_SCHEMA_MISSING:{','.join(missing_src)}")
    if target_rows:
        missing_tgt = sorted(required - set(target_rows[0].keys()))
        if missing_tgt:
            findings.append(f"TARGET_SCHEMA_MISSING:{','.join(missing_tgt)}")

    src_sig = compute_composite_parity_signature(
        source_rows,
        pk_column=pk_column,
        columns=columns,
        amount_column=amount_column,
    )
    tgt_sig = compute_composite_parity_signature(
        target_rows,
        pk_column=pk_column,
        columns=columns,
        amount_column=amount_column,
    )

    usd_delta = (src_sig["sum_amount"] - tgt_sig["sum_amount"]).quantize(Decimal("0.01"))
    xor_equal = src_sig["xor_hash"] == tgt_sig["xor_hash"]
    count_equal = src_sig["row_count"] == tgt_sig["row_count"]
    sum_hash_equal = src_sig["sum_hash"] == tgt_sig["sum_hash"]

    if xor_equal and (not count_equal or not sum_hash_equal):
        findings.append("DUPLICATE_XOR_TRAP")
    if not count_equal:
        findings.append(f"ROW_COUNT_MISMATCH:{src_sig['row_count']}!={tgt_sig['row_count']}")
    if src_sig["distinct_pk_count"] != tgt_sig["distinct_pk_count"]:
        findings.append(
            f"DISTINCT_PK_MISMATCH:{src_sig['distinct_pk_count']}!={tgt_sig['distinct_pk_count']}"
        )
    if abs(usd_delta) > max_amount_delta:
        findings.append(f"AMOUNT_DELTA_EXCEEDED:{usd_delta}")
    if not xor_equal:
        findings.append("XOR_HASH_MISMATCH")
    if not sum_hash_equal:
        findings.append("SUM_HASH_MISMATCH")

    return {
        "passed": len(findings) == 0,
        "findings": findings,
        "usd_delta": usd_delta,
        "source_signature": src_sig,
        "target_signature": tgt_sig,
    }


def _verify_self_checks() -> tuple[dict[str, Any], dict[str, Any]]:
    """Run deterministic clean-match and duplicate-XOR cancellation verification."""
    cols = ("order_id", "region", "total_usd")
    base = [
        {"order_id": "ORD-1", "region": "us-central1", "total_usd": Decimal("149.50")},
        {"order_id": "ORD-2", "region": "us-east1", "total_usd": Decimal("89.00")},
    ]
    clean = evaluate_table_parity(
        base,
        list(reversed(base)),
        pk_column="order_id",
        columns=cols,
        amount_column="total_usd",
    )
    dup_pair = [*base, base[0], base[0]]  # Two identical duplicates cancel under pure BIT_XOR!
    dup_caught = evaluate_table_parity(
        base,
        dup_pair,
        pk_column="order_id",
        columns=cols,
        amount_column="total_usd",
    )
    assert clean["passed"] is True
    assert dup_caught["passed"] is False
    assert "DUPLICATE_XOR_TRAP" in dup_caught["findings"]
    return clean, dup_caught


def _run_live(cfg: LakehouseConfig) -> int:
    """Execute local self-checks plus guarded live partition-level parity SQL."""
    _verify_self_checks()
    rows = execute_query_guarded(
        SQL_PATH.read_text(encoding="utf-8"),
        cfg,
        readonly=True,
        max_bytes_billed=max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        location=cfg.bq_location,
    )
    print(f"[LIVE SOLUTION 08.1] Partition parity rows evaluated: {len(rows)}")
    for row in rows[:10]:
        print(" ", row)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 08.1 solution CLI."""
    clean, dup_caught = _verify_self_checks()
    steps = (
        (
            "Order-Independent Clean Match",
            f"passed={clean['passed']} | usd_delta={clean['usd_delta']}",
        ),
        (
            "Duplicate-Pair XOR Cancellation Trap",
            f"passed={dup_caught['passed']} | findings={','.join(dup_caught['findings'])}",
        ),
        (
            "Partition-Level Single-Pass SQL",
            "Validates order_date partitions with BIT_XOR + SUM(BIGNUMERIC) fingerprint.",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=SQL_PATH,
        live_runner=_run_live,
    )


if __name__ == "__main__":
    raise SystemExit(main())
