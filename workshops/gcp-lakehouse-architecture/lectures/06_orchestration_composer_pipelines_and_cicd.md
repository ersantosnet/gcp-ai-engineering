# Lecture 06 — Orchestration, Cloud Composer 3, Pipelines & Keyless CI/CD

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Companion Module:** [Module 06 (`06.1`–`06.4`)](../06_orchestration_composer_pipelines_and_cicd/README.md) · **Companion ADR:** [ADR 06](../architectures/06_orchestration_eventarc_and_keyless_cicd_adr.md) · **Lectures Hub:** [All Lectures](./README.md)

A Lakehouse architecture with clean Apache Iceberg tables and strong IAM policies still fails in production when its control plane silently promotes corrupt rows, traps worker pools in synchronous polling loops, breaks during major Airflow upgrades, or triggers runaway event storms. This chapter connects the four orchestration tiers on Google Cloud—**Dataform Core `3.0`** (plus **BigQuery Studio Native Pipelines** and the **Data Engineering Agent**), **Managed Service for Apache Airflow (Cloud Composer `3`)**, **Google Cloud Orchestration Pipelines YAML**, and **Eventarc + Cloud Workflows + Cloud Run Jobs**—under a single **keyless Cloud Build** and **SLSA Level `3`** software supply chain.

## 1. Intuition First: Four Control Planes, One State Machine

Treat Lakehouse orchestration like an urban transit network rather than a single vehicle. You do not send a freight locomotive to deliver an envelope across the street, and you do not pack `500` tons of steel into a bicycle courier bag:

1. **SQL-only ELT (`Dataform Core 3.0` / `BigQuery Studio Native Pipelines`):** The conveyor belt inside the warehouse. When data already lives in BigQuery Capacitor or BigQuery Managed Apache Iceberg in `us-central1`, compiling SQLX directly inside BigQuery eliminates external scheduler idle cost (`\$0` orchestrator overhead) and publishes assertion results automatically to the Knowledge Catalog quality scorecard.
2. **Declarative multi-engine batch (`Google Cloud Orchestration Pipelines`):** The automated timetable compiler. When a pipeline coordinates `dataprocServerless`, `bigquery`, `dbt`, and `dataform` across `dev`, `qa`, and `prod`, authoring YAML lets `gcloud` autogenerate Airflow `2` or Airflow `3` DAGs without forcing engineers to rewrite Python code on every major Airflow upgrade.
3. **Programmatic dynamic orchestration (`Cloud Composer 3`):** The central rail dispatch tower. Choose direct Python DAGs when you need complex branching, dynamic task generation, custom `TaskGroup` topologies, fine-grained sensor callbacks, or Airflow `3.x` DAG versioning.
4. **Event-driven micro-ETL (`Eventarc` + `Cloud Workflows` + `Cloud Run Jobs`):** The on-demand courier. When sporadic partner files (`< 2 GB`) land in `bronze/incoming/` or Knowledge Catalog emits a Metadata Change Feed notification, scale-to-zero containers execute `PyIceberg`, `deltalake`, or `DuckDB` in seconds without keeping a cluster warm.

### Operational Sizing Rules

Three compact formulas drive Module `06` capacity and cost decisions (see the [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md), [Hashing and Similarity Sketches](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb), and [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)):

- **Incremental partition pruning savings (`06.1`):** For retained history $H$ days and rolling lookback $w$ days, pruning drops daily scan volume by $S_{\text{saved}} = 1 - \min(w, H) / H$. At $w = 3$ and $H = 365$, daily scans shrink by `99.18%`.
- **Deferrable worker slot savings (`06.2`):** With average cloud job duration $T_{\text{job}}$ minutes and worker submit work $t_{\text{sub}}$ seconds, offloading polling to the `asyncio` Triggerer frees $R_{\text{slot}} = 1 - (t_{\text{sub}} / 60) / T_{\text{job}}$ of worker slot-minutes (`98.89%` for `18`-minute jobs with `12`-second submits).
- **Zero-copy environment multiplier (`06.3`):** Across $E$ environments (`dev`, `qa`, `prod`) with test delta fraction $\delta$, Iceberg WAP branches plus BigQuery Table Clones use $M_{\text{env}} = 1 + (E - 1) \cdot \delta$ instead of $E \times$ (`1.08x` vs. `3.00x` at $\delta = 0.04$).

