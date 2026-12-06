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
"""Lesson 07.4 [LIVE-EXTERNAL] — Reference Solution (SAP BDC Publish Gate & VPC-SC Rules)."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "07.4"
LESSON_TITLE = "Solution: SAP BDC Publish Schema Gate & Directional VPC-SC Policy"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
PREREQUISITE_NOTE = (
    "Reference solution verifies Iceberg non-nullable identifier-field-ids (Break-It #12c) "
    "and directional SAP BDC VPC-SC rules locally without external SAP credentials."
)


def validate_sap_publish_schema(schema: Mapping[str, Any], *, row_count: int) -> list[str]:
    """Return ordered primary-key names when an Iceberg table satisfies SAP BDC publish rules."""
    raw_ids = schema.get("identifier-field-ids") or ()
    id_list = [int(fid) for fid in raw_ids]
    if not id_list:
        raise ValueError("Missing non-empty `identifier-field-ids` (Break-It #12c).")

    by_id = {int(f["id"]): f for f in schema.get("fields", ())}
    pk_cols: list[str] = []
    for fid in id_list:
        fld = by_id.get(fid)
        if fld is None:
            raise ValueError(f"Identifier field id {fid} not present in Iceberg schema.")
        if fld.get("required") is not True:
            raise ValueError(f"Identifier field {fld.get('name')!r} must be non-nullable (required=True).")
        pk_cols.append(str(fld["name"]))

    if row_count < 1:
        raise ValueError("SAP BDC zero-copy publish requires at least 1 committed row.")
    return pk_cols


def required_sap_vpcsc_rule(direction: Literal["query_sap", "publish_to_sap"]) -> dict[str, Any]:
    """Return exact directional VPC-SC specification for SAP BDC query vs. publish."""
    if direction == "query_sap":
        return {
            "rule_type": "EGRESS",
            "service": "storage.googleapis.com",
            "methods": (
                "google.storage.buckets.get",
                "google.storage.objects.get",
                "google.storage.objects.list",
            ),
        }
    if direction == "publish_to_sap":
        return {
            "rule_type": "INGRESS",
            "service": "biglake.googleapis.com",
            "identity_prefix": "principal://iam.googleapis.com/",
        }
    raise ValueError(f"Unsupported direction: {direction!r}.")


def run_solution_checks(_cfg: LakehouseConfig) -> int:
    """Verify positive/negative SAP BDC schema checks and directional VPC-SC rules."""
    good = {
        "identifier-field-ids": [1, 2],
        "fields": [
            {"id": 1, "name": "forecast_id", "required": True, "type": "string"},
            {"id": 2, "name": "week_start_date", "required": True, "type": "date"},
            {"id": 3, "name": "note", "required": False, "type": "string"},
        ],
    }
    assert validate_sap_publish_schema(good, row_count=42) == ["forecast_id", "week_start_date"]
    for bad_schema, rows in (
        ({**good, "identifier-field-ids": []}, 42),
        ({**good, "identifier-field-ids": [1, 3]}, 42),
        (good, 0),
    ):
        try:
            validate_sap_publish_schema(bad_schema, row_count=rows)
            raise AssertionError("Expected ValueError for invalid SAP BDC schema")
        except ValueError:
            pass
    print("[PASS] SAP BDC Break-It #12c primary-key & row-count gate verified.")
    print("[PASS] Query rule:", json.dumps(required_sap_vpcsc_rule("query_sap")))
    print("[PASS] Publish rule:", json.dumps(required_sap_vpcsc_rule("publish_to_sap")))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and local checks."""
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=(
            ("SAP Schema Gate", "Confirm non-nullable identifier-field-ids and row_count >= 1."),
            ("Directional VPC-SC", "Verify EGRESS storage.googleapis.com vs. INGRESS biglake.googleapis.com."),
        ),
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=run_solution_checks,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
