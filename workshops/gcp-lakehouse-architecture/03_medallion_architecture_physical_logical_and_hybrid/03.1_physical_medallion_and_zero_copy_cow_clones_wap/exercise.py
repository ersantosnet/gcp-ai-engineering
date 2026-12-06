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
"""Lesson 03.1 Exercise [LIVE-CORE]: Implement Formula #2 + Iceberg WAP Auto-GC Audit Gate."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

EXEC_TAG = "LIVE-CORE"
LESSON_ID = "03.1"


def audit_wap_and_amplification(
    *,
    bronze_tb: float,
    daily_churn_pct: float,
    retention_days: int,
    tier_count: int = 4,
    active_branches: Sequence[str] = (),
    active_tags: Sequence[str] = (),
) -> dict[str, Any]:
    """TODO: Compute 4-pattern amplification, build validated table-options, and check auto-GC.

    Expected return keys:
    - `comparison`: list of 4 dicts from `compare_medallion_patterns(...)`
    - `table_options`: dict from `build_table_options_payload(compression="zstd", ...)`
    - `auto_gc_eligible`: bool (`True` iff no active branches or tags exist)
    - `drop_commands`: list of Iceberg SQL `ALTER TABLE ... DROP BRANCH/TAG ...` statements
    - `savings_vs_physical_pct`: float (`copy_on_write` percentage reduction vs. `physical`)
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement audit_wap_and_amplification() in Lesson 03.1 exercise.py."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO plan with `--print-plan`, or invoke unimplemented exercise stub."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Lesson {LESSON_ID} Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Lesson {LESSON_ID} Exercise TODO Plan ===")
        print("  1. Call lakehouse_lab.medallion_model.compare_medallion_patterns() for 4 tiers.")
        print("  2. Call lakehouse_lab.catalog_ops.build_table_options_payload(compression='zstd').")
        print("  3. Flag lingering WAP branches/tags that pause automatic snapshot expiration.")
        print("  4. Complete exercise.sql writable 48h clone, 14d snapshot, and delta diff query.")
        return 0

    audit_wap_and_amplification(
        bronze_tb=25.0,
        daily_churn_pct=8.0,
        retention_days=30,
        tier_count=4,
        active_branches=("audit_2026_06_03",),
        active_tags=(),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