```python
s_saved = 1.0 - min(3, 365) / 365
r_slot = 1.0 - (12.0 / 60.0) / 18.0
m_env = 1.0 + (3 - 1) * 0.04
print(f"Scan saved={s_saved:.2%} | Worker slots freed={r_slot:.2%} | 3-env storage={m_env:.2f}x")
```

## 2. End-to-End Orchestration & Promotion Architecture

```mermaid
flowchart TB
    subgraph Ingest["Ingestion & Governance Triggers (us-central1)"]
        GCS["GCS HNS Bucket<br/>(bronze/incoming/)"]
        MCF["Knowledge Catalog<br/>Metadata Change Feeds<br/>(Pub/Sub · Signature-Only)"]
    end

    subgraph EventPlane["Serverless Event Plane (Lesson 06.4)"]
        EA["Eventarc Trigger"]
        WF["Cloud Workflows<br/>(Prefix Guard + BQ Idempotency Ledger<br/>+ entries.get Hydration)"]
        CRJ["Cloud Run Job Micro-ETL<br/>(Writes silver/curated/)"]
    end

    subgraph BatchPlane["Scheduled & GitOps Batch Plane (Lessons 06.2 & 06.3)"]
        YAML["Orchestration Pipelines YAML<br/>(dev / qa / prod Bundles)"]
        CC3["Cloud Composer 3 Gen 3<br/>(Airflow 2.11.1 / 3.x · Triggerer<br/>+ OpenLineage + Remote MCP)"]
        SPK["Managed Service for Apache Spark<br/>(Lightning Engine · Iceberg WAP Branch)"]
        DBT["dbt (airflowWorker)<br/>(Semantic Staging & Tests)"]
    end

    subgraph SqlPlane["SQL-First ELT & Quality Plane (Lesson 06.1)"]
        DF["Dataform Core 3.0 & BQ Studio Pipelines<br/>(defaultIcebergConfig + Incremental MERGE)"]
        GATE["Blocking Assertion Valve<br/>(dependOnDependencyAssertions: true)"]
        GOLD["Gold Data Products<br/>(Capacitor + 4-Part P.C.N.T Iceberg)"]
    end

    subgraph Supply["Keyless Software Supply Chain (Lesson 06.4)"]
        WIF["Git OIDC -> Workload Identity Federation"]
        CB["Cloud Build Private Pool<br/>(SLSA Level 3 VERIFIED)"]
        BA["Binary Authorization<br/>(Cloud Run / GKE / Studio ONLY)"]
    end

    GCS --> EA --> WF --> CRJ -->|"silver/curated/"| GCS
    MCF --> EA
    YAML --> CC3
    CC3 --> SPK --> DBT --> DF
    GCS --> SPK
    DF --> GATE --> GOLD
    WIF --> CB --> BA -.->|"Attested Digest"| CRJ
    CB -.->|"YAML & SQLX Gate"| YAML
    CB -.->|"Compile Check"| DF
```

## 3. Dataform Core 3.0, BigQuery Studio Native Pipelines & Data Engineering Agent

### `workflow_settings.yaml` and Managed Apache Iceberg

Dataform Core `3.0` replaced legacy `dataform.json` with a strict YAML contract (`workflow_settings.yaml`). Three settings matter most in regulated Lakehouses:

1. **`defaultLocation: us-central1`:** Locks compiled queries to the writable regional spine so scripts never accidentally hit cross-location join failures against read-only `US` Borderless Lakehouse Public Datasets (`gs://lakehouse-public-data`).
2. **`preserveGovernanceControls: true`:** Ensures `CREATE OR REPLACE TABLE` operations generated by Dataform preserve BigQuery Policy Tags, dynamic data masking policies (`DataPolicy` v2), and Row-Level Security filters rather than stripping them during nightly runs.
3. **`defaultIcebergConfig`:** Centralizes `bucketName`, `tableFolderRoot`, and `tableFolderSubpath` for **BigQuery Managed Apache Iceberg tables** (GA), allowing SQLX models to store open Parquet + Iceberg metadata inside customer-owned Cloud Storage buckets while maintaining BigQuery query, DML, and lineage ergonomics.

