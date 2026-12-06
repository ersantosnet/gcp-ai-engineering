# Cheatsheet 06 — Orchestration, Dataform, Composer 3, Eventarc & Keyless CI/CD Guide

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Scope:** Module `06` (`06.1`–`06.4`) · **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 06](../lectures/06_orchestration_composer_pipelines_and_cicd.md) | [ADR 06](../architectures/06_orchestration_eventarc_and_keyless_cicd_adr.md) | [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md)

Decision matrix and copy-ready patterns for choosing and combining **Dataform core 3.0**, **BigQuery Studio Native Pipelines**, **Managed Service for Apache Airflow / Cloud Composer 3**, **Google Cloud Orchestration Pipelines YAML**, **Eventarc + Cloud Workflows + Cloud Run Jobs**, and **keyless Cloud Build SLSA Level 3 CI/CD**.

## 1. Orchestration Control-Plane Selector

Select the simplest serverless orchestrator that handles your engine boundary and dependency graph. Avoid provisioning an always-on Composer 3 environment solely for SQL-only DAGs.

| Orchestrator | Idle Cost Baseline | Engine Scope | Primary Authoring Format | Best-Fit Workload |
| :--- | :--- | :--- | :--- | :--- |
| **Dataform core 3.0** | `$0` (pay only BigQuery SQL slots/bytes) | BigQuery Native & BigQuery Tables for Apache Iceberg | SQLX + `workflow_settings.yaml` | In-warehouse Silver/Gold transformations, assertions, incremental tables, Git PR previews |
| **BigQuery Studio Native Pipelines** | `$0` (serverless scheduling) | SQL, Python notebooks, Data Prep, Dataform workflows | Visual DAG + Data Engineering Agent | Analyst-accessible pipelines and unified notebook-to-SQL scheduling inside BigQuery Studio |
| **Orchestration Pipelines YAML** | Uses target serverless runner / Composer 3 | `dataprocServerless`, `bigquery`, `dataform`, `dbt` | Declarative `pipeline.yaml` (autogenerates Airflow 2/3 DAGs) | Standardized multi-engine CI/CD bundles (`dev`/`staging`/`prod`) without hand-written Python DAG boilerplate |
| **Cloud Composer 3** *(Managed Service for Apache Airflow)* | Always-on managed env (`~USD 320/mo` illustrative small baseline) | Cross-cloud, Spark, Dataflow, Dataform, dbt, ML, REST/SaaS | Python Airflow `2.11.1` (default) or Airflow `3.x` DAGs | Complex enterprise DAGs needing sensors, dynamic task mapping, retries, backfills, and SLA tracking |
| **Eventarc + Cloud Workflows + Cloud Run Jobs** | `$0` idle (pay per event/step/second) | GCS arrivals, Metadata Change Feeds, JVM-free micro-ETL, REST APIs | Declarative `workflow.yaml` + container jobs | Reactive, low-latency event-driven ingestion and governance automation (`< 10 GB` files, metadata triggers) |

## 2. Dataform Core 3.0 & Iceberg Configuration (`06.1`)

Use `workflow_settings.yaml` (replacing deprecated `dataform.json`) with **`defaultIcebergConfig`** to standardize BigQuery-managed Iceberg tables on your `us-central1` bucket and connection.

```yaml
defaultProject: my-project-id
defaultLocation: us-central1
defaultDataset: lakehouse_silver
defaultAssertionDataset: lakehouse_assertions
dataformCoreVersion: 3.0.0
defaultIcebergConfig:
  connection: my-project-id.us-central1.lakehouse_conn
  bucketName: my-project-id-lakehouse-ws
```

### Incremental SQLX & Blocking Assertions (Break-It `#10`)

- **Incremental guards:** Always declare `uniqueKey`, `updatePartitionFilter` (prevents full-table `MERGE` scans!), and explicit `onSchemaChange` behavior.
- **Break-It `#10` (Non-Blocking Assertions):** By default, a failing Dataform `assertion` logs an error while downstream `gold_*` tables **still build on bad data** unless downstream tables explicitly depend on it!
- **Fix:** Set **`dependOnDependencyAssertions: true`** inside downstream SQLX `config { ... }` blocks (or list the assertion name directly inside `dependencies: [...]`).

```sql
config {
  type: "incremental",
  schema: "lakehouse_gold",
  uniqueKey: ["order_id"],
  dependOnDependencyAssertions: true,
  bigquery: {
    partitionBy: "order_date",
    clusterBy: ["region_code", "customer_id"],
    updatePartitionFilter: "order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 3 DAY)"
  },
  dependencies: ["silver_orders"]
}
```

## 3. Cloud Composer 3, Airflow 3.x & Remote MCP (`06.2`)

