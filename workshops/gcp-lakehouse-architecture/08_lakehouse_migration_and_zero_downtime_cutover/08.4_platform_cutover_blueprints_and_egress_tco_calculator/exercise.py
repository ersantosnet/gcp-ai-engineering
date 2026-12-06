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
"""Lesson 08.4 [LIVE-CORE] — Exercise Stub (Formula #4 + 6-Gate Cutover & Rollback Engine)."""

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

from lakehouse_lab.cli import ExecTag  # noqa: E402

LESSON_ID = "08.4"
EXEC_TAG: ExecTag = "LIVE-CORE"


def evaluate_cutover_readiness(
    *,
    dataset_size_tb: float,
    monthly_scan_tb: float,
    cache_hit_rate: float,
    use_cci: bool,
    decommissioning_source: bool,
    gates: Mapping[str, Any],
) -> dict[str, Any]:
    """Combine Formula #4 TCO recommendation with all 6 quantitative Go/No-Go cutover gates.

    TODO:
    1. Call `lakehouse_lab.medallion_model.cross_cloud_egress_breakeven(...)`.
    2. Recommend `"FEDERATE"` only when `not decommissioning_source` and Formula #4 recommends
       `"FEDERATE"`; otherwise target `"MIGRATE"`.
    3. Verify all 6 promotion gates:
       - `consecutive_green_parity_days >= 7` and `abs(financial_variance_usd) == 0.0`
       - `cdc_lag_minutes <= max_rpo_minutes`
       - `p95_latency_ratio <= 1.0` and `abs(cost_variance_pct) <= 15.0`
       - `security_negative_tests_passed is True`
       - `sts_phantom_deletes == 0`
       - `rollback_snapshot_verified is True` and `indirection_alias_ready is True`
    4. Return `{"strategy", "tco", "go_for_cutover": bool, "blocked_gates": list[str]}`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement evaluate_cutover_readiness() in 08.4/exercise.py "
        "(compare against 08.4/solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO scaffold under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan ===")
        print("  1. Call cross_cloud_egress_breakeven() (Formula #4) for internet vs CCI.")
        print("  2. Combine decommissioning flag with TCO recommendation.")
        print("  3. Score all 6 Go/No-Go cutover gates and list any blocking gate names.")
        return 0

    evaluate_cutover_readiness(
        dataset_size_tb=10.0,
        monthly_scan_tb=50.0,
        cache_hit_rate=0.5,
        use_cci=False,
        decommissioning_source=False,
        gates={},
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
