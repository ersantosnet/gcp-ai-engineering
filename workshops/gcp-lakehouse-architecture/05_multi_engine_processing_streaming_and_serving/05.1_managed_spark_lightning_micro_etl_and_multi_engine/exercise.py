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
"""Lesson 05.1 [LIVE-OPT-IN] — Exercise Stub (Right-Sized Multi-Engine Selector & Trino Guard)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag  # noqa: E402

LESSON_ID = "05.1"
EXEC_TAG: ExecTag = "LIVE-OPT-IN"
WorkloadKind = Literal["sql_analytics", "micro_etl_python", "distributed_spark", "stateful_stream"]


def select_compute_engine(
    *,
    workload_kind: WorkloadKind,
    input_size_gb: float,
    nqe_native_coverage: float = 0.0,
) -> dict[str, object]:
    """Select the right-sized Google Cloud Lakehouse engine for a workload.

    TODO:
    1. Reject negative `input_size_gb` or `nqe_native_coverage` outside `[0.0, 1.0]`.
    2. Return `"bigquery_sql"` for `"sql_analytics"`, `"cloud_run_jobs_micro_etl"` for
       `"micro_etl_python"` with `input_size_gb < 50.0` (else `"managed_spark"`),
       `"managed_spark"` for `"distributed_spark"`, and `"apache_flink"` (noting
       `managedflink` Beta) for `"stateful_stream"`.
    3. Set `enable_lightning_engine = (engine == "managed_spark" and nqe_native_coverage >= 0.60)`
       and return `{"engine": ..., "enable_lightning_engine": ..., "use_dws_recommended": ...}`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement select_compute_engine() in 05.1/exercise.py "
        "(compare against 05.1/solution.py)."
    )


def validate_trino_capabilities(trino_version: int) -> dict[str, bool]:
    """Return Trino Lakehouse Iceberg REST capability flags for a major Trino version.

    TODO:
    - `credential_vending`: True when `trino_version >= 481`
    - `iceberg_views`: True when `trino_version >= 482`
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement validate_trino_capabilities() in 05.1/exercise.py."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO scaffold under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan ===")
        print("  1. Implement select_compute_engine() routing < 50 GB Python micro-ETL to Cloud Run Jobs.")
        print("  2. Gate Lightning Engine on run-nqe-tool native coverage >= 0.60.")
        print("  3. Implement validate_trino_capabilities() enforcing 481+ cred vending & 482+ Views.")
        return 0

    select_compute_engine(workload_kind="micro_etl_python", input_size_gb=12.0)
    validate_trino_capabilities(482)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
