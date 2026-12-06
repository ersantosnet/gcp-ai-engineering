# Lesson 08.4 — Platform Cutover Blueprints & Egress vs. Cache TCO Calculator

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE` · **Writable Region:** `us-central1` · **Formula:** `#4` (Cross-Cloud Egress Break-Even)
**Navigation:** [<- Prev: 08.3](../08.3_onprem_hadoop_hive_endpoint_sts_and_bigquery_dts/README.md) · [Module 08 Index](../README.md) · [Interactive Notebook](./demo.ipynb) · [Lecture 08](../../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) · [ADR 08](../../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md)

The final mile of a Lakehouse migration is as much an operational choreography problem as a FinOps optimization problem: **which** tables justify physical migration over Borderless Lakehouse federation, **how** you cut over Databricks, AWS, Snowflake, and Microsoft Fabric (plus legacy GCE Dataproc YARN) consumers without visible downtime, and **how** you prove every promotion gate—and execute a sub-5-minute rollback if production metrics wobble. This lesson builds quantitative cutover blueprints and implements **Formula `#4`** (*Cross-Cloud Egress vs. Lakehouse Cache Hit-Rate Break-Even*) using `lakehouse_lab.medallion_model.cross_cloud_egress_breakeven()`.

## 🧠 Intuition First

Deciding whether to keep a cross-cloud table federated or copy it into Cloud Storage works like deciding whether to rent a car each time you visit a city versus leasing a local car. If you visit once a quarter—or your office shuttle (**Lakehouse cache**) covers 90% of your trips—paying per-trip egress stays far cheaper than paying monthly garage rent (**Cloud Storage Standard**) plus keeping the car updated (**incremental CDC**).

The moment repeated dashboards miss the cache and haul the same terabytes across the internet every week, per-trip egress explodes past monthly storage cost. **Formula `#4`** computes that exact tipping point: the **break-even cache hit rate** $h^{*}$. Compare your measured cache hit rate against $h^{*}$ (both over the public internet and over **Cross-Cloud Interconnect**) so every migration decision stands on arithmetic instead of guesswork—and once you decide to cut over, put every dashboard behind a stable view alias with a tagged Iceberg snapshot so flipping forward *or* rolling back is one atomic pointer change.

> **Math Intuition & Go Deeper:** Connect break-even linear optimization, sensitivity sweeps, and latency tail evaluation to [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Statistics for Evaluation](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb), and [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb).

## Learning Objectives

By completing this lesson, you will be able to:

1. Compute **Formula `#4`** (`cross_cloud_egress_breakeven`) across public internet and **Cross-Cloud Interconnect (CCI)** egress profiles to decide deterministically between `FEDERATE` and `REPLICATE`.
2. Execute end-to-end zero-downtime cutover blueprints for **Databricks**, **AWS (Glue/S3/Redshift/EMR)**, **Snowflake**, and **Microsoft Fabric / Azure**, plus map the transition path for **Legacy GCE Dataproc (YARN)**.
3. Orchestrate the four cutover phases: **Bulk Seed + CDC -> Shadow Reads & Burn-In -> Atomic Alias Flip -> Hypercare & Reverse-Sync Rollback Window**.
4. Enforce six objective, SQL-backed Go / No-Go promotion gates (parity, CDC lag, latency/cost, security, deletion reconciliation, and tagged rollback readiness).
5. Create indirection views, BigQuery table snapshots, and Iceberg pre-cutover snapshot tags enabling rapid, zero-data-loss rollbacks.

## Formula `#4`: Cross-Cloud Egress vs. Lakehouse Cache Hit-Rate Break-Even

Using the deterministic analytical model in `lakehouse_lab.medallion_model.cross_cloud_egress_breakeven()` (backed by illustrative public reference list rates in `lakehouse_lab/pricing.json`, dated `2026-11-26`—not live cloud billing telemetry):

