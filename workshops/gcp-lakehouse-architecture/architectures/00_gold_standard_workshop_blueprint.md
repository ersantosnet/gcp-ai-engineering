# Architecture Blueprint 00: Google Cloud Lakehouse Architecture, Governance, Federation, and AI Workshop Topology

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Scope:** End-to-End 10-Module, 40-Lesson (`41`-Notebook) L100-to-L400 Production Engineering Curriculum, Dual-Location Spine (`us-central1` Writable + `US` Read-Only Public Datasets), 7-Dimension Architectural Matrix, Org-Policy Terraform, Deterministic Ledger Teardown, and Lakehouse Architecture Studio (`127.0.0.1:8092`)
**Navigation:** [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) | [Architectures Hub](./README.md) | [Lectures Hub](../lectures/README.md) | [Cheatsheets Hub](../cheatsheets/README.md) | [Slides Hub](../slides/README.md) | [Official References](../references/README.md)

## Architectural Context and Mandate

Enterprise data platforms rarely fail because one SQL statement or Spark transformation cannot parse. They fail when storage formats lock data behind a single compute engine, when naive three-hop physical Medallion pipelines triple storage bills without improving trust, when cross-location joins crash across multi-region and single-region datasets, when direct Cloud Storage bucket permissions bypass table-level catalog ACLs, or when AI agents read raw tables without semantic grounding, fail-closed metadata guards, and PII screening before prompt-injection inspection.

This master Architecture Decision Record defines the reference topology for `workshops/gcp-lakehouse-architecture/` (`README.md` at the workshop root) and enforces four structural guarantees:

1. **Cloud-Native Live-First Execution Without Local JVM Overhead:** The workshop runtime (`lakehouse_lab/`) runs in a pure Python 3.12 `uv` environment (`pyproject.toml`) with zero local `pyspark`, zero `py4j`, and zero local JDK requirement. Multi-engine Spark lessons target Managed Service for Apache Spark remotely (with an optional thin `[spark-connect]` client extra), while lightweight micro-ETL runs via `pyiceberg`, `deltalake`, and `duckdb`. Every lesson `demo.py` and `solution.py` supports `--print-plan` (`--dry-run`, zero-credential offline inspection), `--sql-dry-run` (free live BigQuery byte estimation when SQL is present), and default tagged execution (`LIVE-CORE`, `LIVE-OPT-IN`, or `LIVE-EXTERNAL`) guarded by `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default). Lesson code contains zero fabricated cloud responses and never imports `studio/preview_fixtures.py`.
2. **Three-Layer Pedagogical Topology Plus Interactive Entry Plane:**
   - **Layer 0 — Entry and Interactive Showcase:** Five-badge [`00_setup_and_gcp_lakehouse_compass.ipynb`](../00_setup_and_gcp_lakehouse_compass.ipynb) and the 5-tab Lakehouse Architecture Studio (`studio/`) FastAPI and vanilla-JS SPA bound strictly to loopback `127.0.0.1:8092`.
   - **Layer 1 — Top-Level Reference Hubs:** Ten textbook chapters in [`lectures/`](../lectures/README.md), eleven Architecture Decision Records (`00`–`10`) in [`architectures/`](./README.md), nine operational quick-reference sheets in [`cheatsheets/`](../cheatsheets/README.md) (including the one-page `09_lakehouse_architecture_decision_canvas.md`), four 12-slide Marp presentation decks in [`slides/`](../slides/README.md), the natural-link official documentation index in [`references/README.md`](../references/README.md), and the delivery pacing guide (`INSTRUCTOR_GUIDE.md`).
   - **Layer 2 — Shared Runtime, Org-Policy IaC, Fixtures, and Offline Tests:** Installable `lakehouse_lab/` package (`config`, `schemas`, `preflight`, `sql_guard`, `sql_runner`, `catalog_ops`, `pricing`, `medallion_model`, `safety`, `plots`, `ledger`, `sanitizer`, `teardown`, `cli`), Org-Policy-compliant core Terraform plus four default-off opt-in modules under `infra/`, deterministic synthetic fixture generation and SQL seeding under `data/`, and a fast offline `pytest` suite (`< 5.0s` target) anchored by an immutable SHA-256-locked contract suite (`tests/test_e2e_contracts.py`).
   - **Layer 3 — 10 Balanced Modules / 40 Lessons (`41` Notebooks):** Exactly four standardized `NN.M_<slug>/` lesson bundles per module (`README.md`, 5-badge `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py`, plus `.sql`, `.sqlx`, `dag.py`, `pipeline.yaml`, `beam_pipeline.yaml`, `workflow.yaml`, `cloudbuild.yaml`, and capstone `grade.py` where required).
3. **Mandatory Safety and Metadata Ordering:** Every conversational, RAG, and ADK `2.15` agentic workflow runs Cloud DLP v2 inspection and de-identification strictly before Regional Model Armor screening (`modelarmor.{region}.rep.googleapis.com`) using hyphenated AIP-122 templates (`lakehouse-workshop-dlp-deid` and `lakehouse-workshop-ma-guard`), leaving project-wide Model Armor floor settings untouched. Every Knowledge Catalog metadata lookup passes through a fail-closed FQN guard rejecting `INFORMATION_SCHEMA` segments before invoking `CatalogServiceClient.get_entry()`.
4. **Canonical Models and Zero Credential Leakage:** Active workflows pin only canonical repository models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-3.8-live`, and `gemini-embedding-2`, plus optional `text-embedding-005` and `multimodalembedding@001`). Project identifiers, OAuth tokens, API keys, synthetic user emails, and local workstation paths are masked and scrubbed before outputs are saved.

## End-to-End System Topology

The architecture below separates the five-runtime client surface, the JVM-free `lakehouse_lab/` control plane, the dual-location Lakehouse storage and compute plane, and the governance, security, federation, and AI operational planes.

