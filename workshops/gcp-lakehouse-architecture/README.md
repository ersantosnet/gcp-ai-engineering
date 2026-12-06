# Google Cloud Lakehouse Architecture Mastery Workshop

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Theme:** Cloud-Native, JVM-Free, Live-First L100-to-L400 Production Engineering Workshop on Google Cloud Lakehouse Architecture, Knowledge Catalog, Multi-Engine Streaming, Orchestration, Borderless Cross-Cloud Federation, Zero-Downtime Migration, Unified Semantics, Conversational BI, MLOps, AgentOps & AIOps

> **Pacing & Cost:** 1-Day Executive, 3-Day Architect, or 5-Day Full-Engineering Track (`10 Modules / 40 Lessons / 41 Five-Badge Notebooks` + Interactive 5-Tab Studio on `127.0.0.1:8092`) | **Level:** L100 to L400 | **Cost:** `\$0` offline planning (`--print-plan`) and `\$0` BigQuery SQL dry-runs (`--sql-dry-run`); guarded live execution enforces `maximum_bytes_billed >= 50 MiB` (`100 MiB` default)

## Why This Matters

Modern enterprise data platforms cannot afford locked-in storage silos, duplicated cross-cloud exports, or ungoverned AI agents querying raw tables. **Google Cloud Lakehouse Architecture Mastery Workshop** teaches how to design, secure, govern, operate, and modernize an open, multi-engine Lakehouse on Google Cloud—unifying Cloud Storage Hierarchical Namespace (`HNS`), BigQuery Capacitor, the **Lakehouse runtime catalog** (Apache Iceberg REST with v3 `.puffin` binary deletion vectors and credential vending), **Knowledge Catalog** (formerly Dataplex Universal Catalog), **Managed Service for Apache Spark** (Lightning Engine), streaming CDC, **borderless** cross-cloud federation, unified semantic layers, and **Gemini Enterprise Agent Platform** AI workloads behind Org-Policy-compliant Terraform and strict **Cloud DLP v2 before Regional Model Armor** safety gates.

## Dual-Location Architecture Spine

Every lab and Studio tab enforces a strict separation between read-only public datasets and writable workshop resources so learners avoid cross-location BigQuery join failures:

| Plane | Location | Endpoint / Warehouse | Purpose |
| :--- | :---: | :--- | :--- |
| **Writable Workshop Plane** | `us-central1` | `https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog` | All Terraform buckets (`HNS` + `UBLA` + enforced `PAP`), Managed Folders (`bronze/`, `silver/`, `gold/`), BigQuery datasets, Iceberg REST catalog (`P.C.N.T`), Cloud DLP v2, and Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`). |
| **Read-Only Public Plane** | `US` | `https://biglake.googleapis.com/iceberg/v1/restcatalog` · `gs://lakehouse-public-data` · `gs://biglake-public-nyc-taxi-iceberg` | Zero-setup read probes (`tpc_ds_1g`, `ga4_obfuscated_sample_ecommerce`, `ml_datasets`, `geo_us_boundaries`, `public_data.nyc_taxicab`), benchmark comparisons, and intentional Break-It cross-location join diagnostics. |
| **Model Inference Plane** | `global` (text/embed) · `us-central1` (Live API) | Gemini Enterprise Agent Platform | Canonical active pins: `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2` on `global`; `gemini-3.8-live` on `us-central1`. |

> [!IMPORTANT]
> BigQuery bills caller projects (`GOOGLE_CLOUD_PROJECT`) with a `10 MiB` minimum per referenced table, and all Iceberg REST, Knowledge Catalog, Data Lineage, and Conversational Analytics REST requests include `x-goog-user-project`. Never join a `US` public table directly against a `us-central1` writable table in the same SQL statement.

## Seven-Dimension Engineering Spine

Every architectural decision across the 10 modules is evaluated along seven production dimensions:

