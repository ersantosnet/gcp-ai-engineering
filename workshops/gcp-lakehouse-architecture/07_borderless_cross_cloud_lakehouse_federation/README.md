# Module 07 — Borderless Cross-Cloud Lakehouse Federation

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop Home](../README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Lecture 07](../lectures/07_borderless_cross_cloud_lakehouse_federation.md) · [ADR 07](../architectures/07_borderless_cross_cloud_federation_and_sap_bdc_adr.md) · [Lectures Hub](../lectures/README.md) · [Architectures Hub](../architectures/README.md) · [Official References](../references/README.md)

Enterprise data estates rarely reside inside a single cloud provider or SaaS vendor. Moving petabytes across clouds before every analytical query creates redundant storage bills, stale copies, fragile ETL pipelines, and fractured governance. Module `07` builds a **Borderless Lakehouse** on Google Cloud that queries and shares live data in place across Amazon Web Services, Microsoft Azure, Databricks, Snowflake, SAP Business Data Cloud, Workday, and Salesforce Data 360—while quantifying the exact egress-versus-cache break-even point where selective replication wins.

Three complementary architecture pillars anchor every lesson in this module:

1. **BigQuery Cross-Cloud Connections (GA Nov 2026):** Executes BigQuery compute inside your target Google Cloud region (`us-central1`) directly over Amazon S3, Azure Blob Storage, and Salesforce Data 360 with transparent data caching and full parity for BigQuery AI functions, joins, governance, and materialized views.
2. **Lakehouse Federated Catalogs (`CATALOG_TYPE_FEDERATED`):** Mirrors remote catalog metadata via Apache Iceberg REST or Delta Sharing into the regional **Lakehouse runtime catalog** (`https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog`) so BigQuery and Managed Service for Apache Spark query remote tables through standard four-part `project.catalog.namespace.table` (`P.C.N.T`) identifiers without copying data.
3. **Cross-Cloud Materialized View Replicas:** Pre-computes and refreshes local BigQuery-backed replicas over remote S3 and Iceberg sources when repeated dashboard reads would otherwise exceed cross-cloud egress budgets.

> [!IMPORTANT]
> **Execution Tag (`LIVE-EXTERNAL`) & Zero-Key Discipline:** All four lessons in Module `07` carry **`LIVE-EXTERNAL`** because live remote queries require credentials and catalogs in external cloud or SaaS accounts (AWS, Databricks, Snowflake, Microsoft Fabric, SAP BDC, Workday, or Salesforce). Every `demo.py`, `solution.py`, and `demo.ipynb` runs **real local contract, IAM, VPC-SC, Secret Manager, Iceberg schema, and Formula `#4` FinOps validations** offline or on GCP and emits an explicit `[PREREQUISITE NOTICE]` before any external-cloud call—never substituting fabricated responses. All writable GCP controls (regional Secret Manager secrets, Workload Identity Federation pools, federated catalog definitions, and target BigQuery datasets) stay co-located in **`us-central1`** via the opt-in [`infra/modules/cross_cloud_federation/`](../infra/modules/cross_cloud_federation/main.tf) Terraform module (`enable_cross_cloud_federation = false` by default), with zero static service account keys.

## End-to-End Borderless Lakehouse Topology

The diagram traces how external clouds, partner data platforms, and enterprise SaaS/ERP systems connect into Google Cloud's regional `us-central1` Lakehouse spine through private or TLS transport, keyless identity, and automatic caching.

```mermaid
flowchart LR
    subgraph Clouds["External Cloud & SaaS Data Estates"]
        AWS["AWS Glue & Amazon S3<br/>(Kinesis / MSK Streams)"]
        DBX["Databricks Unity Catalog<br/>(AWS / GCP / Azure / SAP)<br/>Delta UniForm v3 + IRC"]
        SNF["Snowflake Horizon /<br/>Apache Polaris (IRC)"]
        AZ["Azure ADLS Gen2 / Blob &<br/>Microsoft Fabric OneLake<br/>(Event Hubs Streams)"]
        SAP["SAP Business Data Cloud<br/>(Delta Sharing + CSN)<br/>& Workday Data Lake"]
        SFDC["Salesforce Data 360<br/>(DLO / DMO / CIO)"]
    end

    subgraph Transport["Transport, Auth & Perimeters"]
        NET["Cross-Cloud Interconnect<br/>(Dedicated / Partner CCI)<br/>or TLS over Internet"]
        AUTH["Workload Identity Federation<br/>(OIDC / AWS STS) + Regional<br/>Secret Manager (us-central1)"]
        VPCSC["Directional VPC-SC Rules<br/>(Egress to SAP GCS;<br/>Ingress from SAP WIF)"]
    end

    subgraph GCP["Google Cloud Borderless Lakehouse (us-central1)"]
        CCC["BigQuery Cross-Cloud<br/>Connections (GA Nov 2026)<br/>+ Lakehouse Caching"]
        FED["Lakehouse Federated Catalogs<br/>(CATALOG_TYPE_FEDERATED)<br/>Iceberg REST & Delta Sharing"]
        MVR["Cross-Cloud Materialized<br/>View Replicas"]
        PSI["Pub/Sub Cross-Cloud<br/>Import Topics"]
        PUB["Zero-Copy Data Product<br/>Publish (SAP BDC WIF)"]
        KC["Knowledge Catalog<br/>(CSN, Insights, Data Products)"]
    end

    AWS --> NET
    DBX --> NET
    SNF --> NET
    AZ --> NET
    SAP --> VPCSC
    SFDC --> NET
    NET --> AUTH
    VPCSC --> AUTH
    AUTH --> CCC
    AUTH --> FED
    AWS -. "Kinesis / MSK" .-> PSI
    AZ -. "Event Hubs" .-> PSI
    CCC --> MVR
    FED --> MVR
    FED --> KC
    KC --> PUB
    PUB -. "OIDC + identifier-field-ids" .-> SAP
    FED -. "GOOGLE_CLOUD_LAKEHOUSE (GCP only)" .-> DBX
```

