# Lecture 07: Colab Enterprise, BigLake, Storage API, Spark Procedures, and GraphRAG Bridges

**Module Alignment:** [`07_notebooks_lakehouse_and_graph_bridges`](../07_notebooks_lakehouse_and_graph_bridges/) (Lessons `07.1` through `07.3`)
**Industry Vertical:** Logistics Networks, Geospatial Urban Mobility, and Anti-Fraud Entity Graphs
**Runtime Contract:** Google Cloud BigQuery (`US`), Colab Enterprise / BigQuery Studio, BigLake GCS Tables, BigQuery Storage Read/Write API (`google-cloud-bigquery-storage==2.44.0`), Serverless Spark Stored Procedures (zero `local[*]`), ISO GQL `GRAPH_TABLE`
**Companion Navigation:** [Lectures Hub](./README.md) · [ADR 07](../architectures/07_biglake_spark_procedures_and_graphrag_adr.md) · [Cheatsheet 06](../cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md) · [Apache Spark ML Workshop](../../apache-spark-ml/) · [BigQuery Graph Module 05](../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/)

## Engineering Problem

Global logistics operators and fraud investigation teams manage data across open Cloud Storage formats (`Parquet`, `Avro`, `ORC`, `CSV`, `JSON`), real-time geospatial trip streams (`new_york_citibike`), custom PySpark scoring scripts, and relational carrier-warehouse-consignee entity graphs. Production platforms routinely fail at the boundary between notebooks, lakehouse storage, Spark compute, and graph analytics:

1. **Copy-Heavy Storage Sprawl:** Copying terabytes of Parquet shipment files into staging buckets before loading BigQuery duplicates storage cost, breaks single-source-of-truth governance, and leaves stale partitions behind unless audited via `INFORMATION_SCHEMA.TABLE_STORAGE*`.
2. **REST Pagination Bottlenecks vs. gRPC Columnar Streaming:** Exporting multi-million-row training sets via legacy REST `tabledata.list` serializes JSON row-by-row and stalls notebooks, whereas the **BigQuery Storage Read API** streams parallel Arrow/Avro shards directly over gRPC.
3. **Local Spark Anti-Patterns (`master("local[*]")`):** Prototyping PySpark inside a local single-node JVM breaks when moving to Org-Policy cloud environments with BigLake vended credentials. BigQuery **Stored Procedures for Apache Spark** execute PySpark serverlessly straight from GoogleSQL (`engine = 'SPARK'`) with zero local cluster setup.
4. **Vector-Only Retrieval Missing Multi-Hop Fraud Rings:** Semantic search (`VECTOR_SEARCH`) surfaces incident reports mentioning customs delays, yet it cannot traverse 2-hop or 3-hop shared-hub carrier loops linking two shell shippers. Pairing `VECTOR_SEARCH` with ISO GQL `GRAPH_TABLE` bridges unstructured text and structured topology in one warehouse query.

Module `07` connects interactive BigQuery Studio notebooks and Colab Enterprise workflows to BigLake open storage, Serverless Spark procedures, and ISO GQL GraphRAG.

## Core Mental Model

View BigQuery in Module `07` as a **multi-engine lakehouse control plane** rather than a closed SQL silo. Data stays in place—either in native BigQuery storage or in GCS open formats governed by BigLake—while compute routes cleanly to the right engine: GoogleSQL AI and ISO GQL `GRAPH_TABLE` for declarative analytics and graph hops, BigFrames for Pythonic tabular transforms, and Serverless Spark Stored Procedures for distributed PySpark or open-lakehouse workloads.

