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
"""Lesson 03.4 Exercise [LIVE-CORE]: Implement DP Clean Room Budget Session & CEL Audit."""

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
LESSON_ID = "03.4"


def evaluate_clean_room_session(
    *,
    max_epsilon_per_query: float,
    epsilon_budget: float,
    delta_per_query: float,
    delta_budget: float,
    query_requests: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """TODO: Enforce cumulative Data Clean Room privacy budget semantics (Break-It #6).

    Each entry in `query_requests` carries `query_id` (str), `epsilon` (float),
    `delta` (float), and `succeeded` (bool).
    - Reject queries exceeding `max_epsilon_per_query`, `delta_per_query`, or remaining budgets.
    - Deduct upfront and refund when `succeeded` is `False`.
    - Return `verdicts`, `epsilon_used`, `epsilon_remaining`, `delta_used`, `delta_remaining`,
      and `exhausted_count`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement evaluate_clean_room_session() in Lesson 03.4 exercise.py."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO plan with `--print-plan`, or raise NotImplementedError stub."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Lesson {LESSON_ID} Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Lesson {LESSON_ID} Exercise TODO Plan (Break-It #6) ===")
        print("  1. Enforce per-query (max_epsilon_per_query, delta_per_query) caps.")
        print("  2. Track cumulative epsilon_budget & delta_budget with upfront deduction + refund.")
        print("  3. Reject queries once exhausted until ALTER VIEW or view recreation.")
        print("  4. Complete exercise.sql DP SUM + PERCENTILE_CONT with explicit clamping.")
        return 0

    evaluate_clean_room_session(
        max_epsilon_per_query=2.0,
        epsilon_budget=5.0,
        delta_per_query=1e-4,
        delta_budget=5e-4,
        query_requests=[
            {"query_id": "q1", "epsilon": 2.0, "delta": 1e-4, "succeeded": True},
            {"query_id": "q2", "epsilon": 2.0, "delta": 1e-4, "succeeded": False},
            {"query_id": "q3", "epsilon": 2.0, "delta": 1e-4, "succeeded": True},
            {"query_id": "q4", "epsilon": 2.0, "delta": 1e-4, "succeeded": True},
        ],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
