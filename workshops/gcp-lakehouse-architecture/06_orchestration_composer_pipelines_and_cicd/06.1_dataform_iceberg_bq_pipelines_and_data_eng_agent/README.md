# Lesson 06.1 — Dataform Core 3.0 Iceberg, BigQuery Studio Native Pipelines & Data Engineering Agent

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**Execution Tag:** `LIVE-CORE` · **Break-It Lab:** `#10` (Non-Blocking Dataform Assertion) · **Region:** `us-central1`
**Navigation:** [Module 06](../README.md) | [Lecture 06](../../lectures/06_orchestration_composer_pipelines_and_cicd.md) | [ADR 06](../../architectures/06_orchestration_eventarc_and_keyless_cicd_adr.md) | [Lesson 06.2 →](../06.2_cloud_composer_3_airflow3_and_remote_mcp/README.md)

---

## Overview

SQL-first ELT covers most Silver-to-Gold transformations in a Google Cloud Lakehouse because BigQuery compiles queries against native Capacitor tables, BigQuery Managed Apache Iceberg tables, and 4-part `P.C.N.T` Lakehouse runtime catalog tables in the same engine. This lesson authors a complete **Dataform Core `3.0`** repository (`workflow_settings.yaml` with `defaultIcebergConfig` plus four `.sqlx` definitions), compares code-first Dataform with **BigQuery Studio Native Pipelines** and the **Data Engineering Agent**, implements partition-pruned incremental `MERGE`, and reproduces **Break-It `#10`**—a silent data-corruption bug where a failing Dataform assertion still publishes invalid rows into Gold until `dependOnDependencyAssertions: true` and explicit assertion dependencies are enabled.

## 🧠 Intuition First

Think of a Dataform DAG like a pharmaceutical bottling line with an automated lab sensor mounted beside the Silver tank. By default, when you attach an `assertion` to `silver_orders`, Dataform builds a **parallel branch**: the sensor records a red flag on the Knowledge Catalog quality scorecard, yet the pipe leading directly from `silver_orders` to `gold_daily_revenue` has no shutoff valve. Downstream dashboards still drink the bad batch.

Setting `dependOnDependencyAssertions: true` (for built-in `config.assertions`) and adding explicit manual assertions to `dependencies: ["assert_orders_valid"]` installs a **series shutoff valve** between Silver and Gold. If even one bad row appears, the assertion fails and BigQuery never runs the Gold build.

The same discipline governs incremental compute spend. Rebuilding a full multi-year Silver table every day wastes bytes scanned on unchanged history. Pairing `uniqueKey` with a rolling lookback `updatePartitionFilter` shrinks daily scan volume proportionally to the lookback window:

$$S_{\text{saved}} = 1 - \frac{\min(w, H)}{H}$$

Here $w$ is the lookback window in days (`3` days in `workflow_settings.yaml`) and $H$ is total retained history in days (`365` days). When $w = 3$ and $H = 365$, daily incremental scans prune `99.18%` of historical partitions.

```python
total_gb, history_days, lookback_days = 3650.0, 365, 3
incremental_gb = total_gb * (min(lookback_days, history_days) / history_days)
print(f"Scan drops from {total_gb:.0f} GB to {incremental_gb:.1f} GB ({(1 - incremental_gb / total_gb):.2%} saved)")
```