```mermaid
flowchart TB
    subgraph Interactive["1. BigQuery Studio and Colab Enterprise"]
        NB["Scheduled Notebooks, Geospatial Maps, Data Science Agent, Data Apps"]
    end

    subgraph Storage["2. BigLake, Storage API, and Transfers"]
        GCS["GCS Open Formats - Parquet, Avro, ORC, CSV, JSON"]
        BL["BigLake External Tables plus Cloud and Blob Storage Transfers"]
        SAPI["BigQuery Storage Read and Write API - Parallel gRPC Arrow"]
        STG["INFORMATION_SCHEMA.TABLE_STORAGE and USAGE Governance"]
    end

    subgraph Engines["3. Multi-Engine Execution Plane"]
        SQL["BigQuery AI SQL and ISO GQL GRAPH_TABLE"]
        BF["BigFrames Python - Partial Ordering"]
        SPK["Serverless Spark Stored Procedures - engine=SPARK, Zero local mode"]
    end

    subgraph Bridges["4. Cross-Workshop Specialization Bridges"]
        B1["Apache Spark ML Workshop - Iceberg WAP, Lightning Engine, GPUs"]
        B2["BigQuery Graph Module 05 - Property Graphs and GraphRAG"]
        B3["da-unstructured-insights Reference Demo"]
    end

    Interactive --> SQL
    Interactive --> BF
    GCS --> BL
    BL --> SQL
    BL --> SAPI
    SAPI --> BF
    SAPI --> SPK
    SQL --> SPK
    SQL --> STG
    SPK -.-> B1
    SQL -.-> B2
    SQL -.-> B3
```

## Intuition First

Two engineering models clarify Storage API throughput scaling and when hybrid GraphRAG beats standalone vector search.

### Storage Read API Parallel Streams vs. Single-Stream REST Export

- **What it does:** Splits a BigQuery table scan across $P$ parallel gRPC Arrow read streams (`BigQueryReadClient`) with server-side column projection (`selected_fields`) and row filtering (`row_restriction`) instead of serial JSON paging.
- **Why you care:** Exporting a 40-column, 20 GB table when a logistics model only needs 4 numeric columns wastes 90% of bandwidth over REST JSON. Columnar projection plus $P = 8$ parallel Arrow streams shrinks wall-clock transfer by `10x`–`30x` while eliminating JSON string parsing.
- **Knob to turn:** Install `google-cloud-bigquery-storage`, pass `selected_fields` and `row_restriction` into `ReadSession`, and set `max_stream_count` to match your client worker pool.
- **Formula:**
  $$T_{\text{read}} \approx \frac{B_{\text{raw}} \cdot \rho_{\text{cols}} \cdot \rho_{\text{rows}}}{P \cdot R_{\text{stream}}}$$
- **Python intuition:**
  ```python
  raw_gb, col_frac, row_frac, streams, mb_per_s = 20.0, 4 / 40, 0.25, 8, 120.0
  effective_mb = raw_gb * 1024 * col_frac * row_frac   # 512 MB projected
  est_seconds = effective_mb / (streams * mb_per_s)     # ~0.53 s across 8 streams
  ```
- **Go deeper:** [Distributed aggregation and parallelism (`00/09`)](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Vectorized vs. row-based processing (`00/07`)](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb)

### Hybrid GraphRAG Context Precision (Vector Seeds + $k$-Hop Subgraph)

- **What it does:** Uses `VECTOR_SEARCH` to locate $S$ semantically relevant starting entities from unstructured memos, then traverses $k$-hop paths in `GRAPH_TABLE` to gather structured counterparties sharing warehouses, brokers, or devices.
- **Why you care:** A pure vector query on `"delayed bonded customs clearance"` misses Shipper B when Shipper B's own memo uses bland phrasing—even though Shipper B routes `90%` of containers through the exact same flagged broker hub as Shipper A. A 2-hop `GRAPH_TABLE` join surfaces Shipper B deterministically without scanning all $V^2$ entity pairs.
- **Knob to turn:** Cap Stage 1 vector seeds (`top_k <= 20`) and bound graph path length (`{1,2}` or `2` explicit hops) so subgraph expansion stays selective before `AI.GENERATE`.
- **Python intuition:**
  ```python
  # Bounded 2-hop expansion from top-10 vector seeds with average degree 4
  seeds, avg_deg = 10, 4
  max_2hop_paths = seeds * (avg_deg ** 2)  # <= 160 candidate paths (fast SQL join)
  ```
- **Go deeper:** [GraphRAG and structured retrieval (`13/05`)](../../../learning/13-retrieval-augmented-generation/05_graphrag_and_structured_retrieval.ipynb) · [BigQuery Graph Module 05](../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/)

### Worked Example: Auditing Active vs. Long-Term Storage Economics

BigQuery charges roughly half the per-GiB rate for partitions untouched for `90` consecutive days (long-term storage) and supports physical (compressed) vs. logical storage billing models. Querying `INFORMATION_SCHEMA.TABLE_STORAGE` exposes the compression ratio $r = \text{logical} / \text{physical}$ directly:

