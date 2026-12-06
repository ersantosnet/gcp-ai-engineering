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
"""Lesson 01.2 exercise: Validate Cloud Storage bucket physics for Lakehouse workloads."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))


def validate_bucket_design(
    *,
    ubla_enabled: bool,
    hns_enabled: bool,
    uses_managed_folders: bool,
    public_access_prevention: str,
    hosts_mutable_iceberg: bool,
    worm_bucket_lock_enabled: bool,
    autoclass_enabled: bool,
    rpo_minutes_required: int | None = None,
    turbo_replication_enabled: bool = False,
) -> list[str]:
    """Return a list of architectural violation messages (empty list means compliant).

    TODO:
    1. Reject `hns_enabled=True` or `uses_managed_folders=True` when `ubla_enabled=False`.
       (Remember: Managed Folders are valid on BOTH flat and HNS buckets when UBLA is True!)
    2. Reject `public_access_prevention != "enforced"`.
    3. Reject `hosts_mutable_iceberg=True` combined with `worm_bucket_lock_enabled=True`
       (blocks snapshot GC and GDPR deletion).
    4. Reject `hosts_mutable_iceberg=True` combined with `autoclass_enabled=True`
       (avoid Autoclass on high-churn active Iceberg catalogs).
    5. Flag when `rpo_minutes_required` is set to `<= 15` without `turbo_replication_enabled=True`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement validate_bucket_design() in Lesson 01.2 (see solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.2 exercise CLI."""
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 01.2 Exercise")
    parser.add_argument(
        "--print-plan",
        "--dry-run",
        dest="print_plan",
        action="store_true",
        help="Display exercise objectives without executing the stub.",
    )
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Exercise 01.2: Cloud Storage Bucket Physics Validator ===")
        print("  TODO 1: Implement validate_bucket_design() enforcing UBLA, PAP, WORM, Autoclass, RPO.")
        print("  TODO 2: Complete the Storage Insights small-file prefix query in exercise.sql.")
        return 0

    issues = validate_bucket_design(
        ubla_enabled=True,
        hns_enabled=True,
        uses_managed_folders=True,
        public_access_prevention="enforced",
        hosts_mutable_iceberg=True,
        worm_bucket_lock_enabled=False,
        autoclass_enabled=False,
    )
    print(f"Violations: {issues}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