| # | Dimension | Core Google Cloud Capabilities |
| :---: | :--- | :--- |
| **1** | **Storage & Format Physics** | GCS `HNS`, Managed Folders, Rapid Cache, Autoclass, Bucket Lock (WORM), BigQuery Capacitor (`LOGICAL` vs `PHYSICAL`), Iceberg v2/v3 `.puffin` deletion vectors, `table-options`, `table-rules`, Delta 4.0 UniForm |
| **2** | **Identity, Zero-Trust & FinOps** | Org/Folder compute-storage split, IAM Allow/Deny, UAP, IAM Agent Identity (SPIFFE ID), CAA (`mTLS` + DPoP), IAP for Agents, Credential Vending, PAM JIT, VPC-SC, KMS Autokey/EKM, Secret Manager, BigQuery Editions, `FOCUS` billing, Managed DR |
| **3** | **Medallion & Data Sharing** | Pure Physical, zero-copy Copy-on-Write (`CLONE`), Logical Domains/Aspects/RLS/Authorized Datasets, Hybrid `DataProducts` + `ApprovalWorkflowService`, `RANGE` SCD2, Analytics Hub, `WITH DIFFERENTIAL_PRIVACY` Clean Rooms, Confidential Space |
| **4** | **Governance, Quality & Lineage** | Knowledge Catalog Discovery, Business Glossaries, AI Data Insights, `data-relationships` (`schema-join`), Metadata Change Feeds, Profiling & `GraphProfile`, Auto Data Quality, OpenLineage, 3 Remote MCP servers, fail-closed `INFORMATION_SCHEMA` FQN guard, SDP `DataPolicy` v2 |
| **5** | **Multi-Engine, Streaming & Serving** | Managed Service for Apache Spark (Lightning Engine, optional thin `[spark-connect]`), Cloud Run Jobs micro-ETL (`PyIceberg`/`deltalake`/`DuckDB`), Flink/Trino interop, Pub/Sub to Iceberg + SMTs, Managed Kafka, Dataflow `Managed.ICEBERG` & Beam YAML, Datastream, Continuous Queries, MV Replicas, BI Engine, `GEOGRAPHY`, `JSON` `SEARCH INDEX` |
| **6** | **Orchestration, Borderless & Migration** | Dataform core 3.0, Managed Service for Apache Airflow / Cloud Composer 3 (Airflow 2.11/3.x + Remote MCP), Orchestration Pipelines YAML, Eventarc + Cloud Workflows + keyless Cloud Build, Borderless Lakehouse (BigQuery Cross-Cloud Connections, Federated Catalogs, Cross-Cloud Interconnect, SAP BDC publish), SQL Translator, `ICEBERG_CDC`/`DELTA_LAKE_CDC`, STS & Hive Catalog Endpoint |
| **7** | **Semantics, AI, AgentOps & AIOps** | LookML, MetricFlow, Knowledge Studio Context Sets (`lookupContext`), Conversational Analytics API, Gemini Enterprise Federated Query Mode, BigQuery Studio/BigFrames, Iceberg snapshot MLOps, Feature Store, ADK `2.15` `Workflow`, Hosted MCP Fleet, DLP-before-Model-Armor, Log Analytics & self-healing AIOps |

## Three-Layer Workshop Architecture

```mermaid
flowchart TB
    subgraph L0["Layer 0: Entry & Interactive Studio"]
        Compass["00_setup_and_gcp_lakehouse_compass.ipynb<br/>5-Badge Setup & Dual-Location Probes"]
        Studio["Lakehouse Architecture Studio<br/>127.0.0.1:8092 · 5 Interactive Tabs"]
    end

    subgraph L1["Layer 1: Reference Hubs & Facilitation"]
        Hubs["lectures/ · architectures/ · cheatsheets/<br/>slides/ · references/ · INSTRUCTOR_GUIDE.md"]
    end

    subgraph L2["Layer 2: Shared Runtime, Org-Policy IaC & Fixtures"]
        Runtime["lakehouse_lab/<br/>config · schemas · sql_guard · catalog_ops<br/>medallion_model · safety · ledger · teardown"]
        IaC["infra/ Terraform (4 opt-in modules)<br/>data/ Synthetic Fixtures & Seed SQL"]
    end

    subgraph L3["Layer 3: 10 Modules · 40 Lessons · 41 Notebooks"]
        M14["Modules 01-04: Foundations & Storage · Hierarchy & Zero-Trust<br/>4-Way Medallion · Knowledge Catalog & SDP"]
        M57["Modules 05-07: Multi-Engine & Streaming<br/>Orchestration & CI/CD · Borderless Federation"]
        M80["Modules 08-10: Zero-Downtime Migration<br/>Semantic Layer & BI · MLOps, AgentOps, AIOps & Capstone"]
    end

    L0 --> L1 --> L2 --> L3
```

## Workspace Contents & Shared Runtime

Core files initialized in this workshop root include:

