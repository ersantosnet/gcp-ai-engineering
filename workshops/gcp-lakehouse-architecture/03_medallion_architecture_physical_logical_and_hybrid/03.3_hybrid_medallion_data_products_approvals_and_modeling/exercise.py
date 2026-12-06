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
"""Lesson 03.3 Exercise [LIVE-CORE]: Validate DataProduct Caps & changeRequests Batching."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

EXEC_TAG = "LIVE-CORE"
LESSON_ID = "03.3"


def plan_data_product_and_change_requests(
    *,
    product_location: str,
    assets: Sequence[Mapping[str, str]],
    access_groups: Sequence[str],
    metadata_operations: Sequence[Mapping[str, Any]],
    pending_age_days: int,
) -> dict[str, Any]:
    """TODO: Validate Knowledge Catalog DataProduct & ApprovalWorkflowService constraints.

    Rules to enforce:
    - Max `50` `DataAssets` per `DataProduct`, and every asset's `location` must match `product_location`.
    - Max `3` `AccessGroups` per `DataProduct`.
    - Split `metadata_operations` into chunks of `<= 250` with `transactional_rollback=False`.
    - Classify `NEW` request status by `pending_age_days`: `>= 90` -> `"EXPIRED"`,
      `>= 60` -> `"EXPIRING_SOON"`, else `"NEW"`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement plan_data_product_and_change_requests() in Lesson 03.3 exercise.py."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO plan with `--print-plan`, or call unimplemented exercise stub."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Lesson {LESSON_ID} Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Lesson {LESSON_ID} Exercise TODO Plan ===")
        print("  1. Enforce <= 50 same-location DataAssets and <= 3 AccessGroups per DataProduct.")
        print("  2. Chunk ApprovalWorkflowService batch proposals to <= 250 ops (no rollback).")
        print("  3. Classify NEW changeRequest ages against the 90-day TTL (60-day alert).")
        print("  4. Complete exercise.sql RANGE_OVERLAPS audit & logical Silver RANGE_CONTAINS view.")
        return 0

    plan_data_product_and_change_requests(
        product_location="us-central1",
        assets=[{"id": "gold_sales", "location": "us-central1"}],
        access_groups=("analyst", "steward"),
        metadata_operations=[{"op": "UPSERT", "idx": i} for i in range(510)],
        pending_age_days=65,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