```mermaid
flowchart TB
    subgraph ClientPlane["Layer 0 · Five-Runtime Clients and Studio"]
        R1["Local uv Virtualenv - Python 3.12 JVM-Free"]
        R2["Consumer Google Colab - Guarded ADC Auth"]
        R3["Colab Enterprise - Native Attached ADC"]
        R4["Vertex AI Workbench - Managed JupyterLab"]
        R5["BigQuery Studio - SQL, Magics, BigFrames"]
        ST["Lakehouse Architecture Studio - 127.0.0.1:8092"]
    end

    subgraph RuntimePlane["Layer 2 · lakehouse_lab Control Plane"]
        PF["preflight.py - ADC, RAPT Check, Masked Project"]
        SG["sql_guard.py and sql_runner.py - 4-Part P.C.N.T and 50 MiB Floor"]
        CO["catalog_ops.py - GAPIC + Iceberg REST + FQN Guard"]
        MM["medallion_model.py and pricing.py - 5 Deterministic Formulas"]
        SF["safety.py - Cloud DLP v2 strictly before Regional Model Armor"]
        LG["ledger.py and teardown.py - fcntl.flock Reverse Cleanup"]
    end

    subgraph DualLocation["Storage and Multi-Engine Plane"]
        PUB["Read-Only US Public Datasets<br/>gs://lakehouse-public-data and nyc-taxi-iceberg"]
        REG["Writable us-central1 Regional Spine<br/>GCS HNS + Managed Folders + Rapid Cache + BQ Datasets"]
        CAT["Regional Iceberg REST Catalog<br/>biglake.us-central1.rep.googleapis.com"]
        ENG["Engines: BigQuery, Managed Spark Lightning,<br/>Dataflow Beam YAML, Pub/Sub->Iceberg, Flink, Trino, Cloud Run"]
    end

    subgraph EnterprisePlane["Governance, Federation, and AI Operations"]
        KC["Knowledge Catalog - Domains, Aspects,<br/>DataProducts, OpenLineage, 3 Remote MCPs"]
        SEC["Zero Trust - Agent Identity, UAP, CAA mTLS+DPoP,<br/>IAP, VPC-SC, KMS Autokey/EKM, PAM JIT, SecOps"]
        FED["Borderless Lakehouse - Cross-Cloud Connections GA,<br/>Federated Catalogs, MV Replicas, SAP BDC Publish"]
        AIOPS["Semantics and AI Ops - LookML, MetricFlow, Context Sets,<br/>Conversational Analytics, ADK 2.15 Workflow, Log Analytics"]
    end

    ClientPlane --> PF
    PF --> SG
    PF --> CO
    PF --> SF
    SG --> MM
    SG --> ENG
    CO --> PUB
    CO --> CAT
    CO --> KC
    ENG --> REG
    ENG --> CAT
    ENG --> PUB
    KC --> SEC
    REG --> FED
    SF --> AIOPS
    KC --> AIOPS
    AIOPS --> ST
    LG --> REG
    LG --> CAT
    LG --> KC
```

## Dual-Location Strategy: Read-Only `US` Public Datasets vs. Writable `us-central1` Spine

Choosing a single location policy across BigQuery, Cloud Storage, Iceberg REST catalogs, Spark, streaming ingestion, DLP, and Model Armor prevents the most common multi-engine integration failures. The table compares the two distinct location zones used by this workshop.

| Location Zone | Endpoint and Backing Storage | Access Mode | Primary Workshop Usage | Billing and Co-Location Rule |
| :--- | :--- | :---: | :--- | :--- |
| **`us-central1` Regional Spine (Writable Default)** | `https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`, GCS HNS + UBLA bucket (`<project>-lakehouse-ws`), BigQuery datasets (`lakehouse_workshop`, `lakehouse_bronze`, `lakehouse_silver`, `lakehouse_gold`), `lakehouse_conn` | Read / Write | All `LIVE-CORE` DDL/DML, Iceberg v3 `.puffin` deletion vectors, Datastream `blmtConfig`, Managed Spark, Composer 3, Cloud DLP v2, Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`), Knowledge Catalog entries and scans | Single-region co-location across storage, compute, catalog, and safety endpoints; caller `GOOGLE_CLOUD_PROJECT` billed via `x-goog-user-project` and BigQuery job config |
| **`US` Multi-Region Public Datasets (Read-Only)** | `https://biglake.googleapis.com/iceberg/v1/restcatalog` serving `gs://lakehouse-public-data` (`22` namespaces including `tpc_ds_1g`, `ga4_obfuscated_sample_ecommerce`, `ml_datasets`, `geo_us_boundaries`) and `gs://biglake-public-nyc-taxi-iceberg` (`public_data.nyc_taxicab`, `public_data.nyc_taxicab_2021`) | Read-Only | Zero-setup multi-engine REST `/v1/config` probes in [`00` Compass](../00_setup_and_gcp_lakehouse_compass.ipynb), Iceberg v2/v3 inspection (`01.4`), Managed Spark benchmarks (`05.1`), Studio Tab 2, and intentional cross-location failure in Break-It `01.3` | Zero storage cost; queries run in `US` job location and bill the caller's `GOOGLE_CLOUD_PROJECT` with `X-Iceberg-Access-Delegation: vended-credentials` |

### Why Not Make `US` Multi-Region the Writable Default

Putting writable workshop tables in the `US` multi-region creates four operational friction points that single-region `us-central1` eliminates:

