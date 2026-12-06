---
marp: true
theme: default
paginate: true
---

# Deck 03 — Multi-Engine, Streaming CDC, Orchestration & Borderless Federation

**Google Cloud Lakehouse Architecture Mastery (`Modules 05–07`)**

- **Scope:** Multi-Engine Processing, Streaming CDC & Gold Serving (`05.1`–`05.4`) · Orchestration, Eventarc & Keyless CI/CD (`06.1`–`06.4`) · Borderless Cross-Cloud Federation (`07.1`–`07.4`)
- **Break-It Labs:** `#9` (Streaming CDC & Small Files) · `#10` (Non-Blocking Dataform Assertion) · `#11` (Eventarc Infinite Recursion) · `#12a`/`#12b`/`#12c` (Federation Traps)
- **Interactive Companion:** Lakehouse Architecture Studio Tab **3** (Borderless Federation Planner) on `127.0.0.1:8092`
- **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) (`Apache-2.0` · `Copyright 2026 Eri Santos`)
- **Companions:** [Cheatsheet 05](../cheatsheets/05_streaming_cdc_beam_yaml_and_serving_tuning.md) · [Cheatsheet 06](../cheatsheets/06_orchestration_dataform_composer_and_eventarc_guide.md) · [Cheatsheet 07](../cheatsheets/07_borderless_federation_and_migration_matrix.md)

<!-- Speaker note: Cover the execution, automation, and cross-cloud federation spine of Google Cloud Lakehouse across Modules 05, 06, and 07. -->

---

## Slide 2 — Right-Sizing Multi-Engine Compute (`05.1`)

| Engine | Best Fit | Lakehouse Interop & Key Tuning |
| :--- | :--- | :--- |
| **BigQuery SQL** | Petabyte SQL ETL, star joins, BI | Native + Managed Iceberg + `P.C.N.T` REST + Storage API |
| **Managed Spark *(Serverless)*** | Distributed PySpark/Scala, heavy UDFs | **Lightning Engine** (Apache Gluten + Meta Velox), qualify via `run-nqe-tool`, **C4A Axion** Arm, **DWS**, Spark Stored Procedures, optional thin `[spark-connect]` |
| **Cloud Run Jobs Micro-ETL** | `< 10 GB` event-driven files | **JVM-free** (`PyIceberg`, `deltalake`, `DuckDB`), `~2s` start, zero idle |
| **Apache Flink** | Sub-second stateful CEP / streams | Iceberg REST (`flink-support`; managed `managedflink` Beta pointer) |
| **Trino (`481+` / `482+`)** | Multi-engine ad-hoc open SQL | `481+` Credential Vending · `482+` Iceberg Views |

- **Graph Bridge:** Layer GQL property graphs directly over Iceberg/BigQuery Gold entities (companion [BigQuery Graph Workshop](../../bigquery-graph/README.md)).

<!-- Speaker note: Stress matching engine weight to payload size: never spin up a Spark batch for a 25 MB CSV when a JVM-free Cloud Run Job finishes in 3 seconds. -->

---

## Slide 3 — Zero-Compute Streaming, Kafka & CDC (`05.2`)

- **Pub/Sub BigQuery -> Iceberg Subscription:** Fully managed zero-compute writes + `_CHANGE_TYPE` (`UPSERT`/`DELETE`) CDC.
  - **Single Message Transforms (`SMTs`):** Max **`5` SMTs** · JS UDF `<= 20 KB` & `<= 500 ms` · Max **`1` AI Inference SMT** (`60s` timeout).
  - **Import Topics:** Managed ingest from `aws-kinesis`, `amazon-msk`, `azure-event-hub`, `confluent-cloud`, and `cloud-storage`.
- **Managed Service for Apache Kafka:** KRaft, 3-zone HA + **Kafka Connect** (`BigQuerySinkConnector` -> Iceberg, `GcsSinkConnector`, **`MirrorMaker 2.0`** target-as-primary) + **Schema Registry** (**`Avro`/`Protobuf` only**).
- **Change Capture:** Datastream (`Merge` vs. `blmtConfig`), BigQuery `CHANGE HISTORY` (`APPENDS`/`CHANGES`), Firestore/Spanner/Bigtable Change Streams, and Storage Write API.

