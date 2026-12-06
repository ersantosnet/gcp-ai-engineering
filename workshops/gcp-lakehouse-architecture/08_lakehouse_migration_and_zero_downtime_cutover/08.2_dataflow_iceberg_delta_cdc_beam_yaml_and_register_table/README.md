# Lesson 08.2 — Dataflow Iceberg & Delta CDC, Beam YAML & `register-table` (Break-It `#13`)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-OPT-IN` · **Break-It Lab:** `#13` · **Writable Region:** `us-central1` · **Beam SDK:** `2.77.0+`
**Navigation:** [<- Prev: 08.1](../08.1_migration_assessment_sql_translator_and_parity_validation/README.md) · [Module 08 Index](../README.md) · [Interactive Notebook](./demo.ipynb) · [Beam YAML](./beam_pipeline.yaml) · [Lecture 08](../../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) · [ADR 08](../../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md) · [Next: 08.3 ->](../08.3_onprem_hadoop_hive_endpoint_sts_and_bigquery_dts/README.md)

Rewriting hundreds of terabytes of Parquet files just to change catalogs wastes compute, time, and money. This lesson climbs Google Cloud Lakehouse's zero-downtime onboarding ladder: instant metadata-only **`register-table`** adoption (`roles/biglake.admin`), declarative **Dataflow Job Builder Apache Beam YAML** ([`beam_pipeline.yaml`](./beam_pipeline.yaml)) contrasting in-place GCS **`IcebergAddFiles`** against cross-cloud **`CopyFilesToGCS`**, external Iceberg REST and Delta Lake batch imports, and continuous row-level CDC with **Apache Beam `2.77.0+`** (`Managed.ICEBERG_CDC` and `Managed.DELTA_LAKE_CDC`)—concluding with **Break-It `#13`**, where a direct `s3://` `DELTA_LAKE_CDC` config and an unapplied upstream schema change break the pipeline until properly staged and gated.

## 🧠 Intuition First

Suppose you acquire a logistics warehouse full of neatly labeled pallets. You have three very different options depending on where those pallets sit and whether trucks are still arriving:

1. **Same building, modern inventory ledger (`register-table`):** Do not move a single pallet—just hand the warehouse control plane the pointer to the existing `metadata.json` manifest.
2. **Same building, raw pallets with no ledger (`IcebergAddFiles`):** Walk the aisles, scan each Parquet pallet's footer label in parallel, and record its aisle location in a brand-new Iceberg manifest—still moving zero boxes. Only when pallets sit across town in S3 or Azure (`CopyFilesToGCS`) do you truck them into `us-central1` Cloud Storage first.
3. **Live shipping dock still mutating boxes (`ICEBERG_CDC` / `DELTA_LAKE_CDC`):** Replay only the stamped change slips (`INSERT`, `UPDATE_BEFORE`, `UPDATE_AFTER`, `DELETE`) into a `merge-on-read` target using each order's primary key (`equality_columns`). Because `DELTA_LAKE_CDC` inspects only Cloud Storage (`gs://`) batch change logs—and neither CDC connector rebuilds shelves automatically when a box changes shape—you must stage S3 Delta logs to `gs://` (data files *before* `_delta_log/` commits) and apply schema `ALTER TABLE` statements before resuming the next version batch.

