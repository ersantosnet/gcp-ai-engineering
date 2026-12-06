# ADR 01: Storage Formats, Cloud Storage Physics, and Dual-Location Topology

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Status:** Accepted (Baseline Production Architecture)
**Module Scope:** [Module 01 — Lakehouse Foundations and Storage Physics](../01_lakehouse_foundations_and_storage_physics/README.md) (`01.1`–`01.4`)
**Paired Lecture:** [Lecture 01 — Lakehouse Foundations and Storage Physics](../lectures/01_lakehouse_foundations_and_storage_physics.md)
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) | [Official References](../references/README.md)

## Context

An enterprise Google Cloud Lakehouse must serve SQL analysts on BigQuery, distributed ETL and ML teams on Managed Service for Apache Spark, streaming pipelines on Dataflow and Apache Flink, interactive SQL readers on Trino, and lightweight Python micro-ETL (`pyiceberg`, `deltalake`, `duckdb`) without duplicating petabytes across incompatible storage silos.

Four concrete architectural failure modes motivate an explicit, binding storage ADR before IAM, Medallion, or ingestion layers are deployed:

1. **Fragmented Table Formats and Legacy Catalog Lock-In:** Mixing unmanaged Parquet folders, legacy custom `BigQueryMetastoreCatalog` datasets, and proprietary tables breaks credential vending, cross-region disaster recovery, and consistent multi-engine writes.
2. **Flat Bucket Operations and Over-Broad Storage IAM:** Staging jobs on flat object buckets suffer O(N) directory renames, while granting bucket-wide `roles/storage.objectAdmin` leaks Bronze, Silver, and Gold zones across teams. Conversely, placing locked Bucket Lock (WORM) retention on mutable Iceberg table buckets blocks snapshot garbage collection and GDPR erasure.
3. **Storage Billing Surprises and Cross-Location Crashes:** Applying BigQuery `PHYSICAL` billing indiscriminately to high-churn Bronze datasets inflates monthly bills via Time Travel and mandatory 7-day Fail-Safe overhead, while mixing `US` multi-region public benchmarks with `us-central1` writable datasets triggers runtime BigQuery location-mismatch errors.
4. **Unchecked Small-File Proliferation and Unbounded Delete Files:** High-frequency streaming writes without compaction create tens of thousands of tiny Parquet files that stall metadata planning, and v2 positional/equality delete accumulation degrades read latency compared with Iceberg v3 `.puffin` binary deletion vectors.

## Decision

We standardize the Google Cloud Lakehouse storage foundation on **six binding architectural choices**:

1. **Standardize Open Multi-Engine Tables on the Lakehouse Iceberg REST Catalog (`P.C.N.T`):** Use the Lakehouse runtime catalog via the regional Apache Iceberg REST endpoint (`https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`) with 4-part `Project.Catalog.Namespace.Table` naming as the default open read/write tier, using **Iceberg v2** for production GA workloads and **Iceberg v3 `.puffin` binary deletion vectors** where Preview read/delete acceleration applies. Use **BigQuery Native Tables** where BigQuery-exclusive serving optimizations (search indexes, BI Engine, `RANGE` temporal SCD2, materialized serving) dominate, and **BigQuery Managed Iceberg Tables** when BigQuery is the sole writer (streaming via Storage Write API / Pub/Sub CDC) requiring customer-owned Parquet files.
2. **Enforce a Strict Dual-Location Topology:** Co-locate **all writable resources**—Cloud Storage HNS bucket, Managed Folders, BigQuery datasets, Cloud Resource Connection, Iceberg REST catalog, DLP templates, and Regional Model Armor—in single-region **`us-central1`**. Isolate read-only Borderless Lakehouse Public Datasets (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`) in the **`US`** multi-region behind `https://biglake.googleapis.com/iceberg/v1/restcatalog`, enforcing `x-goog-user-project` caller billing and `X-Iceberg-Access-Delegation: vended-credentials`. Guard SQL pre-execution with `lakehouse_lab.sql_guard.detect_cross_location_join()`.
3. **Provision HNS + UBLA + Enforced PAP with Managed Folders and Separated WORM:** Enable Hierarchical Namespace (`hierarchical_namespace { enabled = true }`), Uniform Bucket-Level Access (`uniform_bucket_level_access = true`), and `public_access_prevention = "enforced"` on the primary `us-central1` Lakehouse bucket. Segment `bronze/`, `silver/`, and `gold/` prefixes with **Managed Folders** (paired with Iceberg credential vending for catalog-backed tables). Keep **Bucket Lock (WORM)** on a **dedicated immutable audit/raw archive bucket**—never on buckets hosting mutable Iceberg snapshots—and enable **Rapid Cache** selectively for hot zonal read fanout, **Autoclass** only for cold/unpredictable archive prefixes, **Dual-Region Turbo Replication** only where 15-minute cross-region RPO is contractually required, and **Storage Insights** for BigQuery-based orphan and small-file auditing.
4. **Tier BigQuery Storage Billing Models by Churn (`Formula #1`) and Guard Join Floors (`Formula #5`):** Set high-churn landing schemas (`lakehouse_bronze`) to `storage_billing_model = 'LOGICAL'`, and set low-churn, well-compressed curated schemas (`lakehouse_silver`, `lakehouse_gold`) to `storage_billing_model = 'PHYSICAL'` only when measured compression exceeds the break-even ratio $r_{\text{be}} = (p_{\text{phys}} / p_{\text{log}})(1 + \tau_{\text{tt}} + \tau_{\text{fs}})$. Enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default) in `lakehouse_lab` to accommodate BigQuery's `10 MiB` per-referenced-table minimum query charge.
5. **Enable Declarative Iceberg `table-options` and Strict Nested `table-rules`:** Configure `gcp.biglake.bigquery-dml.enabled = "true"`, `gcp.biglake.table-management.enabled = "true"`, `write.parquet.compression-codec = "zstd"`, `write.target-file-size-bytes = "268435456"` (`256 MB`), `history.expire.max-snapshot-age-ms = "432000000"` (`5` days; max recommended `7` days), and `history.expire.min-snapshots-to-keep = "1"`. Document and monitor the two management exclusions: (a) snapshot GC is skipped whenever WAP branches or tags exist, and (b) orphan files require scheduled Storage Insights cleanup. Validate all table paths against nested `gs://{namespace_path}/.../{table_name}` containment (`validate_table_rule_path()`) and accept automatic Lakehouse `/{random_suffix}` allocation; treat custom `write.data.path` settings cautiously pending environment-specific empirical verification.
6. **Support Zero-Copy Interoperability for Delta Lake and Unstructured Media:** Consume existing Delta Lake tables without file duplication via **Delta Lake 4.0 UniForm** (Iceberg metadata sidecar) or the Lakehouse Hive catalog endpoint (read-only in BigQuery), and catalog unstructured assets via **BigLake Object Tables** behind Cloud Resource Connections.

## Reference Storage Topology

```mermaid
flowchart TB
    subgraph USZone["Read-Only Public Zone (US Multi-Region)"]
        GEP["Global Iceberg REST Endpoint<br/>biglake.googleapis.com/iceberg/v1/restcatalog"]
        PUB1["gs://lakehouse-public-data<br/>(tpc_ds_1g, ga4, ml_datasets, geo)"]
        PUB2["gs://biglake-public-nyc-taxi-iceberg<br/>(public_data.nyc_taxicab)"]
        GEP --> PUB1
        GEP --> PUB2
    end

    subgraph RegZone["Writable Regional Spine (us-central1)"]
        REP["Regional Iceberg REST Endpoint<br/>biglake.us-central1.rep.googleapis.com"]
        subgraph GCSBucket["Primary Lakehouse Bucket (HNS + UBLA + Enforced PAP)"]
            MFB["Managed Folder: bronze/"]
            MFS["Managed Folder: silver/<br/>(Iceberg v2/v3 ZSTD 256 MB)"]
            MFG["Managed Folder: gold/<br/>(P.C.N.T + .puffin DV)"]
            RC["Optional Zonal Rapid Cache (SSD)"]
        end
        WORM["Dedicated Archive Bucket<br/>(Bucket Lock WORM + Autoclass)"]
        subgraph BQZone["BigQuery Datasets (us-central1)"]
            BQB["lakehouse_bronze (LOGICAL)"]
            BQS["lakehouse_silver (PHYSICAL + RANGE SCD2)"]
            BQG["lakehouse_gold (PHYSICAL)"]
            OBJ["BigLake Object Tables & Delta External"]
        end
        SI["Storage Insights Inventory -> BigQuery"]

        REP --> MFS
        REP --> MFG
        GCSBucket --> RC
        GCSBucket --> SI
        BQZone -.->|"Cloud Resource Connection"| GCSBucket
    end

    GUARD["sql_guard.detect_cross_location_join()<br/>Blocks US <-> us-central1 Single-Query Joins"]
    USZone --- GUARD --- RegZone
```

