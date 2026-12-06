# ADR 08 — Zero-Downtime CDC Migration, Legacy Hive Transition & Cutover Strategy

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Status:** Accepted (`2026-11-26`)
**Scope:** Module `08` (`08.1`–`08.4`) · [Module 08 Index](../08_lakehouse_migration_and_zero_downtime_cutover/README.md) · [Lecture 08](../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) · [Architectures Hub](./README.md)

## 1. Context

Organizations adopting Google Cloud Lakehouse rarely start greenfield. Production estates combine multi-cloud warehouses (Snowflake, Amazon Redshift, Teradata), external object-store lakes (Databricks Delta Lake on AWS/GCP/Azure, AWS Glue/S3 Parquet and Iceberg, Microsoft Fabric OneLake), and on-premises Hadoop/HDFS/Hive/Cloudera or legacy GCE Dataproc (YARN) clusters. Migrating these estates introduces six recurring architectural pressures:

1. **Zero-Downtime SLAs:** Business reporting, fraud analytics, and AI agents cannot tolerate multi-day write freezes during petabyte backfills.
2. **Egress & Duplication Cost:** Copying cold or infrequently scanned cross-cloud tables wastes storage and transfer budget, whereas querying hot, uncached remote tables creates runaway egress bills.
3. **Connector & Protocol Constraints:** Dataflow `Managed.DELTA_LAKE_CDC` operates in **batch mode only** against **Cloud Storage (`gs://`)** paths (rejecting direct `s3://` URIs), neither `ICEBERG_CDC` nor `DELTA_LAKE_CDC` supports automatic schema evolution, and event-driven Storage Transfer Service does **not** propagate source object deletions.
4. **Legacy Format Gravity:** On-premises Hive estates store substantial ORC, Avro, Parquet, and Delta data alongside Dataproc Metastore or external HMS catalogs that cannot be converted to Apache Iceberg simultaneously.
5. **Silent Semantic Drift:** Automated SQL dialect translation and cross-engine floating-point/timezone formatting can produce syntactically valid queries that disagree subtly with legacy totals.
6. **Reversibility Under Failure:** Cutover mistakes without an indirection layer, tagged snapshot baseline, or bounded rollback window force prolonged production outages.

## 2. Decision Drivers

- Minimize unnecessary data movement, file rewrites, and cross-cloud egress using deterministic break-even math (Formula `#4`).
- Eliminate unauthenticated or expiring 1-hour static Bearer tokens in Dataflow / Apache Beam YAML migration pipelines.
- Catch deletion gaps, schema-evolution drift, and dialect/precision bugs **before** consumer traffic switches.
- Maintain strict regional co-location in **`us-central1`** for all writable staging buckets, Lakehouse catalogs, Dataflow jobs, and BigQuery parity assets.
- Enforce zero static credentials, least-privilege IAM, and a `50 MiB` (`52_428_800` B) BigQuery `maximum_bytes_billed` guardrail floor (`100 MiB` default) on all validation queries.
- Align every migration decision to the workshop's Seven-Dimension Architectural Spine so migrated workloads land directly in the target governed operating model (never recreating legacy sprawl).

## 3. Architectural Decisions

### Decision `08-D1`: Egress-Gated Selective Migration (Federate First via Formula `#4`)

- **Decision:** Classify every cross-cloud table through `lakehouse_lab.medallion_model.cross_cloud_egress_breakeven()` before scheduling physical migration. Retain tables in **Borderless Lakehouse** (BigQuery Cross-Cloud Connections GA + Lakehouse Federated Catalogs + Cross-Cloud MV Replicas) whenever observed Lakehouse cache hit rate keeps federated monthly cost at or below replicated storage plus incremental CDC cost (and write ownership stays remote); migrate physically into `us-central1` Cloud Storage only when uncached egress exceeds replication or when decommissioning the source platform.
- **Alternatives Considered:**
  - *Lift-and-shift 100% of cross-cloud data upfront:* Rejected due to high one-time egress, unnecessary dual-run overhead on cold archive tables, and delayed time-to-value.
  - *Federate 100% of hot tables permanently:* Rejected because low cache hit rates (`< 50%`) on high-scan tables generate recurring internet egress (`\$0.09/GiB` illustrative reference rate vs. `\$0.02/GiB` over Cross-Cloud Interconnect) exceeding monthly Cloud Storage Standard rates.
