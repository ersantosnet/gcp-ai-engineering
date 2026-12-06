# Module 04 — Knowledge Catalog Governance, Quality, Lineage & Sensitive Data Protection

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Profile:** All four lessons are `LIVE-CORE` (co-located writable resources in `us-central1`)
**Navigation:** [Workshop Home](../README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Lecture 04](../lectures/04_knowledge_catalog_governance_quality_and_lineage.md) · [ADR 04](../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md) · [References Hub](../references/README.md)

## Overview

A multi-engine lakehouse fails in production when storage scales faster than metadata, data quality, lineage, and column-level privacy controls. **Knowledge Catalog** (formerly Dataplex Universal Catalog; APIs `dataplex.googleapis.com` and `datalineage.googleapis.com` remain unchanged) acts as the unified governance control plane across BigQuery native tables, Cloud Storage buckets, BigQuery object tables, **Lakehouse runtime catalog** Apache Iceberg tables (`P.C.N.T`), external Apache Hive catalogs, dbt projects, Databricks Unity Catalog, and SAP Business Data Cloud (SAP BDC).

Module `04` delivers L100-to-L400 hands-on mastery across four `LIVE-CORE` labs and two production **Break-It** labs (`#7` and `#8`). You start with automated discovery, business glossaries, AI-generated data insights (`DataDocumentationSpec`), automatic `schema-join` discovery, and Pub/Sub Metadata Change Feeds; advance through structured and unstructured profiling (`GraphProfile`), policy-as-code Auto Data Quality, ADK metadata enrichment agents (`gemini-3.8-flash`), custom organization policy constraints, and Hive-partitioned metadata exports; wire OpenLineage, the three hosted Knowledge Catalog Remote MCP endpoints, and a fail-closed `INFORMATION_SCHEMA` FQN guard; and finish with multi-cloud Sensitive Data Protection (Cloud DLP) discovery, `DataPolicy` v2 dynamic masking, cross-location policy tag replication, deterministic encryption, compute delegation, and a regional Model Armor preview (keeping project-wide floor settings untouched).

## Control-Plane Architecture

```mermaid
flowchart TB
    subgraph Sources["Multi-Engine & Multi-Cloud Assets"]
        GCS["Cloud Storage & Object Tables<br/>(us-central1 HNS + Managed Folders)"]
        BQ["BigQuery Native & Managed Iceberg<br/>(us-central1 Datasets)"]
        IRC["Lakehouse Iceberg REST (P.C.N.T)<br/>& External Hive / dbt / Unity / SAP BDC"]
        EXT["Multi-Cloud & AI Assets<br/>(Vertex AI Datasets & Amazon S3)"]
    end

    subgraph KC["Knowledge Catalog Control Plane (dataplex.googleapis.com)"]
        DISC["Automated Discovery, Glossaries<br/>& Managed Connectivity (04.1)"]
        INS["DataDocumentationSpec Insights<br/>& schema-join EntryLinks (04.1)"]
        MCF["Metadata Change Feeds<br/>(Pub/Sub Signature-Only, 10m init)"]
        PROF["DataProfileSpec & REST-Only<br/>Unstructured GraphProfile (04.2)"]
        DQ["Auto Data Quality (DataScan)<br/>& Custom Org Constraints (04.2)"]
    end

    subgraph LinMCP["Lineage & Agent Access (datalineage.googleapis.com)"]
        OL["OpenLineage API<br/>(processOpenLineageRunEvent)"]
        MCP["3 Remote MCP Endpoints<br/>(dataplex, data-products, datalineage)"]
        FQN["Fail-Closed FQN Guard<br/>(validate_dataplex_fqn)"]
    end

    subgraph Privacy["Privacy & Safety Gate (us-central1)"]
        SDP["SDP Continuous Discovery<br/>& Data Profiles (04.4)"]
        MASK["DataPolicy v2 Dynamic Masking<br/>& Policy Tag Replication (04.4)"]
        SAFE["Cloud DLP v2 -> Regional Model Armor<br/>(modelarmor.us-central1.rep.googleapis.com)"]
    end

    GCS --> DISC
    BQ --> DISC
    IRC --> DISC
    DISC --> INS --> MCF
    BQ --> PROF --> DQ
    GCS --> PROF
    BQ --> OL --> MCP
    IRC --> OL
    FQN --> MCP
    GCS --> SDP
    BQ --> SDP
    EXT --> SDP
    SDP --> MASK --> SAFE
```

## Lesson Roadmap