## Lesson Progression

Every lesson pairs intuition-first theory and exact troubleshooting guides with runnable local contract checks, valid GoogleSQL (`demo.sql`, `exercise.sql`, `solution.sql`), and a five-badge notebook (`demo.ipynb`).

| Lesson | Directory & Links | Exec Tag | Break-It | Core Production Artifacts & Topics |
| :---: | :--- | :---: | :---: | :--- |
| **07.1** | [`07.1_borderless_architecture_cross_cloud_connections_and_aws_glue`](./07.1_borderless_architecture_cross_cloud_connections_and_aws_glue/README.md) · [Notebook](./07.1_borderless_architecture_cross_cloud_connections_and_aws_glue/demo.ipynb) | `LIVE-EXTERNAL` | **#12a** | **BigQuery Cross-Cloud Connections (GA Nov 2026)** (regional GCP compute, caching, full BigQuery AI & MV parity across S3, Azure Blob & Salesforce Data 360), **Lakehouse Federated Catalogs** (`CATALOG_TYPE_FEDERATED`), **Cross-Cloud Materialized View Replicas**, **Pub/Sub Cross-Cloud Import Topics** (`aws-kinesis`, `amazon-msk`, `azure-event-hub`, `confluent-cloud`), **Cross-Cloud Interconnect (CCI)**, **AWS Glue / S3** federation, and Formula `#4` egress-vs.-cache break-even |
| **07.2** | [`07.2_bidirectional_databricks_unity_catalog_federation`](./07.2_bidirectional_databricks_unity_catalog_federation/README.md) · [Notebook](./07.2_bidirectional_databricks_unity_catalog_federation/demo.ipynb) | `LIVE-EXTERNAL` | **#12b** | Bidirectional **Databricks Unity Catalog** federation across AWS, GCP, Azure, and SAP Databricks: Unity IRC (`uniformIcebergRestCatalog`), `EXTERNAL USE SCHEMA`, Delta UniForm v3 (`VARIANT`, deletion vectors, row lineage), credential vending, Knowledge Catalog `databricks_unity` DTS metadata sync, and **`GOOGLE_CLOUD_LAKEHOUSE`** foreign catalogs (`bl://`, `gs://`, `bq://`) vs. JDBC query federation |
| **07.3** | [`07.3_snowflake_horizon_polaris_and_azure_fabric_onelake`](./07.3_snowflake_horizon_polaris_and_azure_fabric_onelake/README.md) · [Notebook](./07.3_snowflake_horizon_polaris_and_azure_fabric_onelake/demo.ipynb) | `LIVE-EXTERNAL` | — | **Snowflake Horizon Catalog** & **Apache Polaris** Iceberg REST federation (AWS & GCP Snowflake, OAuth/OIDC/WIF, credential vending, troubleshooting), **Azure ADLS Gen2 / Microsoft Fabric OneLake** interoperability (Delta Sharing, Iceberg REST, BigQuery Cross-Cloud Connections GA, Entra ID WIF, region pairing, private CCI routing) |
| **07.4** | [`07.4_saas_erp_sap_bdc_publish_workday_and_salesforce_data360`](./07.4_saas_erp_sap_bdc_publish_workday_and_salesforce_data360/README.md) · [Notebook](./07.4_saas_erp_sap_bdc_publish_workday_and_salesforce_data360/demo.ipynb) | `LIVE-EXTERNAL` | **#12c** | **SAP Business Data Cloud (BDC)** bidirectional query (Delta Sharing + CSN metadata) & zero-copy publish (`gcloud biglake data-product-sharing publish`, WIF OIDC, directional `vpc-sc-config-sap-bdc` rules), **Workday Data Lake** federation, **Salesforce Data 360** (`DLO` / `DMO` / `CIO`), **Google Cloud Cortex Framework** accelerator pointer, and **Apigee / Application Integration** boundary row |

## Three-Part Break-It Lab `#12` Overview

Multi-cloud federation breaks most often on location scope, workspace scope, and metadata contract mismatches rather than SQL syntax. Module `07` isolates three high-frequency production outages across its lessons (each tagged `tags=["raises-exception"]` inside `demo.ipynb` for live notebook execution):

