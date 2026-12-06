# ADR 07 — Borderless Cross-Cloud Lakehouse Federation & SAP BDC Zero-Copy Sharing

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Status:** Accepted (`2026-11-26`)
**Scope:** Module `07` (`07_borderless_cross_cloud_lakehouse_federation`, Lessons `07.1`–`07.4`)
**Navigation:** [Architectures Hub](./README.md) · [Blueprint 00](./00_gold_standard_workshop_blueprint.md) · [Lecture 07](../lectures/07_borderless_cross_cloud_lakehouse_federation.md) · [Module 07 Index](../07_borderless_cross_cloud_lakehouse_federation/README.md) · [Official References](../references/README.md)

## 1. Context & Problem Statement

Enterprise organizations adopting Google Cloud Lakehouse retain high-value authoritative tables across Amazon S3 / AWS Glue, Databricks Unity Catalog (AWS, GCP, Azure, SAP Databricks), Snowflake Horizon / Apache Polaris, Azure ADLS Gen2 / Microsoft Fabric OneLake, SAP Business Data Cloud (BDC), Workday Data Lake, and Salesforce Data 360. Engineering teams face four recurring failure modes when unifying these estates:

1. **Unbounded ETL Duplication:** Replicating every external dataset before exploratory or low-frequency joins doubles storage spend, creates synchronization lag, and multiplies schema-drift outages.
2. **Unmanaged Cross-Cloud Egress Spikes:** Conversely, federating hot BI tables directly over the public internet without partition pruning, caching, Cross-Cloud Interconnect (CCI), or materialized replicas generates surprise source-cloud egress bills.
3. **Credential Sprawl & Region-Affinity Failures:** Storing long-lived static cloud access keys or misplacing Secret Manager secrets globally (or in the wrong region) breaks data residency, violates Organization Policies, and fails federated catalog initialization.
4. **Symmetric Perimeter Over-Exposure & Incomplete Publish Contracts:** Opening broad VPC Service Controls (VPC-SC) bridges for SaaS federation widens the exfiltration blast radius, while publishing Iceberg tables to SAP BDC without non-nullable `identifier-field-ids` fails remote table ingestion.

## 2. Architectural Decision

We standardize on a **Hybrid Borderless Lakehouse** centered in single-region **`us-central1`** (paired with regional remote sources) governed by six mandatory architectural rules:

1. **Three-Pillar Read Strategy:**
   - Use **BigQuery Cross-Cloud Connections (GA Nov 2026)** for direct object-store and SaaS analytical access (Amazon S3, Azure Blob Storage, Salesforce Data 360) executing BigQuery compute in `us-central1` with automatic caching and full BigQuery AI/MV parity.
   - Use **Lakehouse Federated Catalogs** (`google_biglake_iceberg_catalog` with `catalog_type = "CATALOG_TYPE_FEDERATED"`) for multi-table schema discovery over **Apache Iceberg REST** (AWS Glue, Databricks Unity Catalog, Snowflake Horizon, Apache Polaris, Workday Data Lake) and **Delta Sharing** (SAP BDC), surfacing remote assets as 4-part `P.C.N.T` tables shared across BigQuery and Managed Service for Apache Spark.
   - Use **Cross-Cloud Materialized View Replicas** (or transition to Module `08` CDC replication) whenever Formula `#4` (`cross_cloud_egress_breakeven`) marks `recommended_strategy == "REPLICATE"`.
