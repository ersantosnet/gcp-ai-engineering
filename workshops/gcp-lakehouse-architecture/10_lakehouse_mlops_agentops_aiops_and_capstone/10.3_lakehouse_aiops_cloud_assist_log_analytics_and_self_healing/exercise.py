#!/usr/bin/env python3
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
"""Lesson 10.3 Exercise [LIVE-CORE]: Self-healing controller & Gemini FinOps calculator."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

EXEC_TAG = "LIVE-CORE"
CostMode = Literal["standard", "flex", "batch", "batch_with_implicit_cache"]


def decide_self_healing_action(
    table_fqn: str,
    *,
    dq_passed: bool,
    file_count: int,
    avg_file_mb: float,
    retry_count: int = 0,
) -> dict[str, Any]:
    """Select the bounded AIOps self-healing action for a Lakehouse table event.

    TODO:
      1. Validate `table_fqn` via `lakehouse_lab.catalog_ops.validate_dataplex_fqn()`;
         raise `ValueError` on `INFORMATION_SCHEMA` or traversal strings.
      2. If `retry_count >= 2`, return `ESCALATE_CLOUD_ASSIST_INVESTIGATION`.
      3. Else if `not dq_passed`, return `ROLLBACK_WAP_BRANCH`.
      4. Else if `file_count > 1000` and `avg_file_mb < 32.0`, return `SCHEDULE_ICEBERG_COMPACTION`.
      5. Otherwise return `NO_ACTION_HEALTHY`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement decide_self_healing_action() for Lesson 10.3."
    )


def estimate_gemini_finops_savings(
    monthly_standard_usd: float,
    *,
    mode: CostMode,
    cached_input_fraction: float = 0.0,
) -> dict[str, float | str]:
    """Compute effective monthly spend under Gemini 3+ PayGo, Flex, Batch, & Implicit Cache.

    TODO:
      1. Apply `0%` discount for `standard`, `50%` for `flex`, `50%` for `batch`, and
         `95%` on the `cached_input_fraction` (`50%` on uncached) for `batch_with_implicit_cache`.
      2. Return `{"mode": mode, "standard_usd": ..., "optimized_usd": ..., "savings_usd": ...}`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement estimate_gemini_finops_savings() for Lesson 10.3."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 10.3 Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 10.3 Exercise Plan ===")
        print("  1. TODO: Implement decide_self_healing_action() with fail-closed FQN guard.")
        print("  2. TODO: Implement estimate_gemini_finops_savings() for Flex/Batch/Cache stacking.")
        print("  3. TODO: Complete exercise.sql correlating GCP_CLOUDAUDIT with GCP_DLP_CONTEXT.")
        return 0

    decide_self_healing_action(
        "acme.lakehouse_catalog.medallion.gold_orders",
        dq_passed=False,
        file_count=50,
        avg_file_mb=200.0,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
