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
"""Lesson 06.4 Exercise Stub (EXERCISE_STUB): Eventarc Recursion & Keyless CI/CD Guard."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

LESSON_DIR: Path = Path(__file__).resolve().parent
EXEC_TAG = "LIVE-OPT-IN"


def evaluate_event_and_supply_chain(
    workflow_path: Path,
    cloudbuild_path: Path,
) -> dict[str, Any]:
    """Validate Eventarc recursion guards and keyless Cloud Build SLSA Level 3 invariants.

    TODO:
        1. Parse `workflow_path` and verify:
           - strict input prefix `bronze/incoming/` distinct from output prefix `silver/curated/`,
           - generation-keyed idempotency ledger lookup + insert before Cloud Run Job execution,
           - signature-only Metadata Change Feed hydration via `entries.get` (`dataplex.googleapis.com`)
             carrying header `x-goog-user-project`.
        2. Parse `cloudbuild_path` and verify:
           - keyless Workload Identity Federation (zero static service account JSON keys),
           - `options.requestedVerifyOption == "VERIFIED"` (SLSA Level 3 provenance),
           - Binary Authorization scoped strictly to `cloud-run-jobs`, `gke-workers`,
             and `studio-containers` (reject `managed-spark`, `dataflow`, or `composer`).
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement evaluate_event_and_supply_chain() in 06.4/exercise.py "
        "(see solution.py for the reference implementation)."
    )


def main(argv: list[str] | None = None) -> int:
    """Print TODO checklist on `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description="[LIVE-OPT-IN] Lesson 06.4 exercise stub")
    parser.add_argument(
        "--print-plan",
        "--dry-run",
        dest="print_plan",
        action="store_true",
        help="Display exercise TODO checklist without executing the unimplemented stub.",
    )
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-OPT-IN] Exercise 06.4: Eventarc Recursion & Keyless CI/CD ===")
        print("  TODO 1: Verify bronze/incoming/ -> silver/curated/ separation and idempotency ledger")
        print("  TODO 2: Verify Metadata Change Feed entries.get hydration with x-goog-user-project")
        print("  TODO 3: Verify keyless WIF, SLSA Level 3 VERIFIED & Binary Auth container scoping")
        return 0
    evaluate_event_and_supply_chain(LESSON_DIR / "workflow.yaml", LESSON_DIR / "cloudbuild.yaml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
