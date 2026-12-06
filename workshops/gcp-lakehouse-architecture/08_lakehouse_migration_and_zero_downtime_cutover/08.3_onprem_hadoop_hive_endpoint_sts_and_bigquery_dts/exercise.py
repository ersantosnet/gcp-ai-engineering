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
"""Lesson 08.3 [LIVE-EXTERNAL] — Exercise Stub (Break-It #14 STS Reconciliation Sweeper)."""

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

LESSON_ID = "08.3"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"


def reconcile_sts_event_driven_sink(
    source_manifest: Mapping[str, str],
    sink_manifest: Mapping[str, str],
    *,
    max_delete_ratio: float = 0.05,
) -> dict[str, Any]:
    """Plan a circuit-broken STS batch reconciliation sweep closing Break-It #14.

    TODO:
    1. Identify `to_copy` (keys missing in sink or whose ETag differs from source) and
       `phantom_deletes` (keys present in sink but absent from source).
    2. Compute `delete_ratio = len(phantom_deletes) / len(sink_manifest)` (0.0 if empty).
    3. If `phantom_deletes` is empty -> `status = "CLEAN_NO_OP"`, `approved_deletes = []`.
       If `delete_ratio > max_delete_ratio` -> `status = "HALT_OPERATOR_REVIEW"`,
       `approved_deletes = []` (do NOT wipe the sink on an anomalous empty source listing!).
       Otherwise -> `status = "SAFE_TO_PRUNE"`, `approved_deletes = sorted(phantom_deletes)`.
    4. Return `{"status", "delete_ratio", "to_copy", "phantom_deletes", "approved_deletes"}`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement reconcile_sts_event_driven_sink() in 08.3/exercise.py "
        "(compare against 08.3/solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO scaffold under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan (Break-It #14) ===")
        print("  1. Diff source vs GCS sink manifests (key -> etag) for copies & phantom deletes.")
        print("  2. Compute delete_ratio against max_delete_ratio (default 0.05 = 5%).")
        print("  3. Trip HALT_OPERATOR_REVIEW with empty approved_deletes when threshold exceeded.")
        return 0

    reconcile_sts_event_driven_sink({}, {})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