- [`pyproject.toml`](./pyproject.toml) — 100% JVM-free Python `3.12+` project configuration (zero `pyspark`, zero `py4j`, optional thin `[spark-connect]` extra, pinned `google-adk[bigquery-analytics,gcp,mcp]==2.15.0`).
- [`.env.example`](./.env.example) — Sanitized dual-location environment template (`GOOGLE_CLOUD_LOCATION=global`, `GOOGLE_CLOUD_REGION=us-central1`, `BQ_LOCATION=us-central1`, `PUBLIC_LAKEHOUSE_LOCATION=US`, `LAKEHOUSE_STUDIO_PORT=8092`).
- [`lakehouse_lab/`](./lakehouse_lab/__init__.py) — Shared runtime library: `config`, `schemas` (strict Pydantic v2 `extra="forbid"`), `preflight` (Colab Enterprise & RAPT `invalid_rapt` guard), `sql_guard` (linear-time ReDoS-safe scanner & 4,300-digit int protection), `sql_runner` (`50 MiB` floor), `catalog_ops` (`AuthorizedSession` REST + fail-closed `INFORMATION_SCHEMA` FQN guard), `pricing` (`2026-11-26` illustrative snapshot), `medallion_model` (5 deterministic formulas + `100k` small-file curve), `safety` (Cloud DLP v2 strictly before Regional Model Armor), `plots` (headless `Agg`), `ledger` (`fcntl.flock` + atomic writes), `sanitizer`, `teardown`, and `cli`.
- [`data/generate_fixtures.py`](./data/generate_fixtures.py) — Deterministic (`seed=42`) zero-PII multi-industry generator emitting synthetic retail, geospatial, IoT, finance, and SCD2 fixtures (plus optional `--write-small-files 64` into gitignored `data/generated/`).
- [`data/seed_lakehouse_tables.sql`](./data/seed_lakehouse_tables.sql) — Regional `us-central1` Bronze/Silver/Gold, `RANGE<DATE>` SCD2, `GEOGRAPHY`, `JSON` `SEARCH INDEX`, BigQuery Managed Iceberg, 4-part `P.C.N.T` Iceberg REST, and `ROW ACCESS POLICY` seed script.
- [`00_setup_and_gcp_lakehouse_compass.ipynb`](./00_setup_and_gcp_lakehouse_compass.ipynb) — Five-badge setup compass verifying dual-location `us-central1` writable and `US` read-only public dataset probes.
- [`INSTRUCTOR_GUIDE.md`](./INSTRUCTOR_GUIDE.md) — 1-day executive, 3-day architect, and 5-day full-engineering pacing tracks, Break-It facilitation notes, Studio demo script, capstone rubric, and teardown checklist.
- [`infra/`](./infra/README.md) — Org-Policy-compliant `us-central1` Terraform with four default-off opt-in modules (`spark_network`, `org_hierarchy`, `composer3`, `cross_cloud_federation`), [`bootstrap_lakehouse.py`](./infra/bootstrap_lakehouse.py), and [`teardown_lakehouse.py`](./infra/teardown_lakehouse.py).
- [`studio/`](./studio/README.md) — Interactive 5-tab Lakehouse Architecture Studio bound strictly to loopback `127.0.0.1:8092`.
- **Reference Hubs:** [`lectures/`](./lectures/README.md) · [`architectures/`](./architectures/README.md) ([Blueprint 00](./architectures/00_gold_standard_workshop_blueprint.md)) · [`cheatsheets/`](./cheatsheets/README.md) ([1-Page Decision Canvas 09](./cheatsheets/09_lakehouse_architecture_decision_canvas.md)) · [`slides/`](./slides/README.md) · [`references/`](./references/README.md) ([URL manifest](./data/lakehouse_docs_urls.json)).

## Curriculum Overview (10 Modules, 40 Lessons, 41 Notebooks)

Each lesson declares an explicit execution tag (`LIVE-CORE`, `LIVE-OPT-IN`, or `LIVE-EXTERNAL`) and provides a depth-verified `README.md`, 5-badge `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py`, and companion `.sql` / orchestration / Beam YAML artifacts.