| Table Tier | Logical Active GiB | Physical Active GiB | Compression Ratio $r$ | Billing Decision |
| :--- | :---: | :---: | :---: | :--- |
| `logistics_shipments_raw` | `1,200 GiB` | `210 GiB` | `5.71x` | Physical storage billing wins (`r > 2.0` break-even threshold) |
| `logistics_encrypted_blobs` | `800 GiB` | `760 GiB` | `1.05x` | Logical storage billing wins (high-entropy data compresses poorly) |

```python
logical_gib, physical_gib = 1200.0, 210.0
compression_ratio = logical_gib / physical_gib  # 5.71x -> physical billing saves ~65%
```

## BigQuery Engine Internals

### BigQuery Studio, Colab Enterprise, Data Science Agent, and Data Apps (`07.1`)

- **Scheduled Colab Enterprise Notebooks:** BigQuery Studio runs managed Colab Enterprise notebooks backed by reproducible Python environments and scheduled executions, removing manual laptop cron jobs.
- **Geospatial Visualization:** Pair BigQuery `GEOGRAPHY` functions (`ST_GEOGPOINT`, `ST_DISTANCE`, `ST_CLUSTERDBSCAN`) over `new_york_citibike` stations and logistics hubs with interactive map visualizations inside Colab Enterprise.
- **Data Science Agent and Colab Data Apps:** The Data Science Agent automates exploratory SQL/Python notebook synthesis from natural language, while Colab Data Apps publish interactive parameterized stakeholder apps directly from notebook code. Because console UI flows cannot be clicked headlessly, Lesson `07.1` pairs step-by-step Studio walkthroughs with reproducible SQL and BigFrames contract checks.

### BigLake GCS Tables, Storage API, Transfers, and Spark Procedures (`07.2`)

1. **BigLake External Tables:** `CREATE OR REPLACE EXTERNAL TABLE ... WITH CONNECTION ... OPTIONS (format = 'PARQUET' | 'AVRO' | 'ORC' | 'CSV' | 'JSON', uris = ['gs://...'])` delegates GCS read permissions to the Cloud Resource Connection while enforcing BigQuery column-level security, data masking, and row-level policies uniformly across open formats.
2. **Cloud Storage & Blob Storage Transfers:** Automate recurring GCS-to-BigQuery ingestion (`cloud-storage-transfer` and `blob-storage-transfer`) with parameterized schedules and deduplication instead of ad-hoc `bq load` shell loops.
3. **BigQuery Storage Read & Write API (gRPC):** High-throughput columnar Arrow read streams (`BigQueryReadClient`) and low-latency streaming writes (`BigQueryWriteClient`, also powering BigQuery Agent Analytics in Module `09`).
4. **Serverless Spark Stored Procedures:** Declared via `CREATE OR REPLACE PROCEDURE ... WITH CONNECTION ... OPTIONS (engine = 'SPARK', runtime_version = '2.2', main_file_uri = 'gs://...') LANGUAGE PYTHON`. Typed `IN`/`OUT` parameters pass cleanly between SQL callers and PySpark via `SparkProcParamContext` (`BIGQUERY_PROC_PARAM.*`) with zero `local[*]` fallback.

### Cross-Engine Decision Guide and ISO GQL GraphRAG (`07.3`)

- **Cross-Engine Routing:** Keep declarative SQL AI, RAG, `TabFM 1.1`, `TimesFM 3.0`, and ISO GQL inside BigQuery SQL; use BigFrames for Pythonic DataFrame and scikit-learn ergonomics; invoke Serverless Spark Stored Procedures or [Apache Spark ML](../../apache-spark-ml/) for complex PySpark shuffles, Iceberg Write-Audit-Publish (WAP), Lightning Engine Gluten/Velox SIMD, or distributed GPU training.
- **ISO GQL `GRAPH_TABLE` + `VECTOR_SEARCH`:** BigQuery Property Graphs (`CREATE PROPERTY GRAPH`) project existing BigQuery node and edge tables directly as graph schemas with zero data copying. Combining `VECTOR_SEARCH` semantic seeds with `GRAPH_TABLE(...)` multi-hop `MATCH` patterns fuses unstructured text meaning and relational entity topology in one SQL query. **Critical MCP Caveat:** Managed BigQuery MCP's `execute_sql_readonly` does **not** support GQL queries; execute GraphRAG GQL through `google-cloud-bigquery`, `%%bigquery --graph`, or an ADK `FunctionTool` backed by `bq_ai_lab.sql_runner`.

