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
"""Lesson 09.2 Solution [LIVE-CORE, Break-It #15a]: Semantic SQL guard & eval suite scorer."""

from __future__ import annotations

import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import DEFAULT_MAX_BYTES_BILLED, LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_guard import (  # noqa: E402
    detect_cross_location_join,
    validate_sql_guardrails,
)
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
_JOIN_PRED_RE = re.compile(
    r"\bON\s+[A-Za-z_][A-Za-z0-9_]*\.([A-Za-z_][A-Za-z0-9_]*)\s*=\s*"
    r"[A-Za-z_][A-Za-z0-9_]*\.([A-Za-z_][A-Za-z0-9_]*)",
    re.IGNORECASE,
)
_FORBIDDEN_JOIN_COLS: frozenset[str] = frozenset({"region", "channel", "status"})


def guard_conversational_sql(
    sql: str,
    *,
    required_join_column: str,
    required_tokens: Sequence[str],
    max_bytes_billed: int,
    writable_location: str = "us-central1",
) -> tuple[bool, list[str]]:
    """Enforce `sql_guard`, dual-location safety, certified join key, and metric tokens."""
    violations: list[str] = []
    guard = validate_sql_guardrails(sql, readonly=True, max_bytes_billed=max_bytes_billed)
    if not guard.ok:
        violations.extend(f"[{v.code}] {v.message}" for v in guard.violations)

    xloc = detect_cross_location_join(sql, writable_location=writable_location)
    if xloc:
        violations.append(f"[CROSS_LOCATION_JOIN] {', '.join(xloc)}")

    pairs = [(a.lower(), b.lower()) for a, b in _JOIN_PRED_RE.findall(sql)]
    req_col = required_join_column.lower()
    for left, right in pairs:
        if left in _FORBIDDEN_JOIN_COLS or right in _FORBIDDEN_JOIN_COLS:
            violations.append(f"[FANOUT_JOIN] Disallowed join on `{left} = {right}`.")
    if pairs and not any(left == req_col and right == req_col for left, right in pairs):
        violations.append(f"[MISSING_JOIN] Expected certified join on `{required_join_column}`.")

    lowered = sql.lower()
    for token in required_tokens:
        if token.lower() not in lowered:
            violations.append(f"[MISSING_TOKEN] Missing required semantic token `{token}`.")

    return (len(violations) == 0, violations)


def score_eval_suite(
    cases: Sequence[Mapping[str, Any]],
    *,
    rel_tol: float = 1e-4,
    min_wilson_lower: float = 0.80,
) -> dict[str, Any]:
    """Compute execution accuracy, semantic faithfulness, and 95% Wilson score lower bound."""
    total = len(cases)
    if total == 0:
        raise ValueError("cases must be non-empty.")

    exec_passed = 0
    faithful_passed = 0
    for case in cases:
        contract_ok = bool(case.get("contract_ok", False))
        if contract_ok:
            faithful_passed += 1
        val_ok = math.isclose(
            float(case["actual_value"]),
            float(case["expected_value"]),
            rel_tol=rel_tol,
            abs_tol=1e-6,
        )
        if contract_ok and val_ok:
            exec_passed += 1

    z = 1.96
    p = exec_passed / total
    z2 = z * z
    w_low = (
        p + z2 / (2.0 * total) - z * math.sqrt((p * (1.0 - p)) / total + z2 / (4.0 * total * total))
    ) / (1.0 + z2 / total)
    return {
        "total": total,
        "passed": exec_passed,
        "execution_accuracy": round(p, 4),
        "faithfulness_rate": round(faithful_passed / total, 4),
        "wilson_lower_95": round(w_low, 4),
        "release_ready": w_low >= min_wilson_lower,
    }


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(f"[LIVE] Grounded net revenue query returned {len(rows)} tier rows:")
    print(json.dumps(rows, indent=2, default=str))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    bad_ok, bad_v = guard_conversational_sql(
        "SELECT c.tier, SUM(o.total_usd) FROM `acme.b.orders` AS o "
        "INNER JOIN `acme.s.customers` AS c ON o.region = c.region GROUP BY c.tier",
        required_join_column="customer_id",
        required_tokens=("COMPLETED", "refund_usd"),
        max_bytes_billed=DEFAULT_MAX_BYTES_BILLED,
    )
    good_ok, good_v = guard_conversational_sql(
        "SELECT c.tier, SUM(o.total_usd - COALESCE(o.refund_usd, 0)) FROM `acme.b.orders` AS o "
        "INNER JOIN `acme.s.customers` AS c ON o.customer_id = c.customer_id "
        "WHERE o.status = 'COMPLETED' GROUP BY c.tier",
        required_join_column="customer_id",
        required_tokens=("COMPLETED", "refund_usd"),
        max_bytes_billed=DEFAULT_MAX_BYTES_BILLED,
    )
    assert not bad_ok and len(bad_v) >= 3
    assert good_ok and not good_v

    eval_cases = [{"expected_value": 425.0, "actual_value": 425.0, "contract_ok": True}] * 48 + [
        {"expected_value": 425.0, "actual_value": 900.0, "contract_ok": False}
    ] * 2
    summary = score_eval_suite(eval_cases, min_wilson_lower=0.85)
    assert summary["release_ready"] is True

    steps = (
        ("Break-It #15a Blocked", f"Ungrounded SQL rejected with {len(bad_v)} findings"),
        ("Grounded SQL Allowed", "Certified join + COMPLETED + refund_usd passed"),
        (
            "Eval Scorecard",
            f"{summary['passed']}/{summary['total']} (acc={summary['execution_accuracy']}, "
            f"faithfulness={summary['faithfulness_rate']}, wilson_low_95={summary['wilson_lower_95']}, "
            f"release_ready={summary['release_ready']})",
        ),
    )
    return run_lesson_cli(
        lesson_id="09.2",
        title="Conversational Analytics & Eval Solution (Break-It #15a)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