<!-- Speaker note: Highlight that Pub/Sub Import Topics eliminate self-managed bridge VMs for pulling streams from AWS, Azure, and Confluent Cloud. -->

---

## Slide 4 — Break-It `#9`: Streaming CDC & `1 GBps` Beam YAML Tuning (`05.2`)

| Failure Mode | Root Cause | Production Fix |
| :--- | :--- | :--- |
| **1. `~39 KB` Small-File Storm** | Dataflow `Managed.ICEBERG` / Beam YAML left at `autosharding=true` under high parallelism | Set **`autosharding=false`** + explicit **`bucket(id, 64)`** (`~800 KB`+ chunks in `1 GBps` benchmark) + wider `triggering_frequency_seconds` |
| **2. Datastream `blmtConfig` Reject** | Assuming in-place PK upserts or cross-region GCS bucket | `blmtConfig` is **append-only** (dedup in Silver) and requires **same-region** GCS + BigQuery (`us-central1`) |
| **3. Kafka Sink Batch Failure** | Single event exceeds **`10 MiB`** Storage Write API `AppendRows` cap | Offload oversized payloads to GCS (Claim-Check pattern) + attach Dead-Letter Topic |

- **Declarative Execution:** Run `05.2/beam_pipeline.yaml` via `gcloud dataflow yaml run` with zero Java compilation.

<!-- Speaker note: Contrast 39 KB uncompacted fragments vs. 800 KB bucketed streaming files plus background 256 MB Iceberg auto-compaction. -->

---

## Slide 5 — Operational Zero-ETL & Gold Serving Accelerators (`05.3`–`05.4`)

```mermaid
flowchart LR
    OLTP["AlloyDB · Cloud SQL<br/>Spanner Data Boost · Bigtable"] -->|"EXTERNAL_QUERY"| BQ["BigQuery Lakehouse<br/>Continuous Queries"]
    BQ -->|"Reverse ETL"| Sink["Pub/Sub · Bigtable · Feature Store"]
    BQ --> MV["Smart-Tuned MVs &<br/>Cross-Cloud MV Replicas"]
    MV --> BI["BI Engine · LookML · MetricFlow<br/>GEOGRAPHY · JSON SEARCH INDEX"]
```

- **Zero-ETL Guardrail:** Always route `EXTERNAL_QUERY` to **Spanner Data Boost** or OLTP read replicas so analytical joins never starve live transactions.
- **Gold Serving Stack:** **Materialized Views** (Smart Tuning + `max_staleness`), **Cross-Cloud MV Replicas** (local `us-central1` cache for hot S3/Iceberg reads), **BI Engine** (regional in-memory cache), **S2-clustered `GEOGRAPHY`** (`geo_us_boundaries`), and **`JSON` `SEARCH INDEX`** (`LOG_ANALYZER`).

<!-- Speaker note: Remind participants that BigQuery Continuous Queries enable second-latency SQL event processing and AI scoring without standing up separate streaming clusters. -->

---

## Slide 6 — Orchestration Selector & Dataform 3.0 (`06.1` · Break-It `#10`)

| Control Plane | Idle Cost | Best For |
| :--- | :---: | :--- |
| **Dataform core 3.0** | `USD 0` | SQLX Silver/Gold over BigQuery Native & Iceberg (`defaultIcebergConfig`) |
| **BQ Studio Native Pipelines** | `USD 0` | Visual DAGs combining SQL, notebooks, Data Prep + Data Engineering Agent |
| **Orchestration Pipelines YAML** | Target runner | Declarative `pipeline.yaml` (`dataprocServerless`, `bigquery`, `dataform`, `dbt`) |
| **Cloud Composer 3** | Managed env | Complex multi-cloud Airflow `2.11.1` / `3.x` DAGs + sensors + backfills |
| **Eventarc + Cloud Workflows** | `USD 0` | Reactive GCS / Metadata Change Feed micro-ETL (`Cloud Run Jobs`) |

- **Break-It `#10` (Silent Bad Gold Data):** Failing Dataform assertions do **not** block downstream tables by default! Set **`dependOnDependencyAssertions: true`** (plus `uniqueKey` + `updatePartitionFilter` + `onSchemaChange` on incremental models).

