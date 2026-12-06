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
"""Lesson 04.2 [LIVE-CORE]: Profiling, GraphProfile (REST), Auto-DQ, Agents & Org Constraints."""

from __future__ import annotations

import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    DEFAULT_GEMINI_MODEL,
    LakehouseConfig,
    resolve_model_location,
)
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
UNSTRUCTURED_DAILY_SCAN_CAP: int = 140
MAX_CUSTOM_CONSTRAINTS_PER_RESOURCE: int = 20
EXPORT_MAX_ENTRIES_PER_FILE: int = 1_000_000


def binomial_sampling_se(defect_rate: float, sample_rows: int) -> float:
    """Compute binomial standard error `sqrt(p * (1 - p) / n)` for DataProfile sampling."""
    if not (0.0 <= defect_rate <= 1.0):
        raise ValueError("defect_rate must be in [0.0, 1.0].")
    if sample_rows <= 0:
        raise ValueError("sample_rows must be positive.")
    return round(math.sqrt(defect_rate * (1.0 - defect_rate) / sample_rows), 6)


def build_unstructured_profile_rest_request(
    cfg: LakehouseConfig,
    *,
    scan_id: str = "contracts-graph-profile",
    object_table: str = "bronze_contracts_obj",
    publish_graph_profile: bool = True,
    customized_prompt: str = (
        "Extract Supplier, Contract, and SLA NodeTypes with primaryKeys and "
        "GOVERNS / RENEWS EdgeTypes with ForeignKey mappings."
    ),
) -> dict[str, Any]:
    """Build the REST-only `UnstructuredDataProfileSpec` (`GraphProfile`) DataScan request.

    `UnstructuredDataProfileSpec` is absent from `google-cloud-dataplex` 2.22.0 GAPIC and
    must be invoked over REST via `AuthorizedSession` with `x-goog-user-project` (140/day cap).
    """
    parent = f"projects/{cfg.project_id}/locations/{cfg.region}"
    return {
        "method": "POST",
        "url": f"https://dataplex.googleapis.com/v1/{parent}/dataScans?dataScanId={scan_id}",
        "headers": {
            "x-goog-user-project": cfg.project_id,
            "Content-Type": "application/json",
        },
        "body": {
            "type": "UNSTRUCTURED_DATA_PROFILE",
            "data": {
                "resource": (
                    f"//bigquery.googleapis.com/projects/{cfg.project_id}"
                    f"/datasets/{cfg.bq_dataset}/tables/{object_table}"
                )
            },
            "unstructuredDataProfileSpec": {
                "graphProfilePublishingEnabled": publish_graph_profile,
                "customizedPrompt": customized_prompt,
                "globalEndpointEnabled": True,
            },
        },
        "quotaCapPerDay": UNSTRUCTURED_DAILY_SCAN_CAP,
        "publishedAspect": "dataplex-types.global.graph-profile",
    }


def build_policy_as_code_dq_spec(
    cfg: LakehouseConfig,
    *,
    sampling_percent: float = 100.0,
    row_filter: str = "DATE(order_ts) >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)",
) -> dict[str, Any]:
    """Return a GitOps-ready `DataQualitySpec` with BigQuery audit export."""
    return {
        "samplingPercent": sampling_percent,
        "rowFilter": row_filter,
        "catalogPublishingEnabled": True,
        "postScanActions": {
            "bigqueryExport": {
                "resultsTable": (
                    f"//bigquery.googleapis.com/projects/{cfg.project_id}"
                    f"/datasets/{cfg.bq_dataset}/tables/dq_scan_audit_results"
                )
            }
        },
        "rules": [
            {
                "name": "order-id-non-null",
                "column": "order_id",
                "dimension": "COMPLETENESS",
                "threshold": 1.0,
                "nonNullExpectation": {},
            },
            {
                "name": "order-id-unique",
                "column": "order_id",
                "dimension": "UNIQUENESS",
                "threshold": 1.0,
                "uniquenessExpectation": {},
            },
            {
                "name": "total-usd-positive",
                "column": "total_usd",
                "dimension": "VALIDITY",
                "threshold": 1.0,
                "rangeExpectation": {"minValue": "0.01", "strictMinEnabled": False},
            },
            {
                "name": "status-allowed-set",
                "column": "status",
                "dimension": "VALIDITY",
                "threshold": 0.99,
                "setExpectation": {
                    "values": ["PENDING", "SHIPPED", "COMPLETED", "CANCELLED", "REFUNDED"]
                },
            },
        ],
    }


def build_enrichment_agent_config(cfg: LakehouseConfig) -> dict[str, Any]:
    """Return the 4-stage `build-agent-to-enrich-metadata` config pinned to `gemini-3.8-flash`."""
    model_id = cfg.gemini_model or DEFAULT_GEMINI_MODEL
    return {
        "model": model_id,
        "endpointLocation": resolve_model_location(model_id),
        "referenceSample": "GoogleCloudPlatform/knowledge-catalog/samples/enrichment",
        "stages": [
            "enrichment.download (snapshot BigQuery/Iceberg metadata to local Markdown)",
            "enrichment.enrich (ADK agent consults wikis/SOPs via MCP)",
            "git diff --no-index (human steward PR review gate)",
            "src.enrichment.publish (UpdateEntry writing approved overview aspects)",
        ],
    }


