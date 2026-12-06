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
"""Lesson 04.2 Exercise [LIVE-CORE]: Unstructured scan pacing & Custom Org Constraint guard."""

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


def plan_unstructured_profile_batches(
    object_tables: Sequence[str],
    *,
    daily_cap: int = 140,
) -> list[list[str]]:
    """Partition `object_tables` into daily REST batches honoring the 140 scans/day quota cap.

    TODO:
      1. Validate `1 <= daily_cap <= 140` (raise ValueError otherwise).
      2. Slice deduplicated non-empty table names into ordered sublists of size `<= daily_cap`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement plan_unstructured_profile_batches() for Lesson 04.2."
    )


def validate_custom_constraint_spec(
    spec: Mapping[str, Any],
    *,
    existing_count_for_resource: int = 0,
) -> tuple[bool, str]:
    """Validate a `dataplex` or `lineage` CEL custom organization policy constraint.

    TODO:
      1. Reject unsupported lineage resources (`Run`, `LineageEvent`); only `Process` is supported.
      2. Reject `existing_count_for_resource >= 20` (max 20 constraints per resource type).
      3. Require methodTypes to be a non-empty subset of `{"CREATE", "UPDATE"}` and non-empty condition.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement validate_custom_constraint_spec() for Lesson 04.2."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 04.2 Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 04.2 Exercise Plan ===")
        print("  1. TODO: Implement plan_unstructured_profile_batches() (<= 140 scans/day).")
        print("  2. TODO: Implement validate_custom_constraint_spec() (Process-only, <= 20 cap).")
        print("  3. TODO: Complete exercise.sql with multi-dimension DQ gate checks.")
        return 0

    plan_unstructured_profile_batches(["bronze_contracts_obj"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