$$C_{\text{fed}}(h) = S_{\text{month}}(1 - h) r_{\text{egress}} + 0.25 \cdot D \cdot h \cdot r_{\text{cache}}$$

$$C_{\text{rep}} = D \cdot r_{\text{gcs}} + 0.10 \cdot D \cdot r_{\text{egress}}, \qquad h^{*} = \max\left(0, \min\left(1, 1 - \frac{C_{\text{rep}}}{S_{\text{month}} \cdot r_{\text{egress}}}\right)\right)$$

Where:
- $D$: dataset size in TiB; $S_{\text{month}}$: monthly remote bytes scanned in TiB; $h \in [0, 1]$: Lakehouse cache hit rate.
- $r_{\text{egress}}$: illustrative reference rate `\$0.09/GiB` (`\$92.16/TiB`) over internet vs. `\$0.02/GiB` (`\$20.48/TiB`) over **Cross-Cloud Interconnect (CCI)**.
- $r_{\text{gcs}}$: Cloud Storage Standard `\$0.02/GiB-month` (`\$20.48/TiB-month`); $r_{\text{cache}}$: Rapid Cache `\$0.045/GiB-month` (`\$46.08/TiB-month`); replication assumes `10%` monthly incremental CDC transfer volume.

```python
from lakehouse_lab.medallion_model import cross_cloud_egress_breakeven

inet = cross_cloud_egress_breakeven(dataset_size_tb=20.0, monthly_scan_tb=120.0, cache_hit_rate=0.60, use_cci=False)
cci = cross_cloud_egress_breakeven(dataset_size_tb=20.0, monthly_scan_tb=120.0, cache_hit_rate=0.60, use_cci=True)
```

### Worked Sensitivity Table (`20 TiB` Dataset, `120 TiB/month` Scanned)

The table summarizes deterministic analytical outputs from `run_egress_sensitivity_sweep()` (illustrative public reference rates, `2026-11-26`; replicated baseline is `\$593.92/mo` over internet and `\$450.56/mo` over CCI):

| Cache Hit Rate (`h`) | Federated Internet (`USD/mo`) | Internet Strategy (`h* = 94.63%`) | Federated CCI (`USD/mo`) | CCI Strategy (`h* = 81.67%`) |
| :---: | :---: | :---: | :---: | :---: |
| `0%` | `\$11,059.20` | `REPLICATE` | `\$2,457.60` | `REPLICATE` |
| `25%` | `\$8,352.00` | `REPLICATE` | `\$1,900.80` | `REPLICATE` |
| `50%` | `\$5,644.80` | `REPLICATE` | `\$1,344.00` | `REPLICATE` |
| `70%` | `\$3,479.04` | `REPLICATE` | `\$898.56` | `REPLICATE` |
| `85%` | `\$1,854.72` | `REPLICATE` | `\$564.48` | `REPLICATE` |
| `95%` | `\$771.84` | `REPLICATE` | `\$341.76` | `FEDERATE` |

> [!NOTE]
> Notice why checking the exact cost term $C_{\text{fed}}(h)$ alongside $h^{*}$ matters at `95%` over internet: the closed-form $h^{*}$ compares gross egress against $C_{\text{rep}}$, while `recommended_strategy` also adds the `0.25 * D * h * r_cache` hot-cache footprint (`\$218.88/mo` at `h = 0.95`). Enabling **Cross-Cloud Interconnect (CCI)** cuts per-GiB egress by `77.8%` (`\$0.09` -> `\$0.02/GiB`), turning high-cache BI workloads cleanly into `FEDERATE`.

## Four-Platform Cutover Blueprints (+ Legacy GCE Dataproc YARN)