def build_custom_org_constraints(org_id: str = "ORGANIZATION_ID") -> list[dict[str, Any]]:
    """Return CEL custom org policy constraints for `dataplex` and `lineage` (`Process` only)."""
    return [
        {
            "name": f"organizations/{org_id}/customConstraints/custom.requireDataScanCatalogPublish",
            "resourceTypes": ["dataplex.googleapis.com/DataScan"],
            "methodTypes": ["CREATE", "UPDATE"],
            "condition": (
                "resource.dataQualitySpec.catalogPublishingEnabled == true || "
                "resource.dataProfileSpec.catalogPublishingEnabled == true"
            ),
            "actionType": "ALLOW",
            "maxPerResourceType": MAX_CUSTOM_CONSTRAINTS_PER_RESOURCE,
        },
        {
            "name": f"organizations/{org_id}/customConstraints/custom.requireLineageOriginName",
            "resourceTypes": ["datalineage.googleapis.com/Process"],
            "methodTypes": ["CREATE", "UPDATE"],
            "condition": "has(resource.origin.name) && size(resource.origin.name) > 0",
            "actionType": "ALLOW",
            "checkedMethods": ["CreateProcess", "UpdateProcess", "ProcessOpenLineageRunEvent"],
            "unsupportedResources": ["Run", "LineageEvent"],
        },
    ]


def build_metadata_export_job(
    cfg: LakehouseConfig,
    *,
    scope: Literal["project", "organization"] = "project",
) -> dict[str, Any]:
    """Build an `export-metadata` `MetadataJob` writing Hive-partitioned `.jsonl` to GCS."""
    scope_dict = (
        {"organizationLevel": True}
        if scope == "organization"
        else {"projects": [f"projects/{cfg.project_id}"]}
    )
    return {
        "type": "EXPORT",
        "exportSpec": {
            "outputPath": f"gs://{cfg.gcs_bucket}/governance/metadata-exports/",
            "scope": {
                **scope_dict,
                "entryTypes": [
                    "projects/dataplex-types/locations/global/entryTypes/bigquery-table"
                ],
            },
        },
        "hivePartitionPattern": "year=YYYY/month=MM/day=DD/.../1.jsonl",
        "maxEntriesPerFile": EXPORT_MAX_ENTRIES_PER_FILE,
        "requiresSameVpcScPerimeter": True,
    }


def _run_live(cfg: LakehouseConfig) -> int:
    """Validate GAPIC `DataProfileSpec`/`DataQualitySpec` objects and run live DQ assertions."""
    from google.cloud import dataplex_v1

    profile_spec = dataplex_v1.DataProfileSpec(
        sampling_percent=25.0,
        catalog_publishing_enabled=True,
    )
    dq_spec = dataplex_v1.DataQualitySpec(
        sampling_percent=100.0,
        catalog_publishing_enabled=True,
        rules=[
            dataplex_v1.DataQualityRule(
                column="order_id",
                dimension="COMPLETENESS",
                threshold=1.0,
                non_null_expectation=dataplex_v1.DataQualityRule.NonNullExpectation(),
            )
        ],
    )
    print(
        f"[GAPIC OK] DataProfileSpec(sample={profile_spec.sampling_percent}%) · "
        f"DataQualitySpec(rules={len(dq_spec.rules)}) · "
        f"UnstructuredDataProfileSpec=REST-only ({UNSTRUCTURED_DAILY_SCAN_CAP}/day)"
    )

    dq_sql = (
        "SELECT COUNT(*) AS rows_evaluated, "
        "COUNTIF(order_id IS NOT NULL AND total_usd > 0) AS rows_passed "
        "FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`"
    )
    rows = execute_query_guarded(dq_sql, cfg, readonly=True)
    print(f"[BQ DQ OK] {rows[0] if rows else {}}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    cfg = LakehouseConfig.from_env()
    unstruct = build_unstructured_profile_rest_request(cfg)
    dq = build_policy_as_code_dq_spec(cfg)
    agent_cfg = build_enrichment_agent_config(cfg)
    constraints = build_custom_org_constraints()
    export_job = build_metadata_export_job(cfg)
    se = binomial_sampling_se(0.03, 10_000)

    steps = [
        (
            "Serverless Data Profiling",
            f"STANDARD & LIGHTWEIGHT modes; SE(p=0.03, n=10,000)={se}",
        ),
        (
            "REST-Only Unstructured GraphProfile",
            f"POST dataScans ({unstruct['publishedAspect']}, cap={unstruct['quotaCapPerDay']}/day)",
        ),
        (
            "Auto Data Quality Policy-as-Code",
            f"{len(dq['rules'])} declarative rules exported to dq_scan_audit_results",
        ),
        (
            "ADK Metadata Enrichment Agent",
            f"model={agent_cfg['model']} (location={agent_cfg['endpointLocation']}), "
            f"{len(agent_cfg['stages'])} PR-gated stages",
        ),
        (
            "Custom Org Policy Constraints",
            f"{len(constraints)} CEL policies (dataplex + lineage Process; max "
            f"{MAX_CUSTOM_CONSTRAINTS_PER_RESOURCE}/resource)",
        ),
        (
            "Hive-Partitioned Metadata Export",
            f"{export_job['exportSpec']['outputPath']} "
            f"(max {export_job['maxEntriesPerFile']:,} entries/file, same VPC-SC)",
        ),
    ]
    return run_lesson_cli(
        lesson_id="04.2",
        title="Profiling, Unstructured GraphProfile, Auto-DQ, Enrichment Agents & Constraints",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