1. **Regional Iceberg REST Endpoint Alignment:** Google Cloud Lakehouse regional Iceberg REST catalog endpoints (`https://biglake.{region}.rep.googleapis.com/iceberg/v1/restcatalog`) operate in single regions (covering `us-central1` and peer single regions across the Americas, Europe, Asia-Pacific, and the Middle East; see [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints)). Single-region placement ensures deterministic control-plane residency and cleaner VPC Service Controls posture.
2. **Co-Located Multi-Engine Compute and Streaming:** Managed Service for Apache Spark, Dataflow workers, Datastream `blmtConfig` (which requires same-region BigLake Iceberg targets), Cloud Composer 3, Cloud DLP regional templates, and Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`) execute in single regions. Writing directly to a `us-central1` GCS bucket with Hierarchical Namespace (HNS) and Rapid Cache avoids cross-region network transfer charges and latency jitter.
3. **Explicit Teaching of Cross-Location Failure Modes:** Real enterprise environments routinely mix legacy `US` multi-region datasets with newer `us-central1` single-region catalogs. Keeping public benchmarks in `US` and writable assets in `us-central1` lets Break-It `01.3` demonstrate the exact BigQuery location-mismatch error alongside `lakehouse_lab.sql_guard.detect_cross_location_join()`.
4. **Independent Gemini Model Endpoint Routing:** Gemini text, reasoning, and embedding models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) resolve independently to `"global"` via `resolve_model_location()`, while `gemini-3.8-live` resolves to `"us-central1"`. Because `LakehouseConfig` normalizes any blank or `"global"` `region` back to `"us-central1"`, global LLM routing never corrupts regional storage or safety endpoints.

## Seven-Dimension Physical vs. Logical vs. Copy-on-Write vs. Hybrid Architectural Spine

Every module returns to one recurring design question: should a boundary be implemented through **physical copies**, **copy-on-write / zero-copy pointers**, **logical metadata and policy**, or a **hybrid enterprise composition**? The table summarizes all seven architectural dimensions.

| Dimension | Pure Physical | Copy-on-Write / Zero-Copy Bridge | Pure Logical (Metadata and Policy) | Hybrid Enterprise Default | Primary Modules |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **1. Medallion Tiering** | Separate GCS buckets, BigQuery datasets, or Lakehouse catalogs per tier | BigQuery `CREATE TABLE CLONE`, Table Snapshots, Iceberg Write-Audit-Publish (WAP) branches and tags | GCS Managed Folders, Knowledge Catalog Data Domains and Subdomains, `AspectTypes`, Data Governance Tags, Authorized Views, Authorized Datasets (`2,500`-ACL ceiling), Authorized Routines, Row-Level Security (RLS) | Physical immutable WORM Bronze plus logical Silver and Gold certified `DataProducts` governed by `ApprovalWorkflowService` | `01`, `03` |
| **2. Multi-Tenancy and Mesh** | Dedicated project, bucket, and dataset per tenant or domain (Silo) | Shared base storage with per-tenant Materialized Views or zero-copy Table Clones | Single-organization RLS (`FILTER USING`), Policy Tags, Dynamic Masking (`DataPolicy` v2), per-tenant AEAD crypto-shredding (Pool) | Shared storage with logical domain isolation inside one org; dedicated projects, Differential Privacy Data Clean Rooms, or Confidential Space cross-org (Bridge) | `02`, `03`, `04` |
| **3. Compute and Storage Billing** | Single project owns storage bytes and query slots | Shared storage dataset with independent slot reservation assignments | Shared reservation pool allocated across datasets | Central storage project(s) paired with per-domain Compute and BI Reservation projects (BigQuery Editions), `PHYSICAL` vs. `LOGICAL` storage billing, `FOCUS` Billing Export, and FinOps Hub | `01`, `02` |
| **4. Dev / QA / Prod Promotion** | Separate folders and projects with full ETL data copies | Iceberg WAP branches, BigQuery Table Clones, Dataform schema overrides | Airflow 3 DAG versioning and logical environment aspects | Physical Prod VPC-SC perimeter combined with zero-copy clones or branches plus keyless Cloud Build (WIF) and Binary Authorization / SLSA Level 3 for Cloud Run Jobs and GKE worker containers | `01`, `03`, `06` |
| **5. Sharing and Borderless Access** | Batch or CDC replication (Storage Transfer Service, BigQuery DTS, Dataflow CDC) | Analytics Hub Linked Datasets and Stream Sharing, DP Data Clean Rooms, Confidential Space, SAP BDC zero-copy publish (WIF), Delta Sharing, Cross-Cloud Materialized View Replicas | Borderless Lakehouse Cross-Cloud Connections (GA), Lakehouse Federated Catalogs (Iceberg REST and Delta Sharing), Public Iceberg Datasets | Federate external catalogs through Cross-Cloud Connections, Federated Catalogs, MV Replicas, and Cross-Cloud Interconnect; replicate only high-fanout or high-egress tables | `03`, `07`, `08` |
| **6. Security and Compliance** | Separate VPC-SC perimeters, Shared VPC, PSC, Secure Web Proxy (SWP), and dedicated CMEK / Autokey / EKM keys | Per-table CMEK, EKM with KAJ, or AEAD keysets; Log Analytics `_AllLogs` and Cloud Asset Inventory BigQuery audit views | Tag-based Conditional IAM, Unified Access Policies (UAP), IAM Agent Identity (SPIFFE/3LO/PAB), CAA (`mTLS` + RFC 9449 `DPoP`), IAP for Agents, PAM JIT, Policy Simulator, Policy Tags, Data Policies, Credential Vending | Physical VPC-SC (Dry-Run to Enforced) plus Shared VPC/PSC on the outside; logical masking, PAM JIT, Agent Identity, and Credential Vending on the inside | `02`, `04`, `10` |
| **7. Ingestion, Orchestration, and Serving** | Scheduled batch landing and Cloud Composer 3 DAGs | Materialized Views over Iceberg, MV Replicas, BI Engine, Rapid Cache, Connected Sheets | Operational DB federated queries (`EXTERNAL_QUERY` for AlloyDB, Cloud SQL, Spanner Data Boost, Bigtable), Pub/Sub BigQuery-to-Iceberg Subscriptions with SMTs, Eventarc and Cloud Workflows triggers | Zero-compute Pub/Sub-to-Iceberg plus streaming Dataflow Beam YAML / Datastream / Managed Kafka Connect, Eventarc + Workflows, operational Zero-ETL, Continuous Queries, and Reverse ETL | `05`, `06`, `09` |

### Selection Heuristic

Start with **Logical** boundaries when datasets live inside one legal, security, and blast-radius domain and read-time policy enforcement adds negligible compute cost. Introduce **Copy-on-Write** pointers when teams need isolated QA sandboxes, point-in-time ML training snapshots, or atomic WAP publishing without paying full byte duplication. Move to **Physical** separation only when compliance mandates distinct WORM retention, independent KMS/EKM custody, separate VPC-SC perimeters, cross-organization untrusted sharing, or when repeated view recomputation and cross-cloud egress exceed storage cost.

## 2026 Official Naming Discipline

Workshop prose and diagrams use current 2026 Google Cloud product names while preserving API, CLI, IAM, and Terraform identifiers verbatim so scripts remain directly executable.

| Current 2026 Prose Name | Earlier Product Name (Context Only) | Verbatim Technical Identifiers |
| :--- | :--- | :--- |
| **Lakehouse** and **Lakehouse runtime catalog** | BigLake / BigLake Metastore | `biglake.googleapis.com`, `google_biglake_iceberg_catalog`, `roles/biglake.*`, `gcloud biglake` |
| **Knowledge Catalog** | Dataplex Universal Catalog | `dataplex.googleapis.com`, `datalineage.googleapis.com`, `roles/dataplex.*`, `google_dataplex_*`, `gcloud dataplex` |
| **Managed Service for Apache Spark** | Dataproc Serverless | `dataproc.googleapis.com`, `DataprocCreateBatchOperator`, `google-cloud-spark-connect` |
| **Rapid Cache** | Anywhere Cache | Cloud Storage zonal read cache (`us-central1` SSD-backed layer) |
| **Managed Service for Apache Airflow / Cloud Composer 3** | Cloud Composer (Gen 2/3) | `composer.googleapis.com`, `composer.{region}.rep.googleapis.com/mcp`, `gcloud composer` |
| **Gemini Enterprise Agent Platform** | Vertex AI | `aiplatform.googleapis.com`, `FeatureOnlineStore`, `ModelMonitoringService`, `google-cloud-aiplatform` |
| **Borderless Lakehouse** (cross-cloud pattern) | Multi-cloud data access | BigQuery Cross-Cloud Connections, Cross-Cloud Materialized View Replicas, Lakehouse Federated Catalogs, **Cross-Cloud Interconnect** (product name kept verbatim) |
| **Conversational Analytics** | Data QnA / Analytics chat | `geminidataanalytics.googleapis.com` |

## Ten-Module, Forty-Lesson Curriculum Graph (`41` Notebooks)

The curriculum flows in four progressive stages from storage physics and zero-trust foundations through Medallion governance, multi-engine processing and orchestration, borderless federation and migration, and finally semantics, BI, and MLOps/AgentOps/AIOps.

```mermaid
flowchart LR
    C0["00 Compass<br/>LIVE-CORE"] --> M01["01 Foundations &<br/>Storage Physics"]
    M01 --> M02["02 Hierarchy, IAM,<br/>FinOps & Zero Trust"]
    M02 --> M03["03 4-Way Medallion<br/>& Clean Rooms"]
    M03 --> M04["04 Knowledge Catalog,<br/>Lineage & SDP"]
    M04 --> M05["05 Multi-Engine,<br/>Streaming & Serving"]
    M05 --> M06["06 Orchestration,<br/>Eventarc & CI/CD"]
    M04 --> M07["07 Borderless<br/>Federation & SAP BDC"]
    M05 --> M08["08 Migration &<br/>Zero-Downtime CDC"]
    M07 --> M08
    M06 --> M09["09 Semantics, BI &<br/>Gemini Enterprise"]
    M07 --> M09
    M08 --> M10["10 MLOps, AgentOps,<br/>AIOps & Capstone"]
    M09 --> M10
