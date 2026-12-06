# Lesson 07.4 — Enterprise SaaS & ERP Federation: SAP BDC Publish, Workday & Salesforce Data 360

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-EXTERNAL` · **Writable Region:** `us-central1` · **Break-It Lab:** `#12c`
**Navigation:** [Module 07 Index](../README.md) · [Prev: Lesson 07.3](../07.3_snowflake_horizon_polaris_and_azure_fabric_onelake/README.md) · [Notebook (`demo.ipynb`)](./demo.ipynb) · [Lecture 07](../../lectures/07_borderless_cross_cloud_lakehouse_federation.md) · [ADR 07](../../architectures/07_borderless_cross_cloud_federation_and_sap_bdc_adr.md)

## Overview & Learning Objectives

Financial ledgers in **SAP Business Data Cloud (BDC)**, workforce records in **Workday Data Lake**, and unified customer profiles in **Salesforce Data 360** hold an enterprise's most authoritative business entities. Historically, integrating ERP, HR, and CRM platforms forced teams to build and maintain brittle custom extractors that stripped away primary keys, currencies, and semantic definitions the moment files landed in object storage. In this lesson you engineer **bidirectional zero-copy SaaS & ERP federation** in **`us-central1`**—preserving business semantics while enforcing **Workload Identity Federation (WIF)**, **directional VPC Service Controls**, and strict Iceberg primary-key contracts.

After completing this lesson, you will be able to:

1. Architect **bidirectional SAP Business Data Cloud (BDC)** integration: querying live SAP data products through a **Federated Delta Lake Catalog** (Delta Sharing + SAP **CSN** metadata & Knowledge Catalog AI Data Insights) and publishing curated **Knowledge Catalog Data Products** or Lakehouse Iceberg catalogs back to SAP Datasphere via **`gcloud biglake data-product-sharing publish`**.
2. Configure **directional VPC Service Controls** (`vpc-sc-config-sap-bdc`) separating inbound read **egress rules** (`storage.googleapis.com`) from outbound publish **ingress rules** (SAP WIF `principal://` to `biglake.googleapis.com`).
3. Federate **Workday Data Lake** (Preview) and **Salesforce Data 360** across its three layers—**Data Lake Objects (`DLO`)**, **Data Model Objects (`DMO`)**, and **Calculated Insight Objects (`CIO`)**—via **BigQuery Cross-Cloud Connections (GA Nov 2026)**.
4. Position **Google Cloud Cortex Framework** accelerators alongside **Apigee** and **Application Integration** so analytical zero-copy federation stays cleanly separated from transactional API gateways and row-level SaaS workflows.
5. Prevent **Break-It `#12c`**: pre-validate non-nullable Apache Iceberg `identifier-field-ids`, non-empty snapshots (`>= 1` row), and same-region co-location before publishing to SAP BDC.

## 🧠 Intuition First: Sharing a Live Contract vs. Photocopying a Ledger

Consider a company's Finance controller (SAP BDC) collaborating with a Supply Chain AI team (Google Cloud Lakehouse) producing weekly demand forecasts:

- **Inbound Read (SAP -> Google Cloud):** Instead of emailing nightly CSV dumps of general ledger and purchase-order tables, SAP exposes certified data products over **Delta Sharing**. Google Cloud queries live tables in place while importing **SAP Core Schema Notation (CSN)** definitions into Knowledge Catalog so column meanings stay intact.
- **Outbound Zero-Copy Publish (Google Cloud -> SAP Datasphere):** Rather than exporting forecast Parquet files back into SAP storage, Google Cloud publishes a read-only **Lakehouse Iceberg REST table** or **Knowledge Catalog Data Product** to SAP BDC. SAP mounts it as a remote table using short-lived **OIDC Workload Identity Federation** tokens.
- **Why Primary Keys (`identifier-field-ids`) Are Mandatory:** SAP Datasphere maps every remote Iceberg table into a strongly typed CSN entity graph. An Iceberg table without non-nullable primary key IDs (`identifier-field-ids`)—or an empty table with zero rows—is like a shipping manifest with blank tracking numbers: SAP refuses to publish it until every row has a guaranteed unique, non-null key.