- **Consequences:** Teams adopt Cross-Cloud Interconnect (CCI) selectively for sustained multi-terabyte cross-cloud workloads and concentrate CDC engineering exclusively on high-value or retiring tables.

### Decision `08-D2`: Metadata-First Onboarding Ladder (`register-table` -> `IcebergAddFiles` -> `CopyFilesToGCS` -> Managed CDC)

- **Decision:** Standardize on the lowest-movement onboarding path supported by the source table:
  1. Existing GCS Iceberg tables -> [`register-table`](https://docs.cloud.google.com/lakehouse/docs/register-table) (`gcloud biglake iceberg tables register` / REST `/register`, strictly scoped to a privileged migration principal holding `roles/biglake.admin` and `roles/storage.admin` on the target bucket; `--overwrite` gated by change approval).
  2. Existing GCS Parquet directories -> Dataflow Job Builder Apache Beam YAML using **`IcebergAddFiles`** for zero-copy, in-place registration ([Import Parquet tables](https://docs.cloud.google.com/lakehouse/docs/import-parquet-tables)).
  3. Remote S3 / Azure Blob Parquet -> Beam YAML **`CopyFilesToGCS`** staging into `us-central1` GCS before `IcebergAddFiles`, plus structured JSON error output sink (`WriteToJson`).
  4. External Iceberg REST catalogs -> [Import Iceberg tables](https://docs.cloud.google.com/lakehouse/docs/import-iceberg-tables) (initial seed; supports external IRC only) + Beam `2.77.0+` `Managed.ICEBERG_CDC` (batch or streaming `merge-on-read` with `equality_columns`, [Migrate Iceberg CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-iceberg-cdc)).
  5. Delta Lake tables -> [Import Delta Lake tables](https://docs.cloud.google.com/lakehouse/docs/import-delta-lake-tables) (`ReadFromDeltaLake` -> `WriteToIceberg` on `gs://`) + scheduled batch `Managed.DELTA_LAKE_CDC` ([Migrate Delta Lake CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-delta-lake-cdc)).
- **Pipeline Auth Standard:** Every Beam YAML and Dataflow Managed I/O pipeline MUST use `rest.auth.type: "org.apache.iceberg.gcp.auth.GoogleAuthManager"`, `header.x-goog-user-project: "${PROJECT_ID}"`, `header.X-Iceberg-Access-Delegation: "vended-credentials"`, and the single-region endpoint `https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`. Static 1-hour `Authorization: Bearer` tokens are prohibited.

### Decision `08-D3`: Two-Hop GCS Staging & Manual Schema-Gate Protocol for `DELTA_LAKE_CDC` (Break-It `#13`)

- **Decision:** Because Dataflow `Managed.DELTA_LAKE_CDC` is **batch-only** and supports **Cloud Storage (`gs://`) sources only** (rejecting `s3://`, catalog-referenced Unity tables, Delta `<= 1.2.1`, and Automatic CDF), all cross-cloud Delta CDC migrations MUST follow a two-hop architecture:
  1. Enable `delta.enableChangeDataFeed = true` on the source Delta table.
  2. Stage data files, `_change_data/`, and `_delta_log/` to a `us-central1` GCS staging bucket using Storage Transfer Service—enforcing **data-before-log ordering** (copy Parquet files before copying `_delta_log/*.json` commit files) so readers never observe a commit referencing an uncopied file.
  3. Run a version-watermarked, orchestrated batch Dataflow `DELTA_LAKE_CDC` job (Beam `2.77.0+`) mapping `_change_type` (`insert`, `delete`, `update_preimage`, `update_postimage`) into Iceberg `merge-on-read` writes using `sequence_number_column: "_commit_version"`.
  4. **Explicit Schema Gate (for both `ICEBERG_CDC` and `DELTA_LAKE_CDC`):** Before launching every batch watermark increment (or when a schema fingerprint changes), compare source vs. target schema. If a breaking or additive column change is detected, **halt CDC**, apply explicit target `ALTER TABLE` DDL, re-verify schema parity, and resume.
- **Consequences:** Adds one orchestration state table (`migration_cdc_watermarks`) and bounded batch lag (typically `15`–`60` min), eliminating partial commits and mid-run schema crashes.

### Decision `08-D4`: Event-Driven STS Paired with Circuit-Broken Delete Reconciliation (Break-It `#14`)

- **Decision:** For ongoing S3, Azure Blob/ADLS Gen2, and GCS object synchronization after initial backfill, enable **event-driven Storage Transfer Service** (Amazon SQS, Azure Event Grid + Storage Queues, or Pub/Sub) to achieve near-real-time copy latency without recurring `LIST` charges. Pair **every** event-driven transfer unconditionally with a **scheduled batch reconciliation sweep** (nightly during burn-in and mandatory immediately prior to cutover) configured to remove sink-only orphaned objects—protected by a **circuit breaker** that aborts deletion when candidate orphaned objects exceed `5%` of tracked sink objects (configurable per table) pending operator review. For on-premises POSIX/HDFS migrations, deploy fault-tolerant **`tsop-agent`** pools with explicit pool-level bandwidth limits (MB/s) and Kerberos authentication.
- **Alternatives Considered:**
  - *Event-driven STS alone:* Rejected because object deletions never propagate, corrupting non-transactional Parquet/ORC partition totals and retaining GDPR-erased records.
  - *Continuous full-bucket batch `LIST` transfers every 15 minutes:* Rejected due to high source cloud `LIST` API costs and slow scan cycles above 100M objects.
- **Consequences:** Closes the event-driven deletion gap while defending against catastrophic mirror wipes caused by misconfigured source prefixes or expired source credentials.

### Decision `08-D5`: Lakehouse Hive Catalog Endpoint as a Time-Boxed Legacy Transition Bridge

- **Decision:** Use the **Lakehouse Hive catalog endpoint** ([overview](https://docs.cloud.google.com/lakehouse/docs/about-spark-hive-metastore), [usage](https://docs.cloud.google.com/lakehouse/docs/use-spark-hive-metastore), [formats & types](https://docs.cloud.google.com/lakehouse/docs/spark-hive-formats-types), [limitations](https://docs.cloud.google.com/lakehouse/docs/spark-hive-limitations)) alongside `gcloud beta metastore services migrations start` ([DPMS migration](https://docs.cloud.google.com/lakehouse/docs/migrate-dataproc-metastore)) and [external metastore migration](https://docs.cloud.google.com/lakehouse/docs/external-metastore-migration) to retire on-premises HMS, Cloudera, and legacy GCE Dataproc (YARN) DPMS instances rapidly without rewriting ORC, Avro, Parquet, or Spark Delta assets. Time-box Hive-endpoint residence for Tier-1 Silver/Gold tables (target `<= 90` days post-hardware retirement) because the Hive endpoint lacks **credential vending** and exposes Delta Lake tables as **read-only in BigQuery** without BigQuery CDC or Storage Read API support.
- **Consequences:** Decouples infrastructure decommissioning (retiring legacy Hadoop/YARN hardware) from format modernization (upgrading high-value tables to Iceberg v2/v3 on the Iceberg REST catalog `P.C.N.T`).

### Decision `08-D6`: Four-Tier Single-Pass Parity & Indirection-Backed Reversible Cutover

- **Decision:** Gate every production table cutover on a four-tier validation suite—Schema Parity, Volume/Cardinality, Fixed-Scale UTC Aggregates, and Order-Independent Composite Row Hash `(COUNT(*), BIT_XOR(FARM_FINGERPRINT(row)), SUM(CAST(FARM_FINGERPRINT(row) AS BIGNUMERIC)))`—executed as a **single table scan per partition/table** to respect BigQuery's `10 MiB`/table billing floor (Formula `#5`). Route all BI, ML, and AI consumers through a stable indirection layer (BigQuery alias dataset/view or LookML connection) and tag both an Iceberg pre-cutover snapshot (`cutover-v1`) and BigQuery table snapshot prior to flipping traffic.

## 4. RPO, RTO & Trade-Off Matrix by Migration Pattern

| Migration Pattern | Target Cutover RPO | Cutover Freeze Window | Rollback RTO | Principal Trade-Off |
| :--- | :---: | :---: | :---: | :--- |
| **`register-table` (GCS Iceberg)** | `0 s` (same files) | Seconds (writer pause) | `< 1 min` (re-point metadata) | Requires source Iceberg already in same-region GCS + `roles/biglake.admin` |
| **Beam YAML `IcebergAddFiles` (GCS Parquet)** | Batch boundary | Minutes (final manifest commit) | `< 5 min` (drop catalog entry; files untouched) | Batch-only; original GCS Parquet paths become Iceberg-referenced |
| **Dataflow `Managed.ICEBERG_CDC` (Streaming)** | `1–5 min` (`poll_interval_seconds >= 1`) | `< 5 min` (final snapshot drain) | `< 5 min` (alias view flip) | No auto schema evolution; ongoing Dataflow streaming worker cost |
| **Dataflow `Managed.DELTA_LAKE_CDC` (Batch)** | `15–60 min` (schedule cadence) | `15–30 min` (final STS + version batch) | `< 5 min` (alias view flip) | Batch-only & `gs://`-only; requires two-hop STS data-before-log staging |
| **Event-Driven STS + Delete Sweep** | Minutes (creates); nightly/pre-cutover (deletes) | Final sweep duration | `< 5 min` (alias view flip) | Event queue misses deletions until reconciliation sweep completes |
| **BigQuery DTS & Cross-Cloud Transfer** | Hourly / daily schedule | Final incremental run | `< 5 min` (BQ snapshot restore / alias flip) | Managed & serverless, suited to structured warehouse / batch loads |

## 5. Decision Flow Diagram

```mermaid
flowchart TD
    Start["Candidate Source Table"] --> Q1{"Decommissioning source<br/>OR C_fed > C_rep?"}
    Q1 -- "No (stay remote)" --> Fed["Borderless Lakehouse<br/>(Cross-Cloud Connections GA +<br/>Federated Catalog + Cache)"]
    Q1 -- "Yes (migrate)" --> Q2{"Source type & location?"}
    Q2 -- "Iceberg in GCS" --> Reg["register-table<br/>(roles/biglake.admin)"]
    Q2 -- "Parquet in GCS" --> AddF["Beam YAML<br/>IcebergAddFiles (in-place)"]
    Q2 -- "Parquet in S3 / Azure" --> CopyF["Beam YAML CopyFilesToGCS<br/>or STS + IcebergAddFiles"]
    Q2 -- "External Iceberg IRC" --> ICDC["import-iceberg-tables +<br/>Dataflow ICEBERG_CDC (Beam 2.77+)"]
    Q2 -- "Delta Lake (S3 / ADLS / GCS)" --> DStage["Enable CDF -> STS to gs://<br/>(data before _delta_log) -><br/>Batch DELTA_LAKE_CDC (Beam 2.77+)"]
    Q2 -- "On-Prem HDFS / Hive / DPMS" --> HBridge["tsop-agent STS + DPMS/HMS Migration<br/>-> Hive Catalog Endpoint -> Iceberg"]
    Q2 -- "Legacy DW (Redshift / Teradata / Snowflake)" --> DWPath["Batch SQL Translator (metadata ZIP) +<br/>BigQuery DTS / Parquet Seed"]
    AddF --> Gate["Schema Gate + Delete Sweep +<br/>4-Tier Single-Pass Parity"]
    CopyF --> Gate
    Reg --> Gate
    ICDC --> Gate
    DStage --> Gate
    HBridge --> Gate
    DWPath --> Gate
    Gate --> Flip["Shadow Reads -> Tagged Snapshot -><br/>Atomic Alias Flip + Hypercare"]
```

## 6. Security, Network & Governance Boundary Checklist

Before promoting any migration pipeline into production VPC Service Controls (`us-central1`):

- **Zero Static Credentials:** Store remote S3/Azure secrets in **regional Secret Manager** (`projects/PROJECT_ID/locations/us-central1/secrets/...`) or prefer **Workload Identity Federation (WIF)**; remove every static service account JSON key and static `Authorization: Bearer` header.
- **Private Dataflow & Transfer Networking:** Set `use_public_ips: false` on Dataflow workers (enforced in `08.2/beam_pipeline.yaml`), route high-volume cross-cloud transfers over **Cross-Cloud Interconnect (CCI)**, and note VPC-SC Dataflow constraints (no Vertical Autoscaling inside enforced perimeters).
- **Least-Privilege Temporary Migration Roles:** Grant `roles/biglake.admin` + `roles/storage.admin` (required for `register-table`) via **Privileged Access Manager (PAM) JIT** entitlements and revoke immediately upon closing the migration wave.
- **Apache Ranger & Hive Policy Equivalence:** Verify HDFS ACLs map to **GCS Managed Folders** (UBLA enabled), row filters map to single-org BigQuery **Row Access Policies** (never manually assigning `roles/bigquery.filteredDataViewer`), and masked columns map to regional **Policy Tags** + **`DataPolicy` v2** (with cross-region IAM synced separately after `taxonomies:import`).
- **Automatic Table Management Tag Caveat:** Pre-cutover Iceberg snapshot tags (`cutover-v1`) protect rollback points, and Lakehouse automatic snapshot expiration skips tables while tags or branches exist—remove `cutover-v1` once the hypercare window closes so garbage collection resumes cleanly.

## 7. Failure Modes & Rollback Matrix

| Failure Mode | Detection Signal | Automated Guard | Rollback / Remediation Action |
| :--- | :--- | :--- | :--- |
| **`DELTA_LAKE_CDC` pointed at `s3://` or streaming mode** | Pipeline pre-flight validation error | `08.2` pre-flight config validator fails fast before Dataflow submit | Stage via STS to `us-central1` `gs://` with `delta.enableChangeDataFeed=true`; schedule batch mode |
| **Upstream schema drift mid-CDC** | Column-count / type-hash mismatch | Pre-watermark schema fingerprint diff halts job | Drain to last matching snapshot/version, execute target `ALTER TABLE`, resume |
| **STS event-driven phantom deleted files** | Sink object count > source; `COUNT(*)`/`BIT_XOR` drift | Scheduled batch delete reconciliation with `5%` circuit breaker | Run targeted prefix reconciliation sweep; rebuild affected partition metadata |
| **Static 1-hour Bearer token expiry on Dataflow** | `HTTP 401` after 60 minutes | `test_beam_yaml_artifacts.py` rejects literal `Bearer` headers | Switch to `org.apache.iceberg.gcp.auth.GoogleAuthManager` |
| **Duplicate rows cancelling under pure `BIT_XOR`** | `COUNT(*)` or `SUM(hash)` mismatch while `BIT_XOR == 0` | Composite tuple `(COUNT(*), BIT_XOR, SUM(BIGNUMERIC))` | Extract duplicate PKs via `GROUP BY pk HAVING COUNT(*) > 1`; deduplicate |
| **Post-cutover consumer latency or variance breach** | `p99 > 3x` SLA for `15 min` or financial variance `> \$0.01` | Cloud Monitoring alert + runbook trigger | Flip stable view / semantic alias back to legacy connection; preserve GCP `cutover-v1` snapshot for RCA |

## 8. Seven-Dimension Architectural Spine Alignment

Migrated tables land directly inside the workshop's target governed architecture rather than reproducing legacy silos:

| Spine Dimension | Migration Landing Default | Related Lesson |
| :--- | :--- | :---: |
| **1. Medallion Tiering** | Land raw STS/DTS copies in immutable Bronze; register curated GCS Parquet/Iceberg in Silver/Gold | `08.2`, `08.3` |
| **2. Multi-Tenancy & Mesh** | Translate HDFS directory ACLs to GCS Managed Folders; apply single-org RLS and Knowledge Catalog domains | `08.3` |
| **3. Compute & Storage Billing** | Co-locate writable storage in `us-central1`; pass `x-goog-user-project` on every Iceberg REST and Beam YAML job | `08.1`, `08.2` |
| **4. Dev / QA / Prod Promotion** | Rehearse SQL translation, CDC watermarks, and alias flips in isolated staging datasets using zero-copy snapshots | `08.1`, `08.4` |
| **5. Sharing & Borderless Access** | Federate via Borderless Cross-Cloud Connections when $C_{\text{fed}} \le C_{\text{rep}}$ (Formula `#4`); copy hot tables only | `08.4` |
| **6. Security & Compliance** | Regional Secret Manager or WIF, `GoogleAuthManager`, private Dataflow workers (`use_public_ips: false`), PAM JIT | `08.2`, `08.3` |
| **7. Ingestion, Orch & Serving** | Orchestrate scheduled `DELTA_LAKE_CDC` batches and nightly STS delete sweeps; expose stable serving views | `08.2`, `08.3`, `08.4` |

## 9. Verification, Compliance & Related Documents

- **Automated Offline Gate:** [`tests/test_beam_yaml_artifacts.py`](../tests/test_beam_yaml_artifacts.py) enforces Beam YAML schema validity, DAG acyclicity, `GoogleAuthManager` auth, caller billing headers, regional `us-central1` endpoints, `use_public_ips: false` (batch `08.2`), Break-It `#9b` streaming tuning (`05.2`), Pub/Sub SMT bounds (`05.2`), and absence of static Bearer tokens across both `05.2/beam_pipeline.yaml` and `08.2/beam_pipeline.yaml`.
- **Reproducible Incident Labs:** Break-It `#13` (`08.2`) and Break-It `#14` (`08.3`) verify every connector and STS deletion invariant offline and in `tags=["raises-exception"]` notebook cells.
- **SQL Static & Dry-Run Gate:** All `08.1`–`08.4` `.sql` scripts pass `tools/bq_dry_run.py` and `lakehouse_lab.sql_guard.validate_sql_guardrails()`.
- **Review Cadence:** Re-evaluate Decision `08-D3` (`DELTA_LAKE_CDC` batch-only / `gs://`-only limits and manual schema evolution) and Decision `08-D5` (Lakehouse Hive catalog endpoint Preview boundaries) whenever new Apache Beam SDK or Google Cloud Lakehouse release notes land.
- **Related Official Documentation:**
  - [Dataflow Managed I/O for Apache Iceberg](https://docs.cloud.google.com/dataflow/docs/guides/managed-io-iceberg)
  - [Dataflow Job Builder YAML pipelines](https://docs.cloud.google.com/dataflow/docs/guides/job-builder-save-load-yaml)
  - [Storage Transfer Service overview](https://docs.cloud.google.com/storage-transfer/docs/overview)
  - [Delta Lake Change Data Feed](https://docs.delta.io/delta-change-data-feed)
  - [Cross-Cloud Interconnect overview](https://docs.cloud.google.com/network-connectivity/docs/interconnect/concepts/cci-overview)

---

*Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.*