### Incremental SQLX Internals

A Dataform `type: "incremental"` model handles two distinct execution modes from one file:

- **Initial or `--full-refresh` run:** Evaluates `${when(incremental(), ...)}` as an empty string, building the entire historical table unless `protected: true` forbids accidental full rebuilds of multi-petabyte tables.
- **Routine incremental run:** Evaluates the lookback predicate inside `${when(incremental(), ...)}`, compiles `uniqueKey` into an atomic `MERGE`, deduplicates incoming duplicates via `QUALIFY ROW_NUMBER() ... = 1` (preventing BigQuery duplicate-match `MERGE` errors), and injects `updatePartitionFilter` to prune scanned target data. When upstream teams add new fields, `onSchemaChange` (Preview, such as `"EXTEND"`) evolves target columns safely without manual `ALTER TABLE` intervention.

### BigQuery Studio Native Pipelines and Data Engineering Agent

BigQuery Studio layers a visual, Git-backed pipeline experience directly over Dataform primitives so analytics engineers can chain SQL steps, notebooks, and scheduled Dataform releases without managing external scheduler infrastructure. The **Data Engineering Agent (DEA)** accelerates initial pipeline drafting from plain-English requirements—proposing table schemas, incremental transformations, and data quality assertions. Treat DEA output like any junior engineer's pull request: enforce automated CI checks (mirroring [`06.1/solution.py`](../06_orchestration_composer_pipelines_and_cicd/06.1_dataform_iceberg_bq_pipelines_and_data_eng_agent/solution.py)) verifying `dataformCoreVersion` `3.x`, `preserveGovernanceControls: true`, `updatePartitionFilter`, and blocking assertions before merging to `main`.

### Break-It `#10` Forensics: Non-Blocking Dataform Assertions

By default, Dataform executes built-in `config.assertions` (`uniqueKey`, `nonNull`, `rowConditions`) and manual `type: "assertion"` SQLX queries **alongside** downstream models. When a bad batch inserts `total_usd = -45.00`, the assertion fails and logs a red status to the **Knowledge Catalog** data quality scorecard—yet any Gold table referencing only `${ref("silver_orders")}` still executes and serves corrupted metrics!

**Fix:** Always pair **both** controls on Gold models (see [`gold_daily_revenue.sqlx`](../06_orchestration_composer_pipelines_and_cicd/06.1_dataform_iceberg_bq_pipelines_and_data_eng_agent/dataform/definitions/gold_daily_revenue.sqlx)):

- `dependOnDependencyAssertions: true` (blocks on all built-in assertions attached to referenced upstream tables).
- `dependencies: ["assert_orders_valid"]` (blocks explicitly on manual `type: "assertion"` SQLX queries).

## 4. Cloud Composer 3: Gen 3 Architecture, Airflow 3.x & Remote MCP

### Gen 3 Tenant Infrastructure and VPC-SC Realities

**Cloud Composer `3`** (Managed Service for Apache Airflow Gen 3) abstracts GKE cluster management into a Google-managed tenant project. Platform teams gain evergreen runtime patches, drastically simpler VPC attachment, isolated **DAG Processor** components (preventing heavy Python imports from delaying Scheduler heartbeats), and `10x` larger worker ephemeral storage.

Inside **VPC Service Controls** with Private IP enabled (`enable_private_environment = true` in [`infra/modules/composer3/main.tf`](../infra/modules/composer3/main.tf)):

- Public PyPI egress is blocked; host custom and third-party wheels in regional **Artifact Registry** Python repositories.
- Web UI access requires `ANY_IDENTITY` in the VPC-SC ingress/egress rule, constrained via Access Context Manager access levels and explicit service methods.
- Bind `cloud_data_lineage_integration { enabled = true }` so Airflow automatically emits **OpenLineage** events into Knowledge Catalog using `roles/datalineage.producer`.

