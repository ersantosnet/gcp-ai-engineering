# Lesson 06.2 — Cloud Composer 3, Airflow 3.x Readiness & Remote MCP

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**Execution Tag:** `LIVE-OPT-IN` · **Region:** `us-central1` · **Opt-In Terraform:** `enable_composer3 = true`
**Navigation:** [← Lesson 06.1](../06.1_dataform_iceberg_bq_pipelines_and_data_eng_agent/README.md) | [Module 06](../README.md) | [Lecture 06](../../lectures/06_orchestration_composer_pipelines_and_cicd.md) | [ADR 06](../../architectures/06_orchestration_eventarc_and_keyless_cicd_adr.md) | [Lesson 06.3 →](../06.3_orchestration_pipelines_yaml_dbt_and_hybrid_handoff/README.md)

---

## Overview

When a Lakehouse pipeline spans **Managed Service for Apache Spark**, **BigQuery Managed Apache Iceberg**, **Dataform Core `3.0`**, dynamic task mapping, and cross-service SLA dependencies, SQL-only orchestration is no longer enough. **Managed Service for Apache Airflow (Cloud Composer `3`)** executes programmatic Python DAGs inside a Gen 3 tenant architecture that removes cluster-networking toil, separates the DAG Processor from Schedulers, and supports both **Airflow `2.11.1`** (default) and **Airflow `3.x`** (including DAG versioning and strict worker-to-DB isolation). This lesson authors a dual-compatible production DAG ([`dag.py`](./dag.py)), audits it statically via Python AST without requiring a heavy local Airflow installation, aligns it with [`infra/modules/composer3/`](../../infra/modules/composer3/main.tf), and explores the **Managed Airflow Agent** and regional **Remote MCP endpoint** (`https://composer.{region}.rep.googleapis.com/mcp`).

> [!NOTE]
> `06.2` is a non-SQL **`LIVE-OPT-IN`** lesson. All AST audits, Airflow `3.x` readiness checks, deferrable slot-sizing calculations, and Remote MCP contract validations run offline at `\$0` without provisioning a live Composer `3` environment. Live DAG upload requires setting `enable_composer3 = true` in `infra/terraform.tfvars` (approximately `20` minutes to provision).

## 🧠 Intuition First

Imagine an air-traffic controller who refuses to hang up the phone with a flight crew for the entire four-hour trip from Iowa to Frankfurt—blocking one controller desk per airborne plane. That is how a **synchronous** Airflow operator polls a long-running Managed Spark batch or Dataform workflow: an entire Celery worker slot sits idle sleeping between HTTP status polls.

A **deferrable** operator (`deferrable=True`) submits the Managed Spark batch or BigQuery job, records the operation handle, immediately frees the heavyweight worker slot, and hands polling to Airflow's lightweight single-process `asyncio` **Triggerer**. Hundreds of waiting cloud jobs multiplex inside one Triggerer event loop while worker autoscaling shrinks to handle only active submit/callback work.

Compare synchronous versus deferrable worker occupancy in slot-minutes across $N$ concurrent jobs averaging $T_{\text{job}}$ minutes with $t_{\text{sub}}$ seconds of submission work:

$$R_{\text{slot}} = 1 - \frac{t_{\text{sub}} / 60}{T_{\text{job}}}$$

For $24$ concurrent `18`-minute Spark/Dataform jobs (`432` synchronous slot-minutes) with `12` seconds (`0.2` minutes) of worker submission overhead per job (`4.8` deferrable slot-minutes), worker slot occupancy drops by `98.89%`.

```python
jobs, avg_min, submit_sec = 24, 18.0, 12.0
sync_sm, defer_sm = jobs * avg_min, jobs * (submit_sec / 60.0)
print(f"Sync={sync_sm:.1f} vs Deferrable={defer_sm:.1f} slot-min ({(1 - defer_sm / sync_sm):.2%} freed)")
```

