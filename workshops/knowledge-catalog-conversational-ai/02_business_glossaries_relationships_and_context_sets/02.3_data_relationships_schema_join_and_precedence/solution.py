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
"""Lesson 02.3 reference solution: `schema-join` precedence, canonical pairs & fan-out checks."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import (  # noqa: E402
    SCHEMA_JOIN_ASPECT_RESOURCE,
    SCHEMA_JOIN_ASPECT_TYPE,
    validate_schema_join_aspects,
)
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402

PRECEDENCE_ORDER: tuple[str, ...] = ("USER", "TABLE_CONSTRAINTS", "QUERY_HISTORY", "AGENT")


def canonicalize_symmetric_pair(table_a: str, table_b: str) -> tuple[str, str]:
    """Return alphabetically ordered `(first, second)` lowercase table names."""
    a = table_a.strip().lower()
    b = table_b.strip().lower()
    if not a or not b:
        raise ValueError("Both table names must be non-empty.")
    return (a, b) if a <= b else (b, a)


def resolve_join_precedence(candidates: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Return winning join candidate using `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`."""
    if not candidates:
        raise ValueError("`candidates` must contain at least one relationship candidate.")

    def _key(item: Mapping[str, Any]) -> int:
        origin = str(item.get("origin", "")).strip().upper()
        if origin not in PRECEDENCE_ORDER:
            raise ValueError(f"Unsupported origin {origin!r}; expected {PRECEDENCE_ORDER}.")
        return PRECEDENCE_ORDER.index(origin)

    return dict(min(candidates, key=_key))


def detect_join_fanout(left_rows: int, joined_rows: int) -> dict[str, Any]:
    """Return `{'fanout_detected': bool, 'expansion_ratio': float}`."""
    if left_rows <= 0:
        raise ValueError(f"`left_rows` must be > 0, got {left_rows}.")
    if joined_rows < 0:
        raise ValueError(f"`joined_rows` must be >= 0, got {joined_rows}.")
    ratio = round(joined_rows / left_rows, 4)
    return {"fanout_detected": joined_rows > left_rows, "expansion_ratio": ratio}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.3 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Verify schema-join helpers offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    plan = [
        "1. Verify `canonicalize_symmetric_pair` returns identical tuples regardless of argument order.",
        "2. Verify `resolve_join_precedence` ranks `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`.",
        "3. Verify `detect_join_fanout` catches multi-claim premium expansion (`240 / 200 = 1.2x`).",
        "4. Verify `validate_schema_join_aspects` accepts the exact mandatory system aspect.",
        "5. [Live only] Run the grain-preservation check for `fintech_loan_ledger` <-> `fintech_acct_balances`.",
    ]

    if args.print_plan or args.dry_run:
        load_config()
        for step in plan:
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        assert canonicalize_symmetric_pair("B_Tbl", "a_tbl") == canonicalize_symmetric_pair("a_tbl", "B_Tbl")
        win = resolve_join_precedence(
            [{"origin": "AGENT"}, {"origin": "QUERY_HISTORY"}, {"origin": "TABLE_CONSTRAINTS"}]
        )
        assert win["origin"] == "TABLE_CONSTRAINTS"
        assert detect_join_fanout(200, 240) == {"fanout_detected": True, "expansion_ratio": 1.2}
        assert detect_join_fanout(300, 300) == {"fanout_detected": False, "expansion_ratio": 1.0}
        validate_schema_join_aspects(
            {
                SCHEMA_JOIN_ASPECT_TYPE: {
                    "aspectType": SCHEMA_JOIN_ASPECT_RESOURCE,
                    "data": {"joins": [{"sourceColumn": "acct_id", "targetColumn": "acct_id"}], "userManaged": True},
                }
            }
        )
        print("[02.3][solution][dry-run] All checks passed.")
        return 0

    from google.cloud import bigquery

    cfg = verify_gcp_preflight(check_live_apis=True)
    client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    template = (
        "SELECT (SELECT COUNT(*) FROM `kc_ai_workshop.fintech_loan_ledger`) AS left_n, "
        "COUNT(*) AS joined_n "
        "FROM `kc_ai_workshop.fintech_loan_ledger` AS l "
        "INNER JOIN `kc_ai_workshop.fintech_acct_balances` AS b ON l.acct_id = b.acct_id"
    )
    q = template.replace("`kc_ai_workshop.", f"`{cfg.project_id}.{cfg.bq_dataset}.")
    row = next(
        iter(
            client.query(
                q, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=cfg.max_bytes_billed)
            ).result(timeout=60)
        )
    )
    print(f"[02.3][solution][live] {detect_join_fanout(row['left_n'], row['joined_n'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