| Source Platform | Transitional Federation | Bulk Seed & Continuous CDC | SQL / Compute Modernization | Critical Cutover & Rollback Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Databricks** (GCP / AWS / Azure) | GCP workspaces: `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog (`bl://`, `gs://`, `bq://`); cross-cloud: Unity Catalog `uniformIcebergRestCatalog` + `EXTERNAL USE SCHEMA` | Delta UniForm v3 -> `ICEBERG_CDC`; or `delta.enableChangeDataFeed=true` -> STS to `gs://` (data before `_delta_log/`) -> scheduled batch `DELTA_LAKE_CDC` (Beam `2.77.0+`) | Batch SQL Translator (Spark SQL) + Managed Service for Apache Spark + Lightning Engine (`run-nqe-tool`) | Freeze DDL during batch CDC window (Break-It `#13`); dual-run Gold KPIs across 7 daily cycles; keep Unity Catalog read-only during 14-day hypercare |
| **AWS** (Glue / S3 / Redshift / EMR) | BigQuery Cross-Cloud Connections (GA) + Cross-Cloud MV Replicas + Pub/Sub `aws-kinesis`/`amazon-msk` Import Topics | S3: agentless STS (over CCI for high volume) + `IcebergAddFiles` (or `CopyFilesToGCS`); Redshift: BigQuery DTS & Cross-Cloud Transfer | Redshift -> Batch SQL Translator (metadata ZIP); EMR Spark -> Managed Spark (C4A Axion) | Mandatory pre-cutover STS delete reconciliation sweep (Break-It `#14`); verify Redshift `DATEDIFF` sign and `SUPER` JSON paths |
| **Snowflake** | Snowflake Horizon / Apache Polaris Iceberg REST federated catalog | External Iceberg: `import-iceberg-tables` + `ICEBERG_CDC`; native tables: Parquet unload -> STS -> BigQuery / `IcebergAddFiles` or DTS | Batch SQL Translator + Interactive Studio refinement; Tasks/Streams -> Dataform / Composer 3 / BigQuery `CHANGE HISTORY` | Validate `NUMBER(38, s)` -> `BIGNUMERIC` exact pennies and `VARIANT` SQL `NULL` vs. JSON `null`; keep Snowflake warehouse suspended (not dropped) during hypercare |
| **Microsoft Fabric / Azure** (OneLake / ADLS Gen2 / Synapse) | Cross-cloud read for transitional datasets + Pub/Sub `azure-event-hub` Import Topics | Agentless multi-container STS from ADLS Gen2 (Event Grid + Storage Queues + nightly delete sweep); OneLake Delta staged to `gs://` -> `ReadFromDeltaLake` / batch `DELTA_LAKE_CDC` | T-SQL / Synapse -> Batch SQL Translator; Fabric Spark -> Managed Spark; Entra ID -> Cloud Identity / WIF | Close Event Grid deletion gap (Break-It `#14`); verify Entra ID group -> IAM / RLS / `DataPolicy` v2 equivalence |
| **Legacy GCE Dataproc (YARN)** *(migration-source comparison)* | Data already lives in GCS—no cross-cloud egress | In-place `register-table` (Iceberg) or Beam YAML `IcebergAddFiles` (Parquet); migrate DPMS via `gcloud beta metastore services migrations start` | Move YARN Spark jobs directly to serverless **Managed Service for Apache Spark** (Lightning Engine + `DWS`) | Replace `hdfs://` scratch paths and cluster init actions with container images & ephemeral serverless shuffle; retire idle GCE clusters after burn-in |

## Four-Phase Zero-Downtime Cutover & Rollback Architecture