2. **Formula `#4` FinOps Gate & Private Transport:** Every federated dataset exceeding `10 TiB/month` scanned volume must pass an explicit Formula `#4` review comparing public-internet egress, **Cross-Cloud Interconnect (Dedicated or Partner CCI)** egress, and full GCS replication. Use **Pub/Sub Cross-Cloud Import Topics** (`aws-kinesis`, `amazon-msk`, `azure-event-hub`, `confluent-cloud`) for streaming event ingestion rather than running self-managed relay VMs.
3. **Keyless Identity & Co-Located Regional Secrets:** Ban static service account keys and long-lived plaintext tokens in Terraform state. Use **Workload Identity Federation (OIDC / AWS STS)** wherever supported; where OAuth client secrets or tokens are required by remote REST catalogs, store them exclusively in **`google_secret_manager_regional_secret`** pinned to the exact `primary_location` (`us-central1`) of the federated catalog (`infra/modules/cross_cloud_federation/main.tf`).
4. **Explicitly Scoped Bidirectional Databricks Integration:**
   - Inbound (GCP reads Databricks on AWS/GCP): Unity Catalog `uniformIcebergRestCatalog` + `EXTERNAL USE SCHEMA` credential vending + Delta UniForm v3 (`VARIANT`, deletion vectors, row lineage).
   - Outbound (Databricks reads GCP Lakehouse): `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog (`bl://`, `gs://`, `bq://`) **exclusively for Databricks workspaces on Google Cloud**. Route AWS/Azure Databricks consumers through OpenSharing (Delta Sharing + OIDC), JDBC query federation, or scheduled replication.
5. **Strict SAP BDC Zero-Copy Publish & Directional VPC-SC:** Require pre-publish contract verification before `gcloud biglake data-product-sharing publish` (same-region resources, WIF OIDC provider for SAP BDC, non-nullable Iceberg `identifier-field-ids`, and `>= 1` row). Enforce **directional VPC-SC rules**—egress-only to SAP GCS buckets (`storage.googleapis.com`: `buckets.get`, `objects.get`, `objects.list`) for inbound reads, and ingress-only for the SAP WIF `principal://` onto `biglake.googleapis.com` for outbound publish.
6. **Clear Operational vs. Analytical Boundary:** Use **Google Cloud Cortex Framework** accelerators when teams require pre-built SAP/Salesforce analytical models; keep transactional API mediation in **Apigee** and row-level SaaS event triggers in **Application Integration** outside the Lakehouse federation plane.

## 3. System Topology

The diagram shows the control plane, directional security boundaries, and regional `us-central1` caching and serving path implemented by `infra/modules/cross_cloud_federation/` (`enable_cross_cloud_federation = false` by default).

```mermaid
flowchart TB
    subgraph External["Remote Clouds & SaaS Sources"]
        S3["AWS Glue + S3<br/>(IAM Role STS Trust)"]
        DBX_A["Databricks Unity (AWS/Azure)<br/>OpenSharing / IRC"]
        DBX_G["Databricks Unity (GCP)<br/>IRC + GOOGLE_CLOUD_LAKEHOUSE"]
        SNF["Snowflake Horizon / Polaris<br/>(OAuth2 / OIDC IRC)"]
        FAB["Azure ADLS Gen2 / Fabric OneLake<br/>(Entra ID WIF + Delta Sharing)"]
        SAP_EXT["SAP BDC<br/>(SAP GCS Buckets + OIDC Issuer)"]
        SAAS["Workday Data Lake &<br/>Salesforce Data 360 (DLO/DMO/CIO)"]
    end

    subgraph Perimeter["VPC-SC Perimeter (us-central1 Project)"]
        direction TB
        WIF["IAM Workload Identity Pool<br/>(OIDC + AWS Providers)"]
        SM["Regional Secret Manager<br/>location = us-central1<br/>(Out-of-Band Secret Versions)"]
        FC["google_biglake_iceberg_catalog<br/>CATALOG_TYPE_FEDERATED<br/>primary_location = us-central1"]
        CCC["BigQuery Cross-Cloud Connections<br/>(GA Nov 2026) + Encrypted Cache"]
        BQ["BigQuery Regional Slots &<br/>Cross-Cloud MV Replicas"]
        DP["Knowledge Catalog Data Product<br/>(CSN Metadata + Iceberg PKs)"]
    end

    S3 -- "CCI / TLS + STS" --> FC
    DBX_A -- "EXTERNAL USE SCHEMA" --> FC
    DBX_G <-- "IRC & bl:// gs:// bq://" --> FC
    SNF -- "Iceberg REST" --> FC
    FAB -- "CCI / TLS + Entra WIF" --> CCC
    SAAS -- "TLS + OIDC" --> CCC
    SAP_EXT -- "VPC-SC Egress: storage.googleapis.com" --> FC
    DP -- "VPC-SC Ingress: biglake.googleapis.com (SAP WIF)" --> SAP_EXT
    WIF --> FC
    SM --> FC
    FC --> CCC
    CCC --> BQ
    BQ --> DP
```