```

Each module contains exactly four lessons, one textbook lecture, and one Architecture Decision Record (`01`–`10`).

| Module Directory | Lessons (`4` Each) | Exec Tags | Core Engines, Standards, and Artifacts | Paired Lecture & ADR |
| :--- | :--- | :--- | :--- | :--- |
| `01_lakehouse_foundations_and_storage_physics` | `01.1`–`01.4` | All `LIVE-CORE` | 5 Lakehouse archetypes (incl. Hudi row), regional Iceberg REST endpoints, GCS HNS / Managed Folders / Rapid Cache / WORM, Capacitor `LOGICAL` vs. `PHYSICAL`, `RANGE` temporal SCD2, Iceberg v3 `.puffin` deletion vectors, `table-options`, `table-rules`, `US` Public Datasets, Delta 4.0 UniForm, Object Tables | `lectures/01_*.md`, `architectures/01_*.md` |
| `02_resource_hierarchy_iam_finops_and_zero_trust` | `02.1`–`02.4` | `02.1`, `02.3`: `LIVE-OPT-IN`<br/>`02.2`, `02.4`: `LIVE-CORE` | Org/Folder/Project hierarchy, Compute-vs.-Storage split, Shared VPC / PSC / SWP, UAP, IAM Agent Identity (SPIFFE/3LO/PAB), CAA (`mTLS`/`DPoP`), IAP for Agents, Credential Vending, ACL `etag`, PAM JIT, Policy Simulator & Policy Analyzer BQ Export/MCP, VPC-SC Dry-Run, KMS Autokey / EKM / KAJ, Secret Manager Regional/Backup, GDPR AEAD, Audit Manager, SCC DSPM, Log Analytics `_AllLogs` + SecOps `udm_events` + CAI Export, BQ Editions, `FOCUS` Billing Export, App Hub, Managed DR | `lectures/02_*.md`, `architectures/02_*.md` |
| `03_medallion_architecture_physical_logical_and_hybrid` | `03.1`–`03.4` | All `LIVE-CORE` | Physical WORM Bronze, CoW `CREATE TABLE CLONE` / Snapshots / Iceberg WAP, Logical Data Domains / `AspectTypes` / Authorized Views vs. Datasets (`2,500`-ACL ceiling) vs. Routines / RLS, Certified `DataProducts` + `ApprovalWorkflowService` (`changeRequests`), Star (`tpc_ds_1g`)/OBT/Data Vault, Analytics Hub Linked Datasets / Stream Sharing / Custom Org Constraints, `WITH DIFFERENTIAL_PRIVACY` Clean Rooms vs. Confidential Space, Delta Sharing | `lectures/03_*.md`, `architectures/03_*.md` |
| `04_knowledge_catalog_governance_quality_and_lineage` | `04.1`–`04.4` | All `LIVE-CORE` | Automated GCS/BigLake Discovery, Glossaries (JSON/Sheets sync), Managed Connectivity (`dbt`/Unity/SAP CSN), `DataDocumentationSpec` AI Insights, `data-relationships` (`schema-join`), Metadata Change Feeds, Profiling + `UnstructuredDataProfileSpec` (`GraphProfile`, REST `140`/day cap), Auto-DQ `DataScan`, `dataplex`/`lineage` Custom Constraints, `export-metadata`, OpenLineage, 3 Knowledge Catalog Remote MCPs, SDP multi-cloud/AI discovery (incl. S3), `DataPolicy` v2, Policy Tag `taxonomies:import`, `DLP_DETERMINISTIC_ENCRYPT` | `lectures/04_*.md`, `architectures/04_*.md` |
| `05_multi_engine_processing_streaming_and_serving` | `05.1`–`05.4` | `05.1`, `05.2`: `LIVE-OPT-IN`<br/>`05.3`, `05.4`: `LIVE-CORE` | Managed Spark (+ optional `[spark-connect]`), Lightning Engine (Gluten/Velox, `run-nqe-tool`, C4A Axion, `DWS`), Spark Stored Procedures, Cloud Run Jobs micro-ETL, Flink (`managedflink` pointer) / Trino `481+`/`482+`, Pub/Sub BQ->Iceberg + JS/AI SMTs + Cross-Cloud/GCS Import Topics, Managed Kafka Connect + MirrorMaker 2.0 + Schema Registry (`Avro`/`Protobuf`), Dataflow `Managed.ICEBERG` + `beam_pipeline.yaml` (1 GBps tuning), Datastream (`Merge` vs. `blmtConfig`), BQ `CHANGE HISTORY`, Operational DB Zero-ETL, Continuous Queries, Reverse ETL, MV Replicas, BI Engine, `GEOGRAPHY`, `JSON` `SEARCH INDEX` | `lectures/05_*.md`, `architectures/05_*.md` |
| `06_orchestration_composer_pipelines_and_cicd` | `06.1`–`06.4` | `06.1`: `LIVE-CORE`<br/>`06.2`–`06.4`: `LIVE-OPT-IN` | Dataform 3.0 (`workflow_settings.yaml` + `defaultIcebergConfig` + `.sqlx`), BQ Studio Native Pipelines + Data Engineering Agent, Cloud Composer 3 (`dag.py`, Airflow 2.11 / 3 DAG versioning, Managed Airflow Agent & Remote MCP), Orchestration Pipelines (`pipeline.yaml`, `dbt`), Eventarc + Cloud Workflows (`workflow.yaml`) + Cloud Run Jobs, keyless Cloud Build WIF (`cloudbuild.yaml`) + Artifact Registry + Binary Authorization / SLSA Level 3 (Cloud Run/GKE containers) | `lectures/06_*.md`, `architectures/06_*.md` |
| `07_borderless_cross_cloud_lakehouse_federation` | `07.1`–`07.4` | All `LIVE-EXTERNAL` | BigQuery Cross-Cloud Connections (GA), Lakehouse Federated Catalogs, Cross-Cloud MV Replicas, Pub/Sub Cross-Cloud Import Topics, Cross-Cloud Interconnect, AWS Glue/S3, Bidirectional Databricks Unity Catalog (`EXTERNAL USE SCHEMA`, Delta UniForm, `GOOGLE_CLOUD_LAKEHOUSE`), Snowflake Horizon / Apache Polaris, Azure ADLS / Microsoft Fabric OneLake, SAP BDC bidirectional query + zero-copy publish (WIF + `vpc-sc-config-sap-bdc`), Workday, Salesforce Data 360, Cortex Framework pointer | `lectures/07_*.md`, `architectures/07_*.md` |
| `08_lakehouse_migration_and_zero_downtime_cutover` | `08.1`–`08.4` | `08.1`, `08.4`: `LIVE-CORE`<br/>`08.2`: `LIVE-OPT-IN`<br/>`08.3`: `LIVE-EXTERNAL` | Migration assessment, Batch/Interactive SQL Translator, hash/aggregate parity SQL, Dataflow `ICEBERG_CDC` and `DELTA_LAKE_CDC` (Beam 2.77.0+, `beam_pipeline.yaml`, `IcebergAddFiles`, `register-table`), on-prem Hadoop/Hive, Lakehouse Hive Catalog Endpoint, Storage Transfer Service (`tsop-agent`, SQS/Event Grid), BigQuery DTS & Cross-Cloud Transfer, Dataproc Metastore migration, cutover blueprints, egress vs. cache break-even TCO | `lectures/08_*.md`, `architectures/08_*.md` |
| `09_semantic_layer_conversational_bi_and_gemini_enterprise` | `09.1`–`09.4` | `09.1`, `09.2`, `09.4`: `LIVE-CORE`<br/>`09.3`: `LIVE-OPT-IN` | Unified Semantic Layer (Looker LookML + dbt MetricFlow + Knowledge Studio `Context Sets`, `lookupContext` MCP budget), BigQuery Conversational Analytics (`geminidataanalytics.googleapis.com`) over Native + `P.C.N.T` + cross-cloud, Looker Agentic Workflows (Triggered KDA & Scheduled), Gemini Enterprise Federated Query Mode + `acl_info` + Trace Explorer, BQ Studio Data Preparation / Data Canvas / BigFrames over Iceberg, Connected Sheets & Looker Studio Pro | `lectures/09_*.md`, `architectures/09_*.md` |
| `10_lakehouse_mlops_agentops_aiops_and_capstone` | `10.1`–`10.4` | All `LIVE-CORE` | Iceberg snapshot-pinned ML reproducibility (`ml_datasets`), GCS FUSE + HNS + Rapid Cache training reads, Gold Data Product -> `FeatureOnlineStore`, `ModelMonitoringService`, ADK `2.15` `Workflow` (`gemini-3.8-flash`/`gemini-4-argon`), IAM Agent Identity + CAA/IAP, Hosted MCP Fleet + MCP Toolbox behind Agent Gateway & Agent Registry, 5-layer indirect prompt-injection defense, DLP-before-Model-Armor, Cloud Assist / Log Analytics AIOps, Capstone + `100`-pt anti-cheater `grade.py` | `lectures/10_*.md`, `architectures/10_*.md` |

### Five Operational Sizing Formulas

Five deterministic sizing formulas live in `lakehouse_lab/medallion_model.py` (backed by dated reference rates in `lakehouse_lab/pricing.json`) and connect to foundational primers in [`learning/00-math-for-ai/concept_index.md`](../../../learning/00-math-for-ai/concept_index.md):

1. **BigQuery `PHYSICAL` vs. `LOGICAL` Storage Billing Break-Even (`01.3`):** `physical_vs_logical_breakeven()` balances columnar compression ratio against active Time Travel and Fail-Safe churn ratios.
2. **Medallion Storage Amplification Factor (`03.1`):** `medallion_storage_amplification()` compares effective stored TiB and monthly cost across `physical`, `copy_on_write`, `logical`, and `hybrid` patterns.
3. **Iceberg CoW vs. MoR vs. v3 Deletion-Vector Compaction Cost (`01.4`):** `iceberg_compaction_cost()` plus `small_file_planning_curve()` (up to `100,000` files, paired with `64`–`100` live uncompacted small files) quantify rewrite amplification and read-side planning overhead.
4. **Cross-Cloud Egress vs. Lakehouse Cache Hit-Rate Break-Even (`08.4`):** `cross_cloud_egress_breakeven()` compares uncached internet or Cross-Cloud Interconnect scan egress against one-time plus ongoing replication storage.
5. **BigQuery `10 MiB` Per-Table Join Billing Floor (`02.4`):** `bigquery_join_billing_floor()` applies `max(actual_bytes, 10_485_760)` per referenced table so small star-schema joins are accurately budgeted inside the `50 MiB` (`52,428,800` B) workshop cap.

## Execution Tag Contract and Five-Runtime Portability

### Execution Tag Semantics

Every lesson `README.md`, `demo.ipynb`, `demo.py`, and `solution.py` declares exactly one execution tag:

| Execution Tag | Default Behavior (No CLI Flags) | Offline Flag (`--print-plan` / `--dry-run`) | Free SQL Check (`--sql-dry-run`) | Live Cloud Prerequisites |
| :---: | :--- | :--- | :--- | :--- |
| **`LIVE-CORE`** | Runs `verify_gcp_preflight()` and executes real guarded `us-central1` (or read-only `US` public) Google Cloud calls | Renders SQL/YAML/plan and runs `sql_guard` locally with zero credentials (exit `0`) | Submits `QueryJobConfig(dry_run=True)` for `\$0` byte estimation | Active ADC + `GOOGLE_CLOUD_PROJECT` + core `us-central1` Terraform applied |
| **`LIVE-OPT-IN`** | Runs real local and read-only GCP contract checks; prints an explicit prerequisite notice for opt-in resource mutations unless enabled (zero fabricated responses) | Renders Terraform/YAML/DAG/SQL plan and runs contract validators offline (exit `0`) | Submits free dry-run on SQL files when live project is configured | Core setup plus matching opt-in flag (`enable_spark_network`, `enable_org_hierarchy`, `enable_composer3`, or `enable_cross_cloud_federation`) |
| **`LIVE-EXTERNAL`** | Runs real local and GCP contract checks plus prerequisite notice for external-cloud mutation steps (zero fabricated responses) | Renders federation/migration SQL and parameter plans offline (exit `0`) | Offline syntax validation by default (external connections require partner tenants) | External AWS, Databricks, Snowflake, Azure/Fabric, SAP BDC, Workday, Salesforce, or on-prem Hadoop tenant credentials |

### Five-Runtime Notebook Portability Contract

All `41` `.ipynb` notebooks carry five standard launch badges (`Open in Colab`, `Open in Colab Enterprise`, `Open in Vertex AI Workbench`, `Open in BigQuery Studio`, `View on GitHub`) targeting `ersantosnet/gcp-ai-engineering` (`main`), a collapsed Apache-2.0 `Cell 0` (`tags=["license"]`), a single clickable `**Author:** [Eri Santos](...)` attribution in `Cell 1`, and a pure boilerplate `Cell 2` (`tags=["setup"]`) containing zero lesson-specific code.

| Runtime Environment | Detection Signal | Repository Resolution | Authentication Flow | Default Environment Variables |
| :--- | :--- | :--- | :--- | :--- |
| **Local `uv` Checkout** | `pyproject.toml` found in working tree or parent | Direct `sys.path` insertion + local `.env` loader (never loads `.env.example`) | Application Default Credentials (`google.auth.default()`) with Argolis RAPT expiry detection | `GOOGLE_CLOUD_LOCATION="global"`, `GOOGLE_CLOUD_REGION="us-central1"`, `BQ_LOCATION="us-central1"`, `PUBLIC_LAKEHOUSE_LOCATION="US"` |
| **Consumer Google Colab** | `"google.colab" in sys.modules` and `VERTEX_PRODUCT != "COLAB_ENTERPRISE"` | Sparse git checkout of `workshops/gcp-lakehouse-architecture` into temp dir + missing-package install | Interactive `google.colab.auth.authenticate_user()` + optional Colab `userdata` secrets | Regional `us-central1` spine + `US` public read-only probe |
| **Colab Enterprise** | `VERTEX_PRODUCT == "COLAB_ENTERPRISE"` | Sparse git checkout when local tree absent | Skips `authenticate_user()`; uses attached runtime ADC directly | Co-located `us-central1` runtime |
| **Vertex AI Workbench** | `VERTEX_PRODUCT == "WORKBENCH_INSTANCE"` or `DL_ANACONDA_HOME` | Local clone or sparse git checkout | Attached service account ADC | Co-located `us-central1` runtime |
| **BigQuery Studio** | Colab Enterprise runtime opened inside BigQuery Studio | Sparse git checkout + auto-loaded `bigquery_magics` | Attached BigQuery Studio ADC | Unified SQL, `bigquery-magics`, BigFrames over Iceberg, Spark stored procedures |

## Fifteen Signature Break-It Failure Labs

Rather than presenting only happy-path templates, the workshop embeds fifteen reproducible production failure diagnostics across all ten modules. Intentionally raising notebook cells carry `tags=["raises-exception"]` so automated execution succeeds while teaching exact error signatures.

| Break-It # | Lesson | Failure Mode Reproduced | Verified Architectural Remediation |
| :---: | :---: | :--- | :--- |
| **#1** | `01.3` | Cross-location join mixing `US` public Iceberg dataset with `us-central1` writable table, plus high-churn `PHYSICAL` Time Travel / Fail-Safe billing spike | Separate `US` read probes from `us-central1` writes (enforced by `detect_cross_location_join()`); switch high-churn staging datasets to `LOGICAL` billing via Formula #1 |
| **#2** | `01.4` | `64`–`100` live uncompacted small files (paired with `100k`-file analytical curve), `table-options` auto-GC skipped when WAP branches/tags exist, and namespace-escape `table-rules` path | Enable `gcp.biglake.table-management.enabled` (`256 MB` coalesce, `5`-day GC), expire stale WAP refs, and enforce nested `gs://<namespace>/.../<table>` paths via `validate_table_rule_path()` |
| **#3** | `02.2` | Direct `roles/storage.objectViewer` bucket IAM backdoor bypassing Iceberg REST table-level ACLs | Revoke broad bucket reads, require `X-Iceberg-Access-Delegation: vended-credentials`, and pre-check refactors with Policy Simulator and Policy Analyzer BQ Export |
| **#4a** | `02.3` | GDPR ghost rows persisting in snapshots, VPC-SC Dry-Run violation (`containerfilesystem.googleapis.com` or KC dual-listed `bigquery`/`storage`), and Secret Manager backup restore drift | Combine snapshot expiry with AEAD crypto-shredding; audit Dry-Run logs in Log Analytics; re-apply IAM, rotation, `expireTime`, Pub/Sub notifications, and CMEK after secret restore |
| **#4b** | `02.4` | Lakehouse Managed DR hard-failover metadata-ahead-of-GCS skew on `conditionalFailoverReplicationTime` | Use soft failover when source is reachable; validate GCS replication watermark against `conditionalFailoverReplicationTime` before promoting hard failover |
| **#5** | `03.2` | Knowledge Catalog `DataDomainBinding` non-revocation caveat, immutable `AspectType` breaking change, and Authorized Routine `CREATE OR REPLACE` authorization expiry (`2,500`-ACL ceiling) | Revoke underlying IAM explicitly on unbind; evolve `AspectTypes` additively; re-grant routine access on replace or promote to Authorized Datasets |
| **#6** | `03.4` | Cross-organization RLS differencing side-channel over repeated aggregate queries | Enforce `WITH DIFFERENTIAL_PRIVACY` in a BigQuery Data Clean Room with capped `epsilon_budget` / `delta_budget`, or isolate cross-org ML inside Confidential Space TEEs |
| **#7** | `04.3` | Knowledge Catalog `INFORMATION_SCHEMA` lookup throwing `PermissionDenied`, plus `UpdateEntryLink` `PATCH` full-replace wiping prior `schema-join` links | Run fail-closed `validate_dataplex_fqn()` before `get_entry()`; read-modify-write full entry link payloads with preserved links |
| **#8** | `04.4` | Cross-location Policy Tag replication gap (`taxonomies:import` preserves tag IDs without syncing IAM bindings) | Script paired IAM policy export/apply alongside `taxonomies:import` in every target location |
| **#9** | `05.2` | Datastream `blmtConfig` append-only/same-region violation, Dataflow `autosharding=true` `39 KB` small-file explosion, and Kafka Connect `10 MiB` `AppendRows` rejection | Match Datastream region and append semantics; configure `autosharding=false` with `bucket(id, 64)` (`~800 KB` files); chunk or route oversized Kafka messages to GCS DLQ |
| **#10** | `06.1` | Non-blocking Dataform assertion permitting corrupt records to flow into Gold tables | Add `dependOnDependencyAssertions: true` in downstream `.sqlx` config blocks |
| **#11** | `06.4` | Infinite Eventarc trigger recursion caused by writing Silver objects into a watched Bronze bucket prefix | Scope Eventarc filters to distinct bucket/prefix paths and enforce an idempotency ledger |
| **#12a** | `07.1` | Regional Secret Manager secret region mismatch against Borderless Lakehouse federated catalog location | Co-locate Secret Manager regional secrets with the federated catalog connection region |
| **#12b** | `07.2` | `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog error when invoked outside a GCP-hosted Databricks workspace | Apply workspace-cloud scoping rules; use Iceberg REST or Delta Sharing across non-GCP workspaces |
| **#12c** | `07.4` | SAP BDC zero-copy publish rejection when Iceberg tables lack non-nullable `identifier-field-ids` | Define non-nullable Iceberg primary identifier fields and directional `vpc-sc-config-sap-bdc` ingress/egress rules before publishing via WIF |
| **#13** | `08.2` | Dataflow `DELTA_LAKE_CDC` rejecting direct Amazon S3 URIs and halting on manual schema-evolution drift | Stage Delta tables to `gs://` via Storage Transfer Service with `delta.enableChangeDataFeed=true` (batch-only) and synchronize schema evolution gates |
| **#14** | `08.3` | Storage Transfer Service event-driven S3 SQS / Azure Event Grid sync missing upstream object deletions | Pair event-driven puts with scheduled periodic reconciliation sweeps when delete parity is required |
| **#15a** | `09.2` | Ungrounded Conversational Analytics SQL hallucinating metric definitions and join keys | Ground `geminidataanalytics.googleapis.com` in curated Knowledge Studio `Context Sets` (`lookupContext` budget `<= 10` resources) and LookML/MetricFlow definitions |
| **#15b** | `10.2` | PII exposure and indirect prompt injection via malicious table cell values when screening order is skipped | Execute Cloud DLP v2 strictly before Regional Model Armor on both prompts and serialized tool outputs, paired with 5-layer prompt-injection defense and IAM Agent Identity |

