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
"""Lesson 04.1 [LIVE-CORE]: Discovery, Glossaries, Connectivity, AI Insights & Change Feeds."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
SCHEMA_JOIN_PRECEDENCE: tuple[str, ...] = (
    "USER",
    "TABLE_CONSTRAINTS",
    "QUERY_HISTORY",
    "AGENT",
)


def build_glossary_import_job(cfg: LakehouseConfig, *, gcs_prefix: str | None = None) -> dict[str, Any]:
    """Build a managed JSONL Business Glossary bulk-import `MetadataJob` specification."""
    source_uri = gcs_prefix or f"gs://{cfg.gcs_bucket}/governance/glossary/terms.jsonl"
    return {
        "type": "IMPORT",
        "importSpec": {
            "sourceStorageUri": source_uri,
            "entrySyncMode": "FULL",
            "aspectSyncMode": "INCREMENTAL",
            "scope": {
                "glossaries": [
                    f"projects/{cfg.project_id}/locations/global/glossaries/lakehouse-commercial"
                ],
                "entryLinkTypes": [
                    "projects/dataplex-types/locations/global/entryLinkTypes/definition",
                    "projects/dataplex-types/locations/global/entryLinkTypes/related",
                    "projects/dataplex-types/locations/global/entryLinkTypes/synonym",
                ],
            },
        },
        "sheetsRoundTripTools": [
            "glossary-export.py",
            "entrylinks-export.py",
            "glossary_import.py",
        ],
    }


def build_managed_connectivity_specs(cfg: LakehouseConfig) -> dict[str, dict[str, Any]]:
    """Return canonical Managed Connectivity specs for dbt, Databricks Unity, and SAP CSN."""
    return {
        "dbt_metricflow": {
            "cli": "gcloud alpha dataplex dbt metadata-jobs create",
            "artifacts": ["manifest.json", "catalog.json", "run_results.json", "sources.json"],
            "entryGroup": f"projects/{cfg.project_id}/locations/{cfg.region}/entryGroups/dbt-prod",
            "emitsLinks": ["reference", "schema-join"],
        },
        "databricks_unity_dts": {
            "api": "bigquerydatatransfer.projects.locations.transferConfigs.create",
            "dataSourceId": "databricks_unity",
            "metadataDestination": {
                "dataplexConfiguration": {
                    "entryGroup": (
                        f"projects/{cfg.project_id}/locations/{cfg.region}/entryGroups/unity-catalog"
                    )
                }
            },
            "clouds": ["gcp", "aws", "azure"],
            "excludedFromImport": [
                "lineage",
                "genie_semantic_tags",
                "auto_link_to_lakehouse_iceberg_rest",
            ],
        },
        "sap_bdc_csn": {
            "format": "SAP Core Schema Notation (CSN)",
            "entryGroup": f"projects/{cfg.project_id}/locations/{cfg.region}/entryGroups/sap-bdc",
            "purpose": "Grounds Knowledge Catalog & AI agents on SAP business definitions",
        },
    }


def build_data_documentation_scan(
    cfg: LakehouseConfig,
    *,
    table_name: str = "governed_orders_fact",
    publish_to_catalog: bool = True,
) -> dict[str, Any]:
    """Construct a `DATA_DOCUMENTATION` `DataScan` payload (verified against `dataplex_v1`)."""
    scopes = [
        "TABLE_AND_COLUMN_DESCRIPTIONS",
        "SQL_QUERIES",
        "BUSINESS_GLOSSARY_TERM_ASSOCIATIONS",
    ]
    return {
        "type": "DATA_DOCUMENTATION",
        "data": {
            "resource": (
                f"//bigquery.googleapis.com/projects/{cfg.project_id}"
                f"/datasets/{cfg.bq_dataset}/tables/{table_name}"
            )
        },
        "dataDocumentationSpec": {
            "catalogPublishingEnabled": publish_to_catalog,
            "generationScopes": scopes,
            "sqlDialect": "GOOGLE_SQL",
        },
        "supportedLakehouseEngines": ["BigQuery", "Apache Iceberg", "Apache Hive", "SAP BDC"],
    }


def build_metadata_change_feed(cfg: LakehouseConfig) -> dict[str, Any]:
    """Construct a signature-only Pub/Sub Metadata Change Feed (10-min activation SLA)."""
    return {
        "scope": {"projects": [f"projects/{cfg.project_id}"]},
        "filters": {
            "entryTypes": [
                "projects/dataplex-types/locations/global/entryTypes/bigquery-table",
                "projects/dataplex-types/locations/global/entryTypes/glossary-term",
            ],
            "aspectTypes": [
                "projects/dataplex-types/locations/global/aspectTypes/overview",
                "projects/dataplex-types/locations/global/aspectTypes/schema-join",
            ],
            "changeTypes": ["CREATE", "UPDATE", "DELETE"],
        },
        "pubsubTopic": f"projects/{cfg.project_id}/topics/lakehouse-metadata-changes",
        "operationalInvariants": {
            "activationMinutesMax": 10,
            "payloadMode": "SIGNATURE_ONLY_FETCH_VIA_ENTRIES_GET",
            "deliveryGuarantee": "AT_LEAST_ONCE_UNORDERED",
            "excludesGenericStorageAspects": True,
        },
    }


def pick_authoritative_join(candidates: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Select the highest-precedence `schema-join` candidate (`USER > CONSTRAINTS > QUERY > AGENT`)."""
    if not candidates:
        raise ValueError("candidates must be non-empty.")
    rank = {src: idx for idx, src in enumerate(SCHEMA_JOIN_PRECEDENCE)}

    def _key(item: Mapping[str, Any]) -> tuple[int, int]:
        src = str(item.get("inferenceSource", "AGENT")).upper()
        user_managed = 0 if item.get("userManaged") else 1
        return (0 if user_managed == 0 else rank.get(src, len(rank)), user_managed)

    winner = min(candidates, key=_key)
    return dict(winner)