> **Math Intuition & Go Deeper:** Review concurrency bounds, straggler amplification, and queueing throughput in the [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Architecture: Cloud Composer 3 Hybrid Medallion DAG

```mermaid
flowchart LR
    subgraph Tenant["Cloud Composer 3 Gen 3 Tenant Project (us-central1)"]
        DP["Dedicated DAG Processor<br/>(Airflow 2.11.1 / 3.x)"]
        SCH["Scheduler + DAG Versioning"]
        WRK["Airflow Workers<br/>(No Direct DB Access in 3.1.7+)"]
        TRG["Asyncio Triggerer<br/>(deferrable=True Polling)"]
    end

    subgraph TG1["TaskGroup: bronze_to_silver_iceberg"]
        T1["BigQueryCreateTableOperator<br/>(biglakeConfiguration: PARQUET/ICEBERG)"]
        T2["DataprocCreateBatchOperator<br/>(Lightning Engine · deferrable=True)"]
        T3["BigQueryInsertJobOperator<br/>(Parity Gate · deferrable=True)"]
        T1 --> T2 --> T3
    end

    subgraph TG2["TaskGroup: silver_to_gold_dataform"]
        T4["DataformCreateCompilationResult"]
        T5["DataformCreateWorkflowInvocation<br/>(asynchronous=True)"]
        T6["DataformWorkflowInvocationStateSensor<br/>(deferrable=True)"]
        T4 --> T5 --> T6
    end

    OL["Knowledge Catalog<br/>OpenLineage Auto-Integration"]
    MCP["Composer Remote MCP<br/>composer.us-central1.rep.googleapis.com/mcp"]

    DP --> SCH --> WRK
    WRK --> T1
    T2 -.->|"Defer"| TRG
    T3 -.->|"Defer"| TRG
    T6 -.->|"Defer"| TRG
    T3 --> T4
    TG1 -.->|"OpenLineage"| OL
    TG2 -.->|"OpenLineage"| OL
    MCP -.->|"Inspect Runs & Logs"| Tenant
```

## Core Concepts & Production Controls

### 1. Gen 3 Tenant Architecture & Networking

Cloud Composer `3` moves underlying GKE cluster management into a Google-managed **tenant project**, removes the need to reserve complex secondary GKE pod/service CIDR blocks in your VPC, provides evergreen image versioning, separates the **DAG Processor** from **Schedulers** (preventing slow DAG imports from stalling task scheduling), and offers `10x` larger Airflow worker ephemeral storage compared with prior generations.

When running inside **VPC Service Controls** and **Private IP** mode (`enable_private_environment = true` in [`infra/modules/composer3/variables.tf`](../../infra/modules/composer3/variables.tf)):

- Public PyPI access is disabled by default; mirror required Python wheels into regional **Artifact Registry** repositories.
- Accessing the Composer web UI across a VPC-SC perimeter requires an ingress rule specifying `ANY_IDENTITY` (matching the official Composer VPC-SC requirement) scoped to authorized access levels and methods.
- Attach a dedicated least-privilege worker service account (`lakehouse-composer3-sa`) with zero static keys (`roles/composer.worker`, `roles/bigquery.jobUser`, `roles/bigquery.dataEditor`, `roles/biglake.viewer`, `roles/storage.objectUser`, `roles/dataplex.viewer`, `roles/datalineage.producer`).

### 2. Airflow 2.11.1 Default vs. Airflow 3.x Readiness

Cloud Composer `3` defaults to **`composer-3-airflow-2.11.1`** and offers **Airflow `3.x`** builds (`3.1.7`, `3.2.2`, `3.3.1`, with Highly Resilient environments in Preview starting in `3.1.7`). [`dag.py`](./dag.py) enforces five compatibility rules so the same file runs cleanly on both `2.11.1` and `3.x`:

| Compatibility Rule | Broken Legacy Pattern | Airflow `2.11` & `3.x`-Safe Pattern in `dag.py` |
| :--- | :--- | :--- |
| **Task SDK Imports** | Hardcoded internal Airflow 2 modules | `try: from airflow.sdk import DAG, TaskGroup` with `airflow.models.dag` fallback. |
| **Schedule Parameter** | `schedule_interval="0 6 * * *"` (removed in Airflow 3) | `schedule="0 6 * * *"` with explicit `catchup=False`. |
| **Worker DB Isolation** | `provide_session`, `airflow.settings.Session`, `sqlalchemy` | Removed completely—Airflow `3.1.7+` blocks direct worker connections to the metadata DB. |
| **Parse-Time Safety** | Module-level `Variable.get(...)` or network RPCs | Reads static `os.environ.get(...)` values injected via Terraform `software_config.env_variables`. |
| **DAG Versioning** | Mutating DAG shape mid-run breaks running tasks | Airflow `3` pins each `DagRun` to the immutable DAG version active when the run started. |

### 3. Lakehouse Operators & Automatic OpenLineage

[`dag.py`](./dag.py) chains two modular `TaskGroup` stages using official `apache-airflow-providers-google` operators:

1. **`bronze_to_silver_iceberg`:**
   - `BigQueryCreateTableOperator` provisions a BigQuery Managed Apache Iceberg table via `biglakeConfiguration` (`fileFormat: "PARQUET"`, `tableFormat: "ICEBERG"`, regional Cloud Resource Connection, and GCS `storageUri`).
   - `DataprocCreateBatchOperator(deferrable=True)` launches a Serverless **Managed Service for Apache Spark** batch with **Lightning Engine** (`spark.dataproc.engine=lightningEngine`), the regional Iceberg REST catalog (`https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`), caller billing header `x-goog-user-project`, credential vending (`X-Iceberg-Access-Delegation: vended-credentials`), and `rest.auth.type=org.apache.iceberg.gcp.auth.GoogleAuthManager`.
   - `BigQueryInsertJobOperator(deferrable=True)` executes a guarded parity gate enforcing `maximumBytesBilled = "104857600"` (`100 MiB`).
2. **`silver_to_gold_dataform`:**
   - `DataformCreateCompilationResultOperator` compiles the `main` branch of `lakehouse-medallion-repo` in `us-central1`.
   - `DataformCreateWorkflowInvocationOperator(asynchronous=True)` starts the workflow tagged `["silver", "quality_gate", "gold"]` without blocking the worker.
   - `DataformWorkflowInvocationStateSensor(deferrable=True)` delegates status polling to the Triggerer until `SUCCEEDED` (`2`) or terminal failure (`3`/`4`).

Enabling `cloud_data_lineage_integration { enabled = true }` in [`infra/modules/composer3/main.tf`](../../infra/modules/composer3/main.tf) automatically emits **OpenLineage** run events from Spark, BigQuery, and Airflow operators straight into Knowledge Catalog—zero custom lineage hooks required.

### 4. Managed Airflow Agent & Remote MCP Server

Platform teams and AIOps agents inspect environments programmatically through the regional **Cloud Composer Remote MCP Server**:

```text
https://composer.{region}.rep.googleapis.com/mcp
```

For `us-central1`, requests target `https://composer.us-central1.rep.googleapis.com/mcp` using OAuth `2.0` ADC or **IAM Agent Identity** (zero static keys) and pass `x-goog-user-project: <project-id>`. Combined with the **Managed Airflow Agent**, SREs can list environments, triage failed DAG runs, inspect task-instance logs, correlate failures with upstream Knowledge Catalog OpenLineage graphs, and audit DAG pools for Airflow `3.x` migration readiness from natural language or ADK `2.15` workflows.

## Repository Files in This Lesson

| File | Role |
| :--- | :--- |
| [`dag.py`](./dag.py) | Complete Airflow `2.11.1` / `3.x`-ready Composer `3` DAG with `TaskGroup`s, `biglakeConfiguration`, Lightning Engine Spark, deferrable operators, and `100 MiB` BigQuery cap. |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook running static AST inspection, deferrable Triggerer sizing, and Remote MCP descriptor generation offline. |
| [`demo.py`](./demo.py) | CLI script performing Python AST analysis of `dag.py` (no `apache-airflow` install required) and printing the regional MCP endpoint contract. |
| [`exercise.py`](./exercise.py) | Exercise stub: implement `audit_airflow3_readiness(dag_path)` catching worker DB imports, legacy `schedule_interval`, parse-time `Variable.get`, and non-deferrable ops. |
| [`solution.py`](./solution.py) | Complete reference Airflow `3.x` AST auditor and `compute_deferrable_slot_savings()` helper. |

## How to Run & Verify

```bash
# 1. Offline plan & local AST contract verification ($0, zero Airflow wheel needed)
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B demo.py --print-plan
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B demo.py
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B solution.py

# 2. Preview exercise TODOs (bare invocation raises NotImplementedError)
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B exercise.py --print-plan

# 3. Run Module 06 offline contract tests for Lesson 06.2
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/pytest -p no:cacheprovider ../../tests/test_orchestration_artifacts.py -k 06_2 -q
```

### Opt-In Live Deployment (Optional)

```bash
# Enable Composer 3 in infra/terraform.tfvars: enable_composer3 = true
terraform -chdir=../../infra apply -var="enable_composer3=true"
gcloud composer environments storage dags import \
  --environment=lakehouse-composer3 \
  --location=us-central1 \
  --source=dag.py
```

## Official Documentation Links

- [Cloud Composer 3 Overview](https://docs.cloud.google.com/composer/docs/composer-3/composer-overview) — Gen 3 tenant architecture, Airflow `2.11.1` & `3.x` builds, DAG versioning, and sizing.
- [Cloud Composer Remote MCP Server Reference](https://docs.cloud.google.com/composer/docs/reference/mcp) — Regional MCP server URL, IAM permissions, and operational tools.
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview) — Perimeter hardening for Private IP Composer `3`, BigQuery, and Lakehouse catalogs.
- [Lakehouse Managed Spark Support](https://docs.cloud.google.com/lakehouse/docs/spark-support) — Iceberg REST catalog properties, credential vending, and auth manager modes.
- [Knowledge Catalog Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) — OpenLineage integration from Cloud Composer `3` into Knowledge Catalog.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
