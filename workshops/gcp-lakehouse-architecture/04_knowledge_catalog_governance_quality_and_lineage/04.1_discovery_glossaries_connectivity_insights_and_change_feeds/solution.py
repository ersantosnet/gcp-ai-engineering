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
"""Lesson 04.1 Solution [LIVE-CORE]: schema-join precedence & Change Feed deduplication."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
PRECEDENCE_RANK: dict[str, int] = {
    "USER": 0,
    "TABLE_CONSTRAINTS": 1,
    "QUERY_HISTORY": 2,
    "AGENT": 3,
}


def resolve_schema_join_precedence(candidates: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Return the winning `schema-join` record under USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT."""
    if not candidates:
        raise ValueError("candidates must contain at least one schema-join entry.")

    def _sort_key(item: Mapping[str, Any]) -> tuple[int, int]:
        source = str(item.get("inferenceSource", "AGENT")).strip().upper()
        is_user_managed = bool(item.get("userManaged", False))
        rank = 0 if is_user_managed else PRECEDENCE_RANK.get(source, len(PRECEDENCE_RANK))
        return (rank, 0 if is_user_managed else 1)

    return dict(min(candidates, key=_sort_key))


def deduplicate_change_feed_events(
    events: Sequence[Mapping[str, str]],
) -> list[dict[str, str]]:
    """Deduplicate unordered, at-least-once signature-only Metadata Change Feed events."""
    seen: set[tuple[str, str, str]] = set()
    unique: list[dict[str, str]] = []
    for ev in events:
        entry_name = str(ev.get("entry_name", "")).strip()
        update_time = str(ev.get("update_time", "")).strip()
        change_type = str(ev.get("change_type", "UPDATE")).strip().upper()
        if not entry_name:
            continue
        sig = (entry_name, update_time, change_type)
        if sig in seen:
            continue
        seen.add(sig)
        unique.append(
            {
                "entry_name": entry_name,
                "update_time": update_time,
                "change_type": change_type,
                "hydration_action": "DELETE_LOCAL_INDEX" if change_type == "DELETE" else "ENTRIES_GET",
            }
        )
    return unique


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(f"[SOLUTION OK] {len(rows)} tables in {cfg.bq_dataset} need AI Insights descriptions.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    winner = resolve_schema_join_precedence(
        [
            {"pair": "orders.customer_id=customers.customer_id", "inferenceSource": "AGENT"},
            {"pair": "orders.customer_id=customers.customer_id", "inferenceSource": "QUERY_HISTORY"},
            {
                "pair": "orders.customer_id=customers.customer_id",
                "inferenceSource": "TABLE_CONSTRAINTS",
                "userManaged": True,
            },
        ]
    )
    deduped = deduplicate_change_feed_events(
        [
            {
                "entry_name": "projects/p/locations/us-central1/entryGroups/@bigquery/entries/t1",
                "update_time": "2026-11-26T12:00:00Z",
                "change_type": "UPDATE",
            },
            {
                "entry_name": "projects/p/locations/us-central1/entryGroups/@bigquery/entries/t1",
                "update_time": "2026-11-26T12:00:00Z",
                "change_type": "UPDATE",
            },
            {
                "entry_name": "projects/p/locations/us-central1/entryGroups/@bigquery/entries/t2",
                "update_time": "2026-11-26T12:01:00Z",
                "change_type": "DELETE",
            },
        ]
    )
    steps = [
        (
            "Verify schema-join Precedence",
            f"Resolved winner={winner['inferenceSource']} (userManaged={winner.get('userManaged')})",
        ),
        (
            "Deduplicate Signature-Only Feed",
            f"Reduced 3 at-least-once deliveries to {len(deduped)} unique hydration actions",
        ),
        (
            "Audit Undocumented Columns",
            "Run solution.sql against us-central1 INFORMATION_SCHEMA.COLUMN_FIELD_PATHS",
        ),
    ]
    return run_lesson_cli(
        lesson_id="04.1-solution",
        title="Discovery, Glossaries, Insights & Change Feeds (Solution)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