```mermaid
flowchart LR
    P1["Phase A: Seed & CDC<br/>(100% reads/writes on Legacy)"] --> P2["Phase B: Shadow Reads<br/>(Dual-run 7–14 days +<br/>Tier 1–4 Parity Burn-In)"]
    P2 --> Gate{"All 6 Promotion<br/>Gates Green?"}
    Gate -- "No" --> P2
    Gate -- "Yes" --> Snap["Create BQ Table Snapshot +<br/>Iceberg Tag (cutover-v1)"]
    Snap --> P3["Phase C: Atomic Alias Flip<br/>(Quiesce -> Drain Final Watermark -><br/>Flip Stable View / LookML Endpoint)"]
    P3 --> P4["Phase D: Hypercare<br/>(Optional Reverse-Sync +<br/>p99 & Variance Monitors)"]
    P4 -- "Breach: p99 > 3x SLA<br/>or variance > USD 0.01" --> RB["Instant Rollback<br/>(Flip Alias to Legacy +<br/>Keep cutover-v1 for RCA)"]
    P4 -- "Clean Billing Cycle +<br/>Audit Sign-Off" --> Decom["Decommission Legacy<br/>Cluster & Revoke Temp IAM"]
```

### Dual-Write vs. CDC-First Cutover

Prefer **CDC-first single-writer** (legacy owns writes until Phase C drain, then GCP owns writes) over application-level **dual-write** whenever the source exposes reliable change logs (Iceberg snapshots, Delta CDF, Datastream binlog/WAL). Application dual-write risks split-brain partial failures when one cloud succeeds and the other times out. When a stateless producer must feed both platforms concurrently during transition, write **once** to a durable event log (Pub/Sub or Managed Service for Apache Kafka paired with MirrorMaker 2.0) and fan out idempotently to both platforms keyed by immutable event ID.

### Shadow-Read Replay Protocol (Phase B)

During the `7`–`14` day burn-in window before consumer traffic switches:
1. Sample representative BI dashboard queries, scheduled ETL joins, and peak-hour ad-hoc queries from legacy query logs (at least one weekly cycle and one month-end close for financial marts).
2. Replay translated GoogleSQL read-only against `us-central1` Lakehouse tables with `maximum_bytes_billed` caps enabled and isolated query labels (`labels={'phase': 'shadow_replay', 'wave': 'wave2'}`).
3. Compare three telemetry vectors daily: **result parity** (Tier 1–4 checksums), **tail latency** (`p50`/`p95`/`p99` vs. consumer SLA), and **effective spend** (`JOBS_BY_PROJECT` slot-ms or on-demand billed bytes including the `10 MiB`/table floor).

### The Six Mandatory Go / No-Go Promotion Gates

1. **Tier 1–4 Parity Gate:** `0` schema mismatches, `0` row-count delta, `0` `BIT_XOR` + `SUM(BIGNUMERIC)` hash drift, and `\$0.00` financial variance across `>= 7` consecutive burn-in cycles.
2. **CDC Freshness Gate:** Measured replication lag strictly below target RPO (`<= 15 min` streaming, `<= 60 min` scheduled `DELTA_LAKE_CDC`).
3. **Shadow-Read Latency & Cost Gate:** `p95` query latency within SLA and projected monthly compute spend within `±15%` of modeled budget.
4. **Security & Governance Gate:** Positive and negative tests pass across IAM, Managed Folders, Credential Vending (zero bucket-level backdoor), RLS, Policy Tags/`DataPolicy` v2, CMEK, and VPC-SC.
5. **Reconciliation Sweep Gate:** Final STS delete reconciliation sweep returns `CLEAN_NO_OP` (`0` phantom sink objects).
6. **Rollback Readiness Gate:** Indirection view/alias verified, BigQuery table snapshot + Iceberg `cutover-v1` tag created, and rollback trigger rehearsed in staging.

### Rollback Triggers & Atomic Runbook

Trigger rollback immediately (do **not** hot-patch financial tables during an active outage) if any condition fires during Hypercare:
- Any Tier-1 financial reconciliation variance exceeds `\$0.01`.
- Production `p99` query latency exceeds `3x` SLA continuously for `15` minutes.
- Unresolved `PERMISSION_DENIED` or dynamic data masking leak affects a consumer group.