> **Math Intuition & Go Deeper:** Connect CDC `merge-on-read` compaction amplification and distributed partition parallelism to [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## Learning Objectives

By completing this lesson, you will be able to:

1. Register existing GCS Apache Iceberg tables instantaneously via `gcloud biglake iceberg tables register` and REST `/register` with least-privilege scoping (`roles/biglake.admin` + `roles/storage.admin`).
2. Author and validate a **Dataflow Job Builder Apache Beam YAML** pipeline (`beam_pipeline.yaml`) distinguishing zero-copy GCS **`IcebergAddFiles`** from S3/Azure **`CopyFilesToGCS`** staging, using `GoogleAuthManager` (never 1-hour static Bearer tokens).
3. Select accurately among `import-parquet-tables`, `import-iceberg-tables`, `import-delta-lake-tables`, `Managed.ICEBERG_CDC`, and `Managed.DELTA_LAKE_CDC`.
4. Configure Beam `2.77.0+` `merge-on-read` CDC parameters (`equality_columns`, `sequence_number_column`, `change_type_column`, `change_type_map`, `poll_interval_seconds`).
5. Diagnose and remediate **Break-It `#13`**: `DELTA_LAKE_CDC` Amazon S3 rejection, streaming-mode rejection, Delta protocol / Automatic CDF exclusions, and manual pre-CDC schema-evolution drift.

## Architecture: Onboarding Ladder & Two-Hop Delta CDC

```mermaid
flowchart LR
    subgraph ZeroCopy["Zero-Copy GCS Onboarding"]
        GI["Existing GCS Iceberg<br/>(vN.metadata.json)"] --> REG["register-table<br/>(roles/biglake.admin)"]
        GP["Existing GCS Parquet"] --> ADD["Beam YAML: IcebergAddFiles<br/>(In-Place, Batch Only)"]
    end

    subgraph CrossCloud["Cross-Cloud Batch & CDC"]
        S3P["S3 / Azure Parquet"] --> COPY["Beam YAML: CopyFilesToGCS"]
        COPY --> ADD
        IRC["External Iceberg IRC"] --> ICDC["Dataflow Managed.ICEBERG_CDC<br/>(Beam 2.77+ · Batch or Streaming)"]
        S3D["Amazon S3 Delta Lake<br/>(enableChangeDataFeed=true)"] --> STS["STS Two-Hop Stage to gs://<br/>(Data Files BEFORE _delta_log)"]
        STS --> SG["Manual Schema Gate<br/>(ALTER TABLE on Drift)"]
        SG --> DCDC["Dataflow Managed.DELTA_LAKE_CDC<br/>(Beam 2.77+ · Batch Only · gs:// Only)"]
    end

    REG --> LH["us-central1 Lakehouse<br/>Iceberg REST Catalog (P.C.N.T)<br/>(GoogleAuthManager + Vended Creds)"]
    ADD --> LH
    ICDC --> LH
    DCDC --> LH
```

## Lakehouse Onboarding & CDC Comparison Matrix

| Path | Official Doc | Engine / Blueprint | Modes | Source Storage | Rewrites Parquet? | Auto Schema Evolution? |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: |
| **`register-table`** | [Register a table](https://docs.cloud.google.com/lakehouse/docs/register-table) | `gcloud biglake iceberg tables register` / REST `POST .../register` | One-shot | `gs://` Iceberg `metadata.json` | **No** | N/A (metadata pointer) |
| **Parquet Import** | [Import Parquet tables](https://docs.cloud.google.com/lakehouse/docs/import-parquet-tables) | Job Builder YAML: `CreateGlobalInput` -> `IcebergAddFiles` (+ `CopyFilesToGCS`) | **Batch only** | `gs://` (in-place), `s3://` & Azure Blob (copy first) | **No** on GCS; **Yes** copy from S3/Azure | No |
| **External Iceberg Import** | [Import Iceberg tables](https://docs.cloud.google.com/lakehouse/docs/import-iceberg-tables) | Job Builder: *From Apache Iceberg REST Catalog* (supports Calcite filter + keep/drop) | Batch & Streaming | External **IRC only** (non-IRC unsupported) | **Yes** | Initial load only |
| **Delta Lake Initial Import** | [Import Delta Lake tables](https://docs.cloud.google.com/lakehouse/docs/import-delta-lake-tables) | Job Builder: *From Delta Lake (Batch)* (`ReadFromDeltaLake` -> `WriteToIceberg`) | **Batch only** | **`gs://` only** (**S3 unsupported**) | **No** rewrite for GCS import blueprint | Creates schema for new tables; existing target must match |
| **`Managed.ICEBERG_CDC`** | [Migrate Iceberg CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-iceberg-cdc) | Beam Java `2.77.0+` (`Managed.ICEBERG_CDC` -> `merge-on-read`) | Batch & Streaming (`poll_interval_seconds` default `60`, min `1`) | GCS, external IRC, or metastore | Incremental deltas | **No** (manual target DDL first) |
| **`Managed.DELTA_LAKE_CDC`** | [Migrate Delta Lake CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-delta-lake-cdc) | Beam Java `2.77.0+` (`Managed.DELTA_LAKE_CDC` -> `merge-on-read`) | **Batch only** (scheduled) | **`gs://` only** with `delta.enableChangeDataFeed=true` (**S3 unsupported**) | Incremental CDF deltas | **No** (manual target DDL first) |

## Deep Dive: `register-table` CLI & REST Contract

```bash
# Requires roles/biglake.admin (biglake.tables.register) AND roles/storage.admin on the bucket.
gcloud biglake iceberg tables register silver_migrated_orders \
  --catalog=lakehouse_catalog \
  --namespace=medallion \
  --metadata-location="gs://${GCS_BUCKET}/medallion/silver_migrated_orders/metadata/00001-init.metadata.json"
```

Equivalent REST endpoint (single-region `us-central1`):

```text
POST https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog/v1/projects/PROJECT_ID/catalogs/CATALOG_ID/namespaces/NAMESPACE_NAME/register
Headers:
  x-goog-user-project: PROJECT_ID
  Content-Type: application/json
Body:
  {"name": "silver_migrated_orders", "metadata-location": "gs://<bucket>/medallion/silver_migrated_orders/metadata/00001-init.metadata.json"}
```

- Pass `--overwrite` only under a serialized cutover runbook so concurrent automation cannot rewind a table pointer to an older snapshot.
- Keep `metadata-location` strictly nested beneath the parent namespace prefix (`gs://{namespace_path}/.../{table_name}`), validated locally via `lakehouse_lab.catalog_ops.validate_table_rule_path()`.

## Deep Dive: Beam `2.77.0+` CDC Configuration (`ICEBERG_CDC` vs. `DELTA_LAKE_CDC`)

### `Managed.DELTA_LAKE_CDC` Required Change-Type Mapping

When running `Managed.DELTA_LAKE_CDC` on Dataflow (especially with the Portable Runner), read Delta CDF metadata columns `["_commit_version", "_change_type"]` and configure the `Managed.write(Managed.ICEBERG)` sink with `mode: "merge-on-read"`, `sequence_number_column: "_commit_version"`, `equality_columns: ["order_id"]`, and the exact four-entry `change_type_map`:

| Delta Lake CDF `_change_type` | Iceberg `merge-on-read` Action | Notes |
| :--- | :--- | :--- |
| `insert` | `INSERT` | Appends new row version tagged with `_commit_version` |
| `delete` | `DELETE` | Emits equality delete keyed by `equality_columns` |
| `update_preimage` | `UPDATE_BEFORE` | Prior row image (can be dropped when `upsert: true`) |
| `update_postimage` | `UPDATE_AFTER` | Replacement row image applied atomically at `_commit_version` |

### Authentication Standard (No Expiring 1-Hour Bearer Tokens)

Older streaming Iceberg REST samples that passed `header.Authorization: "Bearer <token>"` from `refreshAccessToken()` fail with `HTTP 401` after 60 minutes. Both [`05.2/beam_pipeline.yaml`](../../05_multi_engine_processing_streaming_and_serving/05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc/beam_pipeline.yaml) and [`08.2/beam_pipeline.yaml`](./beam_pipeline.yaml) enforce automatic token refresh via:

```yaml
rest.auth.type: "org.apache.iceberg.gcp.auth.GoogleAuthManager"
header.x-goog-user-project: "${PROJECT_ID}"
header.X-Iceberg-Access-Delegation: "vended-credentials"
```

## Break-It Lab `#13` — `DELTA_LAKE_CDC` S3 Rejection & Schema-Evolution Drift

### Failure Scenario

An engineer migrating a Databricks Delta Lake table from Amazon S3 submits a Dataflow `DELTA_LAKE_CDC` spec containing three realistic bugs:

1. `source_table: "s3://acme-legacy-lake/delta/orders"` (direct Amazon S3 path instead of a `us-central1` `gs://` staging bucket).
2. `streaming: true` (attempting continuous streaming on a batch-only connector) with `enable_change_data_feed: false` or Delta protocol `1.2.0` (`<= 1.2.1` unsupported).
3. Source schema adds `discount_usd: NUMERIC` (`version 42`) while the target Lakehouse Iceberg table still holds the `version 41` columns—neither `ICEBERG_CDC` nor `DELTA_LAKE_CDC` auto-evolves target schemas.

### Exact Remediation Protocol

1. On the source Delta table, confirm Delta protocol `> 1.2.1`, run `ALTER TABLE orders SET TBLPROPERTIES (delta.enableChangeDataFeed = true)` (do not rely on unsupported Automatic CDF or direct Unity Catalog names), and stage files to `gs://<bucket>/staging/delta/orders/` via Storage Transfer Service **copying Parquet and `_change_data/` files before `_delta_log/*.json` commits**.
2. Set `streaming: false` and schedule watermarked batch runs (`start_version` / `end_version`) via Cloud Composer 3 or Orchestration Pipelines on Apache Beam `2.77.0+`.
3. Run a pre-watermark **schema diff gate**: halt CDC before `version 42`, execute `ALTER TABLE ... ADD COLUMN IF NOT EXISTS discount_usd NUMERIC;` on the target Lakehouse table (matching `solution.sql`), verify schema parity, and resume CDC from `version 42`.

### Analytical Compaction Sizing After CDC Runs

High-churn `merge-on-read` CDC accumulates equality delete files. Check post-CDC compaction cost with **Formula `#3`** (`lakehouse_lab.medallion_model.iceberg_compaction_cost()`):

$$C_{\text{compact}} = (G_{\text{rewrite}} + G_{\text{delete}}) \cdot r_{\text{compact}} \cdot f_{\text{small}}$$

```python
from lakehouse_lab.medallion_model import iceberg_compaction_cost

mor_cost = iceberg_compaction_cost(table_size_gb=500.0, update_fraction=0.08, mode="mor")
dv_cost = iceberg_compaction_cost(table_size_gb=500.0, update_fraction=0.08, mode="v3_dv")
```

## Hands-On Lab Files & Verification

| File | Purpose |
| :--- | :--- |
| [`beam_pipeline.yaml`](./beam_pipeline.yaml) | Validated Apache Beam YAML batch blueprint covering both `IcebergAddFiles` (in-place GCS) and `CopyFilesToGCS` (S3 -> GCS staging) |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook including `tags=["raises-exception"]` Break-It `#13` reproduction + full remediation and Beam YAML inspection |
| [`demo.py`](./demo.py) | CLI validator (`--print-plan`, `--sql-dry-run`, and default offline/contract validation with explicit `LIVE-OPT-IN` prerequisite notice) |
| [`demo.sql`](./demo.sql) | Lakehouse `P.C.N.T` target table DDL, pre-CDC schema-evolution `ALTER TABLE`, and CDF watermark tracking table |
| [`exercise.py`](./exercise.py) · [`exercise.sql`](./exercise.sql) | Implement `validate_cdc_migration_spec()` catching all Break-It `#13` faults and complete the manual schema-evolution & CDC watermark SQL |
| [`solution.py`](./solution.py) · [`solution.sql`](./solution.sql) | Complete reference validator and SQL remediation |

```bash
# Offline plan + Beam YAML + SQL guardrail check ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.2_dataflow_iceberg_delta_cdc_beam_yaml_and_register_table/demo.py --print-plan

# Offline Beam YAML test suite validating BOTH 05.2 and 08.2 pipelines
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/pytest -p no:cacheprovider \
  workshops/gcp-lakehouse-architecture/tests/test_beam_yaml_artifacts.py -q
```

## Official Documentation References

- [Register an existing Apache Iceberg table in Lakehouse](https://docs.cloud.google.com/lakehouse/docs/register-table)
- [Import Apache Parquet files into Lakehouse](https://docs.cloud.google.com/lakehouse/docs/import-parquet-tables)
- [Import external Apache Iceberg tables into Lakehouse](https://docs.cloud.google.com/lakehouse/docs/import-iceberg-tables)
- [Import Delta Lake tables into Lakehouse](https://docs.cloud.google.com/lakehouse/docs/import-delta-lake-tables)
- [Migrate Apache Iceberg tables with CDC via Dataflow](https://docs.cloud.google.com/lakehouse/docs/migrate-iceberg-cdc)
- [Migrate Delta Lake tables with CDC via Dataflow](https://docs.cloud.google.com/lakehouse/docs/migrate-delta-lake-cdc)
- [Dataflow Managed I/O for Apache Iceberg](https://docs.cloud.google.com/dataflow/docs/guides/managed-io-iceberg)
- [Save and load Dataflow Job Builder YAML pipelines](https://docs.cloud.google.com/dataflow/docs/guides/job-builder-save-load-yaml)
- [Delta Lake Change Data Feed documentation](https://docs.delta.io/delta-change-data-feed)

---

*Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.*