## Alternatives Considered and Rejected

| Option | Decision | Rationale for Rejection / Narrow Scoping |
| :--- | :---: | :--- |
| **Put all writable datasets in `US` multi-region to join directly with public datasets** | Rejected | Breaks alignment with single-region Iceberg REST endpoints (`biglake.{region}.rep.googleapis.com`), prevents same-region Datastream `blmtConfig`, adds cross-region compute/storage latency against `us-central1` Spark/Dataflow/DLP/Model Armor, and weakens single-region residency controls. |
| **Standardize on Custom Iceberg Catalog for BigQuery (`BigQueryMetastoreCatalog`)** | Rejected for greenfield | Legacy endpoint lacks short-lived credential vending and Managed Disaster Recovery. Retain only during transitional migration of existing deployments. |
| **Use Apache Hudi as the primary GCP multi-engine table format** | Rejected | Lacks native Lakehouse Iceberg REST catalog integration, BigQuery-native managed DML, and credential vending; teams with existing Hudi lakes should convert or federate via Spark rather than adopting Hudi for new GCP lakehouses. |
| **Provision legacy GCE Dataproc (YARN) clusters for standard batch storage writes** | Rejected as default | Adds idle VM spend, OS patching, and cluster management overhead compared with Managed Service for Apache Spark + Lightning Engine. |
| **Apply BigQuery `PHYSICAL` billing to every dataset unconditionally** | Rejected | High-churn Bronze datasets with frequent `MERGE` or overwrite jobs accumulate `7`-day Time Travel plus mandatory `7`-day Fail-Safe physical bytes that exceed `LOGICAL` pricing when compression falls below $r_{\text{be}}$. |
| **Enable Bucket Lock (WORM) on the active Iceberg REST catalog bucket** | Rejected | Locked retention prevents Iceberg snapshot expiration, orphan-file deletion, and GDPR crypto/physical erasure. Isolate WORM compliance inside a separate raw archive bucket. |
| **Use flat GCS buckets with legacy object ACLs for Medallion prefixes** | Rejected | Slow O(N) directory renames in Spark/Hadoop staging and brittle per-object ACL sprawl; Managed Folders (requiring UBLA) + HNS + Iceberg credential vending deliver stronger isolation and atomic folder renames. |

## Seven-Dimension Architectural Placement

| Dimension | Adopted Pattern in ADR 01 | Concrete Mechanism |
| :--- | :--- | :--- |
| **1. Medallion Tiering** | Hybrid | Dedicated WORM archive bucket when legally required; single HNS bucket with Managed Folders (`bronze/`, `silver/`, `gold/`) and logical `P.C.N.T` namespaces for active Lakehouse tiers |
| **3. Compute & Storage Billing** | Hybrid | Dataset-level `LOGICAL` (Bronze) vs. `PHYSICAL` (Silver/Gold); `x-goog-user-project` caller billing header on REST; `>= 50 MiB` `maximum_bytes_billed` guardrail |
| **4. Dev / QA / Prod Promotion** | Copy-on-Write / Zero-Copy | Iceberg snapshot IDs and WAP branches (with monitoring so long-lived tags do not stall auto-GC permanently) |
| **5. Sharing & Borderless Access** | Pure Logical (Public Read) | `US` public Iceberg REST catalogs probed read-only with `vended-credentials` delegation, never copied wholesale |
| **6. Security & Compliance** | Hybrid | UBLA + enforced PAP + nested `table-rules` containment + automatic `/{random_suffix}` + `roles/biglake.admin` gate on `biglake.tables.register` |

## Operational Consequences, Quotas, and Risks

### Positive Consequences