| Feature | Composer 3 Architecture Detail | Operational Best Practice |
| :--- | :--- | :--- |
| **Gen 3 Tenant Architecture** | Google-managed tenant control plane hides GKE cluster and VPC peering management. | Keep `enable_composer3 = false` in dev Terraform until orchestration labs run. |
| **Airflow `2.11.1` vs. `3.x`** | `composer-3-airflow-2.11.1` is default; Airflow `3.x` introduces **DAG versioning**, asset-aware scheduling, and **zero direct worker access to the Airflow metadata DB** (workers talk exclusively via Task Execution API). | Remove any direct SQLAlchemy `Session` calls inside Airflow task Python code before upgrading to Airflow `3.x`. |
| **Deferrable Operators** | `DataprocCreateBatchOperator(..., deferrable=True)`, `BigQueryCreateTableOperator` (with `biglakeConfiguration`), `DataformCreateWorkflowInvocationOperator(..., asynchronous=False)` | Enable `deferrable=True` on long-running Spark/BigQuery/Dataflow sensors so worker slots release to the lightweight Triggerer. |
| **Private IP & VPC-SC** | `composer3_enable_private_environment = true` | Pair with Cloud NAT / Secure Web Proxy for approved PyPI egress; verify Private Service Connect and scoped ingress rules. |
| **Managed Airflow Agent & Remote MCP** | Regional endpoint: `https://composer.{region}.rep.googleapis.com/mcp` | Requires `roles/mcp.toolUser` + least-privilege Composer viewer/user roles; accelerates failed-DAG triage and AIOps root-cause inspection without manual log hunting. |

## 4. Orchestration Pipelines YAML & Hybrid Handoff (`06.3`)

- **Supported action types:** `dataprocServerless` (Managed Spark + Lightning Engine), `bigquery` (SQL), `dataform` (compiled SQLX workflow invocation), and `dbt` (project run/test).
- **Hybrid Spark -> Dataform pattern:** Run Managed Spark (`dataprocServerless`) only for heavy unstructured parsing, complex PySpark UDFs, or Delta/Iceberg compaction into Silver, then immediately hand off to `dataform` for declarative SQL Gold aggregations and blocking assertions.
- **Environment promotion:** Keep one `pipeline.yaml` template and override project, region (`us-central1`), bucket, dataset, and catalog via environment-specific bundle variables (`dev`, `staging`, `prod`) validated in CI before deployment.

## 5. Eventarc, Cloud Workflows, Cloud Run Jobs & Keyless CI/CD (`06.4`)

### Event-Driven Micro-ETL & Break-It `#11` (Recursion Loop)

```mermaid
flowchart LR
    GCS["GCS Object Finalize<br/>prefix: bronze/incoming/"] --> EA["Eventarc Trigger<br/>Attribute Prefix Filter"]
    EA --> WF["Cloud Workflows<br/>Idempotency Check"]
    WF --> CRJ["Cloud Run Job<br/>PyIceberg / DuckDB"]
    CRJ --> SLV["GCS Managed Folder<br/>prefix: silver/curated/"]
```

- **Break-It `#11` (Infinite Eventarc Recursion):** Subscribing Eventarc to `google.cloud.storage.object.v1.finalized` on the **entire bucket** while the Cloud Run Job writes Silver Parquet outputs back to the **same bucket** causes an exponential self-triggering billing storm!
- **Three-Layer Fix:**
  1. Filter triggers strictly by input prefix (`bronze/incoming/`) or route outputs to a separate bucket/folder outside the trigger predicate.
  2. Enforce a deterministic **idempotency key** (`bucket + object + generation`) in a workflow ledger before invoking the Cloud Run Job (mandatory because Eventarc and Knowledge Catalog Metadata Change Feeds provide **at-least-once** delivery).
  3. Set explicit retry ceilings, Cloud Run Job `maxRetries`, and Pub/Sub budget circuit breakers.

### Keyless CI/CD, Binary Authorization & SLSA Level 3 Scope

| Control | Implementation | Exact Scope Boundary |
| :--- | :--- | :--- |
| **Keyless Auth (`WIF`)** | Workload Identity Federation from GitHub Actions / GitLab into a dedicated least-privilege Cloud Build service account | Zero exported service account JSON keys in CI secrets. |
| **SQL & YAML Static Gates** | `bq_dry_run.py` (`$0`), `dataform compile`, `ruff`, `pytest`, `terraform fmt -check && validate` | Fails PR before any live cloud mutation runs. |
| **Artifact Registry + Vulnerability Scan** | Regional `us-central1-docker.pkg.dev` container repository with automated OS/package CVE scanning | Stores immutable digest-pinned (`@sha256:...`) container images. |
| **SLSA Level 3 & Binary Authorization** | Cloud Build generates signed non-falsifiable SLSA Level 3 provenance attestations verified at admission time | Applies strictly to **containerized workloads** (Cloud Run Jobs micro-ETL, GKE custom Spark/Trino workers, and Lakehouse Studio containers) — SQLX/DAG source files rely on Git branch protection, signed commits, and CI policy gates. |

## Official Documentation

- [Dataform Overview](https://docs.cloud.google.com/dataform/docs/overview)
- [Cloud Composer 3 Overview](https://docs.cloud.google.com/composer/docs/composer-3/composer-overview) · [Cloud Composer Remote MCP](https://docs.cloud.google.com/composer/docs/reference/mcp)
- [Google Cloud Orchestration Pipelines Overview](https://docs.cloud.google.com/orchestration-pipelines/docs/overview)
- [Knowledge Catalog Metadata Change Feeds](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview)
- [Managed Spark MCP Guide](https://docs.cloud.google.com/managed-spark/docs/guides/use-dataproc-mcp)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