> **Math Intuition & Go Deeper:** Connect semantic entity key cardinality, join selectivity across ERP/CRM dimensions, and Formula `#4` cross-cloud refresh amortization to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

### Operational Rule: Primary-Key Completeness Gate (Pre-Publish)

For a candidate Iceberg table with row count $N$ and declared composite primary key set $K$ (`identifier-field-ids`), SAP BDC publish readiness requires $N \ge 1$, zero nullable fields in $K$, and exact distinctness:

$$C_{\text{pk}} = \frac{\lvert \text{distinct}(K) \rvert}{N} = 1.0 \quad \text{with} \quad N \ge 1, \quad \text{nulls}(K) = 0$$

```python
rows = [("F-101", "2026-11-01", 420), ("F-102", "2026-11-01", 315)]
pk_values = [(r[0], r[1]) for r in rows]
is_ready = len(rows) >= 1 and all(all(v is not None for v in k) for k in pk_values) and len(set(pk_values)) == len(rows)
print(f"SAP BDC primary-key gate ready={is_ready} (N={len(rows)}, distinct={len(set(pk_values))})")
```

## Bidirectional SAP BDC, Workday & Salesforce Data 360 Architecture

The diagram illustrates directional VPC-SC ingress/egress separation for SAP BDC alongside Workday Data Lake, Salesforce Data 360 (`DLO`/`DMO`/`CIO`), and Knowledge Catalog semantic enrichment.

```mermaid
flowchart LR
    subgraph SAP["SAP Business Data Cloud (BDC)"]
        SAP_DP["SAP BDC Data Products<br/>(Delta Sharing + CSN)<br/>External SAP GCS Buckets"]
        SAP_DS["SAP Datasphere<br/>(Remote Tables Consumer)<br/>SAP OIDC Issuer"]
    end

    subgraph SaaS["Workday & Salesforce Data 360"]
        WD["Workday Data Lake<br/>(Workforce & Finance)"]
        SF["Salesforce Data 360<br/>DLO -> DMO -> CIO"]
    end

    subgraph Perimeter["GCP VPC-SC Perimeter (us-central1)"]
        EGR["VPC-SC Egress Rule<br/>storage.googleapis.com<br/>(buckets.get, objects.get/list)"]
        ING["VPC-SC Ingress Rule<br/>biglake.googleapis.com<br/>(SAP WIF principal://...)"]
        WIF["IAM Workload Identity Pool<br/>(SAP OIDC Provider)"]
        FED["Federated Delta Catalog &<br/>Cross-Cloud Connections (GA)"]
        BQ["BigQuery Compute & AI<br/>(Cortex Framework Models)"]
        KC["Knowledge Catalog<br/>(CSN + AI Data Insights +<br/>Certified Data Products)"]
        ICE["Published Gold Iceberg Table<br/>(Non-null identifier-field-ids,<br/>rows >= 1, same region)"]
    end

    SAP_DP -- "Delta Sharing" --> EGR --> FED --> BQ
    WD -- "Federated Connection" --> FED
    SF -- "Cross-Cloud Connection (GA)" --> FED
    FED -. "SAP CSN Metadata" .-> KC
    BQ --> ICE --> KC
    SAP_DS -- "OIDC Token Exchange" --> WIF --> ING --> ICE
```

### SaaS / ERP Integration & Operational Boundary Matrix