<!-- Speaker note: Walk through 06.1/dataform/workflow_settings.yaml showing defaultIcebergConfig and assert_orders_valid.sqlx gating downstream Gold builds. -->

---

## Slide 7 — Cloud Composer 3, Pipelines YAML & Remote MCP (`06.2`–`06.3`)

- **Cloud Composer 3 (Gen 3 Tenant Architecture):**
  - Managed tenant control plane (zero user-managed GKE clusters or VPC peering).
  - Supports **Airflow `2.11.1`** (default) and **Airflow `3.x`** (**DAG versioning** + **zero direct worker access to Airflow metadata DB** via Task Execution API).
  - Use **deferrable operators** (`DataprocCreateBatchOperator(..., deferrable=True)`, `BigQueryCreateTableOperator` with `biglakeConfiguration`, `Dataform*`) so waiting tasks release worker slots.
  - **Managed Airflow Agent & Remote MCP:** `https://composer.{region}.rep.googleapis.com/mcp` accelerates failed-DAG triage.
- **Orchestration Pipelines YAML (`06.3`):** Autogenerates Airflow 2/3 DAGs with `dev`/`staging`/`prod` CI/CD bundles — ideal for **hybrid Spark -> Dataform** handoffs (heavy PySpark into Silver, SQLX into Gold).

<!-- Speaker note: Note enable_composer3 = false in infra/variables.tf so participants avoid ~USD 320/mo baseline idle spend unless running Module 06 live. -->

---

## Slide 8 — Eventarc, Workflows & Keyless CI/CD (`06.4` · Break-It `#11`)

```mermaid
flowchart LR
    In["GCS bronze/incoming/"] --> EA["Eventarc Prefix Filter"]
    EA --> WF["Cloud Workflows<br/>Idempotency Key"]
    WF --> Job["Cloud Run Job<br/>@sha256 Digest + SLSA L3"]
    Job --> Out["GCS silver/curated/"]
```

- **Break-It `#11` (Infinite Eventarc Recursion):** Triggering on bucket-wide `object.v1.finalized` while writing Silver files into the same bucket creates an exponential billing loop!
  - **Fix:** Strict input prefix filter (`bronze/incoming/`) + deterministic `bucket+object+generation` idempotency check + retry ceiling.
- **Keyless Supply-Chain CI/CD:** GitHub/GitLab OIDC via **WIF** -> Cloud Build (zero static SA keys) -> `bq_dry_run.py` + `pytest` + `ruff` -> regional Artifact Registry -> **SLSA Level 3 & Binary Authorization** (scoped accurately to **containerized** Cloud Run Jobs / GKE / Studio workloads).

<!-- Speaker note: Clarify that Binary Authorization & SLSA Level 3 protect container images, whereas SQLX and DAG code rely on Git branch protection and CI static verification. -->

---

## Slide 9 — Borderless Lakehouse: Five Pillars (`07.1`)

| Pillar | Capability |
| :--- | :--- |
| **1. BigQuery Cross-Cloud Connections *(GA)*** | Native credentialed remote access (WIF / OIDC / AWS IAM role / regional secret) |
| **2. Lakehouse Federated Catalogs** | Live metadata federation over **Apache Iceberg REST** & **Delta Sharing** (`P.C.N.T`) |
| **3. Cross-Cloud MV Replicas** | Incrementally sync hot remote Gold views into local `us-central1` storage |
| **4. Pub/Sub Cross-Cloud Import Topics** | Managed pull from Kinesis, MSK, Azure Event Hubs, and Confluent Cloud |
| **5. Cross-Cloud Interconnect (`CCI`) & Cache** | Private high-throughput interconnect (`$0.02/GiB` vs. `$0.09/GiB` internet, illustrative) + Rapid Cache |

- **AWS Glue / S3 & Break-It `#12a`:** Regional Secret Manager credentials **must match the exact region** of the Lakehouse federated catalog (`us-central1`) — cross-region secret bindings fail!

<!-- Speaker note: Highlight that Borderless Lakehouse keeps open formats first and lets teams combine zero-copy federation with selective MV Replica caching. -->

