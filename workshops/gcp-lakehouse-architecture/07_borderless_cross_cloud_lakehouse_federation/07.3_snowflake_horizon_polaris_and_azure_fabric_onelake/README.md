# Lesson 07.3 — Snowflake Horizon, Apache Polaris & Azure / Microsoft Fabric OneLake

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-EXTERNAL` · **Writable Region:** `us-central1` · **Break-It Lab:** —
**Navigation:** [Module 07 Index](../README.md) · [Prev: Lesson 07.2](../07.2_bidirectional_databricks_unity_catalog_federation/README.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [Lecture 07](../../lectures/07_borderless_cross_cloud_lakehouse_federation.md) · [ADR 07](../../architectures/07_borderless_cross_cloud_federation_and_sap_bdc_adr.md) · [Next: Lesson 07.4](../07.4_saas_erp_sap_bdc_publish_workday_and_salesforce_data360/README.md)

## Overview & Learning Objectives

Two other major analytical estates regularly sit beside Google Cloud Lakehouse inside global enterprises: **Snowflake** (exposing Iceberg tables through **Snowflake Horizon Catalog** or the open-source **Apache Polaris** Iceberg REST catalog) and **Microsoft Azure** (**Azure Blob Storage / ADLS Gen2** and **Microsoft Fabric OneLake**). Instead of building bespoke export pipelines from Snowflake stages or duplicating OneLake workspaces into Cloud Storage, you can federate both estates cleanly over open protocols—**Apache Iceberg REST**, **Delta Sharing**, and **BigQuery Cross-Cloud Connections (GA Nov 2026)**.

After completing this lesson, you will be able to:

1. Connect **Google Cloud Lakehouse** (`CATALOG_TYPE_FEDERATED`) to **Snowflake Horizon Catalog** (on AWS and Google Cloud) and **Apache Polaris** using the open Apache Iceberg REST specification (`v1/config`), OAuth2 / OIDC / Workload Identity Federation, and **credential vending**.
2. Diagnose the primary **Snowflake federation failure modes**—missing catalog-integration privileges, expired regional OAuth secrets, Snowflake network-policy blocks, and stale external Iceberg metadata.
3. Architect **Azure ADLS Gen2 / Blob Storage** and **Microsoft Fabric OneLake** interoperability using **BigQuery Cross-Cloud Connections (GA Nov 2026)**, **Iceberg REST**, **Delta Sharing**, and standalone BigQuery Iceberg external tables.
4. Select low-latency **cross-cloud region pairings** (GCP vs. AWS Snowflake vs. Azure regions) and configure **private connectivity** using **Dedicated or Partner Cross-Cloud Interconnect (CCI)** paired with AWS Direct Connect or Azure ExpressRoute.

## 🧠 Intuition First: Why Open REST Catalogs Beat Bespoke Connectors

For decades, connecting two data warehouses meant installing a proprietary JDBC driver, serializing billions of rows into text or binary wire protocols, and paying *both* warehouses' compute bills simultaneously (one to export, one to ingest).

Open catalog protocols invert that flow into a **two-step museum pass**:

1. **Ask the Front Desk for the Map (`Iceberg REST` or `Delta Sharing`):** BigQuery sends a tiny HTTPS metadata call to **Snowflake Horizon**, **Apache Polaris**, or **OneLake** (`GET /v1/config` and table load endpoints) authenticated via OAuth2, OIDC, or Microsoft Entra ID Workload Identity Federation. The catalog enforces RBAC, returns the exact Parquet file locations for the requested snapshot, and—when **credential vending** is enabled—issues a short-lived, scoped object-store token.
2. **Walk Straight to the Exact Gallery (Direct Pruned Object Reads):** BigQuery compute in **`us-central1`** fetches *only* the surviving Parquet column chunks and row groups directly from Amazon S3, Cloud Storage, or Azure ADLS Gen2 into its encrypted regional **Lakehouse cache**. No Snowflake virtual warehouse wakes up to serve bulk SQL rows, and no duplicate ETL copy lands on disk.

When an enterprise stores Iceberg tables across *both* AWS-hosted Snowflake and Azure OneLake, **region pairing** controls how many milliseconds every metadata handshake and cold row-group fetch waits on the speed of light.

> **Math Intuition & Go Deeper:** Connect tail-latency multiplication across sequential round trips and fixed-cost cache amortization to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

### Operational Sizing Rule: Metadata & Cold-Fetch Latency Floor

A cold federated query over $k$ sequential metadata round trips (OAuth exchange, `/v1/config`, namespace/table load, manifest read) plus $B_{\text{cold}}$ (`GiB`) of uncached Parquet fetched over effective circuit throughput $W$ (`GiB/s`) across link round-trip time $\text{RTT}$ (`ms`) faces a lower-bound transit delay of:

$$T_{\text{cold}} = k \cdot \text{RTT} + \frac{B_{\text{cold}}}{W} \cdot 1000$$

```python
# Compare co-located regional pairing (RTT=18 ms, 10 Gbps CCI ~1.1 GiB/s)
# vs. cross-continent internet (RTT=120 ms, ~0.25 GiB/s) for 2 GiB cold scan (k=4 RTTs)
for label, rtt_ms, gbps_eff in (("paired_cci", 18, 1.10), ("cross_continent_tls", 120, 0.25)):
    t_ms = 4 * rtt_ms + (2.0 / gbps_eff) * 1000.0
    print(f"{label:22s} -> cold_transit_floor={t_ms:,.0f} ms")
