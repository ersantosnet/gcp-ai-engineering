# Lesson 04.1 — Automated Discovery, Business Glossaries, Managed Connectivity, AI Insights & Metadata Change Feeds

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE`
**Module:** [Module 04 — Knowledge Catalog Governance, Quality, Lineage & SDP](../README.md)
**Companions:** [Lecture 04](../../lectures/04_knowledge_catalog_governance_quality_and_lineage.md) · [ADR 04](../../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

Think of a modern warehouse receiving shipments from four freight carriers every minute. If a clerk tries to transcribe packing slips into a static spreadsheet every Friday afternoon, the inventory count is wrong by Friday at 12:01 PM, two departments invent conflicting names for the same SKU, and nobody notices when a pallet changes shelf location.

**Knowledge Catalog** (formerly Dataplex Universal Catalog; API endpoint `dataplex.googleapis.com`) solves the data-catalog equivalent of that warehouse problem with five cooperating feedback loops:

1. **Automated Discovery:** Continuously scans Cloud Storage buckets in `us-central1` and registers structured Parquet/Avro/CSV files as **BigLake external tables** and unstructured PDFs/images/audio as **BigLake object tables** so files become governable immediately without copying bytes.
2. **Business Glossaries (JSON Bulk + Google Sheets Sync):** Binds shared human definitions (*Net Recognized Revenue*, *Enterprise Customer*) to physical columns using typed `EntryLinks` (`definition`, `related`, `synonym`).
3. **Managed Connectivity:** Pulls metadata from `dbt` Core/Cloud (plus MetricFlow), Databricks Unity Catalog, SAP Business Data Cloud (CSN), and custom Managed Spark connectors into the same catalog graph.
4. **AI Data Insights (`DataDocumentationSpec`) & `schema-join` Discovery (`data-relationships`):** Generates descriptions, starter SQL queries, and candidate `JOIN` links across BigQuery, Apache Iceberg, Apache Hive, and SAP BDC—while honoring human-curated precedence (`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`).
5. **Metadata Change Feeds:** Streams lightweight, signature-only `CREATE`/`UPDATE`/`DELETE` notifications over Pub/Sub whenever entries or aspects change, letting downstream pipelines hydrate fresh state via `entries.get`.

> **Math Intuition & Go Deeper:** Connect the change-feed hydration sizing and deduplication concepts in this lesson to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Hashing & Similarity Sketches](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), and [Distributed Aggregation & Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Build `us-central1` BigLake external and object table discovery configurations alongside Knowledge Catalog `Entries`, `EntryGroups`, and `Aspects`.
2. Design Business Glossary bulk-sync pipelines combining managed `metadataJobs` (`type: "IMPORT"`, `entry_sync_mode: "FULL"`, `aspect_sync_mode: "INCREMENTAL"`) with `dataplex-labs` Google Sheets round-trip utilities.
3. Select the exact Managed Connectivity adapter for `dbt`/MetricFlow, Databricks Unity Catalog, SAP CSN, and custom Managed Spark connectors—respecting each connector's documented boundaries.
4. Configure `DataDocumentationSpec` (`DATA_DOCUMENTATION` `DataScan`) in both **Generate and publish** and **Generate without publishing** modes for BigQuery, Apache Iceberg, Apache Hive, and SAP BDC assets.
5. Resolve `dataplex-types.global.schema-join` conflicts deterministically using `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT` precedence and size Pub/Sub **Metadata Change Feed** subscribers for signature-only, unordered, at-least-once delivery.

## Architecture & Event Flow

```mermaid
flowchart LR
    subgraph Sources["us-central1 & External Sources"]
        GCS["GCS HNS Bucket<br/>(Parquet + Unstructured Blobs)"]
        BQ["BigQuery & Lakehouse<br/>Iceberg (P.C.N.T) / Hive"]
        DBT["dbt / MetricFlow<br/>(manifest & catalog JSON)"]
        UNI["Databricks Unity Catalog<br/>(DTS databricks_unity)"]
        SAP["SAP BDC<br/>(CSN Metadata)"]
    end

    subgraph KC["Knowledge Catalog (dataplex.googleapis.com)"]
        DISC["Automated Discovery<br/>& Managed Connectivity"]
        GLOS["Business Glossaries<br/>(JSONL IMPORT + Sheets Sync)"]
        DOC["DataDocumentationSpec<br/>(AI Insights & SQL Queries)"]
        REL["data-relationships<br/>(schema-join EntryLinks)"]
        FEED["Metadata Change Feed<br/>(10-min activation)"]
    end

    subgraph Sub["Downstream Subscriber"]
        PS["Pub/Sub Topic<br/>(Signature-Only Event)"]
        DEDUP["Idempotent Dedup &<br/>entries.get Hydration"]
    end

    GCS --> DISC
    BQ --> DISC
    DBT --> DISC
    UNI --> DISC
    SAP --> DISC
    DISC --> GLOS
    DISC --> DOC
    DISC --> REL
    GLOS --> FEED
    DOC --> FEED
    REL --> FEED
    FEED --> PS --> DEDUP