| Module Directory | Lessons | Execution Tags | Break-It Labs | Focus Areas |
| :--- | :---: | :--- | :---: | :--- |
| [`01_lakehouse_foundations_and_storage_physics/`](./01_lakehouse_foundations_and_storage_physics/README.md) | `01.1`–`01.4` | `LIVE-CORE` (4) | `#1`, `#2` | 5 archetypes, regional Iceberg REST endpoints, GCS `HNS`/Rapid Cache/WORM, Capacitor `LOGICAL` vs `PHYSICAL`, `RANGE` SCD2, Iceberg v3 `.puffin` DVs, `table-options`/`table-rules`, `US` public datasets, Delta 4.0 UniForm |
| [`02_resource_hierarchy_iam_finops_and_zero_trust/`](./02_resource_hierarchy_iam_finops_and_zero_trust/README.md) | `02.1`–`02.4` | `LIVE-CORE` (2), `LIVE-OPT-IN` (2) | `#3`, `#4a`, `#4b` | Org/Folder compute-storage split, IAM/UAP/Agent Identity/CAA/IAP/Credential Vending/PAM, VPC-SC/KMS Autokey/EKM/Secret Manager/GDPR/SecOps, BigQuery Editions, `FOCUS` FinOps, App Hub, Managed DR |
| [`03_medallion_architecture_physical_logical_and_hybrid/`](./03_medallion_architecture_physical_logical_and_hybrid/README.md) | `03.1`–`03.4` | `LIVE-CORE` (4) | `#5`, `#6` | Physical Medallion & zero-copy CoW `CLONE`/WAP, Logical Domains/Aspects/Authorized Datasets/RLS, Hybrid `DataProducts` & `ApprovalWorkflowService`, Analytics Hub, Differential Privacy Clean Rooms, Confidential Space |
| [`04_knowledge_catalog_governance_quality_and_lineage/`](./04_knowledge_catalog_governance_quality_and_lineage/README.md) | `04.1`–`04.4` | `LIVE-CORE` (4) | `#7`, `#8` | Discovery, Glossaries, AI Data Insights, `schema-join`, Change Feeds, Profiling/`GraphProfile`, Auto-DQ, OpenLineage, 3 Remote MCP endpoints, fail-closed `INFORMATION_SCHEMA` FQN guard, SDP `DataPolicy` v2 & Policy Tags |
| [`05_multi_engine_processing_streaming_and_serving/`](./05_multi_engine_processing_streaming_and_serving/README.md) | `05.1`–`05.4` | `LIVE-CORE` (2), `LIVE-OPT-IN` (2) | `#9` | Managed Spark & Lightning Engine, Cloud Run micro-ETL, Flink/Trino, Pub/Sub to Iceberg + SMTs, Managed Kafka, Dataflow `Managed.ICEBERG` & Beam YAML, Datastream, Zero-ETL `EXTERNAL_QUERY`, Continuous Queries, MV Replicas, BI Engine, `GEOGRAPHY`, `JSON` search |
| [`06_orchestration_composer_pipelines_and_cicd/`](./06_orchestration_composer_pipelines_and_cicd/README.md) | `06.1`–`06.4` | `LIVE-CORE` (1), `LIVE-OPT-IN` (3) | `#10`, `#11` | Dataform core 3.0 (`defaultIcebergConfig`), Cloud Composer 3 (Airflow 2.11/3.x + Remote MCP), Orchestration Pipelines YAML (`dbt`/Spark/BQ), Eventarc + Cloud Workflows + Cloud Run Jobs + keyless Cloud Build SLSA L3 |
| [`07_borderless_cross_cloud_lakehouse_federation/`](./07_borderless_cross_cloud_lakehouse_federation/README.md) | `07.1`–`07.4` | `LIVE-EXTERNAL` (4) | `#12a`, `#12b`, `#12c` | BigQuery Cross-Cloud Connections, Federated Catalogs, Cross-Cloud Interconnect, AWS Glue/S3, bidirectional Databricks Unity Catalog, Snowflake Horizon/Polaris, Azure Fabric OneLake, SAP BDC bidirectional & zero-copy publish, Workday, Salesforce Data 360 |
| [`08_lakehouse_migration_and_zero_downtime_cutover/`](./08_lakehouse_migration_and_zero_downtime_cutover/README.md) | `08.1`–`08.4` | `LIVE-CORE` (2), `LIVE-OPT-IN` (1), `LIVE-EXTERNAL` (1) | `#13`, `#14` | Assessment, SQL Translator & parity validation, Dataflow `ICEBERG_CDC`/`DELTA_LAKE_CDC` Beam YAML & `register-table`, Hadoop/Hive Catalog Endpoint, STS & BigQuery DTS, cutover blueprints & egress break-even TCO |
| [`09_semantic_layer_conversational_bi_and_gemini_enterprise/`](./09_semantic_layer_conversational_bi_and_gemini_enterprise/README.md) | `09.1`–`09.4` | `LIVE-CORE` (3), `LIVE-OPT-IN` (1) | `#15a` | LookML, dbt MetricFlow, Knowledge Studio Context Sets (`lookupContext`), Conversational Analytics API, Looker Agentic Workflows, Gemini Enterprise Federated Query Mode & Trace Explorer, BigQuery Studio/BigFrames/Connected Sheets |
| [`10_lakehouse_mlops_agentops_aiops_and_capstone/`](./10_lakehouse_mlops_agentops_aiops_and_capstone/README.md) | `10.1`–`10.4` | `LIVE-CORE` (4) | `#15b` | Iceberg snapshot-pinned MLOps, GCS FUSE + Rapid Cache, Feature Store & Model Monitoring, ADK `2.15` `Workflow` AgentOps + Hosted MCP Fleet + DLP-before-Model-Armor, Cloud Assist & Log Analytics AIOps, 100-pt graded Capstone ([`10.4/grade.py`](./10_lakehouse_mlops_agentops_aiops_and_capstone/10.4_capstone_governed_borderless_lakehouse_platform/grade.py)) |