| Platform / Layer | Primary Integration Pattern | Analytical vs. Operational Scope | Semantic / Accelerator Notes |
| :--- | :--- | :--- | :--- |
| **SAP BDC (Inbound Query)** | Lakehouse **Federated Delta Lake Catalog** (Delta Sharing) + directional VPC-SC **egress** | Analytical zero-copy SQL & Spark reads (`query-sap-data`) | Syncs **SAP CSN** metadata into Knowledge Catalog + AI Data Insights |
| **SAP BDC (Outbound Publish)** | `gcloud biglake data-product-sharing publish` + WIF OIDC + directional VPC-SC **ingress** | Read-only remote tables in SAP Datasphere | Requires non-nullable `identifier-field-ids`, `>= 1` row, and same-region resources |
| **Workday Data Lake** *(Preview)* | Lakehouse cross-cloud federated connection (`set-up-cross-cloud-connection-workday`) | Analytical HR, headcount, and finance joins | Govern downstream columns with BigQuery RLS & `DataPolicy` v2 masking |
| **Salesforce Data 360** | **BigQuery Cross-Cloud Connections (GA Nov 2026)** zero-copy federation | Analytical Customer 360 across **`DLO`** (raw), **`DMO`** (canonical), and **`CIO`** (KPIs) | Preserves full BigQuery SQL, joins, MVs, and `gemini-3.8-flash` AI parity |
| **Google Cloud Cortex Framework** *(accelerator)* | Pre-built BigQuery SQL views, KPI templates, and Dataform/DAG assets | Accelerates **SAP ECC / S/4HANA** and **Salesforce** analytical modeling | Pointer: deploy over federated or replicated tables instead of hand-coding ERP joins |
| **Apigee / Application Integration** *(boundary row)* | API gateway mediation (Apigee) & event-driven SaaS connectors (Application Integration) | **Operational / transactional** REST APIs and low-latency row-level triggers | Do *not* confuse with bulk analytical federation (e.g., use App Integration to post a single SAP journal entry) |

## Key Engineering Details

### 1. SAP BDC Zero-Copy Publish Workflow (`publish-data-to-sap-bdc`)

