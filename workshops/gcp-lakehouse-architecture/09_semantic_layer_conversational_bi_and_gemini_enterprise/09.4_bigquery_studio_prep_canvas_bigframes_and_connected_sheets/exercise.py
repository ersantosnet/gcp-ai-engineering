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
"""Lesson 09.4 Exercise [LIVE-CORE]: Last-mile BI governance & dual-location BigFrames planner."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

EXEC_TAG = "LIVE-CORE"


def validate_bi_surface_governance(
    *,
    surface: str,
    inside_vpc_sc: bool,
    uses_csv_export: bool,
    rls_enabled: bool,
    masking_enabled: bool,
) -> tuple[bool, list[str]]:
    """Validate whether a last-mile BI architecture satisfies Zero-Trust governance.

    TODO:
      1. Reject `uses_csv_export=True` (bypasses RLS, DataPolicy v2 masking, and lineage).
      2. Require `rls_enabled=True` and `masking_enabled=True`.
      3. Reject `surface == "looker_studio_pro_looker_connector"` when `inside_vpc_sc=True`
         (the Looker connector cannot connect to Looker instances inside a VPC-SC perimeter).
      4. Return `(len(violations) == 0, violations)`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement validate_bi_surface_governance() for Lesson 09.4."
    )


def build_bigframes_session_plan(
    *,
    project_id: str,
    target_location: str,
    table_locations: Sequence[str],
    max_bytes_billed: int,
) -> dict[str, Any]:
    """Validate a lazy BigFrames session plan without importing `bigframes` eagerly.

    TODO:
      1. Enforce `max_bytes_billed >= lakehouse_lab.config.MIN_BYTES_BILLED` (50 MiB floor).
      2. Reject any plan where `table_locations` contains more than one distinct location
         or disagrees with `target_location` (prevents US public vs. us-central1 mixups).
      3. Return dict with `project_id`, `location`, `max_bytes_billed`, `read_only` (`location == "US"`).
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement build_bigframes_session_plan() for Lesson 09.4."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 09.4 Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 09.4 Exercise Plan ===")
        print("  1. TODO: Implement validate_bi_surface_governance() (no CSV + VPC-SC caveat).")
        print("  2. TODO: Implement build_bigframes_session_plan() (dual-location + 50 MiB floor).")
        print("  3. TODO: Complete exercise.sql deduplication, status filter, and email masking.")
        return 0

    validate_bi_surface_governance(
        surface="looker_studio_pro_looker_connector",
        inside_vpc_sc=True,
        uses_csv_export=True,
        rls_enabled=False,
        masking_enabled=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