## Production Reference Architecture

```mermaid
sequenceDiagram
    autonumber
    participant Eng as "Logistics Data Engineer"
    participant BQ as "BigQuery SQL and Property Graph - US"
    participant BL as "BigLake GCS Parquet and Storage API"
    participant Spk as "Serverless Spark Stored Procedure"

    Eng->>BL: "Query BigLake Parquet shipments via Cloud Resource Connection"
    Eng->>Spk: "CALL bq_ai_workshop.score_logistics_lanes(min_distance_km => 250.0)"
    Spk->>BL: "Read BigQuery partitions via Storage Read API (gRPC Arrow)"
    Spk-->>BQ: "Write scored risk edges into logistics_lane_edges"
    Eng->>BQ: "Run VECTOR_SEARCH seeds -> ISO GQL GRAPH_TABLE 2-hop fraud traversal"
    BQ-->>Eng: "Return ranked multi-hop carrier rings and AI.GENERATE brief"
```

## Annotated Code Walkthrough

```sql
-- 1. BigLake Parquet external table governed by Cloud Resource Connection
CREATE OR REPLACE EXTERNAL TABLE `my-project-id.bq_ai_workshop.biglake_shipments`
WITH CONNECTION `my-project-id.us.bq_ai_conn`
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://my-project-id-bq-ai-workshop/lakehouse/shipments/*.parquet']
);

-- 2. Audit active vs. long-term storage and compression ratios
SELECT
  table_name,
  ROUND(active_logical_bytes / POW(1024, 3), 3) AS active_logical_gib,
  ROUND(active_physical_bytes / POW(1024, 3), 3) AS active_physical_gib,
  SAFE_DIVIDE(active_logical_bytes, NULLIF(active_physical_bytes, 0)) AS compression_ratio
FROM `my-project-id.bq_ai_workshop.INFORMATION_SCHEMA.TABLE_STORAGE`
ORDER BY active_logical_bytes DESC
LIMIT 20;

-- 3. Serverless Apache Spark Stored Procedure (zero local[*] fallback)
CREATE OR REPLACE PROCEDURE `my-project-id.bq_ai_workshop.score_logistics_lanes`(
  IN min_distance_km FLOAT64,
  OUT flagged_lane_count INT64
)
WITH CONNECTION `my-project-id.us.bq_ai_conn`
OPTIONS (
  engine = 'SPARK',
  runtime_version = '2.2',
  main_file_uri = 'gs://my-project-id-bq-ai-workshop/spark_procs/score_lanes.py'
)
LANGUAGE PYTHON;

-- 4. Property Graph + Hybrid Vector-to-GraphRAG query (executed via BQ client, not MCP)
CREATE OR REPLACE PROPERTY GRAPH `my-project-id.bq_ai_workshop.logistics_fraud_graph`
NODE TABLES (
  `my-project-id.bq_ai_workshop.logistics_entities`
    KEY (entity_id)
    LABEL Entity,
  `my-project-id.bq_ai_workshop.logistics_hubs`
    KEY (hub_id)
    LABEL Hub
)
EDGE TABLES (
  `my-project-id.bq_ai_workshop.logistics_shipments_edges`
    KEY (shipment_id)
    SOURCE KEY (entity_id) REFERENCES `my-project-id.bq_ai_workshop.logistics_entities` (entity_id)
    DESTINATION KEY (hub_id) REFERENCES `my-project-id.bq_ai_workshop.logistics_hubs` (hub_id)
    LABEL SHIPS_THROUGH
);

WITH semantic_seeds AS (
  SELECT base.entity_id, base.memo_text, distance
  FROM VECTOR_SEARCH(
    TABLE `my-project-id.bq_ai_workshop.logistics_entities_vec`,
    'memo_embedding',
    (SELECT AI.EMBED('bonded warehouse customs hold mismatch', endpoint => 'text-embedding-005').result),
    top_k => 10
  )
)
SELECT *
FROM GRAPH_TABLE(
  `my-project-id.bq_ai_workshop.logistics_fraud_graph`
  MATCH (a:Entity)-[e1:SHIPS_THROUGH]->(h:Hub)<-[e2:SHIPS_THROUGH]-(b:Entity)
  WHERE a.entity_id != b.entity_id
  COLUMNS (
    a.entity_id AS src_entity,
    h.hub_id AS shared_hub,
    b.entity_id AS linked_entity,
    e1.delay_hours + e2.delay_hours AS combined_delay_hours
  )
) AS g
WHERE g.src_entity IN (SELECT entity_id FROM semantic_seeds)
ORDER BY combined_delay_hours DESC
LIMIT 20;
```