def estimate_hydration_rps(
    events_per_sec: float,
    *,
    duplicate_ratio: float = 0.05,
    selectivity: float = 0.35,
) -> float:
    """Estimate `entries.get` RPC rate `R_fetch = lambda * (1 + d) * s`."""
    if events_per_sec < 0 or duplicate_ratio < 0 or not (0.0 <= selectivity <= 1.0):
        raise ValueError("Invalid change-feed sizing inputs.")
    return round(events_per_sec * (1.0 + duplicate_ratio) * selectivity, 3)


def _run_live(cfg: LakehouseConfig) -> int:
    """Validate GAPIC `DataDocumentationSpec` & `MetadataFeed` types and run guarded SQL."""
    from google.cloud import dataplex_v1

    doc_spec = dataplex_v1.DataDocumentationSpec(
        catalog_publishing_enabled=False,
    )
    feed_msg = dataplex_v1.MetadataFeed(
        pubsub_topic=f"projects/{cfg.project_id}/topics/lakehouse-metadata-changes",
    )
    print(
        f"[GAPIC OK] DataDocumentationSpec(publish={doc_spec.catalog_publishing_enabled}) · "
        f"MetadataFeed(topic_configured={bool(feed_msg.pubsub_topic)})"
    )

    audit_sql = (
        "SELECT table_name, COUNT(*) AS column_count "
        "FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS` "
        "GROUP BY table_name ORDER BY table_name LIMIT 10"
    )
    rows = execute_query_guarded(audit_sql, cfg, readonly=True)
    print(f"[BQ OK] Audited {len(rows)} tables in {cfg.bq_dataset} ({cfg.bq_location}).")

    sample_joins = [
        {"pair": "orders.customer_id=customers.customer_id", "inferenceSource": "AGENT"},
        {"pair": "orders.customer_id=customers.customer_id", "inferenceSource": "QUERY_HISTORY"},
        {"pair": "orders.customer_id=customers.customer_id", "inferenceSource": "TABLE_CONSTRAINTS"},
        {
            "pair": "orders.customer_id=customers.customer_id",
            "inferenceSource": "USER",
            "userManaged": True,
        },
    ]
    winner = pick_authoritative_join(sample_joins)
    rps = estimate_hydration_rps(50.0, duplicate_ratio=0.04, selectivity=0.30)
    print(f"[PRECEDENCE] Winner={winner['inferenceSource']} · Hydration RPCs/s={rps}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    cfg = LakehouseConfig.from_env()
    doc_payload = build_data_documentation_scan(cfg)
    glossary_payload = build_glossary_import_job(cfg)
    conn_payload = build_managed_connectivity_specs(cfg)
    feed_payload = build_metadata_change_feed(cfg)
    rps = estimate_hydration_rps(50.0, duplicate_ratio=0.04, selectivity=0.30)

    steps = [
        (
            "Automated GCS/BigLake Discovery",
            f"Register gs://{cfg.gcs_bucket}/bronze/contracts/* via {cfg.bq_connection} ({cfg.bq_location})",
        ),
        (
            "Business Glossary Bulk Sync",
            f"metadataJobs IMPORT ({glossary_payload['importSpec']['entrySyncMode']}/"
            f"{glossary_payload['importSpec']['aspectSyncMode']}) + Sheets round-trip tools",
        ),
        (
            "Managed Connectivity",
            f"Adapters configured: {', '.join(conn_payload.keys())}",
        ),
        (
            "DataDocumentationSpec (AI Insights)",
            f"scopes={len(doc_payload['dataDocumentationSpec']['generationScopes'])}, "
            f"engines={','.join(doc_payload['supportedLakehouseEngines'])}",
        ),
        (
            "schema-join Precedence",
            " > ".join(SCHEMA_JOIN_PRECEDENCE),
        ),
        (
            "Metadata Change Feed Sizing",
            f"10m max activation, signature-only, estimated entries.get rate={rps} RPCs/s "
            f"(topic={json.dumps(feed_payload['operationalInvariants']['payloadMode'])})",
        ),
    ]
    return run_lesson_cli(
        lesson_id="04.1",
        title="Automated Discovery, Glossaries, Connectivity, AI Insights & Change Feeds",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