```

## Deep-Dive Technical Mechanics

### 1. Automated GCS/BigLake Discovery & Catalog Metamodel

Every cataloged asset is an **`Entry`** inside an **`EntryGroup`**, typed by an **`EntryType`**, and annotated with encapsulated **`Aspects`** derived from reusable JSON-schema **`AspectTypes`**. System entry groups (`@bigquery`, `@biglake`) populate automatically in `us-central1`. Automated Cloud Storage discovery scans bucket prefixes using a BigQuery Cloud resource connection (`${PROJECT_ID}.us-central1.lakehouse_conn`) to expose structured Parquet/Avro/CSV folders as **BigLake external tables** and unstructured binary objects (invoices, PDFs, audio) as **BigLake object tables**.

### 2. Business Glossaries: JSON Bulk Import & Google Sheets Sync

Production teams avoid clicking through individual UI forms for hundreds of terms:

- **Managed JSON Bulk Import (`projects.locations.metadataJobs.create`):** Sets `type: "IMPORT"`, `entry_sync_mode: "FULL"`, and `aspect_sync_mode: "INCREMENTAL"` reading validated JSONL files staged in GCS (`gs://${GCS_BUCKET}/governance/glossary/`). Supports glossary categories, terms, descriptions, contacts (`dataplex-types.global.contacts`), and `EntryLinks` of type `definition`, `related`, and `synonym`.
- **Google Sheets Round-Trip Utilities (`dataplex-labs`):** Stewards export live glossaries and links (`glossary-export.py`, `entrylinks-export.py`), collaborate in Google Sheets with validation dropdowns, commit exported CSV/JSON diffs to Git, and re-import via `glossary_import.py` and the entry-link importer.

### 3. Managed Connectivity Decision Matrix

| Connector | Execution Path | Imported Metadata | Key Caveat |
| :--- | :--- | :--- | :--- |
| **`dbt` Core / Cloud & MetricFlow** | `gcloud alpha dataplex dbt metadata-jobs create` or `metadataJobs` `IMPORT` (`manifest.json`, `catalog.json`, `run_results.json`, `sources.json`) | Models, MetricFlow semantic models/metrics, tests, source freshness, exposures, `reference` & `schema-join` links | Run right after `dbt build` / `dbt docs generate` in CI/CD |
| **Databricks Unity Catalog** | BigQuery DTS `projects.locations.transferConfigs.create` (`dataSourceId: "databricks_unity"`, `metadataDestination.dataplexConfiguration.entryGroup`) | Metastores, catalogs, schemas, Delta/external/streaming/online/feature/Iceberg REST tables, views, volumes, functions, procedures (GCP, Azure, AWS) | Does **not** import lineage, Genie semantic tags, or auto-link to Lakehouse Iceberg REST entries |
| **SAP BDC (CSN)** | SAP Core Schema Notation metadata import | Business entities, multilingual/domain labels, associations, key definitions | Grounding layer for Conversational Analytics over SAP data |
| **Custom Sources** | Containerized PySpark job on Managed Service for Apache Spark via Cloud Workflows | Arbitrary `EntryType` JSONL files ingested via `metadataJobs` `IMPORT` | `AspectType` fields allow additive evolution only |