## 4. Alternatives Considered & Rejected

The table documents the primary alternatives evaluated and why each was rejected as the default workshop pattern.

| Alternative | Summary | Why Rejected as Default |
| :--- | :--- | :--- |
| **Copy-Everything Batch ETL** | Nightly bulk extraction of all external cloud and SaaS tables into GCS/BigQuery before any analysis | Doubles storage TCO on cold tables ($S \ll D$), increases compliance surface area, and introduces multi-hour staleness; retained selectively via Module `08` when Formula `#4` favors `REPLICATE` |
| **Global Secret Manager Secrets** | Using default global automatic replication for federated catalog credentials | Violates regional affinity of `CATALOG_TYPE_FEDERATED` catalogs (`primary_location = "us-central1"`) and fails residency audits (reproduced in Break-It `#12a`) |
| **Symmetric VPC-SC Perimeter Bridges** | Bridging external partner or SAP integration projects symmetrically | Cannot span external organizations/scoped policies and grants overly broad bidirectional access; directional ingress/egress rules enforce least-privilege API methods |
| **Static Service Account JSON Keys** | Provisioning long-lived GCP or AWS static IAM credentials inside Terraform state | Violates Organization Policy (`iam.disableServiceAccountKeyCreation`), creates rotation debt, and risks secret leakage in state files |
| **Unbounded Public-Internet BI Federation** | Running high-concurrency dashboards directly against remote uncached S3/ADLS tables without CCI or MVs | Generates unpredictable per-TB egress bills and tail-latency spikes; mitigated via regional Lakehouse caching, Cross-Cloud MV Replicas, and CCI |

## 5. Seven-Dimension Architectural Spine Placement

| Spine Dimension | Module `07` Decision |
| :--- | :--- |
| **1. Medallion Tiering** | Remote Bronze/Silver tables stay in place (or read as `DLO`/`DMO`); materialize only hot curated Gold (`CIO` / MV Replica / certified `DataProduct`) in `us-central1` |
| **2. Multi-Tenancy & Mesh** | Domain-scoped federated catalogs with catalog/namespace/table ACLs (`roles/biglake.viewer`) and Knowledge Catalog `DataProducts` for outbound SAP sharing |
| **3. Compute & Storage Billing** | Source cloud bills storage and uncached egress; caller `GOOGLE_CLOUD_PROJECT` bills BigQuery slots (`x-goog-user-project`, `>= 50 MiB` floor) and optional MV storage |
| **4. Dev / QA / Prod Promotion** | Default-off Terraform module (`enable_cross_cloud_federation = false`) with isolated per-environment WIF pools, regional secrets, and pre-publish contract gates |
| **5. Sharing & Borderless Access** | Primary module focus: hybrid mix of Cross-Cloud Connections (GA), Federated Catalogs, MV Replicas, OpenSharing, and SAP BDC zero-copy publish |
| **6. Security & Compliance** | Keyless WIF + regional Secret Manager (`us-central1`) + credential vending + directional VPC-SC ingress/egress + encrypted Google-managed Lakehouse cache |
| **7. Ingestion, Orch & Serving** | Zero-copy SQL reads for batch/analytical tables; Pub/Sub Cross-Cloud Import Topics for external event streams; Cross-Cloud MV Replicas for low-latency BI |

## 6. Operational Limits, Region Pairing & Failure-Mode Contracts

### Reference Cross-Cloud Region Pairing & Transport Matrix

Pair remote source regions geographically close to the target Google Cloud region to keep sequential metadata handshakes and cold Parquet fetches fast, then confirm current feature coverage in the official [regions and capabilities guide](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections).

