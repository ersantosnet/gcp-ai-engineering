# Lesson 07.1 — Borderless Lakehouse Architecture, Cross-Cloud Connections & AWS Glue

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-EXTERNAL` · **Writable Region:** `us-central1` · **Break-It Lab:** `#12a`
**Navigation:** [Module 07 Index](../README.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [Lecture 07](../../lectures/07_borderless_cross_cloud_lakehouse_federation.md) · [ADR 07](../../architectures/07_borderless_cross_cloud_federation_and_sap_bdc_adr.md) · [Next: Lesson 07.2](../07.2_bidirectional_databricks_unity_catalog_federation/README.md)

## Overview & Learning Objectives

Organizations running multi-cloud analytics routinely maintain raw logs and Apache Iceberg tables in **Amazon S3** cataloged by **AWS Glue**, operational object stores in **Azure Blob Storage**, and CRM tables in **Salesforce Data 360**, while consolidating SQL analytics, BI dashboards, and Gemini AI workloads inside Google Cloud. In this lesson you architect the foundational **Borderless Lakehouse** layer in **`us-central1`**—combining **BigQuery Cross-Cloud Connections (GA Nov 2026)**, **Lakehouse Federated Catalogs (`CATALOG_TYPE_FEDERATED`)**, **Cross-Cloud Materialized View Replicas**, **Pub/Sub Cross-Cloud Import Topics**, and **Cross-Cloud Interconnect (CCI)**—and quantify exact federation-versus-replication economics with **Formula `#4`**.

After completing this lesson, you will be able to:

1. Select the right Borderless Lakehouse pillar—**BigQuery Cross-Cloud Connections (GA Nov 2026)**, **Lakehouse Federated Catalogs**, or **Cross-Cloud Materialized View Replicas**—for Amazon S3, Azure Blob Storage, Salesforce Data 360, and AWS Glue sources.
2. Explain how regional GCP compute plus automatic **Lakehouse caching** (encrypted with Google-managed keys) delivers full BigQuery SQL, Gemini AI (`gemini-3.8-flash`), and materialized view parity without duplicating cold tables.
3. Configure **AWS Glue / Amazon S3** federation using `google_biglake_iceberg_catalog` (`CATALOG_TYPE_FEDERATED`), keyless AWS IAM role assumption (STS / OIDC), and **Cross-Cloud Interconnect (Dedicated or Partner CCI)** pairing.
4. Pair analytical table federation with **Pub/Sub Cross-Cloud Import Topics** (`aws-kinesis`, `amazon-msk`, `azure-event-hub`, `confluent-cloud`) for real-time cross-cloud event ingestion.
5. Evaluate **Formula `#4`** (`cross_cloud_egress_breakeven`) to decide deterministically when to federate versus replicate, and prevent **Break-It `#12a`** (Regional Secret Manager vs. federated catalog `primary_location` mismatch).

## 🧠 Intuition First: Compute Stays Home, Pruned Bytes Travel Once

Imagine a regional culinary test kitchen in Iowa (`us-central1`) evaluating specialty ingredients kept in partner warehouses across Virginia and Ohio. Shipping the *entire* partner warehouse to Iowa before checking a recipe wastes rent, trucks, and spoilage. Shipping a single ingredient *again* every time a chef tastes the sauce wastes courier fees.

A **Borderless Lakehouse** solves both extremes with three habits:

1. **Read the Inventory Sheet First (Metadata Federation):** A **Lakehouse Federated Catalog** mirrors remote table schemas and Iceberg snapshot manifests (`metadata.json`) into Google Cloud so BigQuery prunes irrelevant partitions and unselected columns *before* requesting a single data byte.
2. **Keep a Local Pantry of Hot Blocks (Automatic Caching & MV Replicas):** **BigQuery Cross-Cloud Connections** execute SQL, joins, and AI inference inside your GCP region (`us-central1`) and automatically cache fetched Parquet row groups locally using Google-managed encryption keys. For high-concurrency BI dashboards, a **Cross-Cloud Materialized View Replica** pre-computes aggregates locally so repeat queries incur `\$0` remote egress.
3. **Swap Retail Postage for a Dedicated Line (Cross-Cloud Interconnect):** When monthly uncached reads grow large, switching from public internet TLS to **Dedicated or Partner Cross-Cloud Interconnect (CCI)** slashes per-gigabyte source-cloud egress rates and keeps traffic on private circuits.

> **Math Intuition & Go Deeper:** Connect fixed-versus-variable cost crossover points and cache hit-rate amortization directly to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

### Operational Sizing Rule: Cross-Cloud Egress Break-Even (Formula `#4`)

Given remote dataset size $D$ (`TiB`), monthly post-pruning scan volume $S$ (`TiB/month`), cache hit rate $h \in [0, 1]$, egress rate $r_{\text{egress}}$ (`USD/TiB`), GCS Standard rate $r_{\text{gcs}}$, and regional cache rate $r_{\text{cache}}$ (`0.25` active-working-set factor):

$$C_{\text{fed}} = S (1 - h) \cdot r_{\text{egress}} + 0.25 \cdot D \cdot h \cdot r_{\text{cache}}$$

$$C_{\text{rep}} = D \cdot r_{\text{gcs}} + 0.10 \cdot D \cdot r_{\text{egress}}$$

$$h^{*} = \max\left(0, \min\left(1, 1 - \frac{C_{\text{rep}}}{S \cdot r_{\text{egress}}}\right)\right)$$

```python
from lakehouse_lab.medallion_model import cross_cloud_egress_breakeven

# Compare 10 TiB remote S3 dataset scanned 40 TiB/month at 80% cache hit rate
for cci in (False, True):
    out = cross_cloud_egress_breakeven(
        dataset_size_tb=10.0,
        monthly_scan_tb=40.0,
        cache_hit_rate=0.80,
        use_cci=cci,
    )
    print(
        f"use_cci={cci} -> {out['recommended_strategy']} "
        f"(fed=USD {out['federated_monthly_usd']}, rep=USD {out['replicated_monthly_usd']})"
    )
```

All cost figures produced by `cross_cloud_egress_breakeven()` derive from the dated public reference pricing snapshot in `lakehouse_lab/pricing.json` (`as_of: 2026-11-26`)—illustrative analytical estimates, not live cloud billing invoices.

## Architecture: Three Pillars, Pub/Sub Import Topics & AWS Glue

The diagram links the three Borderless Lakehouse query pillars with AWS Glue / S3 federation, regional Secret Manager affinity, private CCI routing, and Pub/Sub cross-cloud stream ingestion.

```mermaid
flowchart LR
    subgraph AWS["AWS Account (e.g., us-east-1 / us-east-2)"]
        GLUE["AWS Glue Data Catalog<br/>(Iceberg Tables)"]
        S3["Amazon S3 Buckets<br/>(Parquet + metadata.json)"]
        KIN["Amazon Kinesis &<br/>Amazon MSK"]
    end

    subgraph Other["Azure & SaaS Sources"]
        BLOB["Azure Blob Storage &<br/>Event Hubs"]
        SF["Salesforce Data 360"]
        CC["Confluent Cloud"]
    end

    subgraph Net["Private or TLS Transport"]
        CCI["Cross-Cloud Interconnect<br/>(Dedicated / Partner CCI)<br/>or Public TLS 1.3"]
    end

    subgraph GCP["Google Cloud (us-central1)"]
        SM["Regional Secret Manager<br/>location = us-central1"]
        FC["Lakehouse Federated Catalog<br/>CATALOG_TYPE_FEDERATED<br/>(glue_catalog_info)"]
        CCC["BigQuery Cross-Cloud<br/>Connections (GA Nov 2026)"]
        CACHE["Regional Lakehouse Cache<br/>(Google-managed keys)"]
        BQ["BigQuery Slots + AI<br/>(gemini-3.8-flash)"]
        MVR["Cross-Cloud MV Replica"]
        PSI["Pub/Sub Cross-Cloud<br/>Import Topics"]
    end

    GLUE --> CCI
    S3 --> CCI
    BLOB --> CCI
    SF --> CCI
    CCI --> FC
    CCI --> CCC
    SM -- "Same-region affinity" --> FC
    FC --> CACHE
    CCC --> CACHE
    CACHE --> BQ
    BQ --> MVR
    KIN -. "aws-kinesis / amazon-msk" .-> PSI
    BLOB -. "azure-event-hub" .-> PSI
    CC -. "confluent-cloud" .-> PSI
    PSI --> BQ
```

### Selecting the Right Cross-Cloud Mechanism

| Source & Pattern | Recommended Pillar | Auth Mechanism | Network Path | Key Operational Advantage |
| :--- | :--- | :--- | :--- | :--- |
| **Amazon S3 / Azure Blob / Salesforce Data 360 ad-hoc or AI SQL** | **BigQuery Cross-Cloud Connections (GA Nov 2026)** | Keyless AWS IAM role / Entra ID / OIDC | TLS or Dedicated / Partner CCI | Compute runs in GCP `us-central1` with caching and full BigQuery AI, join, and MV parity |
| **Multi-table AWS Glue Iceberg catalog** | **Lakehouse Federated Catalog** (`CATALOG_TYPE_FEDERATED`) | Regional Secret Manager (`us-central1`) + AWS IAM role ARN | TLS or Dedicated / Partner CCI | Automatic namespace/table sync under 4-part `P.C.N.T` for BigQuery and Managed Spark |
| **High-read S3 / Iceberg BI dashboards** | **Cross-Cloud Materialized View Replicas** | Inherits BigQuery connection IAM | CCI recommended | Local Capacitor replica serves sub-second BI reads with predictable refresh egress |
| **External streaming brokers (`Kinesis`, `MSK`, `Event Hubs`, `Confluent`)** | **Pub/Sub Cross-Cloud Import Topics** | Role assumption / Entra ID / SASL | TLS or private VPC/CCI | Zero-VM managed pull into Pub/Sub topics feeding BigQuery Managed Iceberg sinks |
| **Hot table failing Formula `#4` ($C_{\text{fed}} > C_{\text{rep}}$)** | **Selective Replication** (Module `08`) | STS / Dataflow managed identity | CCI recommended | Pays egress once for backfill + `10%` incremental changes rather than every scan |

## Key Engineering Details

### 1. Terraform Blueprint for `CATALOG_TYPE_FEDERATED` (AWS Glue)

The workshop's opt-in module [`infra/modules/cross_cloud_federation/main.tf`](../../infra/modules/cross_cloud_federation/main.tf) (disabled by default via `enable_cross_cloud_federation = false`) defines three coordinated resources in `var.region` (`us-central1`):

- `google_secret_manager_regional_secret.federation_credentials` with `location = var.region` (secret version payloads are uploaded out of band so credentials never enter Terraform state).
- `google_iam_workload_identity_pool.borderless` and `google_iam_workload_identity_pool_provider.aws` for keyless AWS trust policies.
- `google_biglake_iceberg_catalog.federated` with `catalog_type = "CATALOG_TYPE_FEDERATED"`, `primary_location = var.region`, and `federated_catalog_options.glue_catalog_info` (`aws_region`, `aws_role_arn`, `warehouse`).

For standalone Azure Blob Storage or Iceberg tables not managed inside a supported remote catalog, create explicit BigQuery Iceberg external tables over a regional Cross-Cloud Connection (see `demo.sql`).

### 2. Region Pairing & Cross-Cloud Interconnect (CCI)

Always check the official [regions and capabilities guide](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections) before selecting a federated catalog region. Pair AWS `us-east-1` / `us-east-2` or Azure `East US` / `Central US` with nearby GCP regions (`us-central1` or `us-east4`) so metadata handshakes and uncached Parquet range reads stay low-latency. Choose **Dedicated CCI** for sustained multi-10 Gbps production estates with direct carrier colocation, or **Partner CCI** when provisioning sub-10 Gbps circuits through a supported interconnect partner.

### 3. Pub/Sub Cross-Cloud Import Topics

While federated catalogs query tables at rest, Pub/Sub natively ingests four external event-stream platforms using managed import topic types:

- `aws-kinesis`: Pulls shard records from Amazon Kinesis Data Streams (`stream_arn`, `consumer_arn`, `aws_role_arn`, `gcp_service_account`).
- `amazon-msk`: Consumes topics from Amazon MSK clusters (`cluster_arn`, `topic`, `aws_role_arn`, `gcp_service_account`).
- `azure-event-hub`: Reads partitions from Azure Event Hubs (`resource_group`, `namespace`, `event_hub`, `client_id`, `tenant_id`, `subscription_id`, `gcp_service_account`).
- `confluent-cloud`: Streams from Confluent Cloud Kafka clusters (`bootstrap_server`, `cluster_id`, `topic`, `identity_pool_id`, `gcp_service_account`).

Once inside Pub/Sub in `us-central1`, attach a zero-compute **BigQuery export subscription** targeting an Apache Iceberg table managed by BigQuery (covered in Lesson `05.2`).

## Break-It Lab `#12a`: Regional Secret Manager vs. Federated Catalog Location Mismatch

### What Breaks

Passing a **global** Secret Manager secret (`projects/PROJECT_ID/secrets/aws-glue-creds`) or a **mismatched regional** secret (`projects/PROJECT_ID/locations/us-east1/secrets/aws-glue-creds`) into a `CATALOG_TYPE_FEDERATED` catalog pinned to `primary_location = "us-central1"` fails credential attachment with a location-affinity error.

### Root Cause & Fix

Federated catalogs resolve OAuth/federation secrets strictly through the regional Secret Manager endpoint matching `primary_location` to uphold regional data residency and fault isolation. Always construct the resource name as `projects/<project-id>/locations/us-central1/secrets/<secret-id>` via `google_secret_manager_regional_secret` (`location = "us-central1"`), never global `google_secret_manager_secret`, and grant `roles/secretmanager.secretAccessor` only on that regional secret. Both `demo.py` and the `tags=["raises-exception"]` cell in `demo.ipynb` reproduce this exact `ValueError` locally and verify the corrected co-located secret.

## Hands-On Files & Verification Commands

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge interactive notebook with Formula `#4` sensitivity plot, AWS Glue & Pub/Sub import config checks, and Break-It `#12a` (`tags=["raises-exception"]`) | Local `uv`, Colab, Colab Enterprise, Workbench, BigQuery Studio |
| [`demo.py`](./demo.py) | Local validator for Regional Secret Manager affinity, AWS Glue `CATALOG_TYPE_FEDERATED` spec, Pub/Sub Cross-Cloud Import Topics, and Formula `#4` | `--print-plan` (`\$0`) or default local contract run (`LIVE-EXTERNAL`) |
| [`demo.sql`](./demo.sql) | BigQuery Cross-Cloud Connection external table, 4-part AWS Glue federated catalog query with `gemini-3.8-flash` AI enrichment, and Cross-Cloud MV Replica DDL | Offline `bq_dry_run.py` syntax validation |
| [`exercise.py`](./exercise.py) / [`exercise.sql`](./exercise.sql) | Guided TODOs: implement `validate_federated_secret_affinity()` and `recommend_borderless_transport()`, plus filtered AWS Glue revenue rollup SQL | Raises `NotImplementedError` until solved (`--print-plan` exits `0`) |
| [`solution.py`](./solution.py) / [`solution.sql`](./solution.sql) | Reference verified Python & SQL solutions | `--print-plan` and default run exit `0` |

```bash
# 1. Inspect execution plan & validate SQL guardrails ($0, no external credentials)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.1_borderless_architecture_cross_cloud_connections_and_aws_glue/demo.py --print-plan

# 2. Run real local contracts (Formula #4, AWS Glue, Pub/Sub Import Topics, Break-It #12a)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.1_borderless_architecture_cross_cloud_connections_and_aws_glue/demo.py

# 3. Verify reference solution
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.1_borderless_architecture_cross_cloud_connections_and_aws_glue/solution.py
```

## Official Documentation References

- [About cross-cloud data access in Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/about-cross-cloud-data-access)
- [Cross-cloud data access codelab](https://docs.cloud.google.com/lakehouse/docs/cross-cloud-data-access-codelab)
- [Query remote data with Lakehouse federated catalogs](https://docs.cloud.google.com/lakehouse/docs/query-remote-data)
- [Regions and capabilities for cross-cloud connections](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections)
- [Set up a cross-cloud connection for AWS Glue](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-aws-glue)
- [Troubleshoot cross-cloud data access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access)
- [Secret Manager regional secrets documentation](https://docs.cloud.google.com/secret-manager/docs)
- [BigQuery materialized views overview](https://docs.cloud.google.com/bigquery/docs/materialized-views)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
