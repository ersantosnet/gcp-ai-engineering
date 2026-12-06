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
"""Lesson 04.1 Exercise [LIVE-CORE]: schema-join precedence & Change Feed hydration sizing."""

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


def resolve_schema_join_precedence(candidates: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Return the winning `schema-join` record under USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT.

    TODO:
      1. Validate `candidates` is non-empty (raise ValueError otherwise).
      2. Treat `userManaged=True` or `inferenceSource='USER'` as highest priority (rank 0).
      3. Rank `TABLE_CONSTRAINTS` (1), `QUERY_HISTORY` (2), `AGENT` (3), and unknown sources last.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement resolve_schema_join_precedence() for Lesson 04.1."
    )


def deduplicate_change_feed_events(
    events: Sequence[Mapping[str, str]],
) -> list[dict[str, str]]:
    """Deduplicate unordered, at-least-once signature-only Metadata Change Feed payloads.

    TODO:
      1. Key each event by `(entry_name, update_time, change_type)`.
      2. Preserve first-seen unique events and retain only signature fields requiring `entries.get`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement deduplicate_change_feed_events() for Lesson 04.1."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 04.1 Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 04.1 Exercise Plan ===")
        print("  1. TODO: Implement resolve_schema_join_precedence() honoring USER priority.")
        print("  2. TODO: Implement deduplicate_change_feed_events() for at-least-once Pub/Sub.")
        print("  3. TODO: Complete exercise.sql to list undocumented columns in us-central1.")
        return 0

    resolve_schema_join_precedence(
        [{"pair": "orders.customer_id=customers.customer_id", "inferenceSource": "AGENT"}]
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