```

Co-located region pairing over CCI trims a `2 GiB` cold fetch from roughly `8.5 s` to `1.9 s`—and subsequent warm hits inside the regional Lakehouse cache drop cross-cloud transit to `0 ms`.

## Architecture: Snowflake Horizon / Polaris & Azure / Fabric OneLake

The diagram compares the authentication, catalog protocol, and private network fabric linking Snowflake (AWS/GCP), Apache Polaris, and Azure ADLS Gen2 / Microsoft Fabric OneLake into Google Cloud `us-central1`.

```mermaid
flowchart LR
    subgraph Snowflake["Snowflake & Open Polaris"]
        HOR["Snowflake Horizon Catalog<br/>(AWS & GCP Deployments)<br/>Iceberg REST + External Volume"]
        POL["Apache Polaris<br/>(Open Iceberg REST Catalog)<br/>OAuth2 / OIDC + Principal Roles"]
    end

    subgraph Azure["Microsoft Azure & Fabric"]
        ADLS["Azure Blob Storage &<br/>ADLS Gen2 (Parquet / Iceberg)"]
        OL["Microsoft Fabric OneLake<br/>(OneLake Table APIs / Iceberg<br/>& Delta Sharing)"]
        ENTRA["Microsoft Entra ID<br/>(OIDC / WIF Federation)"]
    end

    subgraph Fabric["Auth & Private Network Layer"]
        SM["Regional Secret Manager<br/>location = us-central1"]
        CCI["Dedicated / Partner CCI<br/>(Direct Connect / ExpressRoute)<br/>or Public TLS 1.3"]
    end

    subgraph GCP["Google Cloud Lakehouse (us-central1)"]
        FC["Lakehouse Federated Catalog<br/>CATALOG_TYPE_FEDERATED<br/>(4-part P.C.N.T)"]
        CCC["BigQuery Cross-Cloud<br/>Connections (GA Nov 2026)<br/>+ Iceberg External Tables"]
        CACHE["Regional Lakehouse Cache<br/>(Google-managed keys)"]
        BQ["BigQuery Compute + AI &<br/>Cross-Cloud MV Replicas"]
    end

    HOR -- "v1/config + OAuth2/OIDC" --> CCI
    POL -- "v1/config + vended-creds" --> CCI
    OL -- "Iceberg REST / Delta Sharing" --> CCI
    ADLS -- "Pruned Parquet Reads" --> CCI
    ENTRA -. "Keyless Token Exchange" .-> CCC
    SM -- "Co-located OAuth Creds" --> FC
    CCI --> FC
    CCI --> CCC
    FC --> CACHE
    CCC --> CACHE
    CACHE --> BQ