### 4. `DataDocumentationSpec` (AI Data Insights) & `data-relationships`

[Knowledge Catalog Data Insights for Lakehouse](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support) executes a `DATA_DOCUMENTATION` `DataScan` using `DataDocumentationSpec` across BigQuery tables, **Apache Iceberg**, **Apache Hive**, and **SAP BDC** tables (GA for descriptions, relationship graphs, and sample SQL queries):

- **Verified SDK Fields (`google-cloud-dataplex 2.22.0`):** `catalog_publishing_enabled` (`bool`) and `generation_scopes` (`ALL`, `TABLE_AND_COLUMN_DESCRIPTIONS`, `SQL_QUERIES`, `BUSINESS_GLOSSARY_TERM_ASSOCIATIONS`). The REST specification also exposes `sqlDialect` (defaulting to Google SQL).
- **Two Modes:** **Generate and publish** (`catalog_publishing_enabled=True`) persists reusable, editable `overview` descriptions, `schemaRelationships`, and sample SQL `queries` directly onto catalog entries; **Generate without publishing** (`False`) supports exploratory profiling without altering shared catalog state.

Automatic **`data-relationships`** discovery continuously mines BigQuery historical query logs and runs on-demand Data Insights schema/overlap analysis to write `EntryLinks` carrying `dataplex-types.global.schema-join` aspects. Clients read up to `10` resources per call via `LookupEntryLinks` or `LookupContext`. When multiple sources propose a join for the same column pair, automated scans apply strict precedence:

| Priority | Source Token | Protection Rule |
| :---: | :--- | :--- |
| **1 (Highest)** | `USER` | Set `userManaged: true` or `inferenceSource: "USER"` to shield steward joins from automated overwrites |
| **2** | `TABLE_CONSTRAINTS` | Driven by `PRIMARY KEY ... NOT ENFORCED` and `FOREIGN KEY ... NOT ENFORCED` DDL constraints |
| **3** | `QUERY_HISTORY` | Continuously sampled from repeated analytical `JOIN` predicates |
| **4 (Lowest)** | `AGENT` | On-demand LLM schema and value-overlap inference from Data Insights |

> [!WARNING]
> While automated scans respect `USER` precedence, calling `UpdateEntryLink` (`PATCH`) directly **replaces the entire `schema-join` aspect without merging**. Lesson `04.3` (Break-It `#7`) builds and tests the mandatory read-modify-write guard.

### 5. Metadata Change Feeds & Operational Sizing Formula

A **Metadata Change Feed** (`projects.locations.metadataFeeds`) routes `CREATE`, `UPDATE`, and `DELETE` events for entries and aspects to a Pub/Sub topic (`pubsub_topic`). Scope each feed to `organizationLevel`, `projects`, or `entryGroups`, and narrow noise with `filters` (`entryTypes`, `aspectTypes`, `changeTypes`).

- **Activation window:** Allow up to **10 minutes** after creation or update before expecting events.
- **Signature-only payload:** Events contain resource names and modified aspect keys, **not** aspect contents—subscribers hydrate full entries via `entries.get` under their own IAM identity.
- **Delivery semantics:** **At-least-once and unordered**; generic storage aspects are excluded automatically.

To size downstream `entries.get` Catalog API quota under event rate $\lambda$ (events/s), duplicate delivery ratio $d$, and filter selectivity $s \in (0, 1]$:

$$R_{\text{fetch}} = \lambda \cdot (1 + d) \cdot s$$

```python
import numpy as np

# 50 events/s across org, 4% Pub/Sub redelivery, 30% relevant governance aspects
lam, dup_ratio, selectivity = 50.0, 0.04, 0.30
fetch_rps = float(np.round(lam * (1.0 + dup_ratio) * selectivity, 2))  # 15.6 RPCs/s
```

## Hands-On Execution Guide

Run offline planning (`\$0`, no GCP credentials needed), free SQL dry-runs (`\$0` live), or live `us-central1` execution from the repository root:

```bash
# 1. Preview offline plan, validated GAPIC/REST payloads, and static SQL guardrails
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.1_discovery_glossaries_connectivity_insights_and_change_feeds/demo.py --print-plan

# 2. Free live BigQuery dry-run of companion SQL (us-central1)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.1_discovery_glossaries_connectivity_insights_and_change_feeds/demo.py --sql-dry-run

# 3. Run guarded LIVE-CORE workflow (preflight + read-only catalog checks + SQL)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.1_discovery_glossaries_connectivity_insights_and_change_feeds/demo.py

# 4. Complete exercise.py / exercise.sql, then inspect solution.py --print-plan
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/04_knowledge_catalog_governance_quality_and_lineage/04.1_discovery_glossaries_connectivity_insights_and_change_feeds/solution.py --print-plan
```

## File Inventory

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge interactive notebook covering discovery, glossary bulk JSONL, Managed Connectivity payloads, `DataDocumentationSpec`, `schema-join` precedence, and change-feed hydration sizing. |
| [`demo.py`](./demo.py) | `LIVE-CORE` CLI building real `dataplex_v1.DataDocumentationSpec`, `MetadataFeed`, glossary `MetadataJob` payloads, and running guarded live `us-central1` metadata queries. |
| [`exercise.py`](./exercise.py) | Hands-on stub (`--print-plan` prints TODOs; default raises `NotImplementedError`) to implement `resolve_schema_join_precedence()` and `estimate_change_feed_hydration_rps()`. |
| [`solution.py`](./solution.py) | Complete reference implementation passing `--print-plan`, `--sql-dry-run`, and live preflight checks. |
| [`demo.sql`](./demo.sql) | GoogleSQL configuring BigLake object-table discovery DDL, column/table descriptions, `NOT ENFORCED` relational constraints for `schema-join`, and `INFORMATION_SCHEMA` governance queries. |
| [`exercise.sql`](./exercise.sql) | Syntactically valid starter SQL with `-- TODO:` guidance for auditing undocumented columns and missing primary-key constraints in `us-central1`. |
| [`solution.sql`](./solution.sql) | Reference SQL auditing table/column documentation coverage and joining `orders_raw` with `customers` cleanly inside `us-central1`. |

## Production Verification Checklist

- [ ] All writable BigLake external/object tables and `DataScan` jobs reside in `us-central1` using `${PROJECT_ID}.us-central1.lakehouse_conn`.
- [ ] Glossary `metadataJobs` imports specify `entry_sync_mode: "FULL"` and `aspect_sync_mode: "INCREMENTAL"` with reviewed JSONL files in GCS.
- [ ] `DataDocumentationSpec` runs with `catalog_publishing_enabled=False` in exploration sandboxes and `True` only on curated tables.
- [ ] Steward-curated `schema-join` links carry `userManaged: true` (`inferenceSource: "USER"`).
- [ ] Metadata Change Feed consumers tolerate the `10`-minute activation delay, deduplicate at-least-once signatures, and hydrate full entries via `entries.get`.

## Official Documentation Links

- [Knowledge Catalog Data Insights for Lakehouse (Iceberg, Hive & SAP BDC)](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support)
- [Knowledge Catalog Business Glossary Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary)
- [Metadata Change Feeds Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview)
- [Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows)
- [About Knowledge Catalog Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
