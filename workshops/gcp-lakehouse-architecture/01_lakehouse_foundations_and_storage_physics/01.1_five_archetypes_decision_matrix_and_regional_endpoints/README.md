# Lesson 01.1: Five GCP Lakehouse Archetypes, Decision Matrix, and Regional Endpoints

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE`
**Module:** [Module 01 — Lakehouse Foundations and Storage Physics](../README.md) | **Lecture:** [Lecture 01](../../lectures/01_lakehouse_foundations_and_storage_physics.md) | **ADR:** [ADR 01](../../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md) | **Notebook:** [`demo.ipynb`](./demo.ipynb)

Every Lakehouse architecture fails or succeeds on its first design choice: which **catalog control plane** owns table commits, which **storage format** holds the bytes, and which **regional endpoint** anchors control-plane traffic. In this lesson you compare the five Google Cloud Lakehouse table archetypes, place adjacent ecosystem technologies (Apache Hudi, legacy GCE Dataproc YARN, Apigee, Data Agent Kit, and OLTP databases) in their proper boundaries, map decisions across the workshop's seven-dimension spine, and configure regional Apache Iceberg REST catalog endpoints (`biglake.{region}.rep.googleapis.com`).

## 🧠 Intuition First

Think of a modern data platform like a **multi-carrier shipping port**:

- **The shipping containers** are columnar files (Apache Parquet or BigQuery Capacitor). Standard container dimensions allow any crane to lift them without unpacking the cargo inside.
- **The port registry** is the **catalog** (BigQuery Catalog, Lakehouse runtime catalog via Iceberg REST, or Lakehouse Hive catalog). It records which containers constitute version `N` of a shipment so two cranes never overwrite the same manifest simultaneously.
- **The harbor gates** are **regional endpoints** (`https://biglake.{region}.rep.googleapis.com/iceberg/v1/restcatalog`). Routing ships through the harbor located in the same city as the warehouse keeps customs, security checks, and truck routes inside one geographic boundary.

If only one specialized crane (BigQuery) will ever load and unload a container yard, an integrated automated depot (**BigQuery Native Table**) delivers peak speed. The moment multiple cranes (Managed Service for Apache Spark, Apache Flink, Trino, BigQuery, and Python `pyiceberg`/`duckdb`) must safely read and write the same shipment concurrently, standardizing on an open **Lakehouse Iceberg REST Catalog** (`Project.Catalog.Namespace.Table`) eliminates duplicate copies and proprietary lock-in.

> **Math Intuition & Go Deeper:** Columnar container layouts and vectorized scans trade row-level update convenience for SIMD cache efficiency. Connect this intuition to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb).

## Official 2026 Naming Discipline

Google Cloud refreshed product names in April 2026 while keeping API domains, CLI verbs, IAM roles, and Terraform identifiers stable so existing automation keeps running:

| 2026 Product Name | Former Name | Unchanged Technical Identifiers |
| :--- | :--- | :--- |
| **Lakehouse** | BigLake | `biglake.googleapis.com`, `gcloud biglake`, `roles/biglake.*` |
| **Lakehouse runtime catalog** | BigLake Metastore | `google_biglake_iceberg_catalog`, `biglake.{region}.rep.googleapis.com` |
| **Knowledge Catalog** | Dataplex Universal Catalog | `dataplex.googleapis.com`, `datalineage.googleapis.com`, `roles/dataplex.*` |
| **Managed Service for Apache Spark** | Dataproc Serverless | `dataproc.googleapis.com`, `gcloud dataproc batches` |
| **Rapid Cache** | Anywhere Cache | Cloud Storage zonal SSD cache APIs |
| **Gemini Enterprise Agent Platform** | Vertex AI | `aiplatform.googleapis.com` |

## The Five Google Cloud Lakehouse Archetypes

The diagram contrasts how the five archetypes pair catalog control planes with storage engines.

