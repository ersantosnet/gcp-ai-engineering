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
"""Lesson 07.3 [LIVE-EXTERNAL] — Exercise Stub (Azure Region Pairing & Snowflake Triage)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag  # noqa: E402

LESSON_ID = "07.3"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"


def select_azure_gcp_region_pair(azure_region: str) -> str:
    """Map an Azure region (`centralus`, `eastus`, `eastus2`, `westus2`, `westeurope`) to GCP.

    TODO:
    - Normalize lowercase/whitespace and return `"us-central1"` for `"centralus"`,
      `"us-east4"` for `"eastus"`/`"eastus2"`, `"us-west1"` for `"westus2"`,
      and `"europe-west4"` for `"westeurope"`.
    - Raise `ValueError` for unknown Azure regions.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement select_azure_gcp_region_pair() in 07.3/exercise.py "
        "(compare against 07.3/solution.py)."
    )


def diagnose_snowflake_federation_error(status_code: int, error_text: str) -> str:
    """Return error category (`OAUTH_CREDENTIAL_FAILURE`, `NETWORK_POLICY_BLOCK`,
    `CATALOG_PRIVILEGE_MISSING`, `TABLE_OR_METADATA_MISSING`, or `GENERAL_REMOTE_ERROR`).

    TODO: Implement status-code + substring triage matching Lesson 07.3 troubleshooting rules.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement diagnose_snowflake_federation_error() in 07.3/exercise.py."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO plan under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan ===")
        print("  1. Implement select_azure_gcp_region_pair() for lowest-RTT ExpressRoute+CCI pairing.")
        print("  2. Implement diagnose_snowflake_federation_error() for Horizon/Polaris HTTP errors.")
        return 0

    select_azure_gcp_region_pair("centralus")
    diagnose_snowflake_federation_error(403, "Blocked by Snowflake Network Policy IP list")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