**Rollback execution steps (target RTO `< 5 minutes`):**
1. Pause GCP-bound production writers (or route ingress events back to the legacy topic/queue).
2. Flip the stable consumer-facing view alias (or revert the LookML connection target) back to the pre-cutover baseline or legacy federated source:
   ```sql
   CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.gold_orders_serving_v` AS
   SELECT
     order_id, customer_id, region, total_usd, order_date,
     'rollback_pre_cutover_v1' AS active_backend
   FROM `${PROJECT_ID}.${BQ_DATASET}.gold_orders_pre_cutover_v1`;
   ```
3. Preserve the `cutover-v1` Iceberg snapshot tag and BigQuery table snapshot untouched for post-incident root-cause analysis (remembering that Lakehouse automatic snapshot GC skips expiration while tags or branches exist).
4. Replay post-cutover delta events captured in the durable event log back into the legacy store before reopening legacy writes, and record the incident in the migration control table.

### Post-Hypercare Decommissioning Checklist

Never shut down the legacy platform on cutover day. Wait for at least **one clean billing/close cycle** plus written stakeholder and compliance sign-off, then:
1. Verify zero remaining legacy consumer connections over the trailing `14` days.
2. Archive regulatory audit exports and final parity proof-sheets into a WORM Bucket Lock Cloud Storage archive bucket.
3. Revoke temporary migration IAM roles (`roles/biglake.admin` used for `register-table`, STS agent pool tokens, and cross-cloud Secret Manager credentials).
4. Drop temporary staging buckets (`staging/delta/`, `staging/s3_copied/`) and run `teardown_lakehouse.py` for non-production rehearsal assets.

## Hands-On Lab Files

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook running Formula `#4` internet vs. CCI sensitivity sweeps, plotting the break-even curve, evaluating all 4 platform blueprints + Legacy GCE Dataproc, and scoring promotion gates |
| [`demo.py`](./demo.py) | CLI runner supporting `--print-plan` (`\$0` offline), `--sql-dry-run` (`\$0` live BigQuery estimate), and guarded `LIVE-CORE` cutover-gate & snapshot SQL execution |
| [`demo.sql`](./demo.sql) | Pre-cutover table snapshot (`7`-day TTL), stable consumer indirection view (`gold_orders_serving_v`), and SQL-backed 6-gate promotion query |
| [`exercise.py`](./exercise.py) · [`exercise.sql`](./exercise.sql) | Implement `evaluate_cutover_readiness()` combining Formula `#4` TCO recommendation with all 6 promotion gates + complete the Hypercare rollback trigger SQL |
| [`solution.py`](./solution.py) · [`solution.sql`](./solution.sql) | Complete reference decision engine (`evaluate_cutover_readiness` + `evaluate_hypercare_rollback`) and SQL audit query |

```bash
# Offline plan & static SQL guardrail check ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.4_platform_cutover_blueprints_and_egress_tco_calculator/demo.py --print-plan

# Reference solution offline plan (omit --print-plan for guarded LIVE-CORE execution)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.4_platform_cutover_blueprints_and_egress_tco_calculator/solution.py --print-plan
```

## Official Documentation References

- [About cross-cloud data access in Borderless Lakehouse](https://docs.cloud.google.com/lakehouse/docs/about-cross-cloud-data-access)
- [BigQuery table snapshots for reversible rollback](https://docs.cloud.google.com/bigquery/docs/table-snapshots-create)
- [BigQuery table clones (zero-copy copy-on-write)](https://docs.cloud.google.com/bigquery/docs/table-clones-intro)
- [Migrate Apache Iceberg tables with CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-iceberg-cdc)
- [Migrate Delta Lake tables with CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-delta-lake-cdc)
- [Migrate from Dataproc Metastore](https://docs.cloud.google.com/lakehouse/docs/migrate-dataproc-metastore)
- [Google Cloud Cross-Cloud Interconnect overview](https://docs.cloud.google.com/network-connectivity/docs/interconnect/concepts/cci-overview)

---

*Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.*