```

### Protocol & Auth Comparison Across Snowflake, Polaris & Azure / Fabric

| Remote Platform | Supported Cloud(s) | Primary Federation Protocol | Auth & Credential Model | Private Connectivity Option |
| :--- | :--- | :--- | :--- | :--- |
| **Snowflake Horizon Catalog** | AWS, Google Cloud | **Apache Iceberg REST** (`CATALOG_TYPE_FEDERATED`) | OAuth2 in regional `us-central1` Secret Manager or OIDC + vended credentials (`X-Iceberg-Access-Delegation`) | Dedicated / Partner CCI (AWS) or internal GCP backbone (Snowflake on GCP) |
| **Apache Polaris** | AWS, GCP, Azure, On-Prem / GKE | **Apache Iceberg REST** (`v1/config`) | OAuth2 client credentials (`PRINCIPAL_ROLE:ALL` scoped roles) or OIDC + STS/GCS/SAS credential vending | CCI, Cloud Interconnect, or Private Service Connect (when hosted on GCP) |
| **Azure Blob / ADLS Gen2** | Microsoft Azure | **BigQuery Cross-Cloud Connections (GA Nov 2026)** & Iceberg External Tables | Microsoft Entra ID federated application identity (zero static storage account keys) | Partner / Dedicated CCI paired with Azure ExpressRoute |
| **Microsoft Fabric OneLake** | Microsoft Azure | **Delta Sharing**, **Iceberg REST** (OneLake table metadata), or Cross-Cloud Connections | Microsoft Entra ID WIF / OIDC + OneLake RBAC / shortcut scoping | Partner / Dedicated CCI paired with Azure ExpressRoute |

## Key Engineering Details

### 1. Snowflake Horizon Catalog & Apache Polaris Configuration

1. **External Volume & Catalog Integration:** In Snowflake, Iceberg tables backed by an **External Volume** on Amazon S3 or Cloud Storage expose standard Parquet data files and Iceberg snapshots (`metadata.json`). Grant the dedicated federation role read-only `USAGE` on the database, schema, and catalog/external volume plus `SELECT` on target Iceberg tables.
2. **Same-Region Secret Storage & OAuth Scopes:** Store OAuth2 client ID/secret pairs strictly in a **`google_secret_manager_regional_secret`** located in `us-central1` (matching `primary_location` of the Lakehouse federated catalog—Lesson `07.1`, Break-It `#12a`). Scope Apache Polaris / Horizon token requests to a least-privilege read-only principal role (never an admin role).
3. **Snowflake on GCP Bonus:** When Snowflake runs in the *same* Google Cloud region as your Lakehouse catalog (`us-central1`), underlying Cloud Storage reads avoid third-party cloud egress completely—making `CATALOG_TYPE_FEDERATED` over Horizon virtually free of transfer fees.
4. **Credential Vending Preference:** Send `X-Iceberg-Access-Delegation: vended-credentials` on Iceberg REST handshakes so the remote catalog mints short-lived table-scoped tokens rather than sharing broad bucket policies.

### 2. Troubleshooting Snowflake Federation Failures

| Symptom / HTTP Status | Most Likely Root Cause | Remediation |
| :--- | :--- | :--- |
| **`401 Unauthorized` on `/v1/oauth/tokens`** | Expired/rotated OAuth client secret or wrong token endpoint URL | Upload a fresh secret version in `us-central1` regional Secret Manager and verify the Snowflake account identifier hostname |
| **`403 Forbidden` listing namespaces or loading table** | Missing `USAGE` on catalog/schema, missing `SELECT`, or `PRINCIPAL_ROLE` scope omitted | Grant least-privilege read role in Horizon/Polaris and inspect token scope claims |
| **Connection timeout / `403 IP not allowed`** | Snowflake **Network Policy** or S3 bucket policy blocks Google Cloud connection egress | Allowlist documented Google Cloud connection egress rules or route privately through Cross-Cloud Interconnect |
| **Table missing or schema stale** | Table is a native Snowflake proprietary table (not Iceberg) or external metadata wasn't refreshed | Expose the table as Snowflake-managed Iceberg (or externally managed Iceberg) and trigger metadata refresh |
| **High tail latency / unexpected AWS egress** | Unpaired regions (e.g., AWS `eu-west-1` paired with GCP `us-central1`) or `SELECT *` queries | Co-locate paired regions, enforce partition filters + column projection, or add a Cross-Cloud MV Replica |

