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
"""Lesson 05.3 [LIVE-CORE] — Exercise Stub (Zero-ETL Isolation & Reverse ETL Router)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag  # noqa: E402

LESSON_ID = "05.3"
EXEC_TAG: ExecTag = "LIVE-CORE"


def choose_operational_integration(
    *,
    source_db: str,
    monthly_queries: int,
    gb_per_query: float,
    monthly_cdc_gb: float,
    targets_primary_writer: bool,
) -> dict[str, Any]:
    """Recommend Zero-ETL Federation vs. CDC while blocking primary-writer OLTP scans.

    TODO:
    1. Reject `targets_primary_writer=True` with `allowed=False` and a clear reason
       (require Spanner Data Boost, AlloyDB read pool, Cloud SQL read replica, or Bigtable App Profile).
    2. When `monthly_queries * gb_per_query < monthly_cdc_gb`, recommend `"ZERO_ETL_FEDERATION"`
       with the right isolation control per `source_db`; otherwise recommend `"CDC_REPLICATION"`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement choose_operational_integration() in 05.3/exercise.py "
        "(compare against 05.3/solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO scaffold under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan ===")
        print("  1. Block EXTERNAL_QUERY targeting primary OLTP writers.")
        print("  2. Map alloydb / cloud_sql / spanner / bigtable to their isolated read path.")
        print("  3. Compare Q * gb_per_query vs monthly_cdc_gb to select federation or CDC.")
        return 0

    choose_operational_integration(
        source_db="spanner",
        monthly_queries=200,
        gb_per_query=0.01,
        monthly_cdc_gb=50.0,
        targets_primary_writer=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