### Why Every Line Matters

- **`WITH CONNECTION` on BigLake External Table:** Lets BigQuery enforce column-level and row-level policies over raw GCS Parquet files without granting end users broad bucket-level IAM.
- **`INFORMATION_SCHEMA.TABLE_STORAGE`:** Surfaces exact logical-to-physical compression ratios before choosing dataset billing models.
- **Zero-Copy `CREATE PROPERTY GRAPH`:** Projects standard BigQuery tables as nodes and edges without duplicating data into an external graph database.
- **Filter `g.src_entity IN (SELECT entity_id FROM semantic_seeds)` Outside `GRAPH_TABLE`:** Avoids GQL subquery restrictions (`WHERE EXISTS {` is forbidden by `bq_dry_run.py`) while keeping traversal strictly bounded to semantic seeds.

## Break-It Forensics

| Lesson | Failure Mode | Symptom / Error Signature | Root Cause | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`07.2`** | Running `SparkSession.builder.master("local[*]")` inside a cloud lab | Fails Org-Policy and static AST checks; cannot read BigLake vended credentials | Local JVM bypasses Managed Spark IAM and VPC networking | Execute via BigQuery Serverless Spark Stored Procedures (`engine = 'SPARK'`) or Managed Spark |
| **`07.2`** | Missing `google-cloud-bigquery-storage` during large `.to_arrow()` reads | Slow REST JSON fallback warning and multi-minute timeouts | Client falls back to paginated REST API without gRPC Storage Read API | Install `google-cloud-bigquery-storage` and verify `roles/bigquery.readSessionUser` |
| **`07.3`** | Running GQL `GRAPH_TABLE` through Managed BigQuery MCP `execute_sql_readonly` | MCP tool rejection (`GQL not supported`) | Managed MCP explicitly excludes GQL from `execute_sql_readonly` | Run GraphRAG GQL via `google-cloud-bigquery` client, BigQuery Studio, or ADK `FunctionTool` |
| **`07.3`** | Writing `WHERE EXISTS { ... }` inside a `GRAPH_TABLE` pattern | SQL dry-run and BigQuery GQL parse error | BigQuery GQL rejects invalid `WHERE EXISTS {` syntax | Project `GRAPH_TABLE` rows and join or filter with standard SQL CTEs (`IN (SELECT ...)`) |

## Decision Matrix

| Engineering Workload | Best Engine | Companion Bridge |
| :--- | :--- | :--- |
| Interactive geospatial EDA & stakeholder notebooks | BigQuery Studio / Colab Enterprise + BigFrames | `07.1` Data Science Agent + Colab Data Apps |
| Governed SQL analytics over GCS Parquet/Avro/ORC | BigLake External Tables + Storage Transfers | `07.2` `INFORMATION_SCHEMA.TABLE_STORAGE*` |
| Custom distributed PySpark ETL, Iceberg WAP, GPU ML | Serverless Spark Stored Procedures / Managed Spark | [Apache Spark ML Workshop](../../apache-spark-ml/) |
| Unstructured memos + multi-hop fraud/supply graphs | BigQuery `VECTOR_SEARCH` + ISO GQL `GRAPH_TABLE` | [BigQuery Graph Module 05](../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/) · [`da-unstructured-insights`](../../../demos/da-unstructured-insights/) |

## Lesson Implementation Map

| Lesson Directory | Core Primitives | Datasets and Assets | Verification Invariants |
| :--- | :--- | :--- | :--- |
| `07.1_colab_enterprise_data_science_agent_and_apps` | BigQuery Studio notebooks, scheduling, Data Science Agent, `ST_GEOGPOINT`/`ST_DISTANCE` geospatial viz, Colab Data Apps | `new_york_citibike`, `logistics_shipments` | Geospatial SQL and reproducible contract checks pass offline and live |
| `07.2_biglake_storage_api_transfers_and_spark_procs` | BigLake GCS external tables, Storage Read/Write API, Cloud/Blob Transfers, `INFORMATION_SCHEMA.TABLE_STORAGE*`, `CREATE PROCEDURE ... OPTIONS (engine = 'SPARK')` | `logistics_shipments` Parquet/CSV in GCS | Zero `local[*]`; Storage Read API Arrow stream verified |
| `07.3_cross_engine_and_graphrag_bridge` | Cross-engine selection matrix, `CREATE PROPERTY GRAPH`, `VECTOR_SEARCH` + ISO GQL `GRAPH_TABLE` | Filings entity graph + `logistics_shipments` | Zero `WHERE EXISTS {`; links to `apache-spark-ml`, `bigquery-graph`, `da-unstructured-insights` |