## Org-Policy Terraform, Safety Ordering, and Deterministic Ledger

### Core and Opt-In Infrastructure (`infra/`)

The Terraform root stack under `infra/` satisfies strict enterprise Organization Policies by construction:

1. **User-Project Billing Override:** Providers set `user_project_override = true` and `billing_project = var.project_id` so Lakehouse REST, Knowledge Catalog, Cloud DLP v2, and Regional Model Armor requests bill cleanly under user ADC.
2. **Non-Destructive API Enablement:** All `google_project_service` resources set `disable_on_destroy = false` so workshop teardown never disrupts sibling workloads in shared projects.
3. **Storage Hardening and Keyless Auth:** The `us-central1` GCS bucket enables `hierarchical_namespace { enabled = true }`, `uniform_bucket_level_access = true`, and `public_access_prevention = "enforced"`, creates `bronze/`, `silver/`, and `gold/` Managed Folders, and declares zero `google_service_account_key` resources.
4. **Four Default-Off Opt-In Modules:** Cost-bearing or org-scoped modules stay disabled (`default = false`) unless explicitly turned on: `spark_network` (`enable_spark_network`), `org_hierarchy` (`enable_org_hierarchy`), `composer3` (`enable_composer3`), and `cross_cloud_federation` (`enable_cross_cloud_federation`).

