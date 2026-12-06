# Lecture 07 — Borderless Cross-Cloud Lakehouse Federation

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Lectures Hub](./README.md) · [Module 07 Index](../07_borderless_cross_cloud_lakehouse_federation/README.md) · [ADR 07](../architectures/07_borderless_cross_cloud_federation_and_sap_bdc_adr.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Official References](../references/README.md)

## Chapter Summary & Learning Outcomes

Most large enterprises operate multi-cloud and multi-SaaS estates by history, acquisition, or regulatory design: operational logs and transactional data lakes land on Amazon S3 or Azure ADLS Gen2, data engineering teams collaborate in Databricks Unity Catalog or Snowflake, finance and supply-chain ledgers sit in SAP Business Data Cloud (BDC), workforce tables reside in Workday, and customer profiles live in Salesforce Data 360. Copying every table into one cloud before running a single join introduces duplicate storage bills, multi-hour synchronization lag, brittle schema-drift pipelines, and parallel access-control lists that drift out of compliance.

Google Cloud's **Borderless Lakehouse** replaces wholesale "copy everything first" pipelines with selective, zero-copy federation backed by open catalog protocols (**Apache Iceberg REST** and **Delta Sharing**), automatic regional caching, keyless identity, and principled FinOps boundaries. After reading this chapter, you will be able to:

1. Distinguish the three Borderless Lakehouse pillars—**BigQuery Cross-Cloud Connections (GA Nov 2026)**, **Lakehouse Federated Catalogs (`CATALOG_TYPE_FEDERATED`)**, and **Cross-Cloud Materialized View Replicas**—and decide when to pair them with **Pub/Sub Cross-Cloud Import Topics** or **Cross-Cloud Interconnect (CCI)**.
2. Apply **Formula `#4`** (`cross_cloud_egress_breakeven`) to determine whether a workload should **federate in place** (with or without CCI) or **replicate selectively** to Cloud Storage.
3. Design bidirectional **Databricks Unity Catalog** interoperability across AWS, GCP, Azure, and SAP Databricks without hitting the GCP-only workspace scope trap on `GOOGLE_CLOUD_LAKEHOUSE`.
4. Architect Iceberg REST federation for **Snowflake Horizon Catalog** and **Apache Polaris**, alongside **Azure ADLS Gen2 / Microsoft Fabric OneLake** interoperability.
5. Engineer bidirectional **SAP BDC** query and zero-copy data product publish (including Workload Identity Federation, non-nullable `identifier-field-ids`, and directional VPC Service Controls rules), **Workday Data Lake** queries, and **Salesforce Data 360** (`DLO`/`DMO`/`CIO`) federation.

## 🧠 Intuition First: The Interlibrary Loan vs. Buying the Book

Think of a university research library deciding how to serve readers who cite books housed at partner universities.

- **Pure Physical Copy (Bulk ETL / CDC Replication)** buys a personal copy of every volume in every partner catalog and builds extra shelves to store them. It pays off for textbooks assigned to hundreds of students every week, because shipping the same book fifty times costs far more than owning one copy.
- **Borderless Federation (Zero-Copy Query)** operates an express interlibrary loan desk. The reader inspects a unified card catalog (**Lakehouse Federated Catalog**), requests only the exact chapters referenced by their filter (**predicate and column pushdown** over Parquet/Iceberg), and reads them inside the local reading room (**BigQuery Cross-Cloud Connections** executing compute inside your Google Cloud region).
- **Lakehouse Caching & Cross-Cloud Materialized View Replicas** act as the library's short-term reserve shelf. The first reader pays the cross-cloud transit fee; the next twenty readers read the encrypted regional copy at local storage speed and zero repeat egress.
- **Cross-Cloud Interconnect (CCI)** replaces commercial parcel postage (public internet egress) with a dedicated campus courier van—dropping per-gigabyte transit cost, bounding latency jitter, and keeping bytes off the public internet.

Every architectural choice in Module `07` boils down to two questions: *how often are the same remote bytes re-read?* and *who owns the authoritative write transaction and governance policy?*