- Zero-copy multi-engine reads and writes across BigQuery, Managed Spark, Flink, Trino, and JVM-free Python (`pyiceberg`, `duckdb`, `deltalake`).
- Predictable single-region latency, VPC Service Controls compatibility, and explicit cost envelopes (`Formula #1`, `Formula #3`, `Formula #5`).
- Lower read amplification and smaller delete metadata via Iceberg v3 `.puffin` Roaring-bitmap deletion vectors.

### Accepted Trade-Offs and Mitigations

- **WAP Branch/Tag Auto-GC Pause:** Enabling `gcp.biglake.table-management.enabled` does not expire snapshots while tags or branches exist. **Mitigation:** Automate branch cleanup immediately after WAP publish and alert via `INFORMATION_SCHEMA.JOBS` plus snapshot-count checks when snapshot age exceeds `7` days.
- **No Automatic Orphan File Cleanup:** Aborted writers leave unreferenced Parquet files in GCS. **Mitigation:** Query Storage Insights inventory tables against Iceberg `files` metadata tables and delete only unreferenced files older than a safe retention grace period (`>= 7` days).
- **Coalesce Compaction vs. Sort Order:** Automatic coalesce targets `256 MB` files (triggered below `50%` average size or every `24h`) using `zstd` or `snappy` only, without guaranteeing preservation of z-ordering or linear sort layouts. **Mitigation:** Run explicit Spark `rewrite_data_files(strategy => 'sort')` on clustering-sensitive Gold tables.
- **Spark `rest.auth.type` Client Split:** `spark-sql` CLI uses `"google"` while `DataprocSparkSession` uses `"org.apache.iceberg.gcp.auth.GoogleAuthManager"`. **Mitigation:** Generate properties exclusively through `lakehouse_lab.catalog_ops.build_spark_iceberg_catalog_config()`.
- **Regional Endpoint Expansion & Quotas:** Monitor [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints) and [Lakehouse Quotas](https://docs.cloud.google.com/lakehouse/docs/quotas) before deploying into additional regions or scaling commit rates; keep Iceberg client libraries aligned (`1.9` vs. `1.10+`).

## Storage Parameter Baseline and IAM / VPC-SC Invariants

The table pins the concrete production settings enforced across `infra/main.tf`, `data/seed_lakehouse_tables.sql`, and `lakehouse_lab/`.

| Layer | Parameter / Control | Pinned Production Value | Operational Rationale |
| :--- | :--- | :--- | :--- |
| **Iceberg REST Endpoint** | Regional URI (`us-central1`) | `https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog` | Anchors control-plane metadata inside one region and aligns with VPC-SC |
| **Public Read-Only REST** | Global URI (`US`) | `https://biglake.googleapis.com/iceberg/v1/restcatalog` | Serves `gs://lakehouse-public-data` (`22` namespaces) & `nyc-taxi-iceberg` |
| **REST Request Headers** | Billing & Delegation | `x-goog-user-project` + `X-Iceberg-Access-Delegation: vended-credentials` | Attributes caller quota/billing and requests short-lived downscoped tokens |
| **Primary GCS Bucket** | HNS / UBLA / PAP | `hierarchical_namespace=true`, `ubla=true`, `pap="enforced"` | Atomic $O(1)$ directory renames, higher initial QPS, zero public access |
| **Managed Folders** | Prefix IAM | `bronze/`, `silver/`, `gold/` (`google_storage_managed_folder`) | Prefix-scoped IAM supporting both flat and HNS buckets once UBLA is enabled |
| **Compliance Archive** | WORM & Tiering | Separate bucket with locked `retention_policy` + optional Autoclass | Preserves legal immutability without blocking Iceberg snapshot GC or GDPR erasure |
| **BigQuery Storage Billing** | Dataset Model | `LOGICAL` (`lakehouse_bronze`); `PHYSICAL` (`lakehouse_silver`/`gold`) | Prevents Time Travel + mandatory 7-day Fail-Safe billing spikes on high-churn ingest |
| **BigQuery Query Floor** | Cost Cap Guardrail | `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default) | Accommodates `10 MiB` per-referenced-table minimum on multi-table joins |
| **Iceberg Table Options** | Auto Table Mgmt | `table-management=true`, `bigquery-dml=true`, `zstd`, `256 MB`, `5d` GC | Bounds small-file planning latency and snapshot storage growth |
| **Iceberg Table Rules** | Containment & Register | Nested `gs://{namespace_path}/.../{table}` + `/{random_suffix}`; `roles/biglake.admin` | Eliminates cross-namespace path collisions and restricts `biglake.tables.register` |

### IAM, VPC Service Controls, and Re-Evaluation Triggers

1. **Zero Static Service Account Keys:** Compute engines authenticate through attached Google Cloud Service Accounts, Workload Identity Federation (WIF), or IAM Agent Identity—never exported JSON key files.
2. **Least-Privilege Separation Between Storage and Catalog:** Direct Cloud Storage bucket roles (`roles/storage.objectViewer` / `objectUser`) belong strictly to ingestion writers on Managed Folders and BigQuery Cloud Resource Connections. Multi-engine Iceberg REST readers obtain short-lived table-scoped tokens via Credential Vending rather than broad bucket grants (audited in Break-It `02.2`).
3. **Single-Region VPC Service Controls Readiness:** Co-locating `biglake.googleapis.com`, `bigquery.googleapis.com`, `storage.googleapis.com`, `dataplex.googleapis.com`, `dlp.googleapis.com`, and `modelarmor.googleapis.com` in `us-central1` simplifies perimeter ingress/egress design (detailed in ADR `02`).
4. **Re-Evaluation Triggers:** Revisit this ADR when:
   - A regulated workload requires cross-region RPO `<= 15` minutes (promote target bucket to Dual-Region with `rpo = "ASYNC_TURBO"` and pair with Lakehouse Managed Disaster Recovery).
   - A high-fanout workload hits repeated zonal read bottlenecks or inter-region read fees above `2.75` reads/month (attach zonal **Rapid Cache**).
   - Measured 14-day steady-state compression in `INFORMATION_SCHEMA.TABLE_STORAGE` drops below $r_{\text{be}}$ on a `PHYSICAL` dataset (schedule switch back to `LOGICAL`, respecting the `24`-hour propagation window and `14`-day cooldown).
   - Iceberg v3 `.puffin` deletion vectors or Lakehouse `table-options` advance from Preview to GA, or custom `write.data.path` behavior is empirically verified for the target catalog release.
   - An existing customer deploys into a newly added Google Cloud region (verify against [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints) before provisioning).

## Verification and Compliance Checks

1. **Dual-Location Enforcement:** `LakehouseConfig.from_env()` normalizes blank/`"global"` `region` to `"us-central1"` and sets `regional_rest_endpoint == "https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog"`.
2. **Pre-Flight Cross-Location Guard:** `detect_cross_location_join()` catches any statement mixing `US` public dataset markers (`lakehouse-public-data`, `biglake-public-nyc-taxi-iceberg`, `nyc_taxicab`, `tpc_ds_1g`) with `us-central1` writable schemas (verified in Lesson `01.3`).
3. **Storage & IaC Baseline:** Core `infra/main.tf` enforces `hierarchical_namespace { enabled = true }`, `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, `user_project_override = true`, `billing_project = var.project_id`, and `google_storage_managed_folder` for `bronze/`, `silver/`, and `gold/`.
4. **Table Options & Rules Guards:** `build_table_options_payload()` rejects `enable_table_management=True` when `enable_bigquery_dml=False` and restricts codecs to `zstd`/`snappy`; `validate_table_rule_path()` rejects sibling-bucket and `..` traversal escapes (verified in Lesson `01.4`).
5. **Analytical Models:** Deterministic sizing outputs in `lakehouse_lab.medallion_model` match [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md) and `lakehouse_lab/pricing.json`.

## Official Documentation References

- [About Iceberg REST Catalog Endpoint](https://docs.cloud.google.com/lakehouse/docs/about-iceberg-rest-catalog-endpoint)
- [About Custom Iceberg Catalog Endpoint](https://docs.cloud.google.com/lakehouse/docs/about-custom-iceberg-catalog-endpoint)
- [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints)
- [Lakehouse Quotas](https://docs.cloud.google.com/lakehouse/docs/quotas)
- [Configure Table Options](https://docs.cloud.google.com/lakehouse/docs/table-options)
- [Table Management and Security Rules](https://docs.cloud.google.com/lakehouse/docs/table-rules)
- [Use Iceberg v3 Binary Deletion Vectors](https://docs.cloud.google.com/lakehouse/docs/use-iceberg-v3-binary-deletion-vectors)
- [Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