### Concurrency-Safe Ledger and Reverse-Order Teardown

Non-Terraform runtime artifacts created during bootstrap and labs are recorded in `.lakehouse_lab_state.json` (overridable via `LAKEHOUSE_LAB_LEDGER_PATH`) inside `lakehouse_lab/ledger.py`, protected by `threading.RLock()`, POSIX `fcntl.flock(LOCK_EX)`, and atomic `os.replace`.

```mermaid
sequenceDiagram
    autonumber
    participant CLI as "Engineer or Runner CLI"
    participant Boot as "infra/bootstrap_lakehouse.py"
    participant Ledger as ".lakehouse_lab_state.json - fcntl.flock"
    participant GCP as "us-central1 GCP APIs"
    participant TD as "infra/teardown_lakehouse.py"

    CLI->>Boot: "Run bootstrap (or --dry-run)"
    Boot->>GCP: "Seed tables, ensure Iceberg REST catalog and safety templates"
    GCP-->>Boot: "Created or verified resource IDs"
    Boot->>Ledger: "record_resource(kind, resource_id, owner_tag)"
    CLI->>GCP: "Execute LIVE-CORE labs with 50 MiB cap and DLP->Armor"
    CLI->>TD: "Run teardown --owner or --all"
    TD->>Ledger: "Acquire LOCK_EX and list ACTIVE resources"
    TD->>GCP: "Delete in reverse order: templates, catalog, tables, datasets, GCS"
    GCP-->>TD: "Idempotent deletion confirmed"
    TD->>Ledger: "mark_resource_status(DELETED) atomically"
    TD-->>CLI: "Emit sanitized JSON and remaining_active: 0"
```