```mermaid
flowchart LR
    subgraph Writers["Compute Engines"]
        BQ["BigQuery SQL & Storage Write API"]
        OSS["Managed Spark, Flink, Trino, PyIceberg"]
    end

    subgraph Archetypes["Five GCP Lakehouse Archetypes"]
        A1["1. BigQuery Native<br/>(Colossus / Capacitor)"]
        A2["2. BQ Managed Iceberg<br/>(GCS Parquet + BQ Writer)"]
        A3["3. Lakehouse Iceberg REST<br/>(P.C.N.T + Cred Vending + DR)"]
        A4["4. Custom Iceberg Catalog<br/>(Legacy BigQueryMetastoreCatalog)"]
        A5["5. Delta (Hive) / External / Object<br/>(Read-Only Bridge in BigQuery)"]
    end

    BQ -->|"R/W (GA)"| A1
    BQ -->|"R/W (GA)"| A2
    BQ -->|"Read (GA) / DML (Preview)"| A3
    BQ -->|"Read Only"| A4
    BQ -->|"Read Only"| A5

    OSS -->|"Storage Read API"| A1
    OSS -->|"Read Only (Catalog Fed.)"| A2
    OSS -->|"R/W (GA)"| A3
    OSS -->|"R/W (Legacy Plugin)"| A4
    OSS -->|"Spark R/W (Delta/Iceberg)"| A5
```

### Decision Matrix Across Archetypes and Ecosystem Comparisons

Use this table during architecture reviews to pick the right table type per workload and explain where adjacent technologies belong.

| Archetype / Technology | Catalog & Naming | Storage & Format | BigQuery Access | OSS Engine Access | Credential Vending & Managed DR | Best-Fit Workload |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **1. BigQuery Native Table** | BigQuery (`P.D.T`) | Colossus / Capacitor (managed) | Full R/W (GA), CDC, Search, BI Engine, `RANGE` | Read via Storage Read API / catalog link | N/A (managed storage; BQ dataset replication) | Peak BI serving, low-latency SQL, search indexes, high-compression Gold marts |
| **2. BQ Managed Iceberg Table** | BigQuery (`P.D.T`) | Customer GCS (`gs://`); Parquet + Iceberg v2 | Full R/W (GA), Storage Write API, CDC, masking | Read-only via catalog federation | Connection IAM (managed table lifecycle) | Single-writer BigQuery streaming/CDC pipelines requiring customer-owned Parquet files |
| **3. Lakehouse Iceberg REST Catalog** *(Recommended Open)* | Lakehouse runtime catalog (`P.C.N.T`) | Customer GCS (`gs://` single or `bl://` multi-bucket); Iceberg v2 (GA), v3 (Preview) | Read (GA); DDL/DML & auto table mgmt (Preview) | Spark, Flink, Trino R/W (GA); PyIceberg | **Yes** (vended tokens + cross-region Managed DR) | Multi-engine R/W open lakehouses, borderless federation, enterprise Bronze/Silver/Gold |
| **4. Custom Iceberg Catalog** *(Legacy)* | BigQuery (`P.D.T` via `BigQueryMetastoreCatalog`) | Customer GCS (`gs://`); Apache Iceberg | Read | Spark R/W via plugin | **No** | Existing legacy deployments only; migrate greenfield workloads to Iceberg REST |
| **5. Delta Lake (Hive), Iceberg External & Object Tables** | Lakehouse Hive endpoint (Preview) or self-managed | Customer GCS (`_delta_log/`, `metadata.json`, or raw blobs) | Read-only (incl. v3 DV & Delta UniForm; no BQ CDC) | Spark R/W (Delta/Iceberg) | **No** (Hive/external use connection/bucket IAM) | Legacy Delta lakes, unmanaged Iceberg files, or unstructured PDF/image/audio indexing |
| *Comparison:* **Apache Hudi** | External Hive / Spark catalog | Customer GCS; Parquet + Hudi timeline | Via Spark conversion or external Parquet manifest | Spark / Flink Hudi runtime R/W | No native Lakehouse REST vending | Existing Spark/Flink Hudi workloads migrating toward Iceberg REST or BigQuery |
| *Comparison:* **Legacy GCE Dataproc (YARN)** | Hive / Dataproc Metastore / Lakehouse | HDFS (ephemeral) or GCS | Indirect via connectors | Self-managed YARN clusters | Via Lakehouse REST client if configured | Specialized custom YARN daemons only; prefer Managed Service for Apache Spark + Lightning Engine |
| *Comparison:* **Apigee / Application Integration** | API proxy / workflow registry | Stateless mediation (not analytical storage) | Upstream caller or event producer | Indirect via Pub/Sub or REST | OAuth/API key gateway controls | Synchronous API management & SaaS triggers feeding the lakehouse upstream |
| *Comparison:* **Data Agent Kit (DAK)** | Consumes BigQuery & Knowledge Catalog | None (developer/agent skill layer) | Guarded SQL & metadata queries | MCP / CLI integration | Inherits caller IAM & guardrails | Developer productivity and conversational accelerators built above governed tables |
| *Comparison:* **OLTP DBA Tuning** *(AlloyDB, Cloud SQL, Spanner)* | Relational database schema | Transactional row/columnar storage | Zero-ETL `EXTERNAL_QUERY` or Datastream CDC | JDBC / Spark connectors | Database IAM & CMEK | Sub-10 ms transactional OLTP systems acting as upstream sources or serving sinks |

