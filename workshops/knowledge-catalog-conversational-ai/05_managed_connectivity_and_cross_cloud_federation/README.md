# Module 05 — Managed Connectivity, Cross-Cloud Federation & Looker Bridge

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

Enterprise analytics rarely lives in a single engine. Transformation specs sit in dbt Core, curated lakehouse tables live in Databricks Unity Catalog or Snowflake Horizon, ERP finance entities reside in SAP Business Data Cloud (BDC), and governed business metrics run in Looker Core. Module 05 unifies these external sources inside **Google Cloud Knowledge Catalog (formerly Dataplex Universal Catalog)** so downstream Conversational Analytics agents read one consistent metadata, aspect, and lineage graph without duplicating raw data or weakening IAM boundaries.

## Architecture Overview

Every lesson in Module 05 preserves a strict boundary between metadata harvesting and data movement: metadata flows into typed Knowledge Catalog `EntryGroup` resources and OpenLineage graphs, while live data remains in place or uses zero-copy BigLake Delta Sharing.

```mermaid
flowchart LR
    DBT["dbt Core (manifest.json + catalog.json)"] -->|"metadataJobs JSONL + OpenLineage v1"| KC["Knowledge Catalog (EntryGroups + Aspects + Lineage)"]
    UC["Databricks Unity Catalog"] -->|"BigQuery DTS (OAuth M2M via Secret Manager)"| KC
    SF["Snowflake Horizon + Semantic Views"] -->|"BigQuery DTS (Key-Pair via Secret Manager)"| KC
    GCS["Cloud Storage Buckets"] -->|"DataDiscoverySpec Scan"| KC
    SAP["SAP BDC (ORD + CSN, Preview)"] -->|"WIF + Zero-Copy BigLake Delta Sharing"| KC
    BQ["BigQuery Certified Mesh (kc_ai_workshop)"] <-->|"~4h Auto-Sync + Bidirectional Lineage"| LK["Looker Core (LookML Views, Explores, Dashboards)"]
    LK -->|"Catalog Entries + Lineage"| KC
    LK -->|"Explore Data Agents (<= 5 Explores)"| CA["Conversational Analytics (DataChatService.Chat v1)"]
    KC -->|"Grounded Context + Sensitivity Aspects"| CA
    CA --> GE["Gemini Enterprise + LookML Dashboard agent:"]
```

## Lesson Map

Complete the four lessons in sequence to move from local transformation artifacts to multi-cloud transfer blueprints, zero-copy ERP federation, and BI semantic layer agents.

| Lesson | Topic | Core Artifacts & APIs | Live Tenant Gate | Estimated Time |
| :--- | :--- | :--- | :--- | :---: |
| [`05.1`](05.1_dbt_core_semantic_ingestion_and_openlineage/README.md) | dbt Core Semantic Ingestion & OpenLineage | `manifest.json`, `catalog.json`, MetricFlow metrics, `metadataJobs` JSONL, `ProcessOpenLineageRunEvent` (`< 5 MB`), `demo.sql` | Optional GCP ADC (`GOOGLE_CLOUD_PROJECT`) for live BigQuery verification | 35 min |
| [`05.2`](05.2_databricks_unity_and_snowflake_horizon_federation/README.md) | Databricks Unity & Snowflake Horizon Federation | BigQuery DTS transfer blueprints, Snowflake Semantic Views, `DataDiscoverySpec` (GCS), sensitivity aspect mapping | `DATABRICKS_HOST`, `SNOWFLAKE_ACCOUNT` (deterministic validation when unset) | 35 min |
| [`05.3`](05.3_sap_bdc_csn_and_biglake_delta_sharing/README.md) | SAP BDC CSN & BigLake Delta Sharing (Preview) | ORD + CSN harvesting, BigLake Delta Sharing zero-copy, Workload Identity Federation (zero static SA JSON keys), bidirectional lineage | `SAP_BDC_TENANT_URL` (deterministic contract check when unset) | 30 min |
| [`05.4`](05.4_looker_core_lookml_autosync_and_explore_agents/README.md) | Looker Core Auto-Sync & Explore Data Agents | `manage-looker-core-metadata` (`~4h` cadence), LookML AI curation parser, Explore Data Agents (`<= 5` Explores), dashboard `agent:`, `geminidataanalytics` v1 | `LOOKER_INSTANCE_URI` (deterministic validation when unset) | 40 min |