| External Cloud / Source | Representative Source Region(s) | Paired GCP Region | Recommended Private Transport |
| :--- | :--- | :--- | :--- |
| **AWS Glue / Amazon S3 / Databricks AWS / Snowflake AWS** | `us-east-1`, `us-east-2` | `us-east4` or `us-central1` | Dedicated or Partner Cross-Cloud Interconnect (AWS Direct Connect) |
| **AWS (Europe)** | `eu-west-1`, `eu-central-1` | `europe-west4` or `europe-west3` | Dedicated or Partner Cross-Cloud Interconnect |
| **Azure ADLS Gen2 / Blob / Microsoft Fabric OneLake** | `centralus`, `eastus`, `eastus2`, `westus2`, `westeurope` | `us-central1`, `us-east4`, `us-west1`, `europe-west4` | Dedicated or Partner Cross-Cloud Interconnect (Azure ExpressRoute) |
| **Databricks on GCP / Snowflake on GCP** | `us-central1` | `us-central1` | Internal Google Cloud backbone (zero third-party cloud egress) |
| **SAP Business Data Cloud (BDC)** | Same region as GCP catalog (`us-central1`) | `us-central1` | Private/regional GCS path + directional VPC-SC ingress/egress rules |

### Pub/Sub Cross-Cloud Import Topics & SaaS Boundary

For continuous event streams originating outside Google Cloud, pair analytical table federation with managed **Pub/Sub Cross-Cloud Import Topics** rather than self-managed connector VMs:

- `aws-kinesis`: Pulls shards from Amazon Kinesis Data Streams via AWS STS IAM role assumption.
- `amazon-msk`: Consumes topics from Amazon MSK clusters using AWS IAM auth or SASL credentials.
- `azure-event-hub`: Reads partitions from Azure Event Hubs via Microsoft Entra ID federation.
- `confluent-cloud`: Streams from Confluent Cloud topics into regional Pub/Sub using OIDC Workload Identity Federation.

Each import topic feeds a zero-compute BigQuery export subscription targeting an Apache Iceberg table managed by BigQuery in `us-central1` (Module `05.2`). Keep operational REST/GraphQL API mediation in **Apigee** and transactional row-level SaaS triggers in **Application Integration**.

### Enforced Contract Matrix

| Control / Constraint | Enforced Value or Requirement | Verification Mechanism |
| :--- | :--- | :--- |
| **Secret Manager Location Affinity** | `secret.location == catalog.primary_location` (`us-central1`), never `global` | Local validator in `07.1` (Break-It `#12a`) + Terraform `google_secret_manager_regional_secret` |
| **Databricks Outbound Scope** | `GOOGLE_CLOUD_LAKEHOUSE` restricted to `workspace_cloud == "gcp"` with Unity Catalog enabled | Local validator in `07.2` (Break-It `#12b`) |
| **Databricks Inbound Privilege** | `EXTERNAL USE SCHEMA` required for temporary vended credentials on `uniformIcebergRestCatalog` | Pre-flight config check in `07.2` |
| **Knowledge Catalog Unity Sync Limits** | DTS `databricks_unity` imports objects across GCP/Azure/AWS; omits lineage, Genie tags & auto-IRC links | Documented in `07.2` + `Lecture 07` |
| **OneLake Shortcut Hygiene** | Entra ID WIF only (no static SAS/shared keys); zero circular `GCS -> OneLake -> GCS` shortcuts | Local validator in `07.3` |
| **SAP BDC Publish Schema Gate** | Non-empty (`row_count >= 1`), same region, non-nullable `identifier-field-ids` | Local Iceberg schema validator in `07.4` (Break-It `#12c`) |
| **SAP BDC VPC-SC Directionality** | Egress `storage.googleapis.com` (`buckets.get`, `objects.get`, `objects.list`); Ingress `biglake.googleapis.com` (`principal://...`) | Policy JSON validator in `07.4` |
| **Terraform Provider & State Hygiene** | `hashicorp/google >= 8.0.0`; `enable_cross_cloud_federation = false` default; out-of-band secret versions | `infra/modules/cross_cloud_federation/main.tf` + `tests/test_e2e_contracts.py` |

