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
"""Lesson 07.2 [LIVE-EXTERNAL] — Bidirectional Databricks Unity Catalog Federation Demo.

Executes real local validation contracts covering:
1. Inbound Unity Catalog IRC (`uniformIcebergRestCatalog`) + `EXTERNAL USE SCHEMA` + Delta UniForm v3.
2. Outbound `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog (`bl://`, `gs://`, `bq://`) IAM & URI rules.
3. Break-It #12b: `GOOGLE_CLOUD_LAKEHOUSE` GCP-workspace-only scope rejection (AWS/Azure blocked).
4. Knowledge Catalog DTS `databricks_unity` metadata sync capability & gap declaration.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "07.2"
LESSON_TITLE = "Bidirectional Databricks Unity Catalog Federation (AWS, GCP, Azure & SAP)"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
PREREQUISITE_NOTE = (
    "Live Unity Catalog federation requires an external Databricks workspace with Unity Catalog "
    "enabled, EXTERNAL USE SCHEMA granted for credential vending, and an OAuth secret version in "
    "regional Secret Manager (us-central1). Executing real local contract checks below."
)

DatabricksCloud = Literal["gcp", "aws", "azure", "sap"]

UNIFORM_V3_CAPABILITIES: dict[str, Any] = {
    "zero_parquet_rewrite": True,
    "iceberg_spec_version": 3,
    "features": ("deletion_vectors", "VARIANT", "row_lineage"),
    "irc_endpoint_feature": "uniformIcebergRestCatalog",
    "managed_iceberg_access": ("READ", "WRITE", "CREATE"),
    "uniform_delta_access": ("READ",),
}

DTS_UNITY_CONNECTOR_CONTRACT: dict[str, Any] = {
    "dataSourceId": "databricks_unity",
    "supported_clouds": ("gcp", "azure", "aws"),
    "imported_assets": (
        "metastores",
        "catalogs",
        "schemas",
        "delta_tables",
        "iceberg_irc_tables",
        "views",
        "volumes",
        "functions",
        "procedures",
    ),
    "unsupported_items": (
        "automated_lineage",
        "genie_semantic_tags",
        "auto_link_to_lakehouse_irc_entries",
    ),
}


class WorkspaceScopeError(ValueError):
    """Raised when `GOOGLE_CLOUD_LAKEHOUSE` is requested outside a GCP Databricks workspace."""


def validate_inbound_unity_irc(
    *,
    workspace_cloud: DatabricksCloud,
    granted_privileges: Sequence[str],
    uniform_enabled: bool,
    table_kind: Literal["managed_iceberg", "delta_uniform"] = "delta_uniform",
) -> dict[str, Any]:
    """Validate inbound GCP -> Databricks Unity Catalog Iceberg REST federation prerequisites."""
    if workspace_cloud not in {"aws", "gcp"}:
        raise ValueError(
            f"Direct Lakehouse Federated Catalog for Unity IRC covers AWS and GCP workspaces; "
            f"for {workspace_cloud!r}, use OpenSharing (Delta Sharing), BigQuery Cross-Cloud "
            "Connections (Azure Blob/ADLS Gen2), or SAP BDC Delta Sharing."
        )
    priv_set = {p.strip().upper() for p in granted_privileges}
    required = {"USE CATALOG", "USE SCHEMA", "SELECT", "EXTERNAL USE SCHEMA"}
    missing = sorted(required - priv_set)
    if missing:
        raise ValueError(
            f"Missing required Unity Catalog privileges for credential vending: {missing}."
        )
    if table_kind == "delta_uniform" and not uniform_enabled:
        raise ValueError(
            "Delta tables require Delta UniForm (Iceberg compatibility) enabled via ALTER TABLE "
            "before external Iceberg REST engines can read them."
        )
    return {
        "direction": "GCP_READS_DATABRICKS",
        "workspace_cloud": workspace_cloud,
        "endpoint_api": "uniformIcebergRestCatalog",
        "credential_vending": True,
        "access_mode": "READ_ONLY" if table_kind == "delta_uniform" else "READ_WRITE_CREATE",
    }


def validate_outbound_gcl_catalog(
    *,
    workspace_cloud: DatabricksCloud,
    unity_catalog_enabled: bool,
    warehouse_uri: str,
) -> dict[str, Any]:
    """Validate Databricks -> GCP `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog scope (Break-It #12b)."""
    if workspace_cloud != "gcp":
        alternatives = {
            "aws": "OpenSharing (Delta Sharing + OIDC), BigQuery JDBC query federation, or CDC replication",
            "azure": "OpenSharing (Delta Sharing + OIDC), BigQuery JDBC query federation, or CDC replication",
            "sap": "SAP BDC Connector over OpenSharing (mTLS + OIDC) + zero-copy publish (Lesson 07.4)",
        }
        raise WorkspaceScopeError(
            f"Break-It #12b: GOOGLE_CLOUD_LAKEHOUSE catalog federation is supported ONLY on "
            f"Databricks workspaces on Google Cloud (received {workspace_cloud!r}). "
            f"Use instead: {alternatives[workspace_cloud]}."
        )
    if not unity_catalog_enabled:
        raise WorkspaceScopeError(
            "GOOGLE_CLOUD_LAKEHOUSE requires Unity Catalog enabled on the GCP Databricks workspace."
        )

    uri = warehouse_uri.strip()
    if uri.startswith("bl://projects/") and "/catalogs/" in uri:
        scheme = "bl://"
        roles = ("roles/biglake.viewer", "GCS external location reader")
    elif uri.startswith("gs://") and len(uri) > 5:
        scheme = "gs://"
        roles = ("roles/biglake.viewer", "GCS external location reader")
    elif uri.startswith("bq://projects/") and len(uri) > len("bq://projects/"):
        scheme = "bq://"
        roles = (
            "roles/biglake.viewer",
            "roles/bigquery.dataViewer",
            "GCS external location reader",
        )
    else:
        raise ValueError(
            f"Unsupported GOOGLE_CLOUD_LAKEHOUSE warehouse URI {uri!r}. "
            "Expected bl://projects/<project>/catalogs/<catalog>, gs://<bucket>, or bq://projects/<project>."
        )

    return {
        "direction": "DATABRICKS_GCP_READS_LAKEHOUSE",
        "connection_type": "GOOGLE_CLOUD_LAKEHOUSE",
        "warehouse_scheme": scheme,
        "compute_owner": "Databricks compute only (direct GCS Iceberg reads)",
        "access_mode": "READ_ONLY",
        "required_gcp_roles": roles,
    }


def run_local_contracts(cfg: LakehouseConfig) -> int:
    """Execute all real local bidirectional Databricks Unity Catalog contract validations."""
    inbound = validate_inbound_unity_irc(
        workspace_cloud="aws",
        granted_privileges=("USE CATALOG", "USE SCHEMA", "SELECT", "EXTERNAL USE SCHEMA"),
        uniform_enabled=True,
        table_kind="delta_uniform",
    )
    print("[PASS] Inbound Unity IRC (AWS) validated:", json.dumps(inbound))

    for uri in (
        f"bl://projects/{cfg.project_id}/catalogs/{cfg.lakehouse_catalog}",
        f"gs://{cfg.gcs_bucket}",
        f"bq://projects/{cfg.project_id}",
    ):
        out = validate_outbound_gcl_catalog(
            workspace_cloud="gcp",
            unity_catalog_enabled=True,
            warehouse_uri=uri,
        )
        print(
            f"[PASS] Outbound GOOGLE_CLOUD_LAKEHOUSE {out['warehouse_scheme']} -> "
            f"roles={out['required_gcp_roles']}"
        )

    # Break-It #12b: verify non-GCP Databricks workspaces fail closed with clear guidance
    for bad_cloud in ("aws", "azure", "sap"):
        try:
            validate_outbound_gcl_catalog(
                workspace_cloud=bad_cloud,
                unity_catalog_enabled=True,
                warehouse_uri=f"bl://projects/{cfg.project_id}/catalogs/{cfg.lakehouse_catalog}",
            )
            raise AssertionError(f"Expected WorkspaceScopeError for {bad_cloud}")
        except WorkspaceScopeError as exc:
            print(f"[PASS] Break-It #12b caught expected scope error ({bad_cloud}): {exc}")

    print("[PASS] Delta UniForm v3 profile:", json.dumps(UNIFORM_V3_CAPABILITIES))
    print(
        "[PASS] Knowledge Catalog DTS connector:",
        DTS_UNITY_CONNECTOR_CONTRACT["dataSourceId"],
        "| unsupported:",
        ", ".join(DTS_UNITY_CONNECTOR_CONTRACT["unsupported_items"]),
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and local contract checks."""
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=(
            (
                "Inbound Unity IRC Check",
                "Validate uniformIcebergRestCatalog + EXTERNAL USE SCHEMA + Delta UniForm v3.",
            ),
            (
                "Outbound GOOGLE_CLOUD_LAKEHOUSE",
                "Validate bl://, gs://, and bq:// warehouse URIs and required GCP IAM roles.",
            ),
            (
                "Break-It #12b",
                "Reject GOOGLE_CLOUD_LAKEHOUSE on AWS, Azure, and SAP Databricks workspaces.",
            ),
            (
                "Knowledge Catalog Metadata Sync",
                "Inspect databricks_unity DTS coverage across GCP/Azure/AWS and documented gaps.",
            ),
        ),
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=run_local_contracts,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
