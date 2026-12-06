# Lesson 07.2 — Bidirectional Databricks Unity Catalog Federation

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-EXTERNAL` · **Writable Region:** `us-central1` · **Break-It Lab:** `#12b`
**Navigation:** [Module 07 Index](../README.md) · [Prev: Lesson 07.1](../07.1_borderless_architecture_cross_cloud_connections_and_aws_glue/README.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [Lecture 07](../../lectures/07_borderless_cross_cloud_lakehouse_federation.md) · [ADR 07](../../architectures/07_borderless_cross_cloud_federation_and_sap_bdc_adr.md) · [Next: Lesson 07.3](../07.3_snowflake_horizon_polaris_and_azure_fabric_onelake/README.md)

## Overview & Learning Objectives

Many organizations run **Databricks Unity Catalog** across **AWS, Google Cloud (GCP), Microsoft Azure, and SAP Databricks** alongside **BigQuery** and **Google Cloud Lakehouse**. Treating interoperability as a single symmetric link fails quickly in production because inbound access (Google Cloud reading Databricks) and outbound access (Databricks reading Google Cloud) use distinct protocols, IAM roles, compute ownership, and cloud-workspace eligibility rules.

After completing this lesson, you will be able to:

1. Configure **inbound federation** from Google Cloud Lakehouse (`CATALOG_TYPE_FEDERATED` with `unity_catalog_info`) into **Databricks Unity Catalog** on AWS and GCP using the Unity Iceberg REST Catalog API (`uniformIcebergRestCatalog`), **`EXTERNAL USE SCHEMA`**, and temporary **vended credentials**.
2. Enable **Delta Lake UniForm** via zero-rewrite `ALTER TABLE` to expose Delta tables as **Apache Iceberg v3** snapshots (supporting deletion vectors, the `VARIANT` type, and row lineage) without duplicating Parquet data files.
3. Configure **outbound catalog federation** via **`GOOGLE_CLOUD_LAKEHOUSE`** (`bl://`, `gs://`, and `bq://` warehouse URIs) on **Databricks workspaces on Google Cloud**, and contrast direct GCS compute reads against **BigQuery Query Federation (JDBC)** and **OpenSharing (Delta Sharing + OIDC)**.
4. Synchronize Unity Catalog technical metadata across **GCP, Azure, and AWS** into **Knowledge Catalog** via BigQuery Data Transfer Service (`dataSourceId: "databricks_unity"`), accounting for its documented scope boundaries.
5. Diagnose and fix **Break-It `#12b`** (`GOOGLE_CLOUD_LAKEHOUSE` GCP-workspace-only scope error) and troubleshoot the top Databricks borderless federation failures.

## 🧠 Intuition First: Two One-Way Bridges With Different Passports

Picture two neighboring international airports connected by separate arrival and departure terminals. Even though both airlines fly the exact same open-standard aircraft (**Apache Parquet** files described by **Apache Iceberg** or **Delta Sharing** manifests), the passport stamped when entering Airport B differs from the passport stamped when entering Airport A:

- **Google Cloud reading Databricks (Inbound):** Google Cloud presents an OAuth/OIDC credential (stored in a regional `us-central1` Secret Manager secret) to Unity Catalog's open **`uniformIcebergRestCatalog`** endpoint. When the principal holds **`EXTERNAL USE SCHEMA`**, Unity Catalog hands back a short-lived, table-scoped storage token (**credential vending**) so BigQuery or Managed Service for Apache Spark reads the underlying S3 or GCS Parquet files directly—**without** rewriting Delta tables thanks to **Delta UniForm**.
- **Databricks reading Google Cloud (Outbound):** Inside a **Databricks workspace on Google Cloud**, a **`GOOGLE_CLOUD_LAKEHOUSE`** Unity Catalog connection mounts Lakehouse Iceberg tables directly from Cloud Storage (`bl://`, `gs://`, or `bq://`) as read-only foreign tables using **Databricks compute only**. That passport works *only* inside GCP-hosted Databricks workspaces—a Databricks workspace on AWS or Azure must cross via **OpenSharing (Delta Sharing + OIDC)** or **BigQuery JDBC query federation** instead.

> **Math Intuition & Go Deeper:** Connect UniForm metadata-only amortization (zero Parquet rewrite bytes) and cross-cloud egress break-even thresholds to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

### Operational Rule: UniForm Zero-Rewrite Savings Ratio

Enabling Delta UniForm writes only lightweight Iceberg manifest files $M_{\text{ice}}$ (`~0.1%–0.5%` of table bytes) instead of duplicating the Parquet data payload $D$:

$$R_{\text{saved}} = 1 - \frac{M_{\text{ice}}}{D}$$

```python
table_gib = 10_240.0       # 10 TiB managed Delta Lake table
iceberg_meta_gib = 15.0    # ~0.15% Iceberg v3 manifest + metadata footprint
print(f"Storage avoided vs. full copy: {1.0 - iceberg_meta_gib / table_gib:.2%}")
```

Even on a `10 TiB` Delta table, UniForm eliminates roughly `99.85%` of duplicate storage and keeps Parquet single-copy across Delta and Iceberg readers.

## Bidirectional Architecture Across All Four Databricks Clouds

The diagram maps the exact supported protocol for every Databricks cloud hosting model—GCP, AWS, Azure, and SAP Databricks.

```mermaid
flowchart TB
    subgraph DBX_GCP["Databricks on Google Cloud"]
        UC_G["Unity Catalog (GCP)<br/>Delta UniForm v3 + IRC"]
        GCL["GOOGLE_CLOUD_LAKEHOUSE<br/>Foreign Catalog (GCP ONLY)<br/>bl:// · gs:// · bq://"]
    end

    subgraph DBX_AWS["Databricks on AWS"]
        UC_A["Unity Catalog (AWS)<br/>EXTERNAL USE SCHEMA + IRC"]
    end

    subgraph DBX_AZ["Databricks on Azure"]
        UC_Z["Unity Catalog (Azure)<br/>OpenSharing / ADLS Gen2"]
    end

    subgraph DBX_SAP["SAP Databricks"]
        UC_S["Unity Catalog (SAP BDC)<br/>SAP BDC Connector (mTLS+OIDC)"]
    end

    subgraph GCP["Google Cloud Lakehouse (us-central1)"]
        FC["Lakehouse Federated Catalog<br/>CATALOG_TYPE_FEDERATED<br/>(unity_catalog_info)"]
        LRC["Lakehouse Runtime Catalog<br/>Iceberg REST + GCS + BQ"]
        BQ["BigQuery Compute + Cache<br/>(4-part P.C.N.T & JDBC)"]
        KC["Knowledge Catalog<br/>(DTS: databricks_unity)"]
    end

    UC_G -- "uniformIcebergRestCatalog" --> FC
    UC_A -- "uniformIcebergRestCatalog<br/>(CCI / TLS)" --> FC
    FC --> BQ
    LRC -- "Direct GCS Reads<br/>(roles/biglake.viewer)" --> GCL
    BQ -. "JDBC Query Federation /<br/>OpenSharing (OIDC)" .-> UC_A
    BQ -. "OpenSharing (OIDC) /<br/>Cross-Cloud Conn" .-> UC_Z
    UC_S -. "SAP BDC Delta Sharing" .-> FC
    UC_G -. "Metadata Sync" .-> KC
    UC_A -. "Metadata Sync" .-> KC
    UC_Z -. "Metadata Sync" .-> KC
```

### Multi-Cloud Databricks Interoperability Matrix

| Databricks Workspace Cloud | GCP Reads Databricks (Inbound) | Databricks Reads GCP Lakehouse (Outbound) | Metadata Sync to Knowledge Catalog |
| :--- | :--- | :--- | :--- |
| **Databricks on Google Cloud** | Lakehouse Federated Catalog (`unity_catalog_info` via `uniformIcebergRestCatalog`) + `EXTERNAL USE SCHEMA` | **`GOOGLE_CLOUD_LAKEHOUSE`** (`bl://`, `gs://`, `bq://`, direct GCS compute) or BigQuery JDBC federation | DTS `databricks_unity` supported |
| **Databricks on AWS** | Lakehouse Federated Catalog (`unity_catalog_info` via `uniformIcebergRestCatalog`) + `EXTERNAL USE SCHEMA` + CCI/TLS + Lakehouse cache | **OpenSharing** (Delta Sharing + OIDC), BigQuery JDBC federation, or Module `08` replication *(no `GOOGLE_CLOUD_LAKEHOUSE`)* | DTS `databricks_unity` supported |
| **Databricks on Azure** | BigQuery Cross-Cloud Connection (GA) over Azure Blob / ADLS Gen2, Iceberg external table, or OpenSharing (Delta Sharing) | **OpenSharing** (Delta Sharing + OIDC), BigQuery JDBC federation, or replication *(no `GOOGLE_CLOUD_LAKEHOUSE`)* | DTS `databricks_unity` supported |
| **SAP Databricks** | SAP BDC Federated Delta Lake Catalog (Delta Sharing, Lesson `07.4`) | SAP BDC zero-copy publish (WIF + `gcloud biglake data-product-sharing publish`, Lesson `07.4`) via SAP BDC Connector (mTLS + OIDC) | SAP CSN metadata sync + AI Data Insights |

## Key Engineering Details

### 1. Inbound: Unity Catalog IRC, `EXTERNAL USE SCHEMA` & Delta UniForm v3

1. **Enable UniForm without Rewriting Data:** Run `ALTER TABLE` in Databricks to activate Iceberg compatibility (`delta.enableIcebergCompatV2` / Iceberg v3 on managed Delta tables supporting deletion vectors, `VARIANT`, and row lineage). External Iceberg REST clients gain **read-only** access to UniForm Delta tables and **read/write/create** access to Unity Catalog managed Iceberg tables.
2. **Grant Scoped Catalog Privileges:** Unity Catalog requires external locations and the explicit **`EXTERNAL USE SCHEMA`** privilege (in addition to `USE CATALOG`, `USE SCHEMA`, and `SELECT`) before vending temporary cloud storage credentials through `uniformIcebergRestCatalog`.
3. **Wire `unity_catalog_info` in Terraform:** In [`infra/modules/cross_cloud_federation/main.tf`](../../infra/modules/cross_cloud_federation/main.tf), `google_biglake_iceberg_catalog.federated` sets `catalog_type = "CATALOG_TYPE_FEDERATED"`, `primary_location = "us-central1"`, a co-located regional Secret Manager `secret_name`, and `unity_catalog_info { instance_name, catalog_name }`. Automatic Lakehouse caching reduces repeat AWS S3 egress.

### 2. Outbound: `GOOGLE_CLOUD_LAKEHOUSE` URI Schemes & IAM Scope

On **Databricks on Google Cloud** with Unity Catalog enabled, create a `GOOGLE_CLOUD_LAKEHOUSE` connection backed by a keyless GCP service account bound to GCS external locations. Namespaces and Iceberg tables appear as read-only foreign tables under `<foreign-catalog>.<schema>.<table>`:

| Warehouse URI Scheme | Target GCP Resource | Required GCP Service Account Roles | Compute Executed On |
| :--- | :--- | :--- | :--- |
| `bl://projects/<project-id>/catalogs/<catalog-id>` | Lakehouse Iceberg REST catalog | `roles/biglake.viewer` + GCS external location read | Databricks compute only |
| `gs://<bucket-name>` | GCS bucket-backed Iceberg catalog | `roles/biglake.viewer` + GCS external location read | Databricks compute only |
| `bq://projects/<project-id>` | BigQuery-managed Apache Iceberg tables | `roles/biglake.viewer` + **`roles/bigquery.dataViewer`** + GCS external location read | Databricks compute only |
| *BigQuery Query Federation (JDBC)* | BigQuery native Capacitor tables & views | `roles/bigquery.jobUser` + `roles/bigquery.dataViewer` | Both Databricks & BigQuery slots |

### 3. Knowledge Catalog Managed Connectivity (`databricks_unity`)

Configure BigQuery Data Transfer Service (`projects.locations.transferConfigs.create` with `dataSourceId: "databricks_unity"` and `metadataDestination.dataplexConfiguration.entryGroup`) to import Unity Catalog metastores, catalogs, schemas, Delta/external/streaming/online/feature/Iceberg IRC tables, views, volumes, functions, and procedures across **GCP, Azure, and AWS**. Plan around three documented omissions: automated cross-platform lineage, Databricks Genie semantic tags, and automatic linking to Lakehouse Iceberg REST entries are not imported by this connector.

### 4. Troubleshooting Checklist

- **HTTP `403` during credential vending:** Verify `EXTERNAL USE SCHEMA` is granted on the exact Unity Catalog schema and the underlying external location permits external access.
- **Empty table list or missing Delta table:** Confirm Delta UniForm is enabled and at least one post-enable commit generated fresh Iceberg metadata.
- **Permission denied on `bq://projects/<project-id>`:** Confirm `roles/bigquery.dataViewer` was added alongside `roles/biglake.viewer` on the Databricks storage service account.
- **Regional secret error:** Ensure the OAuth secret lives in `projects/<project-id>/locations/us-central1/secrets/...` (Lesson `07.1`, Break-It `#12a`).

## Break-It Lab `#12b`: `GOOGLE_CLOUD_LAKEHOUSE` Non-GCP Workspace Scope Error

### What Breaks

Executing `CREATE CONNECTION ... TYPE GOOGLE_CLOUD_LAKEHOUSE` from a Databricks workspace hosted on **AWS** (`aws`) or **Azure** (`azure`)—or on a workspace where Unity Catalog is disabled—fails scope validation before any catalog metadata is read.

### Root Cause & Fix

`GOOGLE_CLOUD_LAKEHOUSE` catalog federation relies on direct GCP service-account storage bindings and is supported **exclusively on Databricks workspaces running on Google Cloud** with Unity Catalog enabled. `demo.py` and the `tags=["raises-exception"]` cell in `demo.ipynb` raise `WorkspaceScopeError` on non-GCP workspaces and return the exact compliant cross-cloud fallback (**OpenSharing** with OIDC federation, **BigQuery JDBC query federation**, or Module `08` CDC replication).

## Hands-On Files & Verification Commands

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook validating inbound Unity IRC (`EXTERNAL USE SCHEMA`), outbound `bl://`/`gs://`/`bq://` IAM matrices, DTS `databricks_unity` sync gaps, and Break-It `#12b` (`tags=["raises-exception"]`) | Local `uv` or cloud notebook runtimes |
| [`demo.py`](./demo.py) | Real local contract validator for inbound/outbound Databricks Unity Catalog specs, UniForm v3 capabilities, and Break-It `#12b` | `--print-plan` (`\$0`) or default local contract run (`LIVE-EXTERNAL`) |
| [`demo.sql`](./demo.sql) | BigQuery 4-part `P.C.N.T` queries over a federated Databricks Unity Catalog joined with `us-central1` Gold dimensions, plus reference Unity SQL in comments | Offline `bq_dry_run.py` syntax validation |
| [`exercise.py`](./exercise.py) / [`exercise.sql`](./exercise.sql) | Guided TODOs: implement `validate_gcl_connection_scope()` and `required_gcp_roles_for_warehouse_uri()`, plus federated Delta UniForm query | Raises `NotImplementedError` until solved (`--print-plan` exits `0`) |
| [`solution.py`](./solution.py) / [`solution.sql`](./solution.sql) | Reference verified Python & SQL solutions | `--print-plan` and default run exit `0` |

```bash
# 1. Print execution plan & check SQL guardrails ($0, no external credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.2_bidirectional_databricks_unity_catalog_federation/demo.py --print-plan

# 2. Execute real local bidirectional Unity Catalog contracts + Break-It #12b
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.2_bidirectional_databricks_unity_catalog_federation/demo.py

# 3. Verify reference solution
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.2_bidirectional_databricks_unity_catalog_federation/solution.py
```

## Official Documentation References

- [Set up a cross-cloud connection for Databricks Unity Catalog](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-databricks)
- [Troubleshoot borderless Lakehouse for Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-borderless-lakehouse-databricks)
- [Troubleshoot cross-cloud data access for Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-databricks)
- [Query remote data with Lakehouse federated catalogs](https://docs.cloud.google.com/lakehouse/docs/query-remote-data)
- [Delta Lake UniForm (Iceberg compatibility)](https://docs.delta.io/delta-uniform)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