## Lakehouse Architecture Studio (`127.0.0.1:8092`) Boundary

The interactive companion under `studio/` is a FastAPI + vanilla static SPA bound strictly to loopback `STUDIO_HOST = "127.0.0.1"` on default port `8092` (overridable via `LAKEHOUSE_STUDIO_PORT`, validated `1024..65535`, avoiding ports occupied by sibling workshops). It reuses Pydantic v2 request/response contracts from `lakehouse_lab/schemas.py` (`ConfigDict(extra="forbid")`), where every tab response explicitly emits `mode: "LIVE" | "OFFLINE PREVIEW"`.

| Tab | Route (`POST`) | Core Capability | Live vs. Offline Contract |
| :---: | :--- | :--- | :--- |
| **1** | `/api/tab1/medallion-architect` | Deterministic Physical / Copy-on-Write / Logical / Hybrid amplification, DDL, Managed Folders IAM, Authorized Dataset/View specs, and `AspectType` JSON | Backed by `lakehouse_lab.medallion_model` + `pricing.json` |
| **2** | `/api/tab2/storage-benchmarker` | 5-format comparator (BigQuery Native, Iceberg REST, BQ Managed Iceberg, Delta UniForm, Object Tables) + `100k` small-file curve + `US` public dataset read probe | Live mode probes `gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`; offline uses isolated `studio/preview_fixtures.py` |
| **3** | `/api/tab3/federation-planner` | Maps AWS Glue/S3, Databricks (AWS/GCP/Azure/SAP), Snowflake Horizon, Azure/Fabric OneLake, SAP BDC (Query + WIF Publish), Workday, Salesforce Data 360, and on-prem Hadoop/Hive onto Borderless Lakehouse pillars and egress break-even math | Live/offline deterministic planner generating Terraform, CLI, and Beam YAML blueprints |
| **4** | `/api/tab4/governance-inspector` | Knowledge Catalog Domains, `AspectTypes`, `DataProducts`, `changeRequests`, `schema-join`, OpenLineage blast radius, Log Analytics + CAI audit SQL, DLP/DP `epsilon_budget` | Path traversal, SSRF, or disallowed `gcs_uri` returns **`HTTP 422`**; valid-syntax `INFORMATION_SCHEMA` FQN returns **`HTTP 200`** with `fqn_guard_allowed: false` and `entry: {}` (zero Dataplex lookup) |
| **5** | `/api/tab5/ai-safety-ops` | `lookupContext` payload preview, guarded Conversational SQL, Cloud DLP v2 before Regional Model Armor trace, IAM Agent Identity / CAA (`mTLS` + `DPoP`) / IAP policy preview, Hosted MCP Fleet allowlists, and AIOps rollback playbook | Live mode executes guarded read-only screening; offline mode returns visibly labeled `OFFLINE PREVIEW` fixtures |

### Studio Security Controls

