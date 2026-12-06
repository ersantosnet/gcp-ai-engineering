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
"""Lesson 04.3 Exercise [LIVE-CORE, Break-It #7]: Safe schema-join RMW & FQN-guarded filter."""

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


def safe_merge_schema_joins(
    existing: Sequence[Mapping[str, Any]],
    incoming: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Remediate Break-It #7b via non-destructive read-modify-write `schema-join` merge.

    TODO:
      1. Preserve every existing join not superseded by a strictly higher-precedence candidate.
      2. Enforce `USER` (`userManaged=True`) > `TABLE_CONSTRAINTS` > `QUERY_HISTORY` > `AGENT`.
      3. Return deterministically sorted join dicts so `UpdateEntryLink` PATCH is idempotent.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement safe_merge_schema_joins() for Lesson 04.3 (Break-It #7b)."
    )


def filter_catalog_lookup_fqns(
    fqns: Sequence[str],
    *,
    expected_project: str | None = None,
) -> tuple[list[str], list[tuple[str, str]]]:
    """Remediate Break-It #7a using `lakehouse_lab.catalog_ops.validate_dataplex_fqn`.

    TODO:
      1. Split `fqns` into `(allowed_fqns, blocked_with_reasons)`.
      2. Reject INFORMATION_SCHEMA, traversal, URL schemes, and cross-project mismatches.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement filter_catalog_lookup_fqns() for Lesson 04.3 (Break-It #7a)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 04.3 Exercise (Break-It #7)")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 04.3 Exercise Plan (Break-It #7) ===")
        print("  1. TODO: Implement filter_catalog_lookup_fqns() wrapping validate_dataplex_fqn().")
        print("  2. TODO: Implement safe_merge_schema_joins() defeating UpdateEntryLink PATCH wipe.")
        print("  3. TODO: Complete exercise.sql filtering INFORMATION_SCHEMA & flagging cross-region PII.")
        return 0

    filter_catalog_lookup_fqns(["acme.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