1. **Break-It `#12a` (Lesson `07.1`) — Regional Secret Manager Location Mismatch:** Binding a global secret or a regional secret stored in `us-east1` to a `CATALOG_TYPE_FEDERATED` catalog whose `primary_location` is `us-central1` fails validation and credential lookup. Co-locating `google_secret_manager_regional_secret` inside `us-central1` resolves the failure and keeps credentials inside the residency boundary.
2. **Break-It `#12b` (Lesson `07.2`) — `GOOGLE_CLOUD_LAKEHOUSE` Non-GCP Workspace Scope Error:** Attempting to create a `GOOGLE_CLOUD_LAKEHOUSE` foreign catalog from a Databricks workspace hosted on AWS or Azure fails because that connection type is scoped exclusively to **Databricks workspaces on Google Cloud** with Unity Catalog enabled. Non-GCP Databricks workspaces must use OpenSharing (Delta Sharing), BigQuery JDBC query federation, or GCS-side replication via Cross-Cloud Interconnect.
3. **Break-It `#12c` (Lesson `07.4`) — SAP BDC Publish Missing `identifier-field-ids`:** Running `gcloud biglake data-product-sharing publish` on an Iceberg table that omits non-nullable primary key field IDs (`identifier-field-ids`) or contains zero rows fails publish validation. Enforcing non-nullable primary key columns, populated snapshots, and same-region resources before publishing fixes the error cleanly.

## Running Module `07` Offline & Live

Every `demo.py` and `solution.py` supports `--print-plan` (alias `--dry-run`) and default local contract validation at `\$0` with zero external cloud credentials. Every `exercise.py` prints its TODO plan under `--print-plan` and raises `NotImplementedError` on default execution until implemented.

```bash
# Offline plan & SQL guardrail validation ($0, zero credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.1_borderless_architecture_cross_cloud_connections_and_aws_glue/demo.py --print-plan

PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.2_bidirectional_databricks_unity_catalog_federation/demo.py --print-plan

PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.3_snowflake_horizon_polaris_and_azure_fabric_onelake/demo.py --print-plan

PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.4_saas_erp_sap_bdc_publish_workday_and_salesforce_data360/demo.py --print-plan
```

## Companion Hubs & Math Bridges

- **Deep Reading:** [Lecture 07 — Borderless Cross-Cloud Lakehouse Federation](../lectures/07_borderless_cross_cloud_lakehouse_federation.md) and [ADR 07 — Borderless Cross-Cloud Federation & SAP BDC Decisions](../architectures/07_borderless_cross_cloud_federation_and_sap_bdc_adr.md)
- **Opt-In Terraform Blueprint:** [`infra/modules/cross_cloud_federation/main.tf`](../infra/modules/cross_cloud_federation/main.tf) (regional Secret Manager, keyless WIF OIDC/AWS pools, and `google_biglake_iceberg_catalog` with `CATALOG_TYPE_FEDERATED`, disabled by default via `enable_cross_cloud_federation = false`)
- **Math Intuition Bridges:** [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

## Official Documentation References

- **Borderless Lakehouse & Cross-Cloud Connections:** [About cross-cloud data access](https://docs.cloud.google.com/lakehouse/docs/about-cross-cloud-data-access) · [Cross-cloud data access codelab](https://docs.cloud.google.com/lakehouse/docs/cross-cloud-data-access-codelab) · [Query remote data](https://docs.cloud.google.com/lakehouse/docs/query-remote-data) · [Regions and capabilities for cross-cloud connections](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections) · [Troubleshoot cross-cloud data access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access)
- **AWS Glue & Databricks Unity Catalog:** [Set up cross-cloud connection for AWS Glue](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-aws-glue) · [Set up cross-cloud connection for Databricks](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-databricks) · [Troubleshoot borderless Lakehouse for Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-borderless-lakehouse-databricks) · [Troubleshoot cross-cloud data access for Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-databricks) · [Delta Lake UniForm](https://docs.delta.io/delta-uniform)
- **Snowflake Horizon & Open Standards:** [Set up cross-cloud connection for Snowflake](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-snowflake) · [Troubleshoot cross-cloud data access for Snowflake](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-snowflake)
- **SAP BDC & Workday:** [SAP Business Data Cloud overview](https://docs.cloud.google.com/lakehouse/docs/sap-bdc-overview) · [Set up cross-cloud connection for SAP BDC](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-sap-bdc) · [Query SAP data](https://docs.cloud.google.com/lakehouse/docs/query-sap-data) · [Publish data to SAP BDC](https://docs.cloud.google.com/lakehouse/docs/publish-data-to-sap-bdc) · [VPC Service Controls for SAP BDC](https://docs.cloud.google.com/lakehouse/docs/vpc-sc-config-sap-bdc) · [Troubleshoot SAP BDC access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-sap-bdc-access) · [Set up cross-cloud connection for Workday](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-workday)
- **Security & Networking Primitives:** [Secret Manager documentation](https://docs.cloud.google.com/secret-manager/docs) · [VPC Service Controls overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview) · [BigQuery materialized views](https://docs.cloud.google.com/bigquery/docs/materialized-views)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