### Airflow 2.11.1 Default vs. Airflow 3.x Migration Contract

Composer `3` defaults to **`composer-3-airflow-2.11.1`** and supports **Airflow `3.x`** (`3.1.7`, `3.2.2`, `3.3.1`, with Highly Resilient environments in Preview from `3.1.7`). Airflow `3.x` introduces two architectural upgrades that reshape DAG authoring:

1. **Immutable DAG versioning:** In-flight `DagRun` instances finish on the exact DAG version active when they started, preventing mid-run topology changes from stranding tasks.
2. **Zero direct worker DB access (`3.1.7+`):** Airflow workers communicate exclusively through the Task Execution API rather than opening direct SQLAlchemy sessions to the metadata database. Any legacy DAG importing `provide_session`, `airflow.utils.session`, `airflow.settings.Session`, or raw `sqlalchemy` breaks on Airflow `3.1.7+`.

Pair that isolation with `schedule=` (replacing removed `schedule_interval=`), static environment-variable configuration (avoiding parse-time `Variable.get()` calls), and `deferrable=True` on `DataprocCreateBatchOperator`, `BigQueryInsertJobOperator`, and `DataformWorkflowInvocationStateSensor` so Airflow's `asyncio` Triggerer handles polling.

### Managed Airflow Agent and Remote MCP

Cloud Composer exposes a regional hosted **Model Context Protocol (MCP)** endpoint at `https://composer.{region}.rep.googleapis.com/mcp` (for `us-central1`: `https://composer.us-central1.rep.googleapis.com/mcp`). Authenticated via OAuth `2.0` ADC or **IAM Agent Identity** with `x-goog-user-project`, the **Managed Airflow Agent** and ADK `2.15` AIOps agents inspect environments, summarize failing DAG runs, read task-instance logs, and validate Airflow `3` readiness without granting agents raw SSH or cluster admin access.

## 5. Google Cloud Orchestration Pipelines YAML & Hybrid Medallion Handoff

Writing identical Python wrapper boilerplate across `50` teams scales poorly. **Google Cloud Orchestration Pipelines** replaces repetitive Python DAGs with a declarative YAML specification (`pyspark`, `notebook`, `sql`, `python`, and `pipeline` actions targeting `dataprocServerless`, `dataprocOnGce`, `bigquery`, `python > local`, `dbt > airflowWorker`, and `dataform` [`airflowWorker` or `dataformService`]).

- **Single supported runner, dual Airflow portability:** Currently, **Managed Service for Apache Airflow** (Gen 2 or Gen 3, Airflow `2` or `3`) is the sole runner environment. Because `gcloud` autogenerates the Airflow DAG from YAML, teams upgrade from Airflow `2.11` to Airflow `3.x` without migrating user code.
- **Automatic resource provisioning:** Declaring `resources.dataform` auto-provisions the repository binding, `releaseConfig` (`releaseCompilationResult: auto`), and `workflowConfig`.
- **Three-plane Dev/QA/Prod isolation:** In [`06.3/pipeline.yaml`](../06_orchestration_composer_pipelines_and_cicd/06.3_orchestration_pipelines_yaml_dbt_and_hybrid_handoff/pipeline.yaml), every promotion isolates (a) Apache Iceberg WAP branches (`wap_dev`, `wap_qa`, `wap_release`), (b) zero-copy BigQuery Table Clone checkpoints (`lakehouse_silver_*_clones`), and (c) Dataform `schemaSuffix` overrides (`_dev`, `_qa`, `""`) alongside isolated `dbt` targets. Always expire merged or abandoned Iceberg WAP branches so automatic Lakehouse garbage collection (`5`-day default snapshot age) is never pinned indefinitely!

## 6. Event-Driven Serverless Lakehouse & Keyless Software Supply Chain

### Eventarc, Cloud Workflows, Cloud Run Jobs & Metadata Change Feeds