## Quickstart

```bash
# 1. Sync the isolated JVM-free Python 3.12 virtual environment
uv sync --exclude-newer 2026-11-26T00:00:00Z --directory workshops/gcp-lakehouse-architecture

# 2. Run the offline unit and acceptance test suite (< 5s)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/pytest -p no:cacheprovider workshops/gcp-lakehouse-architecture/tests -q

# 3. Generate deterministic synthetic fixtures into gitignored data/generated/
workshops/gcp-lakehouse-architecture/.venv/bin/python workshops/gcp-lakehouse-architecture/data/generate_fixtures.py --rows 200 --write-small-files 64

# 4. Preview infrastructure bootstrap offline (zero ledger mutation)
workshops/gcp-lakehouse-architecture/.venv/bin/python workshops/gcp-lakehouse-architecture/infra/bootstrap_lakehouse.py --dry-run

# 5. Launch the Interactive Lakehouse Architecture Studio (loopback 127.0.0.1:8092)
LAKEHOUSE_STUDIO_OFFLINE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -m studio.app
# Open http://localhost:8092  |  Health check: curl -s http://127.0.0.1:8092/api/health

# 6. Verify deterministic zero-orphan teardown (final line: remaining_active: 0)
workshops/gcp-lakehouse-architecture/.venv/bin/python workshops/gcp-lakehouse-architecture/infra/teardown_lakehouse.py --dry-run
```

## Math Intuition & Companion Bridges

All five operational sizing formulas (Physical vs Logical storage break-even, Medallion storage amplification, Iceberg CoW/MoR/v3 DV compaction cost, cross-cloud egress vs cache hit-rate break-even, and BigQuery `10 MiB`/table join billing floor) live in `lakehouse_lab/medallion_model.py` and pair with intuition-first derivations in [`learning/00-math-for-ai/`](../../learning/00-math-for-ai/README.md) and the [**Math Concept Index**](../../learning/00-math-for-ai/concept_index.md).

- **Companion Workshops:** [BigQuery AI, ML & BigFrames](../bigquery-ai-ml-bigframes/README.md) · [Apache Spark ML & Open Lakehouse](../apache-spark-ml/README.md) · [BigQuery Graph](../bigquery-graph/README.md) · [Agent Platform MLOps](../agent-platform-mlops/README.md) · [Google Cloud Model Armor](../model-armor/README.md)

## Prerequisites for Live Google Cloud Execution

- **Local Environment:** Python `3.12+`, `uv`, and Terraform `1.9+` (for core `us-central1` provisioning; zero Java/JDK required).
- **Google Cloud Project:** Configured in gitignored `.env` (copied from [`.env.example`](./.env.example)) with ADC authenticated via `gcloud auth application-default login`.
- **Core APIs (`us-central1`):** BigQuery, BigQuery Storage, BigQuery Connection, BigLake, Dataplex, Data Lineage, Conversational Analytics (`geminidataanalytics.googleapis.com`), Cloud Storage, Cloud DLP, Model Armor, Gemini Enterprise Agent Platform (`aiplatform.googleapis.com`), Secret Manager, Cloud Logging, Cloud Monitoring, and Service Usage.
- **Safety Invariant:** Regional Model Armor uses template-level calls (`modelarmor.us-central1.rep.googleapis.com`) executed strictly after Cloud DLP v2 de-identification; project-wide Model Armor floor settings are never modified.

## License & Public Dataset Attribution

- **License:** Apache License, Version 2.0 (`Apache-2.0`).
  Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
- **Official Documentation:** [Google Cloud Lakehouse Documentation](https://docs.cloud.google.com/lakehouse/docs) and [Borderless Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets).
- **Public Dataset Attributions:** Read-only `US` Borderless Lakehouse public warehouses (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`) are hosted by Google Cloud Public Datasets under their respective terms; all read probes bill the caller's Google Cloud project. Local synthetic fixtures generated by `data/generate_fixtures.py` contain zero real personal data and use reserved `*.example.com` domains.
