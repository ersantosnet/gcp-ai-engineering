# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 06.1 Exercise Stub (EXERCISE_STUB): Dataform Core 3.0 Blocking Assertions."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

LESSON_DIR: Path = Path(__file__).resolve().parent
EXEC_TAG = "LIVE-CORE"


def audit_dataform_quality_gates(dataform_dir: Path) -> dict[str, Any]:
    """Audit a Dataform Core 3.0 project and return blocking-assertion compliance findings.

    TODO:
        1. Parse `workflow_settings.yaml` and confirm `dataformCoreVersion` starts with `"3."`,
           `defaultLocation == "us-central1"`, `preserveGovernanceControls is True`, and
           `defaultIcebergConfig` sets `bucketName`, `tableFolderRoot`, and `tableFolderSubpath`.
        2. Verify `silver_orders.sqlx` defines `type: "incremental"`, `uniqueKey`,
           `updatePartitionFilter`, `onSchemaChange`, and `${when(incremental(), ...)}`.
        3. Remediate Break-It #10: fail audit if any Gold model omits
           `dependOnDependencyAssertions: true` or misses `assert_orders_valid` in `dependencies`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement audit_dataform_quality_gates() in 06.1/exercise.py "
        "(see solution.py for the reference implementation)."
    )


def main(argv: list[str] | None = None) -> int:
    """Print TODO plan with `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 06.1 exercise stub")
    parser.add_argument(
        "--print-plan",
        "--dry-run",
        dest="print_plan",
        action="store_true",
        help="Display exercise TODO checklist without executing the unimplemented stub.",
    )
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Exercise 06.1: Dataform Core 3.0 Blocking Assertions ===")
        print("  TODO 1: Validate workflow_settings.yaml defaultIcebergConfig and Core 3.x pin")
        print("  TODO 2: Verify incremental MERGE keys and partition filter in silver_orders.sqlx")
        print("  TODO 3: Enforce dependOnDependencyAssertions: true on downstream Gold models")
        print("  TODO 4: Complete partition-pruned MERGE and assertion checks in exercise.sql")
        return 0
    audit_dataform_quality_gates(LESSON_DIR / "dataform")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
