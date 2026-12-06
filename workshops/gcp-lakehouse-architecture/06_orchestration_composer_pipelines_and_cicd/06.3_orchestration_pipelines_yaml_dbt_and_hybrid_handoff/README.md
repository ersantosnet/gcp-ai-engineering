# Lesson 06.3 — Orchestration Pipelines YAML, dbt & Hybrid Medallion Handoff

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**Execution Tag:** `LIVE-OPT-IN` · **Region:** `us-central1` · **Runner:** Managed Service for Apache Airflow (Gen 2 / Gen 3)
**Navigation:** [← Lesson 06.2](../06.2_cloud_composer_3_airflow3_and_remote_mcp/README.md) | [Module 06](../README.md) | [Lecture 06](../../lectures/06_orchestration_composer_pipelines_and_cicd.md) | [ADR 06](../../architectures/06_orchestration_eventarc_and_keyless_cicd_adr.md) | [Lesson 06.4 →](../06.4_eventarc_workflows_cloud_run_and_keyless_cicd/README.md)

---

## Overview

Maintaining hundreds of hand-written Python Airflow DAGs creates recurring migration toil across major Airflow releases and invites copy-paste drift between `dev`, `qa`, and `prod`. **Google Cloud Orchestration Pipelines** solves this with a **declarative YAML DSL** and `gcloud` deployment workflow that autogenerates portable Airflow `2` and Airflow `3` DAGs on a **Managed Airflow runner environment**, provisions backing resources (including Dataform repositories, release configs with `releaseCompilationResult: auto`, and workflow configs), and promotes versioned pipeline bundles through GitOps CI/CD. This lesson authors a complete multi-engine [`pipeline.yaml`](./pipeline.yaml) combining `dataprocServerless`, `bigquery`, `dbt` (`airflowWorker`), and `dataform` (`dataformService`), and implements a zero-copy **Dev/QA/Prod Hybrid Medallion promotion handoff** using Apache Iceberg **Write-Audit-Publish (WAP)** branches, BigQuery **Table Clones**, and Dataform **schema overrides**.

> [!NOTE]
> `06.3` is a non-SQL **`LIVE-OPT-IN`** lesson. YAML validation, topological cycle detection, and multi-environment `${env.*}` bundle rendering execute offline at `\$0`. Live deployment requires a Managed Service for Apache Airflow runner environment (`enable_composer3 = true` in `infra/terraform.tfvars`).

## 🧠 Intuition First

Think of a hand-written Python DAG like assembling furniture without numbered blueprints—every major Airflow upgrade forces you to inspect every screw in every file. **Orchestration Pipelines YAML** acts like a compiler front end: you declare **what** actions run (`dataprocServerless`, `bigquery`, `dbt`, `dataform`), **which** upstream actions must finish first (`dependsOn`), and **how** `dev`, `qa`, and `prod` differ (`environments`). The platform generates the Airflow `2` or Airflow `3` Python DAG at deploy time, so upgrading the runner requires zero DAG rewrites.

Equally critical is how you test changes in `dev` and `qa` without copying terabytes of production tables. Physical environment cloning multiplies storage spend linearly by the number of environments $E$. Pairing **Apache Iceberg WAP branches** with **BigQuery zero-copy Table Clones** stores only the mutated delta fraction $\delta$ per non-production environment:

$$M_{\text{env}} = 1 + (E - 1) \cdot \delta$$

With $E = 3$ environments (`dev`, `qa`, `prod`) and a `4%` daily schema/row test delta ($\delta = 0.04$), zero-copy clones consume $1.08\times$ base storage instead of $3.00\times$—cutting non-production storage spend by `64%`.

```python
base_tb, envs, delta = 50.0, 3, 0.04
physical_tb = base_tb * envs
cow_tb = base_tb * (1.0 + (envs - 1) * delta)
print(f"Physical={physical_tb:.1f} TB vs Zero-Copy WAP/Clone={cow_tb:.1f} TB ({(1 - cow_tb / physical_tb):.0%} saved)")
```

