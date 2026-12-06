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
"""Lesson 04.3 Solution [LIVE-CORE, Break-It #7]: FQN guard & non-destructive schema-join RMW."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import validate_dataplex_fqn  # noqa: E402
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
PRECEDENCE_ORDER: dict[str, int] = {
    "USER": 0,
    "TABLE_CONSTRAINTS": 1,
    "QUERY_HISTORY": 2,
    "AGENT": 3,
}


def safe_merge_schema_joins(
    existing: Sequence[Mapping[str, Any]],
    incoming: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Non-destructive read-modify-write merge protecting `USER` joins across PATCH calls."""
    by_key: dict[tuple[str, str, str, str], dict[str, Any]] = {}

    def _key(item: Mapping[str, Any]) -> tuple[str, str, str, str]:
        return (
            str(item.get("leftTable", "")).strip().lower(),
            str(item.get("leftColumn", "")).strip().lower(),
            str(item.get("rightTable", "")).strip().lower(),
            str(item.get("rightColumn", "")).strip().lower(),
        )

    def _rank(item: Mapping[str, Any]) -> tuple[int, int]:
        is_user = bool(item.get("userManaged", False))
        src = str(item.get("inferenceSource", "AGENT")).strip().upper()
        base = 0 if is_user else PRECEDENCE_ORDER.get(src, 99)
        return (base, 0 if is_user else 1)

    for rec in existing:
        by_key[_key(rec)] = dict(rec)
    for rec in incoming:
        k = _key(rec)
        prev = by_key.get(k)
        if prev is None or _rank(rec) < _rank(prev):
            by_key[k] = dict(rec)

    return [by_key[k] for k in sorted(by_key)]


def filter_catalog_lookup_fqns(
    fqns: Sequence[str],
    *,
    expected_project: str | None = None,
) -> tuple[list[str], list[tuple[str, str]]]:
    """Partition candidate FQNs into `(allowed, blocked_with_reasons)` fail-closed."""
    allowed: list[str] = []
    blocked: list[tuple[str, str]] = []
    for fqn in fqns:
        ok, reason = validate_dataplex_fqn(fqn, expected_project=expected_project)
        if ok:
            allowed.append(fqn)
        else:
            blocked.append((fqn, reason))
    return allowed, blocked


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(f"[SOLUTION LINEAGE] Summarized {len(rows)} regional PII exposure rows.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    allowed, blocked = filter_catalog_lookup_fqns(
        [
            "acme-lakehouse-prod.lakehouse_workshop.gold_orders",
            "acme-lakehouse-prod.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS",
            "other-proj.lakehouse_workshop.gold_orders",
            "../etc/passwd",
        ],
        expected_project="acme-lakehouse-prod",
    )
    merged = safe_merge_schema_joins(
        [
            {
                "leftTable": "orders",
                "leftColumn": "customer_id",
                "rightTable": "customers",
                "rightColumn": "customer_id",
                "inferenceSource": "USER",
                "userManaged": True,
            }
        ],
        [
            {
                "leftTable": "orders",
                "leftColumn": "customer_id",
                "rightTable": "customers",
                "rightColumn": "customer_id",
                "inferenceSource": "AGENT",
            },
            {
                "leftTable": "orders",
                "leftColumn": "order_id",
                "rightTable": "shipments",
                "rightColumn": "order_id",
                "inferenceSource": "TABLE_CONSTRAINTS",
            },
        ],
    )
    steps = [
        (
            "Break-It #7a Remediation (FQN Filter)",
            f"allowed={len(allowed)}, blocked={len(blocked)} (zero RPCs on INFORMATION_SCHEMA/traversal)",
        ),
        (
            "Break-It #7b Remediation (RMW Join Merge)",
            f"merged_count={len(merged)}, customer_id source={merged[0]['inferenceSource']} preserved",
        ),
        (
            "Multi-Region PII Exposure SQL",
            "Run solution.sql summarizing cross-region PII propagation excluding INFORMATION_SCHEMA",
        ),
    ]
    return run_lesson_cli(
        lesson_id="04.3-solution",
        title="OpenLineage, Remote MCPs & Break-It #7 (Solution)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