---

## Slide 10 — Bidirectional Databricks, Snowflake & Fabric (`07.2`–`07.3` · Break-It `#12b`)

- **Databricks Unity Catalog (Bidirectional):**
  - **Read Databricks from GCP:** Unity `EXTERNAL USE SCHEMA` + `uniformIcebergRestCatalog` + **Delta UniForm v3**.
  - **Read GCP from Databricks:** `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog (`bl://`, `gs://`, `bq://`).
  - **Break-It `#12b`:** `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog works **only on Databricks on Google Cloud workspaces** — AWS/Azure workspaces use Iceberg REST / Delta Sharing cross-cloud federation.
- **Snowflake Horizon / Apache Polaris:** Iceberg REST federation authenticated via OAuth 2.0 / OIDC / WIF + external-volume credential alignment.
- **Azure ADLS Gen2 / Microsoft Fabric OneLake:** Entra ID OIDC/WIF + Iceberg/UniForm/Delta Sharing interop; pair hot BI queries with `us-central1` Cross-Cloud MV Replicas.

<!-- Speaker note: Note that all four Module 07 lessons are tagged LIVE-EXTERNAL: they run real local/GCP contract validations offline and explain exact external tenant setup cleanly. -->

---

## Slide 11 — SaaS & ERP: SAP BDC, Workday & Salesforce Data 360 (`07.4` · Break-It `#12c`)

- **SAP Business Data Cloud (`SAP BDC`) — Bidirectional Zero-Copy:**
  - **Query SAP from BigQuery:** Delta Sharing federated catalog (`query-sap-data`) with zero ETL duplication.
  - **Publish GCP to SAP BDC:** `gcloud biglake data-product-sharing publish` via keyless **WIF** + directional **VPC-SC** ingress/egress (`vpc-sc-config-sap-bdc`).
  - **Break-It `#12c`:** SAP BDC zero-copy publish **fails unless** the Iceberg table defines non-nullable **`identifier-field-ids`** (primary key metadata)!
  - Pre-built ERP/CRM modeling pointer: **Google Cloud Cortex Framework**.
- **Workday Data Lake:** Cross-Cloud Connection with immediate Knowledge Catalog Policy Tags & `DataPolicy` v2 HR/finance masking.
- **Salesforce Data 360:** Zero-copy federation across **`DLO`** (Data Lake), **`DMO`** (Data Model), and **`CIO`** (Calculated Insight) objects.

<!-- Speaker note: Remind architects to verify VPC-SC perimeter creation order and required BigQuery edition prerequisites in current official docs before enforcing perimeters on cross-cloud connections. -->

---

## Slide 12 — Module `05`–`07` Takeaways & Next Steps

1. **Match engine to workload:** BigQuery SQL for petabyte analytics, Managed Spark + Lightning Engine for distributed Python/Scala, JVM-free Cloud Run Jobs for `< 10 GB` micro-ETL.
2. **Prevent streaming small files up front:** Beam YAML `autosharding=false` + `bucket(id, 64)`, respect Datastream `blmtConfig` append-only/same-region rules, and stay below Kafka's `10 MiB` `AppendRows` cap.
3. **Make orchestration fail safe:** Dataform `dependOnDependencyAssertions: true`, deferrable Composer 3 operators (Airflow 3 no-DB-access ready), Eventarc prefix filters + idempotency keys, and keyless WIF CI/CD.
4. **Build Borderless cleanly:** Co-locate federated secrets in `us-central1`, check Databricks GCP-workspace scope, and declare non-nullable `identifier-field-ids` before SAP BDC publish.
5. **Run Next:** Complete Labs `05.1`–`07.4` and model internet vs. CCI egress in **Studio Tab 3 (`http://localhost:8092`)**.

**Next Deck:** [Deck 04 — Migration, Semantics, Conversational BI, MLOps, AgentOps & AIOps](./04_migration_semantics_bi_and_ai_ops_deck.md) · *Copyright 2026 Eri Santos (`Apache-2.0`)*

<!-- Speaker note: Verify opt-in flags stay false after Module 05/06 demos unless learners have dedicated sandbox budgets. -->
