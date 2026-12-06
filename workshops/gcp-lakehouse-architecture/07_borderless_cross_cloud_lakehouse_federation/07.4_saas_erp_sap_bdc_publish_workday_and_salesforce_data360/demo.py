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
"""Lesson 07.4 [LIVE-EXTERNAL] — SAP BDC Publish, Workday & Salesforce Data 360 Demo.

Executes real local validations for:
1. SAP BDC zero-copy publish Iceberg schema gate (`identifier-field-ids`, non-nullable PKs,
   row_count >= 1, same-region resources) — reproduces Break-It #12c.
2. Directional VPC Service Controls rules (`vpc-sc-config-sap-bdc`: egress `storage.googleapis.com`
   for inbound queries; ingress SAP WIF `principal://` -> `biglake.googleapis.com` for publish).
3. Salesforce Data 360 (`DLO` / `DMO` / `CIO`), Workday Data Lake, Cortex Framework accelerator,
   and Apigee / Application Integration operational boundary mapping.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "07.4"
LESSON_TITLE = "SAP BDC Bidirectional Publish, Workday & Salesforce Data 360"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
PREREQUISITE_NOTE = (
    "Live SAP BDC sharing, Workday queries, and Salesforce Data 360 federation require external "
    "tenant OIDC/WIF trust, opt-in Terraform (`enable_cross_cloud_federation = true`), and "
    "directional VPC-SC rules. Executing real local publish & security contracts below."
)

SALESFORCE_DATA360_LAYERS: dict[str, dict[str, str]] = {
    "DLO": {
        "full_name": "Data Lake Object",
        "medallion_analog": "Bronze (raw ingested CRM/event streams)",
        "recommended_use": "Audit lineage and specialized ML feature extraction",
    },
    "DMO": {
        "full_name": "Data Model Object",
        "medallion_analog": "Silver (identity-resolved canonical entities)",
        "recommended_use": "Default zero-copy join layer with SAP BDC and BigQuery orders",
    },
    "CIO": {
        "full_name": "Calculated Insight Object",
        "medallion_analog": "Gold (pre-aggregated multidimensional KPIs)",
        "recommended_use": "Executive BI & AI agents (pair with MV Replica for high concurrency)",
    },
}

REQUIRED_SAP_QUERY_STORAGE_METHODS: frozenset[str] = frozenset(
    {
        "google.storage.buckets.get",
        "google.storage.objects.get",
        "google.storage.objects.list",
    }
)


class SapBdcPublishContractError(ValueError):
    """Raised when an Iceberg table violates SAP BDC zero-copy publish requirements."""


def validate_sap_bdc_publish_contract(
    *,
    iceberg_schema: Mapping[str, Any],
    row_count: int,
    catalog_region: str,
    bucket_region: str,
    sap_bdc_region: str,
    wif_oidc_issuer_uri: str,
) -> dict[str, Any]:
    """Validate an Apache Iceberg table before `gcloud biglake data-product-sharing publish`.

    Reproduces Break-It #12c when `identifier-field-ids` is missing/empty, references a nullable
    field (`required != True`), or the table holds zero rows.
    """
    if not wif_oidc_issuer_uri.strip().startswith("https://"):
        raise SapBdcPublishContractError(
            "SAP BDC publish requires an HTTPS OIDC issuer URI configured in Workload Identity Federation."
        )

    regions = {catalog_region.strip().lower(), bucket_region.strip().lower(), sap_bdc_region.strip().lower()}
    if len(regions) != 1 or "" in regions or "global" in regions:
        raise SapBdcPublishContractError(
            f"Same-region co-location required across catalog ({catalog_region!r}), "
            f"bucket ({bucket_region!r}), and SAP BDC ({sap_bdc_region!r})."
        )

    fields_by_id: dict[int, Mapping[str, Any]] = {}
    for field in iceberg_schema.get("fields", ()):
        fields_by_id[int(field["id"])] = field

    raw_ids = iceberg_schema.get("identifier-field-ids") or ()
    id_fields = [int(fid) for fid in raw_ids]
    if not id_fields:
        raise SapBdcPublishContractError(
            "Break-It #12c: Iceberg table lacks `identifier-field-ids`. Declare non-nullable "
            "primary key columns (`ALTER TABLE ... SET IDENTIFIER FIELDS ...`) before publishing to SAP BDC."
        )

    pk_names: list[str] = []
    for fid in id_fields:
        field = fields_by_id.get(fid)
        if field is None:
            raise SapBdcPublishContractError(
                f"Break-It #12c: identifier-field-id {fid} does not exist in Iceberg schema fields."
            )
        if field.get("required") is not True:
            raise SapBdcPublishContractError(
                f"Break-It #12c: identifier field {field.get('name')!r} (id={fid}) is nullable "
                "(`required` must be True) — SAP BDC requires non-nullable primary keys."
            )
        pk_names.append(str(field["name"]))

    if row_count < 1:
        raise SapBdcPublishContractError(
            f"Break-It #12c: Iceberg table has {row_count} rows; SAP BDC publish requires at least 1 row."
        )

    return {
        "status": "PUBLISH_READY",
        "region": next(iter(regions)),
        "identifier_field_ids": id_fields,
        "primary_key_columns": pk_names,
        "row_count": row_count,
        "cli_command": "gcloud biglake data-product-sharing publish",
    }


def build_directional_sap_vpcsc_policies(
    *,
    sap_wif_principal: str = (
        "principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global"
        "/workloadIdentityPools/lakehouse-borderless-pool/subject/sap-bdc-tenant"
    ),
    external_sap_project: str = "projects/SAP_EXTERNAL_PROJECT_NUMBER",
) -> dict[str, Any]:
    """Generate directional VPC-SC egress (query SAP) & ingress (publish to SAP) rules."""
    if not sap_wif_principal.startswith("principal://iam.googleapis.com/"):
        raise ValueError("SAP publish ingress rule requires a WIF `principal://iam.googleapis.com/...` identity.")
    return {
        "inbound_query_sap_egress_rule": {
            "egressFrom": {"identityType": "ANY_IDENTITY"},
            "egressTo": {
                "resources": [external_sap_project],
                "operations": [
                    {
                        "serviceName": "storage.googleapis.com",
                        "methodSelectors": [
                            {"method": m} for m in sorted(REQUIRED_SAP_QUERY_STORAGE_METHODS)
                        ],
                    }
                ],
            },
        },
        "outbound_publish_to_sap_ingress_rule": {
            "ingressFrom": {
                "identities": [sap_wif_principal],
                "sources": [{"accessLevel": "*"}],
            },
            "ingressTo": {
                "resources": ["*"],
                "operations": [{"serviceName": "biglake.googleapis.com"}],
            },
        },
    }


def run_local_contracts(cfg: LakehouseConfig) -> int:
    """Execute real local SAP BDC publish, Break-It #12c, VPC-SC, and SaaS contract checks."""
    valid_schema: dict[str, Any] = {
        "type": "struct",
        "schema-id": 0,
        "identifier-field-ids": [1, 2],
        "fields": [
            {"id": 1, "name": "forecast_id", "required": True, "type": "string"},
            {"id": 2, "name": "week_start_date", "required": True, "type": "date"},
            {"id": 3, "name": "material_number", "required": True, "type": "string"},
            {"id": 4, "name": "predicted_units", "required": True, "type": "long"},
            {"id": 5, "name": "confidence_score", "required": False, "type": "double"},
        ],
    }
    res = validate_sap_bdc_publish_contract(
        iceberg_schema=valid_schema,
        row_count=1_250,
        catalog_region=cfg.region,
        bucket_region=cfg.region,
        sap_bdc_region=cfg.region,
        wif_oidc_issuer_uri="https://bdc-oidc.acme.example.com",
    )
    print("[PASS] Valid SAP BDC publish contract:", json.dumps(res))

    # Break-It #12c: verify missing identifier-field-ids, nullable PK, and zero rows all fail closed
    broken_cases = (
        ("missing_identifier_field_ids", {**valid_schema, "identifier-field-ids": []}, 100),
        (
            "nullable_primary_key",
            {
                **valid_schema,
                "identifier-field-ids": [1, 5],  # field 5 (`confidence_score`) is nullable!
            },
            100,
        ),
        ("empty_table_zero_rows", valid_schema, 0),
    )
    for label, schema_case, rows in broken_cases:
        try:
            validate_sap_bdc_publish_contract(
                iceberg_schema=schema_case,
                row_count=rows,
                catalog_region=cfg.region,
                bucket_region=cfg.region,
                sap_bdc_region=cfg.region,
                wif_oidc_issuer_uri="https://bdc-oidc.acme.example.com",
            )
            raise AssertionError(f"Expected SapBdcPublishContractError for {label}")
        except SapBdcPublishContractError as exc:
            print(f"[PASS] Break-It #12c caught ({label}): {exc}")

    vpcsc = build_directional_sap_vpcsc_policies()
    print("[PASS] Directional SAP BDC VPC-SC rules:", json.dumps(vpcsc, indent=2))
    print("[PASS] Salesforce Data 360 layers:", ", ".join(SALESFORCE_DATA360_LAYERS))
    print(
        "[INFO] Accelerators & boundaries: Google Cloud Cortex Framework accelerates SAP/Salesforce "
        "SQL modeling; Apigee & Application Integration handle operational APIs/row triggers."
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and local checks."""
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=(
            (
                "SAP BDC Publish Gate",
                "Verify WIF OIDC issuer, same-region resources, non-null identifier-field-ids & rows >= 1.",
            ),
            (
                "Break-It #12c",
                "Fail closed on missing identifier-field-ids, nullable PK column, and empty table.",
            ),
            (
                "Directional VPC-SC Rules",
                "Build separate egress (storage.googleapis.com) and ingress (biglake.googleapis.com) policies.",
            ),
            (
                "Workday, Data 360 & Cortex",
                "Map DLO/DMO/CIO layers, Workday federation, Cortex Framework, and Apigee/App Integration.",
            ),
        ),
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=run_local_contracts,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
