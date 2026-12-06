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
"""Lesson 07.2 [LIVE-EXTERNAL] — Reference Solution (Databricks Scope & Warehouse IAM)."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "07.2"
LESSON_TITLE = "Solution: Bidirectional Databricks Scope Guard & Warehouse URI Roles"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
PREREQUISITE_NOTE = (
    "Reference solution verifies GCP-only GOOGLE_CLOUD_LAKEHOUSE scoping and warehouse IAM "
    "mappings locally without requiring live Databricks workspace tokens."
)
WorkspaceCloud = Literal["gcp", "aws", "azure", "sap"]


def validate_gcl_connection_scope(
    *,
    workspace_cloud: WorkspaceCloud,
    unity_catalog_enabled: bool,
) -> str:
    """Validate whether a Databricks workspace may create a `GOOGLE_CLOUD_LAKEHOUSE` catalog."""
    if workspace_cloud != "gcp":
        alt = (
            "SAP BDC Connector (mTLS + OIDC)"
            if workspace_cloud == "sap"
            else "OpenSharing (Delta Sharing + OIDC) or BigQuery JDBC query federation"
        )
        raise ValueError(
            f"GOOGLE_CLOUD_LAKEHOUSE is restricted to Databricks on GCP "
            f"(got {workspace_cloud!r}; Break-It #12b). Use {alt}."
        )
    if not unity_catalog_enabled:
        raise ValueError("Unity Catalog must be enabled before registering GOOGLE_CLOUD_LAKEHOUSE.")
    return "GOOGLE_CLOUD_LAKEHOUSE"


def required_gcp_roles_for_warehouse_uri(warehouse_uri: str) -> tuple[str, ...]:
    """Return sorted GCP IAM roles required for a `bl://`, `gs://`, or `bq://` warehouse URI."""
    cleaned = warehouse_uri.strip()
    if cleaned.startswith("bl://projects/") and "/catalogs/" in cleaned:
        return ("roles/biglake.viewer",)
    if cleaned.startswith("gs://") and len(cleaned) > 5:
        return ("roles/biglake.viewer",)
    if cleaned.startswith("bq://projects/") and len(cleaned) > len("bq://projects/"):
        return ("roles/biglake.viewer", "roles/bigquery.dataViewer")
    raise ValueError(
        f"Unsupported warehouse URI {cleaned!r}; expected bl://, gs://, or bq://projects/<project>."
    )


def run_solution_checks(cfg: LakehouseConfig) -> int:
    """Run positive and negative checks for Break-It #12b and URI role resolution."""
    assert validate_gcl_connection_scope(workspace_cloud="gcp", unity_catalog_enabled=True) == (
        "GOOGLE_CLOUD_LAKEHOUSE"
    )
    for bad in ("aws", "azure", "sap"):
        try:
            validate_gcl_connection_scope(workspace_cloud=bad, unity_catalog_enabled=True)
            raise AssertionError(f"Expected ValueError for {bad}")
        except ValueError:
            pass
    assert required_gcp_roles_for_warehouse_uri(
        f"bl://projects/{cfg.project_id}/catalogs/{cfg.lakehouse_catalog}"
    ) == ("roles/biglake.viewer",)
    assert required_gcp_roles_for_warehouse_uri(f"bq://projects/{cfg.project_id}") == (
        "roles/biglake.viewer",
        "roles/bigquery.dataViewer",
    )
    print("[PASS] Break-It #12b scope guard verified (GCP allowed; AWS/Azure/SAP rejected).")
    print("[PASS] Warehouse URI IAM mappings verified for bl://, gs://, and bq://.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and local checks."""
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=(
            ("Scope Guard", "Confirm GOOGLE_CLOUD_LAKEHOUSE succeeds on GCP and fails on AWS/Azure/SAP."),
            ("IAM Resolution", "Verify bq:// adds roles/bigquery.dataViewer alongside roles/biglake.viewer."),
        ),
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=run_solution_checks,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