## What You Will Build

1. A deterministic dbt Core extractor that merges `manifest.json`, `catalog.json`, and MetricFlow definitions into Knowledge Catalog `ImportItem` JSONL lines and size-capped (`< 5 MB`) OpenLineage v1 `RunEvent` dictionaries, paired with a read-only GoogleSQL verification query (`05.1/demo.sql`).
2. A cross-cloud managed connectivity validator covering Databricks Unity Catalog, Snowflake Horizon (including Semantic Views), and Cloud Storage discovery scans, normalizing disparate vendor tags into canonical `kc-data-sensitivity` and `official-data-product-spec` aspects.
3. A zero-copy SAP Business Data Cloud (Preview) federation contract that parses Core Schema Notation (`CSN`) and Open Resource Discovery (`ORD`) descriptors, enforces Workload Identity Federation without static service account JSON keys, and models bidirectional lineage edges.
4. A LookML AI-readiness parser and `geminidataanalytics` v1 proto builder over `data/lookml_sample/*.lkml` that enforces hidden-field exclusion, the `<= 5` Explores recommendation, dashboard `agent:` binding, and `DataChatService.Chat` routing (rejecting `QueryData` for Looker).

## External Tenant Environment Variables

Lessons `05.2` through `05.4` integrate with third-party or separately licensed platforms. Every script and notebook works deterministically with zero external licenses by validating local repository blueprints in `../data/connector_specs/` and `../data/lookml_sample/` whenever the corresponding tenant variable is empty.

| Variable | Lesson | Authentication Mode | Behavior When Unset |
| :--- | :---: | :--- | :--- |
| `DATABRICKS_HOST` | `05.2` | OAuth M2M secret in Secret Manager | Validates `databricks_unity_transfer.json` and aspect mappings deterministically (`rc=0`) |
| `SNOWFLAKE_ACCOUNT` | `05.2` | Key-pair secret in Secret Manager | Validates `snowflake_horizon_transfer.json` and Semantic View aspect mapping (`rc=0`) |
| `SAP_BDC_TENANT_URL` | `05.3` | Workload Identity Federation (WIF) + Secret Manager Delta Share profile | Runs ORD/CSN, WIF, and bidirectional lineage contract checks (`rc=0`) |
| `LOOKER_INSTANCE_URI` | `05.4` | Looker Core OAuth / API credentials | Parses `data/lookml_sample/*.lkml` and validates `geminidataanalytics` v1 protos (`rc=0`) |

## Quick Verification Commands

Run each lesson in offline dry-run mode from the `workshops/knowledge-catalog-conversational-ai/` directory using the workshop virtual environment:

```bash
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.1_dbt_core_semantic_ingestion_and_openlineage/demo.py --dry-run
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.2_databricks_unity_and_snowflake_horizon_federation/demo.py --dry-run
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.3_sap_bdc_csn_and_biglake_delta_sharing/demo.py --dry-run
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.4_looker_core_lookml_autosync_and_explore_agents/demo.py --dry-run
```

## Official Documentation References

| Resource | Documentation Link |
| :--- | :--- |
| Managed Connectivity Overview | [Managed connectivity in Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/managed-connectivity-overview) |
| Supported Metadata Connectors | [Metadata connectors](https://docs.cloud.google.com/knowledge-catalog/docs/connectors) |
| dbt Metadata Transfer | [Import metadata from dbt](https://docs.cloud.google.com/knowledge-catalog/docs/dbt-transfer) |
| Databricks Unity Catalog Transfer | [Import metadata from Databricks Unity Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/databricks-unity-transfer) |
| Snowflake Horizon Transfer | [Import metadata from Snowflake](https://docs.cloud.google.com/knowledge-catalog/docs/snowflake-horizon-transfer) |
| SAP Business Data Cloud Integration | [Manage SAP Business Data Cloud metadata](https://docs.cloud.google.com/knowledge-catalog/docs/manage-sap-bdc-metadata) |
| Looker Core Auto-Sync | [Manage Looker Core metadata](https://docs.cloud.google.com/knowledge-catalog/docs/manage-looker-core-metadata) |
| OpenLineage Integration | [Import OpenLineage events](https://docs.cloud.google.com/knowledge-catalog/docs/open-lineage) |

## License

Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.