> **Math Intuition & Go Deeper:** Explore parallel dependency graphs and storage amplification models in the [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Architecture: Declarative Multi-Engine Hybrid Promotion

```mermaid
flowchart LR
    YAML["pipeline.yaml<br/>(dev / qa / prod Matrix)"]
    GEN["gcloud Bundle Deploy<br/>(Autogenerates Airflow 2/3 DAG)"]
    S1["1. dataprocServerless<br/>(PySpark + Lightning Engine<br/>Iceberg WAP Branch)"]
    S2["2. bigquery<br/>(Zero-Copy CREATE TABLE CLONE<br/>Pre-Promotion Checkpoint)"]
    S3["3. bigquery<br/>(Fail-Closed Silver WAP Audit<br/>ERROR() on Invalid Rows)"]
    S4["4. dbt (airflowWorker)<br/>(Semantic Staging Build & Tests)"]
    S5["5. dataform (dataformService)<br/>(releaseCompilationResult: auto<br/>schemaSuffix + Blocking Assertions)"]

    YAML --> GEN --> S1 --> S2 --> S3 --> S4 --> S5
```

## Core Concepts & Production Controls

### 1. Supported Action Types & Runner Portability

Google Cloud Orchestration Pipelines supports five declarative action types (`pyspark`, `notebook`, `sql`, `python`, and `pipeline`) spanning heterogeneous Google Cloud execution engines:

| Engine Target | Execution Mode in `pipeline.yaml` | Primary Lakehouse Responsibility |
| :--- | :--- | :--- |
| `dataprocServerless` | Serverless batch (Lightning Engine) | Heavy PySpark Bronze-to-Silver curation, unstructured parsing, and Iceberg WAP branch commits. |
| `dataprocOnGce` *(comparison option)* | Ephemeral or existing cluster | Specialized legacy Spark workloads requiring custom cluster lifecycle policies (prefer `dataprocServerless` by default). |
| `bigquery` | Regional GoogleSQL job (`us-central1`) | Zero-copy `CREATE TABLE CLONE` checkpoints, fast parity assertions, and warehouse merges. |
| `dbt` | `airflowWorker` | Existing `dbt` SQL models, semantic MetricFlow staging tables, and `dbt build` contract tests. |
| `dataform` | `dataformService` (or `airflowWorker`) | Managed SQLX Gold promotion with `releaseCompilationResult: auto`, blocking assertions, and Knowledge Catalog quality scorecards. |
| `python` | `local` (runner worker) | Lightweight control-plane checks or REST metadata notifications. |

Currently, **Managed Service for Apache Airflow** (Composer Gen 2 or Gen 3, running Airflow `2` or Airflow `3`) is the supported runner environment. Because deployment autogenerates the underlying DAG code, teams migrate runners from `composer-3-airflow-2.11.1` to `composer-3-airflow-3.x` simply by redeploying the same YAML bundle—eliminating manual Python refactoring.

### 2. Automatic Resource Provisioning (`resources:`)

Instead of wiring Dataform compilation IDs manually through XCom expressions (as required in raw Python DAGs in Lesson `06.2`), [`pipeline.yaml`](./pipeline.yaml) declares managed resources directly inside the `resources.dataform` block:

- `repository`: `lakehouse-medallion-repo`
- `releaseConfig`: tracks `gitCommitish: main`, sets `releaseCompilationResult: auto` so fresh commits compile automatically without manual release API calls, and injects `schemaSuffix: "${env.dataformSchemaSuffix}"`.
- `workflowConfig`: scopes execution to `includedTags: ["silver", "quality_gate", "gold"]` with `transitiveDependenciesIncluded: true`.

### 3. Dev / QA / Prod Hybrid Medallion Promotion Handoff

Promoting a multi-engine Lakehouse release safely requires isolating **three distinct state planes** simultaneously so `dev` and `qa` engineers never overwrite `prod` Silver or Gold assets:

| State Plane | `dev` Isolation | `qa` Isolation | `prod` Isolation | Rollback Mechanism |
| :--- | :--- | :--- | :--- | :--- |
| **Apache Iceberg Catalog** | `icebergWapBranch: wap_dev` | `icebergWapBranch: wap_qa` | `icebergWapBranch: wap_release` | Drop unpromoted WAP branch; `main` pointer remains untouched (note: remember to expire old WAP branches so automatic Iceberg GC can reclaim data files). |
| **BigQuery Native Storage** | `lakehouse_silver_dev_clones` | `lakehouse_silver_qa_clones` | `lakehouse_silver_prod_clones` | Restore instantly via zero-copy `CREATE OR REPLACE TABLE ... CLONE` from pre-promotion checkpoint. |
| **Dataform SQLX Targets** | `schemaSuffix: "_dev"` | `schemaSuffix: "_qa"` | `schemaSuffix: ""` | Pin `releaseConfig` to prior verified Git commit SHA and re-invoke workflow. |
| **dbt Semantic Layer** | `dbtTarget: dev` | `dbtTarget: qa` | `dbtTarget: prod` | Separate profile dataset per target; `dbt build` fails fast on schema/test violations. |

Notice the isolation invariants enforced programmatically in [`solution.py`](./solution.py) and [`tests/test_orchestration_artifacts.py`](../../tests/test_orchestration_artifacts.py):

1. Every environment MUST declare a **unique** `icebergWapBranch` and `bqCloneDataset`.
2. Non-production environments (`dev`, `qa`) MUST specify a **non-empty** `dataformSchemaSuffix`, while `prod` MUST use `""`.
3. Zero unresolved `${env.*}` template tokens may remain after rendering a target bundle.
4. The `dependsOn` graph MUST be a strict **directed acyclic graph (DAG)** verified by Kahn's topological sort before deployment.

### 4. Coexisting `dbt` and Dataform Without Duplicating Logic

Many enterprises run both `dbt` (owned by analytics engineers maintaining semantic models or MetricFlow configs) and **Dataform Core `3.0`** (owned by BigQuery platform teams authoring Iceberg tables and native Knowledge Catalog quality scorecards). Avoid duplicating transformation logic by drawing a crisp boundary:

- Run **`dataprocServerless`** strictly for Bronze-to-Silver binary/unstructured/Spark transformations committing to Iceberg.
- Assign each Silver-to-Gold domain to **one** SQL compiler (`dbt` *or* `dataform`) and pass the handoff through a verified table contract with `BQ` audit checks (`bq_audit_silver_wap_gate`) so Knowledge Catalog OpenLineage links the full end-to-end graph across engines.

### 5. GitOps Promotion Workflow (`dev` → `qa` → `prod`)

Promoting a pipeline bundle safely combines deterministic offline validation with immutable environment targets:

1. **Pull request (`dev`):** Run `solution.py` and `pytest tests/test_orchestration_artifacts.py -k 06_3` to confirm Kahn's topological sort is acyclic, `dataformSchemaSuffix` is `_dev`, and zero unresolved `${env.*}` variables leak into action configs.
2. **Release candidate (`qa`):** Deploy the versioned YAML bundle targeting `lakehouse-composer3-qa`. Spark writes onto `wap_qa`, BigQuery creates a zero-copy checkpoint in `lakehouse_silver_qa_clones`, `dbt build --target qa` verifies semantic staging models, and Dataform compiles into `*_qa` schemas.
3. **Production promotion (`prod`):** After `qa` assertions pass, promote the exact same YAML artifact (with `dataformSchemaSuffix: ""` and `icebergWapBranch: wap_release`) onto `lakehouse-composer3`. Because the runner autogenerates the Airflow DAG, migrating `lakehouse-composer3` from Airflow `2.11.1` to Airflow `3.x` requires only redeploying the existing bundle.
4. **Post-promotion branch hygiene:** Fast-forward `main` to the audited WAP snapshot and drop expired `wap_dev`/`wap_qa` branches. Leaving stale Apache Iceberg branches or tags attached prevents automatic Lakehouse garbage collection (`5`-day default `max-snapshot-age-ms`) from reclaiming historical Parquet files.

### 6. Common Orchestration Pipelines Failure Modes

| Symptom | Root Cause | Fix |
| :--- | :--- | :--- |
| `ValueError: Cycle detected` in CI | Mutual `dependsOn` edge introduced between `dbt` and `dataform` actions | Keep strict unidirectional Medallion order (`Spark` → `BQ Clone` → `BQ Audit` → `dbt` → `Dataform`) |
| `qa` run overwrites `prod` Gold table | Empty `dataformSchemaSuffix: ""` copied into `qa` environment block | Enforce non-empty `dataformSchemaSuffix` on non-prod targets via `render_environment_bundle()` |
| Rising GCS storage bytes after tests | Unexpired `wap_dev` / `wap_qa` Iceberg branches pinning old snapshots | Run scheduled `ALTER TABLE ... DROP BRANCH` cleanup after PR merge |
| Slow `dbt` execution on shared worker | Large Python `dbt` runs contending for Composer worker CPU/RAM | Keep `dbt` strictly pushdown SQL in BigQuery (`us-central1`) and cap `maximumBytesBilled` |

## Repository Files in This Lesson

| File | Role |
| :--- | :--- |
| [`pipeline.yaml`](./pipeline.yaml) | Complete declarative Orchestration Pipelines YAML with `dev`/`qa`/`prod` matrix, Managed Airflow 2/3 runner, auto Dataform resources, and 5-step multi-engine DAG. |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook executing Kahn's topological sort, inspecting cycle rejection, and comparing zero-copy vs. physical environment cloning costs. |
| [`demo.py`](./demo.py) | CLI script parsing `pipeline.yaml`, checking acyclic order, and summarizing engines and runner portability. |
| [`exercise.py`](./exercise.py) | Exercise stub: implement `render_environment_bundle(pipeline_path, env_name)` enforcing `${env.*}` substitution and Dev/QA/Prod isolation guards. |
| [`solution.py`](./solution.py) | Complete reference renderer verifying unique WAP branches, unique clone datasets, non-empty dev/qa `schemaSuffix`, and zero leaked template placeholders. |

## How to Run & Verify

```bash
# 1. Offline plan & local YAML DAG verification ($0, zero Airflow runner required)
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B demo.py --print-plan
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B demo.py
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B solution.py

# 2. Preview exercise TODOs (bare invocation raises NotImplementedError)
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B exercise.py --print-plan

# 3. Run Module 06 offline contract tests for Lesson 06.3
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/pytest -p no:cacheprovider ../../tests/test_orchestration_artifacts.py -k 06_3 -q
```

## Official Documentation Links

- [Google Cloud Orchestration Pipelines Overview](https://docs.cloud.google.com/orchestration-pipelines/docs/overview) — Declarative YAML syntax, supported engines, versioned CI/CD bundles, and Managed Airflow runners.
- [BigQuery Table Clones Introduction](https://docs.cloud.google.com/bigquery/docs/table-clones-intro) — Zero-copy Copy-on-Write clones for fast, low-cost environment isolation and rollback.
- [Dataform Overview](https://docs.cloud.google.com/dataform/docs/overview) — Release configs, schema overrides, and `dataformService` execution.
- [Cloud Composer 3 Overview](https://docs.cloud.google.com/composer/docs/composer-3/composer-overview) — Gen 3 Managed Airflow runner environments supporting Airflow `2` and `3`.
- [Lakehouse Table Options](https://docs.cloud.google.com/lakehouse/docs/table-options) — Automatic garbage collection semantics and snapshot/branch retention considerations.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
