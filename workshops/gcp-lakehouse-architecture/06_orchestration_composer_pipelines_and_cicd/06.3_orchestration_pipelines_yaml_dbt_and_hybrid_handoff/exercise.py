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
"""Lesson 06.3 Exercise Stub (EXERCISE_STUB): Multi-Env Hybrid Promotion Renderer."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

LESSON_DIR: Path = Path(__file__).resolve().parent
EXEC_TAG = "LIVE-OPT-IN"


def render_environment_bundle(pipeline_path: Path, env_name: str) -> dict[str, Any]:
    """Resolve `pipeline.yaml` for `dev`, `qa`, or `prod` and validate promotion guards.

    TODO:
        1. Load `pipeline_path` and verify `env_name` exists in `environments` (`dev`, `qa`, `prod`).
        2. Substitute `${env.<key>}` placeholders inside action configs without leaking unresolved tokens.
        3. Verify isolation invariants: `dev` and `qa` MUST specify a non-empty `dataformSchemaSuffix`,
           all environments MUST use distinct `icebergWapBranch` and `bqCloneDataset` values, and
           the Spark -> BQ Clone -> BQ Audit -> dbt -> Dataform graph MUST be acyclic.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement render_environment_bundle() in 06.3/exercise.py "
        "(see solution.py for the reference implementation)."
    )


def main(argv: list[str] | None = None) -> int:
    """Print TODO checklist on `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description="[LIVE-OPT-IN] Lesson 06.3 exercise stub")
    parser.add_argument(
        "--print-plan",
        "--dry-run",
        dest="print_plan",
        action="store_true",
        help="Display exercise TODO checklist without executing the unimplemented stub.",
    )
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-OPT-IN] Exercise 06.3: Orchestration Pipelines YAML & Hybrid Handoff ===")
        print("  TODO 1: Resolve ${env.*} substitutions for dev, qa, and prod bundles")
        print("  TODO 2: Enforce non-empty schemaSuffix in dev/qa and distinct WAP/clone targets")
        print("  TODO 3: Verify releaseCompilationResult == 'auto' and acyclic action order")
        return 0
    render_environment_bundle(LESSON_DIR / "pipeline.yaml", "dev")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
