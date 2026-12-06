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
"""Lesson 01.4 exercise: Audit Iceberg v3 table health, table-rules, and WAP auto-GC readiness."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))


def evaluate_iceberg_table_health(
    *,
    namespace_path: str,
    table_location: str,
    avg_file_size_mb: float,
    file_count: int,
    active_wap_branches_or_tags: Sequence[str],
    enable_table_management: bool = True,
    enable_bigquery_dml: bool = True,
    compression: str = "zstd",
    target_file_size_mb: float = 256.0,
) -> dict[str, object]:
    """Audit an Iceberg REST table for path safety, compaction, codec, and auto-GC blockers.

    TODO:
    1. Validate `table_location` under `namespace_path` with `validate_table_rule_path()`.
    2. Build/validate table options with `build_table_options_payload()` (catching `ValueError`
       and recording an issue string instead of crashing).
    3. Flag `needs_compaction = file_count > 1 and avg_file_size_mb < (target_file_size_mb * 0.5)`.
    4. Flag `auto_gc_paused = enable_table_management and len(active_wap_branches_or_tags) > 0`.
    5. Always include an advisory reminder when `enable_table_management=True` that orphan files
       are not cleaned automatically.
    6. Return dict with keys `path_ok`, `options_ok`, `needs_compaction`, `auto_gc_paused`,
       and `findings`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement evaluate_iceberg_table_health() in Lesson 01.4 (see solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.4 exercise CLI."""
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 01.4 Exercise")
    parser.add_argument(
        "--print-plan",
        "--dry-run",
        dest="print_plan",
        action="store_true",
        help="Display exercise objectives without calling the unimplemented stub.",
    )
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Exercise 01.4: Iceberg Table Health & table-rules Auditor ===")
        print("  TODO 1: Implement evaluate_iceberg_table_health() for paths, options, WAP & files.")
        print("  TODO 2: Complete the Iceberg table evolution & Object Table SQL in exercise.sql.")
        return 0

    report = evaluate_iceberg_table_health(
        namespace_path="my-project-id-lakehouse-ws/medallion",
        table_location="gs://my-project-id-lakehouse-ws/medallion/gold_orders",
        avg_file_size_mb=4.0,
        file_count=100,
        active_wap_branches_or_tags=("audit_branch_01",),
    )
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