### 3. Azure ADLS Gen2 & Microsoft Fabric OneLake Interoperability

- **Standalone Azure Blob / ADLS Gen2 Tables:** Use **BigQuery Cross-Cloud Connections (GA Nov 2026)** to query Parquet, Avro, CSV, Delta, or Apache Iceberg external tables directly with regional GCP compute, automatic encrypted caching, and full BigQuery AI parity. Authorize the BigQuery connection's managed identity as a federated credential on a **Microsoft Entra ID** application holding `Storage Blob Data Reader` scoped to the exact container/prefix—never an account SAS token or shared key.
- **Microsoft Fabric OneLake:** OneLake stores Fabric Lakehouse tables natively in Delta Parquet and exposes Iceberg compatibility metadata via OneLake table APIs alongside **Delta Sharing** bridges. Keep **OneLake shortcuts** pointing at GCS or S3 clean of circular references (never shortcut GCS -> OneLake -> BigQuery federation back to the same GCS bucket!).
- **Recommended North America & Europe Region Pairings:** Pair Azure `Central US` -> GCP `us-central1`, Azure `East US` / `East US 2` -> GCP `us-east4`, Azure `West US 2` -> GCP `us-west1`, and Azure `West Europe` -> GCP `europe-west4` (confirm current supported matrix in the official [regions and capabilities guide](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections)).

## Hands-On Files & Verification Commands

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook checking Horizon/Polaris Iceberg REST configs, Snowflake error diagnostics, Azure/OneLake region-pairing latency matrix, and Entra ID WIF guardrails | Local `uv` or cloud notebook runtimes |
| [`demo.py`](./demo.py) | Local validator for Horizon/Polaris OAuth + vended-credential payloads, circular OneLake shortcut guard, region-pairing latency table, and Snowflake failure classifier | `--print-plan` (`\$0`) or default local contract run (`LIVE-EXTERNAL`) |
| [`demo.sql`](./demo.sql) | Four-part Snowflake Horizon federated query, Azure ADLS Gen2 / OneLake external Iceberg table via Cross-Cloud Connection (GA), and three-cloud join rollup | Offline `bq_dry_run.py` syntax validation |
| [`exercise.py`](./exercise.py) / [`exercise.sql`](./exercise.sql) | Guided TODOs: implement `select_azure_gcp_region_pair()` and `diagnose_snowflake_federation_error()`, plus cross-cloud Horizon + Azure join SQL | Raises `NotImplementedError` until solved (`--print-plan` exits `0`) |
| [`solution.py`](./solution.py) / [`solution.sql`](./solution.sql) | Reference verified Python & SQL solutions | `--print-plan` and default run exit `0` |

```bash
# 1. Print offline execution plan & validate SQL guardrails ($0)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.3_snowflake_horizon_polaris_and_azure_fabric_onelake/demo.py --print-plan

# 2. Execute real local Snowflake Horizon, Polaris & Azure/OneLake contract checks
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.3_snowflake_horizon_polaris_and_azure_fabric_onelake/demo.py

# 3. Verify reference solution
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.3_snowflake_horizon_polaris_and_azure_fabric_onelake/solution.py
```

## Official Documentation References

- [Set up a cross-cloud connection for Snowflake Horizon Catalog](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-snowflake)
- [Troubleshoot cross-cloud data access for Snowflake](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-snowflake)
- [Regions and capabilities for cross-cloud connections](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections)
- [Query remote data with Lakehouse federated catalogs](https://docs.cloud.google.com/lakehouse/docs/query-remote-data)
- [Troubleshoot cross-cloud data access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access)
- [Apache Iceberg REST catalog documentation](https://docs.cloud.google.com/lakehouse/docs/about-iceberg-rest-catalog-endpoint)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
