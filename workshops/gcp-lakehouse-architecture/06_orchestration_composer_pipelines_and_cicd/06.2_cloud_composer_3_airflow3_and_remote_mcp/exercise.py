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
"""Lesson 06.2 Exercise Stub (EXERCISE_STUB): Airflow 3.x Auditor & Triggerer Slot Math."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

LESSON_DIR: Path = Path(__file__).resolve().parent
EXEC_TAG = "LIVE-OPT-IN"


def audit_airflow3_readiness(dag_path: Path) -> dict[str, Any]:
    """Audit a Composer 3 Python DAG for Airflow 3.x compatibility and deferrable ops.

    TODO:
        1. Parse `dag_path` via `ast.parse` and reject legacy `schedule_interval=` kwargs,
           worker DB imports (`airflow.utils.session`, `airflow.settings`, `sqlalchemy`),
           `provide_session`, and module-level `Variable.get()` calls.
        2. Verify `DataprocCreateBatchOperator`, `BigQueryInsertJobOperator`, and
           `DataformWorkflowInvocationStateSensor` all pass `deferrable=True`.
        3. Verify `BigQueryCreateTableOperator` configures `biglakeConfiguration` with
           `PARQUET` + `ICEBERG` and returns `{"ok": bool, "findings": list[str]}`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement audit_airflow3_readiness() in 06.2/exercise.py "
        "(see solution.py for the reference implementation)."
    )


def main(argv: list[str] | None = None) -> int:
    """Print TODO checklist on `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description="[LIVE-OPT-IN] Lesson 06.2 exercise stub")
    parser.add_argument(
        "--print-plan",
        "--dry-run",
        dest="print_plan",
        action="store_true",
        help="Display exercise TODO checklist without executing the unimplemented stub.",
    )
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-OPT-IN] Exercise 06.2: Cloud Composer 3 & Airflow 3.x Readiness ===")
        print("  TODO 1: Reject schedule_interval=, worker DB sessions, and top-level Variable.get()")
        print("  TODO 2: Enforce deferrable=True on Spark, BigQuery, and Dataform sensor tasks")
        print("  TODO 3: Estimate worker-slot savings using compute_deferrable_slot_savings()")
        return 0
    audit_airflow3_readiness(LESSON_DIR / "dag.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
