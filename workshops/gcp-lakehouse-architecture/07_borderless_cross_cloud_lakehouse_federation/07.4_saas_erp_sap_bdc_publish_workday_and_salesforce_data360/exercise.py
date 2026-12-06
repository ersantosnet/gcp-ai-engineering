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
"""Lesson 07.4 [LIVE-EXTERNAL] — Exercise Stub (SAP BDC Publish Gate & VPC-SC Direction)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag  # noqa: E402

LESSON_ID = "07.4"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"


def validate_sap_publish_schema(schema: Mapping[str, Any], *, row_count: int) -> list[str]:
    """Return ordered primary-key column names if an Iceberg table is ready for SAP BDC publish.

    TODO:
    1. Reject empty/missing `identifier-field-ids` with `ValueError` (Break-It #12c).
    2. Reject any identifier field missing from `schema["fields"]` or having `required != True`.
    3. Reject `row_count < 1`.
    4. Return the list of non-nullable primary key column names.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement validate_sap_publish_schema() in 07.4/exercise.py "
        "(compare against 07.4/solution.py)."
    )


def required_sap_vpcsc_rule(direction: Literal["query_sap", "publish_to_sap"]) -> dict[str, Any]:
    """Return the required VPC-SC rule type (`EGRESS` or `INGRESS`) and restricted service.

    TODO:
    - `"query_sap"` -> `{"rule_type": "EGRESS", "service": "storage.googleapis.com",
      "methods": ("google.storage.buckets.get", "google.storage.objects.get",
      "google.storage.objects.list")}`
    - `"publish_to_sap"` -> `{"rule_type": "INGRESS", "service": "biglake.googleapis.com",
      "identity_prefix": "principal://iam.googleapis.com/"}`
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement required_sap_vpcsc_rule() in 07.4/exercise.py."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO plan under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan ===")
        print("  1. Implement validate_sap_publish_schema() blocking Break-It #12c.")
        print("  2. Implement required_sap_vpcsc_rule() separating query EGRESS from publish INGRESS.")
        return 0

    validate_sap_publish_schema(
        {
            "identifier-field-ids": [1],
            "fields": [{"id": 1, "name": "forecast_id", "required": True, "type": "string"}],
        },
        row_count=10,
    )
    required_sap_vpcsc_rule("publish_to_sap")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