> **Math Intuition & Go Deeper:** Connect partition pruning and distributed aggregation overhead to the [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Architecture: Dataform Core 3.0 Medallion DAG with Shutoff Valve

```mermaid
flowchart LR
    B["bronze_events.sqlx<br/>(type: declaration -> orders_raw)"]
    S["silver_orders.sqlx<br/>(type: incremental · Managed Iceberg<br/>uniqueKey + updatePartitionFilter)"]
    CA["Built-In Config Assertions<br/>(uniqueKey · nonNull · rowConditions)"]
    MA["assert_orders_valid.sqlx<br/>(type: assertion · zero-row contract)"]
    KC["Knowledge Catalog<br/>Data Quality Scorecard"]
    G["gold_daily_revenue.sqlx<br/>(dependOnDependencyAssertions: true<br/>dependencies: assert_orders_valid)"]

    B --> S
    S --> CA
    S --> MA
    CA -->|"Auto-Publish"| KC
    MA -->|"Auto-Publish"| KC
    CA -->|"Blocking Valve"| G
    MA -->|"Blocking Valve"| G
    S -.->|"ref('silver_orders')"| G
```

## Core Concepts & Production Controls

### 1. `workflow_settings.yaml` (Dataform Core 3.0)

Dataform Core `3.0` replaced legacy `dataform.json` with `workflow_settings.yaml`. In our repository at [`dataform/workflow_settings.yaml`](./dataform/workflow_settings.yaml), six settings establish regional governance and open-format storage defaults:

| Setting | Configured Value | Production Purpose |
| :--- | :--- | :--- |
| `dataformCoreVersion` | `3.0.16` | Pins the Dataform Core `3.0` compiler so CI/CD and BigQuery Studio compile identically. |
| `defaultLocation` | `us-central1` | Co-locates compiled SQL jobs with the writable GCS HNS bucket and Lakehouse catalog (never mixes `US` public datasets). |
| `defaultDataset` / `defaultAssertionDataset` | `lakehouse_silver` / `lakehouse_assertions` | Separates assertion diagnostic views from curated Silver consumer tables. |
| `preserveGovernanceControls` | `true` | Retains existing BigQuery Policy Tags, column masking rules, and Row-Level Security across table rebuilds. |
| `defaultIcebergConfig` | `bucketName`, `tableFolderRoot: silver`, `tableFolderSubpath: dataform_iceberg` | Centralizes GCS storage paths for GA BigQuery Managed Apache Iceberg tables authored in SQLX. |
| `vars` | `env`, `bronzeDataset`, `goldDataset`, `incrementalLookbackDays` | Exposes parameterized environment overrides via Dataform `releaseConfig` `compilationOverrides`. |

### 2. Incremental SQLX & Schema Evolution

[`dataform/definitions/silver_orders.sqlx`](./dataform/definitions/silver_orders.sqlx) defines an incremental Silver model (`type: "incremental"`) backed by Apache Iceberg (`PARQUET`):

- **Conditional incremental predicate:** `${when(incremental(), ...)}` restricts the Bronze scan to the trailing `incrementalLookbackDays` (`3`) days on routine runs while scanning full history on `--full-refresh` (unless `protected: true` prevents accidental full rebuilds).
- **Idempotent upsert (`uniqueKey`):** Dataform compiles `uniqueKey: ["order_id"]` into a GoogleSQL `MERGE` statement rather than blind `INSERT` appends, while `QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_ts DESC) = 1` prevents `UPDATE/MERGE must match at most one source row` errors on duplicate Bronze batches.
- **Target pruning (`updatePartitionFilter`):** Limits the scanned portion of the target table during `MERGE`, avoiding full-table target scans on every incremental tick. (On native BigQuery tables this prunes partitions directly; on BigQuery Managed Iceberg tables pair with `CLUSTER BY order_date, region, status` for block pruning, as reflected in [`demo.sql`](./demo.sql) and [`solution.sql`](./solution.sql).)
- **Controlled drift (`onSchemaChange`):** Dataform supports `onSchemaChange` (Preview), such as `"EXTEND"`, to append newly introduced upstream Bronze columns safely instead of failing nightly pipelines.

### 3. Built-In Assertions vs. Manual SQLX Assertions

Dataform supports two assertion layers, and both publish outcomes automatically into the **Knowledge Catalog** data quality scorecard:

1. **Built-in `config.assertions`** inside `silver_orders.sqlx`: validates `uniqueKey` / `uniqueKeys`, `nonNull`, and SQL `rowConditions` with zero boilerplate.
2. **Manual SQLX assertions** (`type: "assertion"`) in [`dataform/definitions/assert_orders_valid.sqlx`](./dataform/definitions/assert_orders_valid.sqlx): arbitrary GoogleSQL returning failing rows; `0` rows passes, `>= 1` row fails and leaves a queryable diagnostic view in `lakehouse_assertions`.

### 4. BigQuery Studio Native Pipelines & Data Engineering Agent

Inside **BigQuery Studio**, teams can orchestrate SQL queries, notebooks, and Dataform-backed transformations without provisioning an external Airflow cluster:

- **BigQuery Studio Native Pipelines** compile directly on top of Dataform repository primitives (version-controlled Git workspaces, visual DAG editing, scheduled workflow configurations, and automatic lineage to Knowledge Catalog), giving analysts a low-friction canvas while platform engineers review the underlying Git artifacts.
- **Data Engineering Agent (DEA)** accepts natural-language engineering specifications (for example, *"ingest `orders_raw`, deduplicate by `order_id`, reject negative `total_usd`, and publish `gold_daily_revenue` with blocking assertions"*), proposes multi-step pipeline code and quality assertions inside BigQuery Studio, and lets engineers inspect diffs and dry-run cost estimates before committing. Always review agent-generated SQLX to confirm `dependOnDependencyAssertions: true`, `preserveGovernanceControls: true`, and `updatePartitionFilter` are present—never auto-promote unreviewed SQL to `prod`.

## Break-It Lab `#10`: Non-Blocking Dataform Assertions

### Failure Mode

Suppose a faulty upstream checkout release lands `3` records with `total_usd = -45.00` into `lakehouse_bronze.orders_raw`. You run Dataform with `silver_orders.sqlx`, `assert_orders_valid.sqlx`, and a Gold table that only calls `FROM ${ref("silver_orders")}` **without** `dependOnDependencyAssertions: true` or `dependencies: ["assert_orders_valid"]`.

1. `silver_orders` completes and stores the `3` negative orders.
2. Both `silver_orders_assertions_rowConditions` and `assert_orders_valid` execute in parallel with `gold_daily_revenue` and **FAIL**.
3. `gold_daily_revenue` **still succeeds** and publishes corrupted negative revenue to executive dashboards.

### Root Cause & Exact Fix

Dataform treats assertions as **leaf diagnostic nodes** by default unless a downstream action declares a dependency edge on them (or an invocation explicitly binds `includeDependentAssertions` with blocking dependencies). Remediate both assertion layers in [`dataform/definitions/gold_daily_revenue.sqlx`](./dataform/definitions/gold_daily_revenue.sqlx):

```javascript
config {
  type: "table",
  name: "gold_daily_revenue",
  dependOnDependencyAssertions: true,   // Blocks on silver_orders built-in config.assertions
  dependencies: ["assert_orders_valid"] // Blocks on manual SQLX assertion
}
```

In raw GoogleSQL scripts ([`solution.sql`](./solution.sql)), enforce the identical fail-closed contract using `SELECT IF(COUNT(*) > 0, ERROR(...), 'PASS')` immediately before `CREATE OR REPLACE TABLE` so the script aborts before touching Gold.

## Repository Files in This Lesson

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook walking through `workflow_settings.yaml`, SQLX parsing, Break-It `#10` (`raises-exception` cell), and optional live `\$0` BigQuery dry-run. |
| [`demo.py`](./demo.py) | CLI script validating Dataform assets, demonstrating Break-It `#10`, and running a guarded BigQuery dry-run (`--print-plan` works offline at `\$0`). |
| [`exercise.py`](./exercise.py) / [`exercise.sql`](./exercise.sql) | Hands-on stubs: implement `audit_dataform_quality_gates()` and complete the incremental partition-pruned `MERGE` + blocking assertion SQL. |
| [`solution.py`](./solution.py) / [`solution.sql`](./solution.sql) | Reference auditor, incremental scan-savings helper, and complete regional GoogleSQL pipeline including `P.C.N.T` Gold parity check. |
| [`dataform/workflow_settings.yaml`](./dataform/workflow_settings.yaml) | Dataform Core `3.0` config with `defaultIcebergConfig` and `preserveGovernanceControls: true`. |
| [`dataform/definitions/*.sqlx`](./dataform/definitions/silver_orders.sqlx) | Full 4-node DAG (`bronze_events.sqlx`, `silver_orders.sqlx`, `assert_orders_valid.sqlx`, `gold_daily_revenue.sqlx`). |

## How to Run & Verify

```bash
# 1. Offline plan and static SQL guardrail verification ($0, zero credentials required)
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B demo.py --print-plan
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B solution.py --print-plan

# 2. Confirm the exercise stub raises NotImplementedError until you implement it
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B exercise.py --print-plan

# 3. Free live BigQuery SQL dry-run (requires GOOGLE_CLOUD_PROJECT + ADC)
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B demo.py --sql-dry-run

# 4. Run the Module 06 offline contract test suite
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/pytest -p no:cacheprovider ../../tests/test_orchestration_artifacts.py -k 06_1 -q
```

## Official Documentation Links

- [Dataform Overview](https://docs.cloud.google.com/dataform/docs/overview) — Core `3.0` repositories, `workflow_settings.yaml`, SQLX tables, incremental runs, and release configs.
- [Knowledge Catalog Auto Data Quality Overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview) — Unified data quality scorecards receiving published assertion outcomes.
- [Knowledge Catalog Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) — Automatic column- and table-level lineage for BigQuery and Dataform executions.
- [Google Cloud Lakehouse Tables](https://docs.cloud.google.com/lakehouse/docs/lakehouse-tables) — BigQuery Managed Apache Iceberg table architecture on Cloud Storage.
- [Lakehouse Table Options](https://docs.cloud.google.com/lakehouse/docs/table-options) — Compaction, garbage collection, and Iceberg table configuration properties.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