1. **Provision Keyless WIF Pool & OIDC Provider:** Enable `infra/modules/cross_cloud_federation/` (`enable_cross_cloud_federation = true`, setting `oidc_issuer_uri` to your SAP BDC tenant OIDC issuer and a strict `oidc_attribute_condition`). Grant `roles/biglake.viewer` and `roles/storage.objectViewer` strictly to the federated principal or impersonated keyless service account.
2. **Enforce Same-Region Co-Location:** Keep the GCS bucket, Lakehouse Iceberg REST catalog, Knowledge Catalog `DataProduct`, and target SAP BDC sharing region inside the exact same region (such as `us-central1`).
3. **Prepare Compliant Iceberg Tables:** Ensure every published Iceberg table has non-nullable primary-key fields declared in `identifier-field-ids` and at least one committed row.
4. **Publish via CLI:**
   ```bash
   gcloud biglake data-product-sharing publish \
     --project="PROJECT_ID" \
     --location="us-central1" \
     --catalog="lakehouse_catalog" \
     --data-product="demand_forecast_gold"
   ```
   *(Replace flags against the exact current CLI signature documented in [Publish data to SAP BDC](https://docs.cloud.google.com/lakehouse/docs/publish-data-to-sap-bdc) and verify regional availability first.)*

### 2. Directional VPC Service Controls (`vpc-sc-config-sap-bdc`)

Keep your VPC-SC perimeter tightly directional—never replace these two rules with a broad perimeter bridge:

- **Querying SAP BDC (`egressPolicies`):** Allow your BigQuery execution identities to invoke `storage.googleapis.com` methods **`google.storage.buckets.get`**, **`google.storage.objects.get`**, and **`google.storage.objects.list`** against external SAP Cloud Storage buckets.
- **Publishing to SAP BDC (`ingressPolicies`):** Allow the exact SAP Workload Identity federated principal (`principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/POOL_ID/subject/SAP_SUBJECT`) to invoke **`biglake.googleapis.com`** on your publishing project.

### 3. Salesforce Data 360 Object Hierarchy (`DLO` / `DMO` / `CIO`)

Mapping Salesforce Data 360 layers directly to your Medallion architecture keeps governance clean:

- **`DLO` (Data Lake Object — Bronze analog):** Raw ingested CRM, Commerce, or Marketing Cloud streams; read selectively for data-science feature engineering or audit lineage.
- **`DMO` (Data Model Object — Silver analog):** Identity-resolved canonical Customer 360 entities (`ssot__Individual__dlm`, `ssot__Account__dlm`, `ssot__SalesOrder__dlm`); ideal default join layer with SAP and BigQuery transactions.
- **`CIO` (Calculated Insight Object — Gold analog):** Pre-aggregated multidimensional KPIs (Lifetime Value, RFM segments, Churn Risk); pair with Cross-Cloud MV Replicas when executive dashboards scan them heavily.

## Break-It Lab `#12c`: SAP BDC Publish Failure Lacking Non-Nullable `identifier-field-ids`

### What Breaks

Invoking `gcloud biglake data-product-sharing publish` on a Lakehouse Iceberg table whose schema has empty `identifier-field-ids` (`[]`), points an identifier field at a **nullable** column (`required: false`), contains **zero rows** (`row_count == 0`), or spans mismatched regions fails pre-publish validation.

### Root Cause & Fix

SAP BDC translates published Iceberg metadata into remote CSN entity definitions in SAP Datasphere, which require non-nullable primary key columns (`required: true` on every field ID listed in `identifier-field-ids`) and at least one row to materialize schema validation. In Spark/Iceberg DDL, declare key columns `NOT NULL`, assign identifier fields (`ALTER TABLE ... SET IDENTIFIER FIELDS forecast_id, week_start`), commit initial records, and gate CI/CD with `validate_sap_bdc_publish_contract()` (reproduced in `demo.py` and the `tags=["raises-exception"]` cell in `demo.ipynb`).

## Hands-On Files & Verification Commands

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook validating SAP BDC publish contracts (Break-It `#12c`, `tags=["raises-exception"]`), directional VPC-SC policy JSON, Workday, and Salesforce Data 360 `DLO`/`DMO`/`CIO` mappings | Local `uv` or cloud notebook runtimes |
| [`demo.py`](./demo.py) | Local validator for Iceberg `identifier-field-ids`, directional SAP BDC VPC-SC ingress/egress rules, WIF principal formatting, and SaaS/ERP boundary matrix | `--print-plan` (`\$0`) or default local contract run (`LIVE-EXTERNAL`) |
| [`demo.sql`](./demo.sql) | Four-part SAP BDC Delta Sharing query, Workday headcount join, Salesforce Data 360 `DMO`/`CIO` join, and SAP-publishable Gold Iceberg view/table pattern | Offline `bq_dry_run.py` syntax validation |
| [`exercise.py`](./exercise.py) / [`exercise.sql`](./exercise.sql) | Guided TODOs: implement `validate_sap_publish_schema()` and `validate_sap_vpcsc_direction()`, plus SAP + Salesforce Data 360 Customer-to-Cash SQL | Raises `NotImplementedError` until solved (`--print-plan` exits `0`) |
| [`solution.py`](./solution.py) / [`solution.sql`](./solution.sql) | Reference verified Python & SQL solutions | `--print-plan` and default run exit `0` |

```bash
# 1. Print offline execution plan & validate SQL guardrails ($0)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.4_saas_erp_sap_bdc_publish_workday_and_salesforce_data360/demo.py --print-plan

# 2. Execute real local SAP BDC publish (Break-It #12c), VPC-SC & SaaS contracts
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.4_saas_erp_sap_bdc_publish_workday_and_salesforce_data360/demo.py

# 3. Verify reference solution
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/07_borderless_cross_cloud_lakehouse_federation/07.4_saas_erp_sap_bdc_publish_workday_and_salesforce_data360/solution.py
```

## Official Documentation References

- [SAP Business Data Cloud (BDC) integration overview](https://docs.cloud.google.com/lakehouse/docs/sap-bdc-overview)
- [Set up a cross-cloud connection for SAP BDC](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-sap-bdc)
- [Query SAP data from Google Cloud Lakehouse](https://docs.cloud.google.com/lakehouse/docs/query-sap-data)
- [Publish data products to SAP BDC](https://docs.cloud.google.com/lakehouse/docs/publish-data-to-sap-bdc)
- [Configure VPC Service Controls for SAP BDC](https://docs.cloud.google.com/lakehouse/docs/vpc-sc-config-sap-bdc)
- [Troubleshoot SAP BDC access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-sap-bdc-access)
- [Set up a cross-cloud connection for Workday Data Lake](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-workday)
- [VPC Service Controls overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