## Self-Check Review Questions

1. **Storage Billing Economics:** A BigQuery dataset holds `4,000 GiB` of active logical data that compresses to `620 GiB` of active physical bytes (`compression_ratio = 6.45x`). Which storage billing model (logical vs. physical) is more cost-effective, and which `INFORMATION_SCHEMA` view reports these numbers?
2. **BigLake Governance:** Why does creating a BigLake table with a Cloud Resource Connection provide stronger security than a plain GCS external table?
3. **Spark Execution Contract:** How does a BigQuery SQL workflow pass typed runtime thresholds (such as `min_distance_km`) into a Serverless Spark Stored Procedure without embedding secrets or running `local[*]`?
4. **GraphRAG Execution Path:** Why must an ADK agent route an ISO GQL `GRAPH_TABLE` GraphRAG query through a dedicated `FunctionTool` using `google-cloud-bigquery` rather than the Managed BigQuery MCP `execute_sql_readonly` tool?

## Worked Review Solutions

1. **Storage Billing Economics:** Because physical storage billing costs roughly `2x` logical per GiB, any table whose compression ratio exceeds `~2.0x` (here `6.45x`) saves substantially under **physical storage billing**. Audit active and long-term logical vs. physical bytes using `INFORMATION_SCHEMA.TABLE_STORAGE` and `INFORMATION_SCHEMA.TABLE_STORAGE_USAGE`.
2. **BigLake Governance:** A BigLake table delegates GCS bucket reads to the Cloud Resource Connection service account so analysts never need broad `roles/storage.objectViewer` access on the underlying bucket, enabling BigQuery column-level security, policy tags, dynamic data masking, and row-level access policies uniformly on Parquet/Avro/ORC files.
3. **Spark Execution Contract:** Declare typed `IN`/`OUT` parameters in `CREATE OR REPLACE PROCEDURE ... OPTIONS (engine = 'SPARK', ...)` and read/write them inside PySpark via `SparkProcParamContext` / `BIGQUERY_PROC_PARAM.*` while Dataproc Serverless executes the job under the connection's cloud IAM identity.
4. **GraphRAG Execution Path:** Managed BigQuery MCP's `execute_sql_readonly` explicitly does not support Graph Query Language (GQL). Wrapping the guarded `GRAPH_TABLE` query inside an ADK `FunctionTool` backed by `bq_ai_lab.sql_runner` enforces `maximum_bytes_billed >= 50 MiB` and read-only SQL validation while preserving full ISO GQL support.

## Official Documentation References

- [Create BigQuery Studio Notebooks](https://docs.cloud.google.com/bigquery/docs/create-notebooks)
- [Orchestrate Scheduled Notebooks](https://docs.cloud.google.com/bigquery/docs/orchestrate-notebooks)
- [Colab Enterprise Data Science Agent](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent)
- [Geospatial Visualization in Colab](https://docs.cloud.google.com/bigquery/docs/geospatial-visualize-colab)
- [Colab Data Apps](https://docs.cloud.google.com/bigquery/docs/colab-data-apps)
- [Create BigLake Tables for Cloud Storage](https://docs.cloud.google.com/bigquery/docs/create-cloud-storage-table-biglake)
- [BigQuery Storage API Reference](https://docs.cloud.google.com/bigquery/docs/reference/storage)
- [BigQuery Stored Procedures for Apache Spark](https://docs.cloud.google.com/bigquery/docs/spark-procedures)
- [Cloud Storage Transfers Overview](https://docs.cloud.google.com/bigquery/docs/cloud-storage-transfer-overview)
- [Blob Storage Transfers](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer-intro)
- [INFORMATION_SCHEMA.TABLE_STORAGE](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage)
- [BigQuery Graph Search and GraphRAG](https://docs.cloud.google.com/bigquery/docs/graph-search)