For sporadic file drops and metadata-driven governance, combining **Eventarc**, **Cloud Workflows**, and **Cloud Run Jobs** achieves true scale-to-zero economics. When integrating **Knowledge Catalog Metadata Change Feeds** (`projects.locations.metadataFeeds`), engineer around four documented behaviors:

1. **Up to `10`-minute activation delay** after creating or editing a feed.
2. **Signature-only Pub/Sub payloads** (generic storage aspects excluded): call `entries.get` (`GET https://dataplex.googleapis.com/v1/{entryName}?view=FULL` with `x-goog-user-project`) on `CREATE`/`UPDATE` to retrieve full aspect content, and skip hydration on `DELETE`.
3. **At-least-once, unordered delivery:** Track idempotency keys (`mcf:<messageId>` or GCS `bucket/object#generation`) inside a parameterized ledger table before triggering side effects.
4. **Enterprise API comparison:** Route external partner APIs, rate limiting, and SaaS webhook integrations through **Apigee** or **Application Integration** upstream into Pub/Sub or GCS rather than embedding B2B integration logic inside ETL workflows.

### Break-It `#11` Forensics: Infinite Eventarc Recursion Loops

When an Eventarc trigger watches `google.cloud.storage.object.v1.finalized` across an entire shared bucket and a Cloud Run Job writes output files back into that same bucket without a prefix filter, every output file triggers a fresh execution. With fan-out $k = 2$ output files per run, just $12$ recursive hops produce $(2^{13} - 1) / (2 - 1) = 8{,}191$ runs! Prevent recursion permanently by (a) separating Bronze and Silver buckets where possible, (b) enforcing a strict input regex (`^bronze/incoming/.+\.(parquet|jsonl|csv)$`) paired with a strictly disjoint output prefix (`silver/curated/`), and (c) recording `bucket/object#generation` in an idempotency ledger prior to invoking `googleapis.run.v2.projects.locations.jobs.run`.

### Keyless Cloud Build, SLSA Level 3 & Binary Authorization Boundaries

Enterprise org policies prohibit downloadable service account JSON keys. [`06.4/cloudbuild.yaml`](../06_orchestration_composer_pipelines_and_cicd/06.4_eventarc_workflows_cloud_run_and_keyless_cicd/cloudbuild.yaml) replaces static keys with external CI OIDC -> **Workload Identity Federation (WIF)**, executes inside a **Cloud Build Private Pool** (VPC-SC compliant), sets `requestedVerifyOption: VERIFIED` to mint non-falsifiable **SLSA Level `3`** build provenance, pins immutable `@sha256:` digests from **Artifact Registry**, scans package vulnerabilities, and signs KMS-backed **Binary Authorization** attestations.

**Scope precision is non-negotiable:** Binary Authorization deploy-time admission enforcement and Continuous Validation are supported on **Cloud Run (Services and Jobs), GKE, Cloud Service Mesh, and Google Distributed Cloud**—covering this platform's Cloud Run micro-ETL jobs, GKE worker pools, and Lakehouse Architecture Studio container. They do **not** apply directly to **Managed Service for Apache Spark**, **Dataflow**, or **Cloud Composer** managed runtimes outside GKE; secure those managed engines with VPC Service Controls, Artifact Registry IAM, pinned image/wheel digests, and GitOps code review.

## 7. Mapping Across the Four Medallion Patterns

| Medallion Pattern | Primary Orchestrator | Quality-Gate Mechanism | Environment Isolation |
| :--- | :--- | :--- | :--- |
| **Pure Physical** | Cloud Composer `3` or Orchestration Pipelines | BigQuery `ERROR()` audit + Dataform blocking assertions | Separate Bronze/Silver/Gold buckets or prefixes per env |
| **Copy-on-Write (`CLONE` / WAP)** | Orchestration Pipelines YAML (`06.3`) | WAP branch audit before fast-forward to `main` | Distinct `icebergWapBranch` + zero-copy `CREATE TABLE CLONE` |
| **Logical Medallion** | Dataform Core `3.0` (`view` + `preserveGovernanceControls`) + Metadata Change Feeds | Auto-DQ scans triggered via `metadataFeeds` + `entries.get` | Dataform `schemaSuffix` + Knowledge Catalog domain aspects |
| **Hybrid Medallion** *(recommended)* | Spark (Bronze→Silver Iceberg) + Dataform/`dbt` (Silver→Gold) + Eventarc micro-ETL | Series blocking valve (`dependOnDependencyAssertions: true`) + idempotency ledger | 3-plane isolation (WAP + Table Clones + Dataform `schemaSuffix`) |

