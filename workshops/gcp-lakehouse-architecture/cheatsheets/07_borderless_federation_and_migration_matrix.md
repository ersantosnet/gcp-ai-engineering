# Cheatsheet 07 — Borderless Cross-Cloud Federation & Zero-Downtime Migration Matrix

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Scope:** Modules `07` & `08` (`07.1`–`08.4`) · **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 07](../lectures/07_borderless_cross_cloud_lakehouse_federation.md) | [Lecture 08](../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) | [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md)

Complete field guide to Google Cloud's **Borderless Lakehouse** cross-cloud federation pillars (zero-copy query, bidirectional catalog federation, SAP BDC publish, and Cross-Cloud Interconnect) paired with zero-downtime CDC migration, Lakehouse Hive Catalog Endpoint, Storage Transfer Service, and egress break-even math.

## 1. Five Borderless Lakehouse Pillars

Build cross-cloud architectures from five composable primitives rather than brittle one-off export scripts:

| Pillar | Primary Role | Network / Egress Profile |
| :--- | :--- | :--- |
| **1. BigQuery Cross-Cloud Connections (GA)** | Native remote catalog/storage credential binding (WIF / OIDC / AWS IAM role / regional Secret Manager) for querying remote tables from BigQuery | Reads remote blocks on demand; pair with caching or CCI for recurring queries |
| **2. Lakehouse Federated Catalogs** | Live metadata federation over open **Apache Iceberg REST** and **Delta Sharing** protocols (`P.C.N.T`) | Metadata synced without duplicating Parquet files |
| **3. Cross-Cloud Materialized View Replicas** | Incrementally refreshes hot remote Gold aggregations into local `us-central1` BigQuery storage | Converts repeated per-query cross-cloud egress into one incremental delta sync |
| **4. Pub/Sub Cross-Cloud Import Topics** | Native managed pull from `aws-kinesis`, `amazon-msk`, `azure-event-hub`, and `confluent-cloud` | Continuous event streaming without self-managed bridge VMs |
| **5. Cross-Cloud Interconnect (`CCI`) & Caching** | Dedicated high-bandwidth private L2/L3 connectivity (`$0.02/GiB` illustrative vs. `$0.09/GiB` internet) + Lakehouse Rapid Cache | Cuts per-GiB transfer unit cost by `~4.5x` and eliminates repeat remote reads |

## 2. Source-Platform Borderless Federation Matrix (Module `07`)

| Source Platform | Protocol / Catalog Path | Auth Mechanism | Direction | Critical Setup Rule / Break-It Trap |
| :--- | :--- | :--- | :---: | :--- |
| **AWS Glue / Amazon S3** | Cross-Cloud Connection + Iceberg REST / S3 Parquet | Keyless AWS IAM Role trust (`WIF`) or scoped regional secret | Read into GCP | **Break-It `#12a`:** Regional Secret Manager secret **must reside in the exact same region** as the Lakehouse federated catalog (`us-central1`). |
| **Databricks Unity Catalog** | `uniformIcebergRestCatalog` + Delta UniForm v3 (`EXTERNAL USE SCHEMA`) <-> `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog (`bl://`, `gs://`, `bq://`) | OAuth / OIDC / WIF + Unity `EXTERNAL USE SCHEMA` privilege | **Bidirectional** | **Break-It `#12b`:** Databricks' `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog applies strictly to **Databricks on Google Cloud workspaces** (AWS/Azure workspaces use Iceberg REST / Delta Sharing cross-cloud paths instead). |
| **Snowflake Horizon / Apache Polaris** | Cross-Cloud Connection + Iceberg REST catalog endpoint | OAuth 2.0 / OIDC / WIF + regional Secret Manager | Read into GCP | Match Horizon/Polaris namespace roles with vended external-volume storage permissions; confirm allowed IP/VPC-SC rules. |
| **Azure ADLS Gen2 / Microsoft Fabric OneLake** | Iceberg REST / UniForm / OneLake shortcuts + Delta Sharing | Microsoft Entra ID OIDC / WIF federation | Interop / Read | Align Entra token audience and OneLake external data sharing approvals; replicate hot BI tables into `us-central1` MV Replicas. |
| **SAP Business Data Cloud (`SAP BDC`)** | Delta Sharing read (`query-sap-data`) + zero-copy publish (`publish-data-to-sap-bdc` via `gcloud biglake data-product-sharing publish`) | Keyless **WIF** + directional `vpc-sc-config-sap-bdc` ingress/egress rules | **Bidirectional** | **Break-It `#12c`:** Zero-copy publish to SAP BDC **fails unless** the target Iceberg table declares non-nullable **`identifier-field-ids`** (primary key metadata). See **Cortex Framework** for pre-built SAP ERP/CRM modeling accelerators. |
| **Workday Data Lake** | Cross-Cloud Connection (`set-up-cross-cloud-connection-workday`) | OAuth / scoped credential in regional Secret Manager | Read into GCP | Verify HR/finance PII columns immediately receive Knowledge Catalog Policy Tags and `DataPolicy` v2 masking. |
| **Salesforce Data 360** | Zero-copy federation over **`DLO`** (Data Lake Object), **`DMO`** (Data Model Object), and **`CIO`** (Calculated Insight Object) | OAuth / federated connection | Bidirectional zero-copy | Keep curated customer-360 metrics consistent with LookML / Knowledge Studio Context Sets. |