| Lesson | Exec Tag | Break-It | Core Capabilities & Deliverables |
| :--- | :---: | :---: | :--- |
| [**04.1 — Discovery, Glossaries, Connectivity, AI Insights & Change Feeds**](./04.1_discovery_glossaries_connectivity_insights_and_change_feeds/README.md) ([`demo.ipynb`](./04.1_discovery_glossaries_connectivity_insights_and_change_feeds/demo.ipynb)) | `LIVE-CORE` | — | Automated GCS/BigLake discovery, `Entries`, Business Glossaries (`metadataJobs` JSON bulk import + Google Sheets round-trip sync), Managed Connectivity (`dbt`, Databricks Unity, SAP CSN), `DataDocumentationSpec` (AI Data Insights for Iceberg, Hive, and SAP BDC), `data-relationships` (`schema-join` `EntryLinks` with `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT` precedence), and Metadata Change Feeds (`10`-minute activation, signature-only payload, at-least-once delivery). |
| [**04.2 — Profiling, Unstructured `GraphProfile`, Auto-DQ, Enrichment Agents & Org Constraints**](./04.2_profiling_unstructured_graphprofile_dq_agents_and_constraints/README.md) ([`demo.ipynb`](./04.2_profiling_unstructured_graphprofile_dq_agents_and_constraints/demo.ipynb)) | `LIVE-CORE` | — | Serverless Data Profiling (`STANDARD` and `LIGHTWEIGHT`), REST-only `UnstructuredDataProfileSpec` -> `GraphProfile` (`140`/day cap), Auto Data Quality (`DataScan`) Policy-as-Code, `build-agent-to-enrich-metadata` workflow (`gemini-3.8-flash` on `global`), `dataplex` & `lineage` CEL Custom Org Policy Constraints (up to `20` per resource type), and Hive-partitioned `.jsonl` `export-metadata` (`1,000,000` entries/file). |
| [**04.3 — OpenLineage, 3 Remote MCP Endpoints, Impact Analysis & FQN Guard**](./04.3_openlineage_remote_mcp_impact_analysis_and_fqn_guard/README.md) ([`demo.ipynb`](./04.3_openlineage_remote_mcp_impact_analysis_and_fqn_guard/demo.ipynb)) | `LIVE-CORE` | **#7** | OpenLineage ingestion (`processOpenLineageRunEvent`), three Knowledge Catalog Remote MCP endpoints (`dataplex/mcp`, `dataplex/mcp/data-products`, `datalineage/mcp` `search_lineage`), multi-region impact analysis, PII propagation tracing, and `lakehouse_lab.catalog_ops.validate_dataplex_fqn`. **Break-It `#7`:** `INFORMATION_SCHEMA` `PermissionDenied` crash prevented by fail-closed FQN guard plus the `UpdateEntryLink` `PATCH` full-replace trap wiping existing `schema-join` links. |
| [**04.4 — SDP Multi-Cloud Discovery, `DataPolicy` v2, Policy Tags & Compute Delegation**](./04.4_sdp_multicloud_discovery_datapolicy_v2_and_policy_tags/README.md) ([`demo.ipynb`](./04.4_sdp_multicloud_discovery_datapolicy_v2_and_policy_tags/demo.ipynb)) | `LIVE-CORE` | **#8** | Sensitive Data Protection continuous discovery across BigQuery/BigLake, GCS, Vertex AI datasets, and Amazon S3 (heuristic sampling up to `30 GB` per bucket), `DataPolicy` v2 dynamic data masking (`SHA256`, `EMAIL_MASK`, `ALWAYS_NULL`, custom UDFs), `DLP_DETERMINISTIC_ENCRYPT`, Spark-BigQuery Connector compute delegation, and Regional Model Armor preview (zero floor-setting changes). **Break-It `#8`:** Cross-location Policy Tag replication gap where `taxonomies:import` preserves tag IDs without syncing IAM bindings. |

## Prerequisites & Dual-Location Guardrails

1. **Completed Setup:** Verified `us-central1` environment via [`00_setup_and_gcp_lakehouse_compass.ipynb`](../00_setup_and_gcp_lakehouse_compass.ipynb) and seeded core tables from [`data/seed_lakehouse_tables.sql`](../data/seed_lakehouse_tables.sql).
2. **Enabled APIs (`us-central1`):** `dataplex.googleapis.com`, `datalineage.googleapis.com`, `bigquery.googleapis.com`, `bigquerydatapolicy.googleapis.com`, `datacatalog.googleapis.com`, `dlp.googleapis.com`, `modelarmor.googleapis.com`, `biglake.googleapis.com`, `storage.googleapis.com`, and `pubsub.googleapis.com`.
3. **REST Attribution & Line-of-Defense Rules:** All REST requests via `AuthorizedSession` (including Data Lineage `searchLinks` / `processOpenLineageRunEvent` and REST-only `UnstructuredDataProfileSpec`) send `x-goog-user-project: <PROJECT_ID>`. BigQuery queries enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor; `100 MiB` default). Never join `US` public datasets directly against `us-central1` writable tables.
4. **Offline Zero-Cost Verification:** Every lesson `demo.py` and `solution.py` supports `--print-plan` (`\$0`, zero GCP credentials) and `--sql-dry-run` (`\$0` live estimate). Every `exercise.py` exposes `--print-plan` and raises `NotImplementedError` until implemented.

## Companion Reference Material

- **Textbook Lecture:** [Lecture 04 — Knowledge Catalog Governance, Quality, Lineage & Sensitive Data Protection](../lectures/04_knowledge_catalog_governance_quality_and_lineage.md)
- **Architecture Decision Record:** [ADR 04 — Knowledge Catalog, OpenLineage & SDP Control Plane](../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md)
- **Math Intuition Bridges:** [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md) · [Hashing & Similarity Sketches](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) · [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Probability & Information](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [From EDA to Data Contracts](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb)
- **Planned Hub Companions:** `cheatsheets/04_knowledge_catalog_mcp_and_sdp_reference.md` and `slides/02_medallion_governance_lineage_and_sdp_deck.md` (indexed under [`cheatsheets/`](../cheatsheets/README.md) and [`slides/`](../slides/README.md)).

## Official Documentation Links

- [Knowledge Catalog Data Insights for Lakehouse (Iceberg, Hive & SAP BDC)](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support)
- [Knowledge Catalog Business Glossary Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary)
- [Metadata Change Feeds Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview)
- [Data Profiling Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-profiling-overview)
- [Auto Data Quality Overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview)
- [Policy-as-Code Data Quality Workflow](https://docs.cloud.google.com/knowledge-catalog/docs/build-policy-as-code-data-quality-workflow)
- [About Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)
- [Data Lineage MCP Server Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp)
- [Sensitive Data Protection Data Profiles](https://docs.cloud.google.com/sensitive-data-protection/docs/data-profiles)
- [BigQuery Column-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
