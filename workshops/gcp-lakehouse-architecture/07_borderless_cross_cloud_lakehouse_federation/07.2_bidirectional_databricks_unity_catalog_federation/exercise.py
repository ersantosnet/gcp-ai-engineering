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
"""Lesson 07.2 [LIVE-EXTERNAL] — Exercise Stub (Databricks Scope Guard & Warehouse IAM)."""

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

LESSON_ID = "07.2"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
WorkspaceCloud = Literal["gcp", "aws", "azure", "sap"]


def validate_gcl_connection_scope(
    *,
    workspace_cloud: WorkspaceCloud,
    unity_catalog_enabled: bool,
) -> str:
    """Validate whether a Databricks workspace may use `GOOGLE_CLOUD_LAKEHOUSE`.

    TODO:
    1. Raise `ValueError` if `workspace_cloud != "gcp"` (Break-It #12b), naming supported
       cross-cloud alternatives (OpenSharing / BigQuery JDBC / SAP BDC Connector).
    2. Raise `ValueError` if `not unity_catalog_enabled`.
    3. Return `"GOOGLE_CLOUD_LAKEHOUSE"` when eligible.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement validate_gcl_connection_scope() in 07.2/exercise.py "
        "(compare against 07.2/solution.py)."
    )


def required_gcp_roles_for_warehouse_uri(warehouse_uri: str) -> tuple[str, ...]:
    """Return sorted GCP IAM roles required for a `bl://`, `gs://`, or `bq://` warehouse URI.

    TODO:
    - `bl://projects/<p>/catalogs/<c>` or `gs://<bucket>` -> `("roles/biglake.viewer",)`
    - `bq://projects/<p>` -> `("roles/biglake.viewer", "roles/bigquery.dataViewer")`
    - Any other scheme -> raise `ValueError`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement required_gcp_roles_for_warehouse_uri() in 07.2/exercise.py."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO plan under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan ===")
        print("  1. Implement validate_gcl_connection_scope() enforcing GCP-only workspace scope.")
        print("  2. Implement required_gcp_roles_for_warehouse_uri() for bl://, gs://, and bq://.")
        return 0

    validate_gcl_connection_scope(workspace_cloud="gcp", unity_catalog_enabled=True)
    required_gcp_roles_for_warehouse_uri("bq://projects/acme-lakehouse-prod")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