- **Health Routes:** Exposed exclusively on `GET /api/health` and `GET /health` (never registering reserved platform probe paths).
- **Mandatory Response Headers:** Every response sets `Content-Security-Policy` (`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and `Permissions-Policy`.
- **Method, Rate, and SSRF Guards:** Allows only `GET`, `POST`, and `HEAD` (`HTTP 405` otherwise); applies a bounded sliding-window rate limiter (`600` requests per `60s`, capped at `256` tracked clients -> `HTTP 429`); validates every `gcs_uri` against `{lakehouse-public-data, biglake-public-nyc-taxi-iceberg, active workshop bucket}` and rejects non-`gs://` schemes (HTTP, HTTPS, and local file URIs), metadata IPs, and path traversal with `HTTP 422`.
- **Safe Frontend Rendering:** Uses `textContent`, `document.createElement`, and `replaceChildren()` exclusively, with non-blocking inline banners and auto-dismissing toasts (zero unsafe HTML sinks and zero native browser blocking dialogs).

## Sibling Workshop and Adjacent Portfolio Ownership

To avoid duplicating existing repository tracks while giving enterprise architects complete decision coverage, adjacent topics stay strictly scoped as comparison rows, upstream producer mentions, or cross-links.

| Sibling Workshop or Adjacent Product | Kept Out of Standalone Lessons (Cross-Link / Comparison Row Only) | Owned by `gcp-lakehouse-architecture` |
| :--- | :--- | :--- |
| [`apache-spark-ml`](../../apache-spark-ml/README.md) | Distributed MLlib / PySpark ML estimators, LSH, GPU XGBoost, DDP, DeepSpeed, and RayDP | Iceberg REST `P.C.N.T` governance, Credential Vending, `table-options` auto-compaction/GC, CoW/MoR/v3 deletion vectors, multi-engine ELT concurrency, and Lightning Engine Lakehouse joins |
| [`bigquery-ai-ml-bigframes`](../../bigquery-ai-ml-bigframes/README.md) & [`bigquery-graph`](../../bigquery-graph/README.md) | Deep `AI.PARSE_DOCUMENT` / OCR tuning, `TabFM 1.1`, `TimesFM 3.0`, deep BigFrames ML internals, and ISO GQL tutorials | Object Tables + `UnstructuredDataProfileSpec` (`GraphProfile`) governance, `graph-iceberg` and BigFrames-over-Iceberg bridges, unified LookML / MetricFlow / Context Sets semantics, `P.C.N.T` Conversational Analytics, Looker Agentic Workflows, and Studio Prep / Canvas / Connected Sheets |
| [`agent-platform-mlops`](../../agent-platform-mlops/README.md), [`model-armor`](../../model-armor/README.md) & `google-adk-*` | Generic KFP v2 tutorials, Model Armor red-teaming CTF labs, and introductory ADK workflow syntax | Lakehouse MLOps (Iceberg snapshot-pinned training, GCS FUSE + HNS + Rapid Cache, Gold Data Product -> `FeatureOnlineStore`), Lakehouse AgentOps (Medallion-scoped ADK `2.15` `Workflow`, IAM Agent Identity + CAA/IAP, Hosted MCP Fleet + MCP Toolbox behind Agent Gateway, DLP-before-Armor), and Lakehouse AIOps |
| **GCE Dataproc (Legacy YARN)** | Standalone YARN cluster administration and manual Hadoop node tuning (comparison row and migration source only) | When to select Managed Service for Apache Spark (Serverless + Lightning Engine) vs. GCE Dataproc, plus Dataproc Metastore migration (`08.3`) |
| **Apigee / Application Integration** | API proxy authoring and SaaS integration flow design (upstream producer mention / comparison row only) | Event-driven Lakehouse ingestion (`Eventarc` + `Cloud Workflows`, Pub/Sub Import Topics, Managed Kafka Connect) and Agent Gateway governance |
| **Data Agent Kit (DAK)** | Standalone IDE plugin walkthroughs (cross-link and comparison row in `09.2`) | Enterprise API-driven Conversational Analytics (`geminidataanalytics.googleapis.com`), Context Sets, and Gemini Enterprise Federated Query Mode |
| **OLTP DBA Tuning** | Transactional indexing, vacuum, sharding, and lock tuning for AlloyDB / Cloud SQL / Spanner / Bigtable (comparison row only) | Operational DB Zero-ETL federation (`EXTERNAL_QUERY`, Spanner Data Boost), Change Streams, Datastream CDC, Continuous Queries, and Reverse ETL (`05.2`, `05.3`) |

## Reference Hub and Verification Topology

Layer 1 documentation hubs pair with automated static and offline quality checks run by `tools/verify_workshop.py` and the workshop `pytest` suite.

| Hub or Deliverable | Location | Quality Contract |
| :--- | :--- | :--- |
| **Textbook Lectures** | [`lectures/`](../lectures/README.md) (`README.md` + `01`–`10`) | Strict Markdown, Mermaid syntax, escaped LaTeX/currency, relative links, zero retired models or prose link counts |
| **Architecture Blueprints** | [`architectures/`](./README.md) (`README.md` + `00`–`10`) | End-to-end ADRs, verified platform quotas/caveats, clean Mermaid diagrams, natural official links |
| **Operational Cheatsheets** | [`cheatsheets/`](../cheatsheets/README.md) (`README.md` + `01`–`09`) | Decision matrices, IAM/VPC-SC checklists, FinOps tables, plus 1-page Architecture Decision Canvas (`09`) |
| **Presentation Decks** | [`slides/`](../slides/README.md) (`README.md` + `01`–`04`) | Four 12-slide Marp decks aligned to Modules `01`–`02`, `03`–`04`, `05`–`07`, and `08`–`10` |
| **Master Reference Hub** | [`references/README.md`](../references/README.md) | Complete natural-link official Lakehouse documentation index reconciled against `data/lakehouse_docs_urls.json` plus curated cross-product docs |
| **Lesson Bundles & Notebooks** | `01_*`–`10_*` + [`00_setup_and_gcp_lakehouse_compass.ipynb`](../00_setup_and_gcp_lakehouse_compass.ipynb) | `README.md >= 150` lines with `🧠 Intuition First`, math budget (`<= 4` display / `<= 14` heavy inline + relative `learning/` link), 5 launch badges, clean/scrubbed outputs, 4-part `P.C.N.T` SQL validation, anti-fake and cloud-native Spark AST checks |
| **Offline & E2E Tests** | `tests/` (incl. immutable `tests/test_e2e_contracts.py`) | Sub-5-second offline suite covering runtime, orchestration YAML/DAGs, Beam YAML, Studio security headers/`422`/`200` contracts, and `100`-pt anti-cheater capstone grader |

## Production Readiness Checklist

- [ ] Copy [`.env.example`](../.env.example) to `.env` (gitignored), set `GOOGLE_CLOUD_PROJECT`, and keep `GOOGLE_CLOUD_REGION=us-central1`, `BQ_LOCATION=us-central1`, and `PUBLIC_LAKEHOUSE_LOCATION=US`.
- [ ] Run `lakehouse_lab.preflight.verify_gcp_preflight(check_live_apis=True)` in [`00_setup_and_gcp_lakehouse_compass.ipynb`](../00_setup_and_gcp_lakehouse_compass.ipynb) so expired ADC/RAPT sessions fail fast.
- [ ] Verify read-only connectivity against `US` Borderless Lakehouse Public Datasets (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`) with `x-goog-user-project` and `X-Iceberg-Access-Delegation: vended-credentials`.
- [ ] Apply core `us-central1` Terraform under `infra/` with all four opt-in `enable_*` flags kept at `false`, then run `infra/bootstrap_lakehouse.py --dry-run` before live bootstrap.
- [ ] Validate SQL templates with `tools/bq_dry_run.py` (splitting `us-central1` writable SQL and `US` public read SQL when running live dry-runs) before executing paid queries.
- [ ] Launch Lakehouse Architecture Studio strictly on `127.0.0.1:8092` and confirm `GET /api/health` returns `HTTP 200` with security headers.
- [ ] Execute `infra/teardown_lakehouse.py --all` and confirm `infra/teardown_lakehouse.py --dry-run` reports `remaining_active: 0` before running `terraform destroy`.

## Official Documentation References

- [Google Cloud Lakehouse Documentation](https://docs.cloud.google.com/lakehouse/docs)
- [Lakehouse Introduction](https://docs.cloud.google.com/lakehouse/docs/introduction)
- [Lakehouse Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints)
- [Borderless Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [About Lakehouse Catalogs](https://docs.cloud.google.com/lakehouse/docs/about-lakehouse-catalogs)
- [Apache Iceberg REST Catalog Endpoint](https://docs.cloud.google.com/lakehouse/docs/about-iceberg-rest-catalog-endpoint)
- [About Cross-Cloud Data Access](https://docs.cloud.google.com/lakehouse/docs/about-cross-cloud-data-access)
- [Lakehouse Credential Vending](https://docs.cloud.google.com/lakehouse/docs/credential-vending)
- [Knowledge Catalog Documentation](https://docs.cloud.google.com/dataplex/docs)
- [Sensitive Data Protection (Cloud DLP) Documentation](https://docs.cloud.google.com/sensitive-data-protection/docs)
- [Model Armor Documentation](https://docs.cloud.google.com/model-armor/docs)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
