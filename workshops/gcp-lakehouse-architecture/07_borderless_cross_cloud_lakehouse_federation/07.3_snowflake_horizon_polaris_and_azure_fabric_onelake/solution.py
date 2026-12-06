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
"""Lesson 07.3 [LIVE-EXTERNAL] — Reference Solution (Azure Pairing & Snowflake Triage)."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "07.3"
LESSON_TITLE = "Solution: Azure-GCP Region Pairing & Snowflake Error Triage"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
PREREQUISITE_NOTE = (
    "Reference solution validates region pairing and Snowflake Horizon/Polaris HTTP error triage "
    "locally without external Snowflake or Azure credentials."
)

_REGION_MAP: dict[str, str] = {
    "centralus": "us-central1",
    "eastus": "us-east4",
    "eastus2": "us-east4",
    "westus2": "us-west1",
    "westeurope": "europe-west4",
}


def select_azure_gcp_region_pair(azure_region: str) -> str:
    """Return recommended paired Google Cloud region for a supported Azure region."""
    key = azure_region.strip().lower()
    if key not in _REGION_MAP:
        raise ValueError(f"Unsupported Azure region {azure_region!r}; expected {sorted(_REGION_MAP)}.")
    return _REGION_MAP[key]


def diagnose_snowflake_federation_error(status_code: int, error_text: str) -> str:
    """Classify Snowflake Horizon / Apache Polaris Iceberg REST federation errors."""
    lower = error_text.lower()
    if status_code == 401 or "invalid_client" in lower or "oauth" in lower:
        return "OAUTH_CREDENTIAL_FAILURE"
    if status_code == 403 and ("network policy" in lower or "ip" in lower):
        return "NETWORK_POLICY_BLOCK"
    if status_code == 403:
        return "CATALOG_PRIVILEGE_MISSING"
    if status_code == 404 or "metadata" in lower or "not an iceberg" in lower:
        return "TABLE_OR_METADATA_MISSING"
    return "GENERAL_REMOTE_ERROR"


def run_solution_checks(_cfg: LakehouseConfig) -> int:
    """Verify Azure-GCP region pairs and Snowflake Horizon/Polaris failure triage."""
    assert select_azure_gcp_region_pair("centralus") == "us-central1"
    assert select_azure_gcp_region_pair("WestEurope") == "europe-west4"
    assert diagnose_snowflake_federation_error(401, "invalid_client") == "OAUTH_CREDENTIAL_FAILURE"
    assert (
        diagnose_snowflake_federation_error(403, "Blocked by Snowflake Network Policy IP rule")
        == "NETWORK_POLICY_BLOCK"
    )
    assert (
        diagnose_snowflake_federation_error(403, "Missing USAGE privilege")
        == "CATALOG_PRIVILEGE_MISSING"
    )
    assert (
        diagnose_snowflake_federation_error(404, "Iceberg metadata file not found")
        == "TABLE_OR_METADATA_MISSING"
    )
    print("[PASS] Azure->GCP region pairs verified across North America and Europe.")
    print("[PASS] Snowflake Horizon/Polaris HTTP error triage verified (401/403-net/403-iam/404).")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and local checks."""
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=(
            ("Region Pairing", "Confirm lowest-RTT Azure->GCP region mapping."),
            ("Snowflake Triage", "Classify 401/403/404 Iceberg REST failures deterministically."),
        ),
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=run_solution_checks,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