## 8. Review Questions & Worked Answers

1. **Q: Why did a Dataform run still update `gold_daily_revenue` even though `assert_orders_valid` failed and appeared red in Knowledge Catalog?**
   *A:* Dataform treats assertions as non-blocking leaf nodes by default. Setting `dependOnDependencyAssertions: true` blocks Gold on built-in `config.assertions` declared inside `silver_orders.sqlx`, and listing `dependencies: ["assert_orders_valid"]` blocks Gold on the manual SQLX assertion.
2. **Q: Your legacy Composer 2 DAG imports `provide_session` to query `TaskInstance` rows directly from the Airflow database and calls `Variable.get("bucket")` at line 12. What fails when migrating to Cloud Composer 3 with Airflow `3.1.7+`?**
   *A:* Airflow `3.1.7+` removes direct worker access to the metadata database (breaking `provide_session` / SQLAlchemy queries), and module-level `Variable.get()` forces database/API lookups on every DAG Processor parse cycle. Replace parse-time lookups with Terraform-injected `os.environ.get(...)` variables (or Jinja `{{ var.value.* }}` at runtime) and migrate any metadata inspection to the Airflow REST / Task Execution API.
3. **Q: A Knowledge Catalog Metadata Change Feed was created three minutes ago, no Pub/Sub messages have arrived yet, and your consumer expects the full aspect JSON inside `message.data`. Identify both bugs.**
   *A:* First, newly created `metadataFeeds` take up to `10` minutes to activate. Second, Metadata Change Feeds emit **signature-only payloads** (at-least-once and unordered); on `CREATE`/`UPDATE` events the consumer must call `entries.get` (`?view=FULL`) with `x-goog-user-project` to hydrate aspect content.
4. **Q: Can you claim that enabling Binary Authorization enforces SLSA Level `3` deploy-time admission on Managed Service for Apache Spark and Dataflow jobs?**
   *A:* No. Cloud Build can produce SLSA Level `3` provenance (`requestedVerifyOption: VERIFIED`) for container images, but Binary Authorization deploy-time admission enforcement covers **Cloud Run, GKE, Cloud Service Mesh, and Google Distributed Cloud**—not Managed Spark, Dataflow, or Composer managed runtimes outside GKE.

## Official Documentation References

- [Dataform Overview](https://docs.cloud.google.com/dataform/docs/overview)
- [Cloud Composer 3 Overview](https://docs.cloud.google.com/composer/docs/composer-3/composer-overview)
- [Cloud Composer Remote MCP Reference](https://docs.cloud.google.com/composer/docs/reference/mcp)
- [Google Cloud Orchestration Pipelines Overview](https://docs.cloud.google.com/orchestration-pipelines/docs/overview)
- [Knowledge Catalog Metadata Change Feeds](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview)
- [Knowledge Catalog Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows)
- [Knowledge Catalog Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage)
- [BigQuery Table Clones Introduction](https://docs.cloud.google.com/bigquery/docs/table-clones-intro)
- [Eventarc Overview](https://docs.cloud.google.com/eventarc/docs/overview)
- [Cloud Workflows Overview](https://docs.cloud.google.com/workflows/docs/overview)
- [Cloud Run Jobs](https://docs.cloud.google.com/run/docs/create-jobs)
- [Cloud Build Overview](https://docs.cloud.google.com/build/docs/overview)
- [Binary Authorization Overview](https://docs.cloud.google.com/binary-authorization/docs/overview)
- [Google Cloud Lakehouse Tables](https://docs.cloud.google.com/lakehouse/docs/lakehouse-tables)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