> [!NOTE]
> When deploying BigQuery Cross-Cloud Connections inside an enforced VPC Service Controls perimeter, verify perimeter creation order and required BigQuery edition prerequisites in current official Google Cloud documentation before production rollout.

## 3. Egress vs. Replication Break-Even (Formula #4)

Decide mathematically when to **FEDERATE** in place vs. **REPLICATE** to GCS `us-central1` (`lakehouse_lab.medallion_model.cross_cloud_egress_breakeven`, using illustrative `2026-11-26` rates: internet egress `$0.09/GiB`, CCI `$0.02/GiB`, GCS Standard `$0.02/GiB-mo`, Rapid Cache `$0.045/GiB-mo`):

```python
from lakehouse_lab.medallion_model import cross_cloud_egress_breakeven

res = cross_cloud_egress_breakeven(
    dataset_size_tb=20.0,
    monthly_scan_tb=80.0,
    cache_hit_rate=0.75,
    use_cci=True,
)
# Returns: federated_monthly_usd, replicated_monthly_usd, uncached_egress_tb,
#          breakeven_cache_hit_rate, recommended_strategy ("FEDERATE" | "REPLICATE")
```

- **Federate** when `monthly_scan_tb` is low-to-moderate relative to `dataset_size_tb`, data residency blocks copying, or cache hit rate exceeds `breakeven_cache_hit_rate` (especially over CCI).
- **Replicate (or use Cross-Cloud MV Replicas)** when repeated full-table BI/ML scans drive uncached egress above `GCS storage + incremental CDC transfer`.

## 4. Zero-Downtime Migration & CDC Tooling Matrix (Module `08`)