## 7. Production Rollout & Monitoring Runbook

1. **Pre-Flight FinOps & Region Check:** Run `lakehouse_lab.medallion_model.cross_cloud_egress_breakeven` on each candidate table, confirm regional pairing, and record whether a Cross-Cloud Materialized View Replica or CCI circuit is needed before provisioning connections.
2. **Stage VPC-SC in Dry-Run Mode:** Add directional SAP BDC egress and ingress policies in VPC-SC dry-run first, inspect Cloud Audit Logs for unexpected `storage.googleapis.com` or `biglake.googleapis.com` denials, and promote to enforced mode once zero legitimate calls trigger violations.
3. **Upload Secrets Out of Band:** Apply `infra/` with `enable_cross_cloud_federation = true` to create empty regional secret containers in `us-central1` and keyless WIF pools, then upload initial OAuth secret versions via `gcloud secrets versions add` with automated rotation notifications.
4. **Gate Outbound SAP BDC Publishes in CI:** Run non-nullable `identifier-field-ids`, primary-key distinctness, and `row_count >= 1` checks in CI before invoking `gcloud biglake data-product-sharing publish`, and monitor `INFORMATION_SCHEMA.JOBS` plus source-cloud egress alerts for cache hit-rate regression.

## 8. Consequences & Operational Risks

- **Positive:** Teams deliver cross-cloud joins, BigQuery AI enrichment, and SAP Datasphere publishing in hours without copying cold terabytes, while retaining deterministic FinOps thresholds via Formula `#4` and zero static keys.
- **Trade-Offs & Mitigations:**
  - *Remote Catalog Availability & Throttling:* Federated queries depend on source catalog APIs and object-store SLAs; mitigate critical BI paths with **Cross-Cloud Materialized View Replicas** and staleness bounds (`max_staleness`).
  - *Schema Drift at the Source:* Upstream column drops or incompatible type widenings can break downstream Gold views; schedule Knowledge Catalog metadata syncs and Data Quality checks (Module `04`) on federated entries.
  - *Cache Encryption & Residency:* Automatic Lakehouse caching encrypts cached bytes with Google-managed keys inside the target GCP region; workloads requiring Customer-Managed or External Encryption Keys (CMEK/EKM) at rest for every cached byte should evaluate regional replication into a CMEK/EKM-protected bucket or BigQuery dataset (Modules `02` and `08`).

## Official Documentation References

- [About cross-cloud data access](https://docs.cloud.google.com/lakehouse/docs/about-cross-cloud-data-access) · [Regions and capabilities for cross-cloud connections](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections) · [Query remote data](https://docs.cloud.google.com/lakehouse/docs/query-remote-data) · [Troubleshoot cross-cloud data access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access)
- [Set up cross-cloud connection for AWS Glue](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-aws-glue) · [Set up cross-cloud connection for Databricks](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-databricks) · [Set up cross-cloud connection for Snowflake](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-snowflake) · [Set up cross-cloud connection for Workday](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-workday)
- [SAP BDC overview](https://docs.cloud.google.com/lakehouse/docs/sap-bdc-overview) · [Set up cross-cloud connection for SAP BDC](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-sap-bdc) · [Query SAP data](https://docs.cloud.google.com/lakehouse/docs/query-sap-data) · [Publish data to SAP BDC](https://docs.cloud.google.com/lakehouse/docs/publish-data-to-sap-bdc) · [VPC Service Controls for SAP BDC](https://docs.cloud.google.com/lakehouse/docs/vpc-sc-config-sap-bdc) · [Troubleshoot SAP BDC access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-sap-bdc-access)
- [Troubleshoot borderless Lakehouse for Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-borderless-lakehouse-databricks) · [Troubleshoot cross-cloud data access for Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-databricks) · [Troubleshoot cross-cloud data access for Snowflake](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-snowflake) · [Cross-cloud data access codelab](https://docs.cloud.google.com/lakehouse/docs/cross-cloud-data-access-codelab)
- [Secret Manager documentation](https://docs.cloud.google.com/secret-manager/docs) · [VPC Service Controls overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