> **Math Intuition & Go Deeper:** Connect fixed-vs.-variable amortization, cache hit-rate break-even curves, and partition-pruned remote reads to [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## 1. The Three Pillars of the Borderless Lakehouse

Rather than deploying remote compute clusters inside third-party clouds to inspect external files, Google Cloud centralizes analytical compute inside your chosen Google Cloud region (`us-central1` throughout this workshop) and federates metadata and pruned byte ranges over open protocols.

```mermaid
flowchart TB
    subgraph Control["Control Plane (Metadata & Auth)"]
        IRC["Apache Iceberg REST Protocol<br/>(AWS Glue, Databricks IRC,<br/>Snowflake Horizon, Polaris)"]
        DS["Delta Sharing Protocol<br/>(SAP BDC, OpenSharing,<br/>Fabric OneLake)"]
        CONN["BigQuery Cross-Cloud Connections<br/>(GA Nov 2026: S3, Azure Blob,<br/>Salesforce Data 360)"]
    end

    subgraph Runtime["Google Cloud Regional Runtime (us-central1)"]
        CAT["Lakehouse Federated Catalog<br/>CATALOG_TYPE_FEDERATED<br/>(4-part P.C.N.T)"]
        CACHE["Encrypted Regional Lakehouse Cache<br/>(Google-managed keys)"]
        ENG["BigQuery Compute (Slots / AI / BI)<br/>& Managed Service for Apache Spark"]
        MVR["Cross-Cloud Materialized<br/>View Replicas"]
    end

    subgraph Stream["Event-Driven Cross-Cloud Ingestion"]
        PS["Pub/Sub Cross-Cloud Import Topics<br/>(aws-kinesis, amazon-msk,<br/>azure-event-hub, confluent-cloud)"]
    end

    IRC --> CAT
    DS --> CAT
    CONN --> CACHE
    CAT --> CACHE
    CACHE --> ENG
    ENG --> MVR
    PS --> ENG
```

### Pillar Comparison

The table summarizes how the three query pillars differ in protocol, scope, and ideal workload shape.

| Pillar | Primary Protocol / Mechanism | Remote Sources Covered | Compute & Cache Behavior | Feature Parity & Best Fit |
| :--- | :--- | :--- | :--- | :--- |
| **BigQuery Cross-Cloud Connections (GA Nov 2026)** | Managed BigQuery connection reading remote object stores & SaaS stores | Amazon S3, Azure Blob Storage, Salesforce Data 360 | Runs in your GCP region (`us-central1`) with automatic caching | Full parity for BigQuery SQL joins, Gemini AI functions, RLS/masking, and MVs; ideal for object-store and Data 360 reads |
| **Lakehouse Federated Catalogs** (`CATALOG_TYPE_FEDERATED`) | Synchronizes remote catalog metadata into Lakehouse runtime catalog | AWS Glue, Databricks Unity Catalog, Snowflake Horizon, Workday Data Lake, SAP BDC (Delta Sharing) | Shared metadata across BigQuery & Managed Spark; automatic Lakehouse caching (Google-managed keys) | Eliminates per-table external DDL; exposes remote namespaces under 4-part `P.C.N.T` with schema discovery |
| **Cross-Cloud Materialized View Replicas** | Incremental regional replica over remote BigLake / S3 / Iceberg tables | High-read Amazon S3 & Iceberg sources | Pre-computed results stored in BigQuery Capacitor storage in `us-central1` | Sub-second BI serving and predictable egress cap when many dashboards query the same hot remote table |

### Streaming Cross-Cloud Events & Network Transport

Table federation solves analytical reads over historical and batch-updated tables. When operational events originate on non-GCP message brokers, **Pub/Sub Cross-Cloud Import Topics** ingest streams natively without deploying custom connector VMs across four external source types:

- **`aws-kinesis`:** Pulls shards directly from Amazon Kinesis Data Streams via AWS IAM role assumption.
- **`amazon-msk`:** Consumes topics from Amazon Managed Streaming for Apache Kafka (MSK) using keyless auth or SASL credentials.
- **`azure-event-hub`:** Reads partitions from Azure Event Hubs via Microsoft Entra ID federation.
- **`confluent-cloud`:** Ingests managed Kafka streams from Confluent Cloud into regional Pub/Sub topics feeding BigQuery Managed Iceberg subscriptions.

For the underlying network transport, **TLS over the public internet** gets prototypes running fast, while **Cross-Cloud Interconnect (CCI)**—available as **Dedicated CCI** (direct physical Layer 2 ports) or **Partner CCI** (carrier-provisioned circuits)—provides predictable private bandwidth, lower source-cloud egress rates (AWS Direct Connect / Azure ExpressRoute equivalent pricing tiers), and compliance with zero-public-internet mandates.

## 2. Operational FinOps: Egress vs. Cache Hit-Rate Break-Even (Formula `#4`)

Federating a table eliminates duplicate storage costs at the price of reading uncached byte ranges across cloud boundaries. Let $D$ be the remote dataset size (`TiB`), $S$ the monthly scanned volume after partition pruning and column projection (`TiB/month`), $h \in [0, 1]$ the regional Lakehouse cache hit rate, $r_{\text{egress}}$ the source-cloud egress rate (`USD/TiB`, lower over CCI than public internet), $r_{\text{gcs}}$ the Cloud Storage Standard rate (`USD/TiB-month`), and $r_{\text{cache}}$ the regional cache footprint rate (`USD/TiB-month`, amortized at a `0.25` active-working-set factor in `lakehouse_lab.medallion_model`).

$$C_{\text{fed}} = S (1 - h) \cdot r_{\text{egress}} + 0.25 \cdot D \cdot h \cdot r_{\text{cache}}$$

$$C_{\text{rep}} = D \cdot r_{\text{gcs}} + 0.10 \cdot D \cdot r_{\text{egress}}$$

Assuming a `10%` monthly incremental CDC refresh rate on the replicated baseline, ignoring the small cache working-set term yields the clean break-even hit rate:

$$h^{*} = \max\left(0, \min\left(1, 1 - \frac{C_{\text{rep}}}{S \cdot r_{\text{egress}}}\right)\right)$$

```python
from lakehouse_lab.medallion_model import cross_cloud_egress_breakeven

for use_cci in (False, True):
    res = cross_cloud_egress_breakeven(
        dataset_size_tb=20.0,
        monthly_scan_tb=60.0,
        cache_hit_rate=0.75,
        use_cci=use_cci,
    )
    print(f"cci={use_cci} -> {res}")
```

### Reading the Formula Like an Architect

Three operational levers dominate every cross-cloud FinOps review:

1. **Prune Before Crossing the Wire:** Partitioning by event date, clustering on selective keys, and projecting `5` columns out of `80` shrinks $S$ by `10x–50x` before caching even engages.
2. **Watch the Scan-to-Size Ratio ($S / D$):** Cold regulatory archives or ad-hoc exploration tables ($S < 0.3 D$) almost always favor **`FEDERATE`**, even with `0%` cache hits. Hot operational Gold tables scanned dozens of times daily ($S > 5 D$) demand high cache hit rates ($h > 0.85$), a **Cross-Cloud Materialized View Replica**, or scheduled **CDC replication** (Module `08`).
3. **Separate Rate Reduction from Architecture Choice:** Switching from public internet to **Cross-Cloud Interconnect** lowers $r_{\text{egress}}$ in *both* $C_{\text{fed}}$ and the incremental CDC term of $C_{\text{rep}}$, dramatically reducing total dollars spent while gently shifting the crossover toward federation because fixed Cloud Storage cost $D \cdot r_{\text{gcs}}$ stays constant.

## 3. AWS Glue & Amazon S3 Federation Internals

Connecting Google Cloud Lakehouse to **AWS Glue** and **Amazon S3** uses `CATALOG_TYPE_FEDERATED` in `google_biglake_iceberg_catalog` (see [`infra/modules/cross_cloud_federation/main.tf`](../infra/modules/cross_cloud_federation/main.tf)) paired with `glue_catalog_info` (`aws_region`, `aws_role_arn`, `warehouse`) and a **co-located regional Secret Manager secret** (`google_secret_manager_regional_secret` in `us-central1`) or AWS STS role-assumption trust policy.

### Authentication & Least-Privilege Flow

1. **Identity Binding:** The GCP BigLake federated catalog service identity or Workload Identity Federation provider exchanges a short-lived signed OIDC token for temporary AWS STS credentials by assuming a dedicated least-privilege AWS IAM role (`aws_role_arn`) scoped to `glue:GetDatabase*`, `glue:GetTable*`, `s3:GetObject`, and `s3:ListBucket` on the exact target bucket prefixes.
2. **Region Pairing:** Pair `aws_region` geographically close to your GCP region (for example, AWS `us-east-1` / `us-east-2` with GCP `us-east4` or `us-central1`) following the official [regions and capabilities matrix](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections) to control tail latency and verify supported capabilities.
3. **Caching & Query Execution:** When BigQuery evaluates a `SELECT` against `` `project.glue_fed_cat.sales_db.orders` ``, the Lakehouse runtime catalog resolves the current Iceberg `metadata.json` snapshot, checks the encrypted regional Lakehouse cache, fetches only missing Parquet row groups from S3, and executes joins, window functions, and BigQuery AI calls directly on regional GCP slots.

### Break-It `#12a` Forensics — Regional Secret Manager Location Mismatch

- **Failure Mode:** Engineers create a Secret Manager secret using default **global** replication (`projects/PROJECT_ID/secrets/fed-creds`) or in a different region (`projects/PROJECT_ID/locations/us-east1/secrets/fed-creds`), then pass its resource name to a federated catalog pinned to `primary_location = "us-central1"`.
- **Root Cause:** Federated catalog credential resolution enforces strict regional affinity so secret payloads stay inside the catalog's data-residency region and survive control-plane isolation.
- **Fix:** Provision `google_secret_manager_regional_secret` with `location = var.region` (`us-central1`), upload secret versions out of band (never storing plaintext tokens in Terraform state), and grant `roles/secretmanager.secretAccessor` scoped strictly to the catalog's regional secret resource.

## 4. Bidirectional Databricks Unity Catalog Federation

Enterprises frequently run **Databricks Unity Catalog** alongside Google Cloud Lakehouse—spanning workspaces on **AWS, Google Cloud (GCP), Microsoft Azure, and SAP Databricks**. Module `07.2` treats interoperability strictly in **both directions**, because each direction relies on a different protocol, compute owner, and workspace constraint.

```mermaid
flowchart LR
    subgraph Inbound["Direction A: GCP Reads Databricks (AWS / GCP)"]
        UC1["Databricks Unity Catalog<br/>(EXTERNAL USE SCHEMA +<br/>Delta UniForm v3)"]
        IRC1["Unity IRC Endpoint<br/>(uniformIcebergRestCatalog)<br/>Temporary Vended Creds"]
        BL1["GCP Lakehouse Federated Catalog<br/>(CATALOG_TYPE_FEDERATED)<br/>us-central1"]
        BQ1["BigQuery & Managed Spark<br/>(Read-Only Remote Queries)"]
        UC1 --> IRC1 --> BL1 --> BQ1
    end

    subgraph Outbound["Direction B: Databricks on GCP Reads Lakehouse"]
        GCS2["GCS Iceberg Tables<br/>bl:// · gs:// · bq://"]
        BL2["Lakehouse Runtime Catalog<br/>(roles/biglake.viewer +<br/>roles/bigquery.dataViewer)"]
        UC2["Databricks on GCP ONLY<br/>GOOGLE_CLOUD_LAKEHOUSE<br/>Foreign Catalog"]
        DBXC["Databricks Compute<br/>(Direct GCS Iceberg Reads)"]
        GCS2 --> BL2 --> UC2 --> DBXC
    end
```

### Direction A: Google Cloud Queries Databricks Unity Catalog

- **Delta UniForm (Iceberg Compatibility):** Enabling UniForm via `ALTER TABLE` exposes Delta Lake tables as Apache Iceberg metadata snapshots **without rewriting underlying Parquet files**. Managed Delta Lake tables with UniForm support **Iceberg v3** capabilities including deletion vectors, the `VARIANT` semi-structured type, and row lineage.
- **Unity Catalog IRC Endpoint (`uniformIcebergRestCatalog`):** Exposes managed Iceberg tables (read/write/create for compatible external engines) and UniForm-enabled Delta Lake tables (read-only). Granting **`EXTERNAL USE SCHEMA`** authorizes Unity Catalog to issue temporary **vended credentials** scoped strictly to underlying storage files.
- **Knowledge Catalog Metadata Enrichment:** Separately from runtime query federation, **BigQuery Data Transfer Service** (`dataSourceId: "databricks_unity"`) imports metastores, catalogs, schemas, Delta/Iceberg/streaming/feature tables, views, volumes, functions, and procedures across **GCP, Azure, and AWS** into Knowledge Catalog for unified search. Note documented limits: lineage, Genie semantic tags, and automatic entry-link stitching to Lakehouse Iceberg REST entries are not imported automatically.

### Direction B: Databricks Queries Google Cloud Lakehouse

- **`GOOGLE_CLOUD_LAKEHOUSE` Catalog Federation (Direct GCS Reads):** Maps Google Cloud Lakehouse catalogs as read-only foreign tables under Unity Catalog's three-level namespace (`<foreign-catalog>.<schema>.<table>`), executing queries exclusively on **Databricks compute** directly over Cloud Storage. Supports three warehouse URI schemes:
  1. `bl://projects/<project-id>/catalogs/<catalog-id>` — Lakehouse Iceberg REST catalogs (`roles/biglake.viewer` + GCS external location).
  2. `gs://<bucket-name>` — GCS bucket-backed Iceberg catalogs.
  3. `bq://projects/<project-id>` — BigQuery-managed Apache Iceberg tables (additionally requires `roles/bigquery.dataViewer` on the storage service account).
- **BigQuery Query Federation (JDBC Pushdown):** A separate pattern that pushes SQL predicates down to BigQuery over JDBC, executing across *both* Databricks and BigQuery compute—useful when querying BigQuery native Capacitor tables or views not materialized as Iceberg.

### Break-It `#12b` Forensics — `GOOGLE_CLOUD_LAKEHOUSE` GCP-Only Workspace Scope Error

- **Failure Mode:** A platform team running Databricks on **AWS** or **Azure** copies a `CREATE CONNECTION ... TYPE GOOGLE_CLOUD_LAKEHOUSE` script and encounters a scope validation rejection.
- **Root Cause:** `GOOGLE_CLOUD_LAKEHOUSE` catalog federation is supported **only on Databricks workspaces hosted on Google Cloud** with Unity Catalog enabled.
- **Fix:** For Databricks on AWS or Azure, choose one of three supported cross-cloud patterns: (1) mount **OpenSharing** (Delta Sharing secured with OIDC federation), (2) use **BigQuery Query Federation** over JDBC when BigQuery slots should evaluate the query, or (3) replicate shared Gold outputs using Storage Transfer Service / Dataflow CDC (Module `08`). For **SAP Databricks**, use the native **SAP BDC Connector** over OpenSharing (mTLS + OIDC) with automatic sync of column comments, primary/foreign keys, and governance tags.

## 5. Snowflake Horizon, Apache Polaris & Azure / Microsoft Fabric OneLake

### Snowflake Horizon Catalog & Apache Polaris (Iceberg REST)

Snowflake deployments on **AWS** and **Google Cloud** expose Iceberg-managed tables through **Snowflake Horizon Catalog**, while open multi-engine teams often self-host or consume **Apache Polaris** (the open-source Apache Iceberg REST catalog originated alongside Horizon). Both conform to the open Iceberg REST specification (`v1/config`, namespace listing, table metadata resolution, and OAuth2 / OIDC bearer tokens):

- **Catalog Registration:** Configure a Lakehouse federated catalog pointing to the Horizon / Polaris REST endpoint with OAuth2 client credentials stored in a **co-located `us-central1` regional Secret Manager secret** (or federated OIDC/WIF token exchange where supported).
- **Credential Vending vs. External Volume IAM:** Prefer Iceberg REST vended credentials (`X-Iceberg-Access-Delegation: vended-credentials`) so BigQuery receives short-lived scoped tokens for the remote S3 or GCS external volume without static cloud access keys.
- **Common Snowflake Federation Failures:** Expired OAuth secrets, missing `USAGE` privileges on the catalog integration or Iceberg namespace, Snowflake network policies blocking GCP egress CIDRs (fixed by adding the documented GCP connection egress rules or routing over Private/CCI transport), and unrefreshed external Iceberg metadata pointers.

### Azure ADLS Gen2 & Microsoft Fabric OneLake Interoperability

Azure enterprises typically store analytical estates in **Azure Blob Storage / ADLS Gen2** or consolidated **Microsoft Fabric OneLake** (Delta Parquet and Iceberg metadata via OneLake table APIs / shortcuts). Google Cloud supports three interoperable access paths:

| Azure / Fabric Pattern | Access Path from Google Cloud | Auth & Network Model | When to Prefer |
| :--- | :--- | :--- | :--- |
| **BigQuery Cross-Cloud Connections (GA Nov 2026)** | BigQuery connection to Azure Blob Storage / ADLS Gen2 (`us-central1` compute + caching) | Microsoft Entra ID federated application identity + optional Partner/Dedicated CCI | Direct SQL, BigQuery AI, and MV joins over Parquet, Avro, CSV, or Iceberg files in Azure |
| **Iceberg REST / Delta Sharing Federation** | Federated catalog over OneLake Iceberg metadata or Delta Sharing endpoint | OIDC / Entra ID Workload Identity Federation + regional Secret Manager | Multi-table schema discovery without maintaining per-table external definitions |
| **Cross-Cloud MV Replica or BigQuery External Iceberg Table** | Pre-computed MV replica or explicit `CREATE EXTERNAL TABLE ... OPTIONS (format = 'ICEBERG')` | Entra ID federation + CCI | Hot dashboards needing sub-second reads, or standalone Iceberg tables outside a federated catalog |

Region-pair carefully (for instance, Azure `East US` / `Central US` with GCP `us-east4` / `us-central1`), enable **Private Link / ExpressRoute + Cross-Cloud Interconnect** when regulatory controls disallow public internet paths, and avoid cross-continent pairing that doubles RTT and egress tiers.

## 6. Enterprise SaaS & ERP Federation: SAP BDC, Workday & Salesforce Data 360

ERP, HR, and CRM platforms contain the highest-value business semantics in an enterprise—and historically forced the most fragile custom ABAP, OData, and REST extractors.

### SAP Business Data Cloud (BDC): Bidirectional Zero-Copy Sharing

SAP BDC integrates natively with Google Cloud Lakehouse in **two directions**:

1. **Inbound (Query SAP BDC from Google Cloud):** Registers a **Federated Delta Lake Catalog** in the Lakehouse runtime catalog speaking the open **Delta Sharing** protocol over SAP-hosted data products. BigQuery and Managed Spark query live SAP tables in place (`query-sap-data`) without staging ETL. **Knowledge Catalog** simultaneously ingests **SAP Core Schema Notation (CSN)** metadata and runs **AI Data Insights** (`dataplex-insights-support`) so human analysts and conversational AI agents preserve SAP business terms, currencies, and primary/foreign key semantics.
2. **Outbound (Zero-Copy Publish from Google Cloud to SAP BDC):** Publishes Lakehouse Iceberg REST catalogs or curated **Knowledge Catalog Data Products** for read-only discovery inside SAP BDC (for example, mounted as remote tables in **SAP Datasphere**) via `gcloud biglake data-product-sharing publish`. Four strict prerequisites apply:
   - **Workload Identity Federation (WIF):** Configure an IAM Workload Identity Pool and OIDC provider trusting the SAP BDC OIDC issuer (`google_iam_workload_identity_pool_provider.oidc` in `infra/modules/cross_cloud_federation/main.tf`).
   - **Same-Region Co-Location:** The Lakehouse catalog, GCS bucket, Knowledge Catalog Data Product, and SAP BDC endpoint region must match.
   - **Non-Nullable Primary Keys (`identifier-field-ids`):** Every published Iceberg table must declare non-nullable primary key columns in its Iceberg schema `identifier-field-ids`.
   - **Non-Empty Table:** Every published Iceberg table must contain at least one committed row.

### Directional VPC Service Controls for SAP BDC (`vpc-sc-config-sap-bdc`)

Unlike symmetric perimeter bridges, SAP BDC requires **explicit directional rules** aligned with the direction of data flow:

- **Querying SAP (BigQuery reads SAP BDC):** Add an **egress rule** on your GCP perimeter allowing `storage.googleapis.com` methods `google.storage.buckets.get`, `google.storage.objects.get`, and `google.storage.objects.list` against the external SAP-managed Cloud Storage buckets.
- **Publishing to SAP (SAP BDC reads GCP Lakehouse):** Add an **ingress rule** on your GCP perimeter allowing the SAP Workload Identity federated principal (`principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/POOL_ID/subject/SUBJECT`) to invoke `biglake.googleapis.com`.

### Break-It `#12c` Forensics — SAP BDC Publish Missing `identifier-field-ids`

- **Failure Mode:** `gcloud biglake data-product-sharing publish` fails schema pre-validation against a newly created Gold Iceberg table.
- **Root Cause:** Standard `CREATE TABLE` statements in Spark or SQL produce Iceberg schemas with `identifier-field-ids: []` (or reference nullable columns), and empty newly seeded tables have zero rows. SAP Datasphere / BDC remote table catalogs require deterministic non-nullable primary keys to emit valid CSN entity definitions.
- **Fix:** Mark primary key columns `NOT NULL`, set `identifier-field-ids` in the Iceberg table schema (`ALTER TABLE ... SET IDENTIFIER FIELDS ...`), commit at least one valid snapshot row, and run a local pre-publish contract validator before invoking the CLI.

### Workday Data Lake, Salesforce Data 360 & Cortex Framework

- **Workday Data Lake (Preview):** Connects via a Lakehouse cross-cloud federated connection (`set-up-cross-cloud-connection-workday`) so HR, headcount, and finance analysts join Workday workforce tables directly against BigQuery operational facts while retaining regional IAM and masking.
- **Salesforce Data 360 (`DLO` / `DMO` / `CIO`):** Integrates via zero-copy file/catalog federation and **BigQuery Cross-Cloud Connections (GA Nov 2026)** across all three Salesforce Data 360 object layers:
  - **Data Lake Objects (`DLO`):** Raw ingested event and CRM landing containers analogous to Bronze.
  - **Data Model Objects (`DMO`):** Harmonized Customer 360 canonical entities (Individual, Unified Account, Sales Order) analogous to Silver.
  - **Calculated Insight Objects (`CIO`):** Pre-aggregated multidimensional KPIs (Lifetime Value, Churn Propensity, Engagement Score) analogous to Gold.
- **Google Cloud Cortex Framework *(accelerator pointer)*:** When teams need pre-built BigQuery SQL reporting models, KPI views, Dataform/DAG templates, and entity mappings for **SAP ECC / S/4HANA** and **Salesforce** (rather than modeling raw ERP tables from scratch), deploy the open-source Google Cloud Cortex Framework templates over your federated or replicated SAP and Salesforce layers.
- **Apigee & Application Integration *(boundary distinction)*:** Borderless Lakehouse handles *analytical, bulk, and SQL/ML federation* across SaaS/ERP tables; use **Apigee** for external REST/GraphQL API gateway mediation and rate limiting, and **Application Integration** for transactional, low-latency, row-level SaaS workflow triggers (such as updating a single Salesforce opportunity or posting an SAP journal entry).

## 7. Four-Way Architectural Trade-Off Matrix (Dimension 5)

The table places every Module `07` capability along the workshop's four-pattern architectural spectrum.

| Pattern | Borderless Lakehouse Mechanism | Storage Footprint | Egress Profile | Governance & Latency |
| :--- | :--- | :--- | :--- | :--- |
| **Pure Physical** | Batch/CDC copies (`STS`, `DTS`, Dataflow CDC — Module `08`) | `2x` (source + GCS/BigQuery) | One-time seed + incremental CDC only | Local GCP latency; requires managing sync SLA & dual IAM |
| **Copy-on-Write / Zero-Copy Publish** | SAP BDC zero-copy publish, Cross-Cloud MV Replicas, Delta Sharing / OpenSharing | `1x` (or compact aggregated MV) | Refresh-only (MV) or consumer-driven | Strong contract enforcement (`identifier-field-ids`, WIF, VPC-SC) |
| **Pure Logical (Federation)** | BigQuery Cross-Cloud Connections (GA), Lakehouse Federated Catalogs (`CATALOG_TYPE_FEDERATED`) | `1x` (source stays single copy) | Proportional to $S(1 - h)$ uncached bytes | Instant zero-ETL onboarding; remote source availability & latency apply |
| **Hybrid Enterprise Default** | Federate cold/medium & SaaS tables; attach Lakehouse cache + CCI; materialize hot Gold tables as MV Replicas or CDC copies | `1.1x–1.3x` (only hot Gold copied) | Minimized via Formula `#4` cutoff | Single governance plane in Knowledge Catalog + predictable FinOps |

## 8. Review Questions & Worked Answers

1. **Q:** A `50 TiB` Amazon S3 Iceberg table is scanned for `15 TiB/month` total across quarterly compliance queries with a `20%` cache hit rate over public internet. Should you federate or replicate first?
   - **A:** Uncached egress is $15 \times (1 - 0.20) = 12\text{ TiB/month}$. Compare $C_{\text{fed}}$ against storing a full `50 TiB` GCS copy plus `5 TiB/month` (`10%`) incremental CDC egress via `cross_cloud_egress_breakeven()`. Because $S / D = 0.30$ is small, evaluate exact `pricing.json` outputs: if `12 TiB` of public internet egress exceeds `50 TiB` of GCS Standard (`~USD 1,024`) plus `5 TiB` CDC egress, pairing **Cross-Cloud Interconnect** (dropping $r_{\text{egress}}$ sharply) or pruning partitions to lower $S$ turns federation cheaper without maintaining a `50 TiB` duplicate copy.
2. **Q:** Why can a Databricks workspace on AWS *not* create a `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog, whereas Google Cloud *can* federate a Databricks Unity Catalog on AWS?
   - **A:** Direction A uses Unity Catalog's open `uniformIcebergRestCatalog` HTTP endpoint with `EXTERNAL USE SCHEMA` vended credentials over TLS or CCI, which works for Unity Catalog on both AWS and GCP. Direction B's `GOOGLE_CLOUD_LAKEHOUSE` direct-GCS catalog federation is scoped strictly to Databricks workspaces hosted on Google Cloud.
3. **Q:** You must both query SAP BDC Finance tables from BigQuery and publish a BigQuery-curated Demand Forecast Data Product back to SAP Datasphere inside an enforced VPC-SC perimeter. What directional rules are required?
   - **A:** Two separate directional rules: an **egress rule** permitting `storage.googleapis.com` (`buckets.get`, `objects.get`, `objects.list`) to read external SAP Cloud Storage buckets for inbound queries, and an **ingress rule** permitting the SAP WIF federated principal (`principal://iam.googleapis.com/...`) to call `biglake.googleapis.com` for outbound zero-copy publish.
4. **Q:** Which Salesforce Data 360 layer maps closest to a curated Silver canonical entity versus a Gold pre-aggregated metric?
   - **A:** **Data Model Objects (`DMO`)** represent harmonized canonical entities (Silver), **Calculated Insight Objects (`CIO`)** represent pre-aggregated business KPIs (Gold), and **Data Lake Objects (`DLO`)** hold raw ingested landing records (Bronze).
5. **Q:** An engineer deploys a `CATALOG_TYPE_FEDERATED` catalog in `us-central1` referencing a global Secret Manager secret and hits a startup error. What happened and how do you prevent recurrence?
   - **A:** Federated catalogs require a **regional** Secret Manager secret co-located in the exact `primary_location` (`us-central1`). Provision `google_secret_manager_regional_secret` with `location = var.region` in Terraform and validate location parity in CI before apply.

## Official Documentation References

- [About cross-cloud data access](https://docs.cloud.google.com/lakehouse/docs/about-cross-cloud-data-access) · [Cross-cloud data access codelab](https://docs.cloud.google.com/lakehouse/docs/cross-cloud-data-access-codelab) · [Query remote data](https://docs.cloud.google.com/lakehouse/docs/query-remote-data) · [Regions and capabilities for cross-cloud connections](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections) · [Troubleshoot cross-cloud data access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access)
- [Set up cross-cloud connection for AWS Glue](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-aws-glue) · [Set up cross-cloud connection for Databricks](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-databricks) · [Troubleshoot borderless Lakehouse for Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-borderless-lakehouse-databricks) · [Troubleshoot cross-cloud data access for Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-databricks)
- [Set up cross-cloud connection for Snowflake](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-snowflake) · [Troubleshoot cross-cloud data access for Snowflake](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-snowflake)
- [SAP BDC overview](https://docs.cloud.google.com/lakehouse/docs/sap-bdc-overview) · [Set up cross-cloud connection for SAP BDC](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-sap-bdc) · [Query SAP data](https://docs.cloud.google.com/lakehouse/docs/query-sap-data) · [Publish data to SAP BDC](https://docs.cloud.google.com/lakehouse/docs/publish-data-to-sap-bdc) · [VPC Service Controls for SAP BDC](https://docs.cloud.google.com/lakehouse/docs/vpc-sc-config-sap-bdc) · [Troubleshoot SAP BDC access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-sap-bdc-access) · [Set up cross-cloud connection for Workday](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-workday)
- [Delta Lake UniForm](https://docs.delta.io/delta-uniform) · [Secret Manager documentation](https://docs.cloud.google.com/secret-manager/docs) · [VPC Service Controls overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview) · [BigQuery materialized views](https://docs.cloud.google.com/bigquery/docs/materialized-views)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