## The Seven-Dimension Architectural Spine

Every lesson across Modules `01`–`10` classifies boundaries into **Pure Physical**, **Copy-on-Write / Zero-Copy**, **Pure Logical (Metadata and Policy)**, or **Hybrid Enterprise Default** across seven dimensions:

1. **Medallion Tiering:** Separate buckets/datasets vs. CoW clones and WAP branches vs. Managed Folders, Data Domains, and Authorized Datasets.
2. **Multi-Tenancy and Mesh:** Silo projects vs. shared tables with clones/MVs vs. Pool RLS and masking vs. Bridge (clean rooms cross-org).
3. **Compute and Storage Billing:** Single-project billing vs. split Storage and Compute Edition reservation projects with `FOCUS` export.
4. **Dev / QA / Prod Promotion:** Full ETL copies vs. zero-copy branches/clones vs. Airflow 3 DAG versioning and keyless CI/CD.
5. **Sharing and Borderless Access:** Batch/CDC replication vs. Analytics Hub and MV Replicas vs. Borderless Cross-Cloud Connections and Federated Catalogs.
6. **Security and Compliance:** Separate VPC-SC perimeters and CMEK/EKM vs. UAP, IAM Agent Identity, CAA (`mTLS` + `DPoP`), IAP, PAM JIT, and Credential Vending.
7. **Ingestion, Orchestration, and Serving:** Batch Composer 3 DAGs vs. Rapid Cache and BI Engine vs. zero-compute Pub/Sub-to-Iceberg and operational Zero-ETL.

## Regional Apache Iceberg REST Endpoints and Quotas

Lakehouse provides a **global** Iceberg REST endpoint (`https://biglake.googleapis.com/iceberg/v1/restcatalog`) used by `US` multi-region public datasets and multi-region catalogs, plus **single-region endpoints** (`https://biglake.{region}.rep.googleapis.com/iceberg/v1/restcatalog`) that guarantee regional metadata residency and tight VPC Service Controls alignment.

In `lakehouse_lab/config.py`, `REGIONAL_ICEBERG_REST_REGIONS` enumerates the verified single-region endpoints across four geographic areas:

- **Americas:** `northamerica-northeast1`, `northamerica-northeast2`, `us-central1` *(workshop writable default)*, `us-east1`, `us-east4`, `us-east5`, `us-south1`, `us-west1`, `us-west2`, `us-west3`, `us-west4`
- **Europe:** `europe-west1`, `europe-west2`, `europe-west3`, `europe-west4`, `europe-west6`, `europe-west8`, `europe-west9`, `europe-west10`
- **Asia-Pacific:** `asia-south1`, `asia-south2`
- **Middle East:** `me-central2`