| Source Estate | Recommended Migration Tool | Mode / Format | Critical Contract / Break-It Trap |
| :--- | :--- | :--- | :--- |
| **SQL Dialects (Databricks, Snowflake, Hive, Redshift, Teradata)** | **BigQuery Batch & Interactive SQL Translator** + Migration Assessment | Automated DDL/DML/SQL transpilation | Pair every translated query with **3-layer parity validation**: row count, aggregate sums/min/max, and deterministic row-hash (`FARM_FINGERPRINT`) diff. |
| **Apache Iceberg (`S3` / `ADLS` / `GCS`)** | **Dataflow `ICEBERG_CDC`** (Beam `2.77.0+`, `merge-on-read`, `equality_columns`) + Job Builder YAML | Incremental CDC or `IcebergAddFiles` (in-place zero-copy for GCS Parquet) vs. `CopyFilesToGCS` | Use `register-table` (requires `roles/biglake.admin`) when Iceberg metadata already resides on `gs://` with zero byte movement. |
| **Delta Lake (`S3` / `ADLS` / `GCS`)** | **Dataflow `DELTA_LAKE_CDC`** (`ReadFromDeltaLake` Beam YAML) + `import-delta-lake-tables` | **Batch-only** incremental CDF sync | **Break-It `#13`:** `DELTA_LAKE_CDC` **rejects direct Amazon S3 URIs** — stage files to `gs://` via Storage Transfer Service first, verify **`delta.enableChangeDataFeed = true`** on the source Delta table, and reconcile manual schema-evolution drift prior to cutover. |
| **On-Prem Hadoop / HDFS / Cloudera / Hive** | **Storage Transfer Service (`tsop-agent` agent pools)** + **Lakehouse Hive Catalog Endpoint** (`about-spark-hive-metastore`) | Bulk + event-driven (`S3 SQS` / `Azure Event Grid`) | **Break-It `#14`:** STS event-driven transfers **do not automatically mirror source deletions** into GCS unless deletion sync is configured separately — schedule periodic reconciliation sweeps before cutover. Check `spark-hive-formats-types` and `spark-hive-limitations` for legacy SerDe gaps. |
| **Dataproc Metastore / External HMS** | `gcloud beta metastore services migrations start` & external metastore migration workflow | Managed metadata transfer | Freeze schema DDL during final delta sync and validate dual-read parity before redirecting Spark jobs. |
| **SaaS & Warehouse Bulk Loads** | **BigQuery Data Transfer Service (`DTS`)** & Cross-Cloud Transfer | Scheduled managed backfill + incremental | Use for S3, Redshift, Teradata, Google Ads, Campaign Manager, and scheduled GCS drops. |

### Four-Gate Platform Cutover Checklist (Databricks, AWS, Snowflake, Fabric)

1. **Gate 1 — Discovery & Dual-Location Design:** Map table sizes, update rates, SerDe/type gaps, and `us-central1` target layout; confirm egress TCO model.
2. **Gate 2 — Initial Load + Continuous CDC / Shadow Read:** Stage historical snapshots (`STS` / `register-table` / `IcebergAddFiles`), turn on CDC sync, and replay production BI/SQL workloads in shadow mode.
3. **Gate 3 — Automated Parity Sign-Off:** Zero unexplained diffs on row counts, business KPI aggregates, null ratios, `FARM_FINGERPRINT` row hashes, and RLS/masking policies across `7`–`14` consecutive days.
4. **Gate 4 — Flip Consumers & Rehearse Rollback:** Redirect BI/agents to Lakehouse Gold (`P.C.N.T` / views), keep reverse-sync or read-only source fallback warm through one full billing/month-end close, then decommission legacy compute.

## Official Documentation

- [About Cross-Cloud Data Access](https://docs.cloud.google.com/lakehouse/docs/about-cross-cloud-data-access) · [Regions & Capabilities](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections) · [Query Remote Data](https://docs.cloud.google.com/lakehouse/docs/query-remote-data)
- [AWS Glue Setup](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-aws-glue) · [Databricks Setup](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-databricks) · [Snowflake Setup](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-snowflake) · [Workday Setup](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-workday)
- [SAP BDC Overview](https://docs.cloud.google.com/lakehouse/docs/sap-bdc-overview) · [Publish Data to SAP BDC](https://docs.cloud.google.com/lakehouse/docs/publish-data-to-sap-bdc) · [SAP BDC VPC-SC Config](https://docs.cloud.google.com/lakehouse/docs/vpc-sc-config-sap-bdc)
- [Register Table](https://docs.cloud.google.com/lakehouse/docs/register-table) · [Migrate Iceberg CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-iceberg-cdc) · [Migrate Delta Lake CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-delta-lake-cdc) · [Migrate Dataproc Metastore](https://docs.cloud.google.com/lakehouse/docs/migrate-dataproc-metastore) · [Spark Hive Metastore Endpoint](https://docs.cloud.google.com/lakehouse/docs/about-spark-hive-metastore)
- [Storage Transfer Service](https://docs.cloud.google.com/storage-transfer/docs/overview) · [Dataflow Job Builder YAML](https://docs.cloud.google.com/dataflow/docs/guides/job-builder-save-load-yaml) · [Delta Change Data Feed](https://docs.delta.io/delta-change-data-feed)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
