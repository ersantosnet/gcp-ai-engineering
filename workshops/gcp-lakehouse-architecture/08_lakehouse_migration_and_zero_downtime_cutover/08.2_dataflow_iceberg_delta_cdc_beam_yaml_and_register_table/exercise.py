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
"""Lesson 08.2 [LIVE-OPT-IN] — Exercise Stub (Break-It #13 CDC Migration Spec Auditor)."""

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

LESSON_ID = "08.2"
EXEC_TAG: ExecTag = "LIVE-OPT-IN"


def audit_cdc_migration_spec(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Audit a Dataflow ICEBERG_CDC / DELTA_LAKE_CDC config for Break-It #13 traps.

    TODO:
    1. Require Apache Beam SDK `>= 2.77.0`, `write_mode == "merge-on-read"`, and non-empty
       `equality_columns`.
    2. For `DELTA_LAKE_CDC`, reject non-`gs://` URIs (including `s3://`), `streaming=True`,
       `enable_change_data_feed=False`, `use_automatic_cdf=True`, `catalog_based_source=True`,
       Delta protocol `<= 1.2.1`, or incomplete `change_type_map`.
    3. Compute missing/changed columns between `source_schema` and `target_schema` and emit
       exact `ALTER TABLE ... ADD COLUMN IF NOT EXISTS ...` DDL statements when additive
       schema drift exists (neither CDC connector auto-evolves schemas).
    4. Return `{"valid": bool, "violations": list[str], "required_ddl": list[str], "stage_order": list[str]}`
       where `stage_order` lists `["parquet_and_change_data", "_delta_log_commits"]` for staged Delta.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement audit_cdc_migration_spec() in 08.2/exercise.py "
        "(compare against 08.2/solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO scaffold under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan (Break-It #13) ===")
        print("  1. Enforce Beam >= 2.77.0, merge-on-read, and equality_columns.")
        print("  2. Enforce DELTA_LAKE_CDC gs://-only, batch-only, CDF enabled, Delta > 1.2.1.")
        print("  3. Detect source vs target schema drift and generate manual ALTER TABLE DDL.")
        print("  4. Emit STS data-before-_delta_log copy order for cross-cloud Delta staging.")
        return 0

    audit_cdc_migration_spec({})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