> [!NOTE]
> Google Cloud periodically adds new single-region Iceberg REST endpoints (check the live [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints) table and [Lakehouse Release Notes](https://docs.cloud.google.com/lakehouse/docs/release-notes) before finalizing non-`us-central1` deployments). Never assume a global endpoint satisfies strict single-region residency mandates.

### Operational Sizing Formula: Multi-Table Scoring Heuristic

When scoring a candidate workload across read-only BI speed, multi-engine write concurrency, and open-format portability with normalized weights $\sum_{j=1}^{m} w_j = 1$, evaluate the weighted suitability score:

$$S_a = \sum_{j=1}^{m} w_j \cdot x_{a,j}$$

```python
import numpy as np

# Criteria: [bq_serving_speed, multi_engine_rw, cred_vending_and_dr] (0..5 scale)
weights = np.array([0.30, 0.45, 0.25])
scores = {"bq_native": [5, 1, 3], "bq_managed_iceberg": [4, 2, 3], "iceberg_rest": [4, 5, 5]}
for name, vec in scores.items():
    print(f"{name:20s}: {float(weights @ np.array(vec)):.2f}")
```

### Key Quotas and Troubleshooting Checkpoints

- Always attach `header.x-goog-user-project: <project-id>` on Iceberg REST requests so quota consumption and billing resolve cleanly to your active project rather than failing with `HTTP 403` (`USER_PROJECT_DENIED`).
- Never pass `region="global"` into `build_regional_rest_endpoint()`—`LakehouseConfig` automatically normalizes blank or `"global"` regions to `"us-central1"` while keeping Gemini text/embedding models independently routed to `"global"`.
- Review [Lakehouse Quotas and Limits](https://docs.cloud.google.com/lakehouse/docs/quotas) for catalog/namespace/table object limits and commit QPS ceilings, and consult [Lakehouse Troubleshooting](https://docs.cloud.google.com/lakehouse/docs/troubleshooting) for HTTP `409` optimistic-concurrency commit conflicts when multiple engines update the same Iceberg table concurrently.

## Hands-On Artifacts and Verification Commands

| File | Purpose |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook: inspect `LakehouseConfig`, build regional REST endpoints, score the 5 archetypes visually, compare `spark_sql` vs. `dataproc_session` headers, and validate 4-part `P.C.N.T` SQL |
| [`demo.py`](./demo.py) | CLI workflow supporting `--print-plan` (offline), `--sql-dry-run` (free live BigQuery byte check), and default `LIVE-CORE` public REST `/v1/config` + `us-central1` readiness check |
| [`demo.sql`](./demo.sql) | Side-by-side DDL comparing BigQuery Native, BigQuery Managed Iceberg, and 4-part Lakehouse Iceberg REST (`P.C.N.T`) tables in `${BQ_REGION}` (`us-central1`) |
| [`exercise.py`](./exercise.py) / [`exercise.sql`](./exercise.sql) | Implement `recommend_archetype()` and author a 4-part `P.C.N.T` Gold query respecting single-region naming |
| [`solution.py`](./solution.py) / [`solution.sql`](./solution.sql) | Complete verified reference implementations |

```bash
# Offline plan & static SQL guardrail check (zero GCP credentials required)
uv run python demo.py --print-plan
uv run python solution.py --print-plan

# Confirm exercise stub raises NotImplementedError until completed
uv run python exercise.py

# Live free SQL dry-run (requires configured .env and ADC)
uv run python demo.py --sql-dry-run
```

## Official Documentation References

- [Google Cloud Lakehouse Documentation](https://docs.cloud.google.com/lakehouse/docs)
- [Lakehouse Introduction](https://docs.cloud.google.com/lakehouse/docs/introduction)
- [Lakehouse Key Concepts](https://docs.cloud.google.com/lakehouse/docs/key-concepts)
- [Lakehouse Basics](https://docs.cloud.google.com/lakehouse/docs/lakehouse-basics)
- [Lakehouse Release Notes](https://docs.cloud.google.com/lakehouse/docs/release-notes)
- [Lakehouse Quotas and Limits](https://docs.cloud.google.com/lakehouse/docs/quotas)
- [About Lakehouse Catalogs](https://docs.cloud.google.com/lakehouse/docs/about-lakehouse-catalogs)
- [About the Iceberg REST Catalog Endpoint](https://docs.cloud.google.com/lakehouse/docs/about-iceberg-rest-catalog-endpoint)
- [About the Custom Iceberg Catalog Endpoint](https://docs.cloud.google.com/lakehouse/docs/about-custom-iceberg-catalog-endpoint)
- [Lakehouse Catalog Features](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-features)
- [Lakehouse Tables Overview](https://docs.cloud.google.com/lakehouse/docs/lakehouse-tables)
- [Lakehouse Catalog Tables](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-tables)
- [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints)
- [Lakehouse Troubleshooting](https://docs.cloud.google.com/lakehouse/docs/troubleshooting)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
