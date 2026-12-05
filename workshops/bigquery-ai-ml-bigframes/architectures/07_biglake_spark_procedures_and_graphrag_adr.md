# ADR 07: Colab Enterprise, BigLake Storage API, Spark Stored Procedures, and GraphRAG Bridges

**Status:** Accepted
**Module Scope:** [`07_notebooks_lakehouse_and_graph_bridges`](../07_notebooks_lakehouse_and_graph_bridges/) (`07.1`–`07.3`) — Logistics, Geospatial, and Fraud Graphs
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Lecture 07](../lectures/07_colab_enterprise_biglake_spark_and_graphrag.md) | [Cheatsheet 06](../cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md)

## Context and Architectural Problem

Logistics and anti-fraud teams work across heterogeneous formats and compute surfaces: Parquet/Avro/ORC/CSV/JSON shipment drops in Cloud Storage, geospatial route telemetry (`new_york_citibike`), high-throughput streaming transfers, custom PySpark graph feature jobs, and multi-hop entity relationships spanning corporate filings and supplier rings. Architectures stall in three recurring ways:

1. **Engine Mismatch and Data Copying:** Running distributed PySpark locally (`master("local[*]")`) or exporting multi-terabyte BigQuery tables over REST JSON paging instead of BigQuery Storage Read API (gRPC Arrow streams) saturates memory and wastes hours in serialization.
2. **Siloed Unstructured Files and Graph Relationships:** Vector search retrieves semantically similar incident memos, but without ISO GQL `GRAPH_TABLE` traversal over BigQuery Property Graphs it cannot surface 2-hop or 3-hop shared-carrier fraud rings linking two otherwise unrelated shipments.
3. **Unreproducible Console-Only Notebook Experiments:** Data Science Agent sessions and Colab Data Apps accelerate exploration, yet teams fail to capture scheduling, runtime version pins, and storage-usage telemetry (`INFORMATION_SCHEMA.TABLE_STORAGE*`) needed to move notebooks to production.

## Decision

Unify Module `07` around four cloud-native interoperability planes—BigQuery Studio / Colab Enterprise orchestration, BigLake open-format storage + Storage Read/Write API + Serverless Spark Stored Procedures (zero `local[*]`), an explicit cross-engine routing framework, and hybrid Vector + ISO GQL `GRAPH_TABLE` GraphRAG:

1. **Colab Enterprise and BigQuery Studio Orchestration:** Pair interactive geospatial visualization (`new_york_citibike` + logistics lanes), Data Science Agent exploration, and Colab Data Apps with scheduled headless execution and reproducible SQL/Python contract verification.
2. **BigLake Open-Format Tables, Storage API, and Transfers:** Expose GCS `Parquet`, `Avro`, `ORC`, `CSV`, and `JSON` shipment lakes through BigLake tables governed by Cloud Resource connections (`roles/storage.objectViewer`) without duplicating storage. Stream high-throughput reads and writes over the BigQuery Storage Read/Write API (gRPC Arrow/Avro), automate ingestion with Cloud Storage and Blob Storage Transfers, and audit active/long-term bytes via `INFORMATION_SCHEMA.TABLE_STORAGE*` and `TABLE_STORAGE_USAGE*`.
3. **Serverless Spark Stored Procedures (`engine = "SPARK"`, Zero `local[*]`):** Invoke managed Serverless Spark directly from GoogleSQL (`CREATE OR REPLACE PROCEDURE ... WITH CONNECTION ... OPTIONS (engine = 'SPARK', ...)`), exchanging typed parameters via `SparkProcParamContext` / `BIGQUERY_PROC_PARAM.*`. Route deep distributed Spark ML, Iceberg WAP, and Lightning Engine workloads to the companion [Apache Spark ML Workshop](../../apache-spark-ml/).
4. **Hybrid Vector + ISO GQL GraphRAG Bridge:** Combine `VECTOR_SEARCH` semantic seed discovery with ISO GQL `GRAPH_TABLE(...)` multi-hop traversals (`graph-search`) over BigQuery Property Graphs to ground fraud and supply-chain narratives. Because Managed BigQuery MCP's `execute_sql_readonly` does not support GQL queries, execute GraphRAG GQL through the BigQuery Python client or `%%bigquery --graph`, and bridge learners to [BigQuery Graph Module 05](../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/) and [`demos/da-unstructured-insights/`](../../../demos/da-unstructured-insights/).

## Cross-Engine Lakehouse and GraphRAG Topology

```mermaid
flowchart TB
    subgraph Studio["1. BigQuery Studio and Colab Enterprise"]
        NB["Scheduled Notebooks, Data Science Agent, Geospatial Viz, Data Apps"]
    end

    subgraph Storage["2. BigLake and Storage API Plane"]
        GCS["GCS Open Formats - Parquet, Avro, ORC, CSV, JSON"]
        BL["BigLake External Tables and Storage Transfers"]
        SAPI["BigQuery Storage Read and Write API - gRPC Arrow"]
        META["INFORMATION_SCHEMA.TABLE_STORAGE and USAGE Views"]
    end

    subgraph Compute["3. Cross-Engine Compute Routing"]
        BQSQL["BigQuery AI SQL and ISO GQL GRAPH_TABLE"]
        BF["BigFrames Python - Pandas and Sklearn Ergonomics"]
        SPK["BigQuery Spark Stored Procedures - Serverless, Zero local mode"]
    end

    subgraph GraphRAG["4. Hybrid Vector plus GraphRAG Synthesis"]
        VS["VECTOR_SEARCH Semantic Seed Nodes"]
        GT["GRAPH_TABLE Multi-Hop Supplier and Carrier Paths"]
        GEN["AI.GENERATE Grounded Fraud and Logistics Brief"]
    end

    Studio --> BQSQL
    Studio --> BF
    GCS --> BL
    BL --> BQSQL
    BL --> SAPI
    SAPI --> BF
    SAPI --> SPK
    BQSQL --> SPK
    BQSQL --> META
    BQSQL --> VS
    VS --> GT
    GT --> GEN
```

## Cross-Engine Workload Selection Matrix

The table defines concrete routing thresholds between BigQuery AI SQL, BigFrames, Serverless Spark Stored Procedures, and BigQuery Graph.

| Workload Profile | Primary Engine | Storage Interface | Key Advantage | Escape Hatch |
| :--- | :--- | :--- | :--- | :--- |
| **Declarative SQL AI, RAG, `TabFM 1.1`, `TimesFM 3.0`** | BigQuery AI SQL | Native BigQuery tables, ObjectRef, BigLake | Zero cluster startup; native pipe syntax `\|>` and SQL governance | Move complex imperative Python loops to BigFrames or Spark |
| **Pythonic Tabular EDA, Scikit-Learn Pipelines, `bbq.ai`** | BigFrames (`2.54.0`) | Compiles to GoogleSQL + Storage Read API | Familiar `pandas`/`sklearn` API with partial ordering and zero OOM | Switch to Spark for custom distributed PyTorch/Ray or Iceberg WAP |
| **Custom PySpark / Scala ETL, Complex Shuffles, Open Iceberg/Delta** | Spark Stored Procedures / Managed Spark | BigLake Iceberg/GCS + BigQuery Spark Connector | Full Spark 4.x ecosystem invoked directly inside SQL pipelines | Keep standard joins/aggregations in BigQuery SQL to avoid cluster spin-up |
| **Multi-Hop Entity Relationships + Semantic Retrieval** | BigQuery Graph (`GRAPH_TABLE`) + `VECTOR_SEARCH` | Standard BigQuery node/edge tables + `VECTOR INDEX` | Expressive ISO GQL path patterns fused with vector recall in one SQL query | Execute via BigQuery Python client (not Managed MCP `execute_sql_readonly`) |

## Reference SQL Patterns (Spark Stored Procedure + GraphRAG Bridge)

```sql
-- 1. Serverless Apache Spark Stored Procedure (zero local[*] fallback)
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

-- 2. Hybrid GraphRAG: VECTOR_SEARCH seeds -> ISO GQL GRAPH_TABLE 2-hop traversal
WITH semantic_seeds AS (
  SELECT base.entity_id, base.summary_text, distance
  FROM VECTOR_SEARCH(
    TABLE `my-project-id.bq_ai_workshop.logistics_entities_vec`,
    'summary_embedding',
    (SELECT AI.EMBED('customs delay bonded warehouse carrier mismatch', endpoint => 'text-embedding-005').result),
    top_k => 10
  )
),
graph_paths AS (
  SELECT src_id, hub_id, dst_id, hop_risk_score
  FROM GRAPH_TABLE(
    `my-project-id.bq_ai_workshop.logistics_fraud_graph`
    MATCH (a:Entity)-[e1:SHIPS_THROUGH]->(h:Hub)<-[e2:SHIPS_THROUGH]-(b:Entity)
    WHERE a.entity_id != b.entity_id
    COLUMNS (
      a.entity_id AS src_id,
      h.hub_id AS hub_id,
      b.entity_id AS dst_id,
      e1.risk_score + e2.risk_score AS hop_risk_score
    )
  )
)
SELECT
  s.entity_id,
  s.distance,
  g.hub_id,
  g.dst_id,
  g.hop_risk_score
FROM semantic_seeds AS s
JOIN graph_paths AS g
  ON s.entity_id = g.src_id
ORDER BY g.hop_risk_score DESC
LIMIT 20;
```

## Anti-Patterns and Remediation

1. **Anti-Pattern — Running `master("local[*]")` Inside Workshop Spark Scripts:** Bypasses cloud networking, IAM, and BigLake vended credentials. Execute Spark strictly through Serverless Spark Stored Procedures (`engine = 'SPARK'`) or Managed Service for Apache Spark.
2. **Anti-Pattern — Submitting ISO GQL `GRAPH_TABLE` Through Managed BigQuery MCP `execute_sql_readonly`:** Managed MCP explicitly rejects GQL inside `execute_sql_readonly`. Run GraphRAG queries through the BigQuery Python SDK (`google-cloud-bigquery`), BigQuery Studio, or an ADK `FunctionTool` backed by `bq_ai_lab.sql_runner`.
3. **Anti-Pattern — Exporting Full BigQuery Tables via REST `tabledata.list`:** Throttles on JSON pagination. Enable `google-cloud-bigquery-storage` (`BigQueryReadClient`) so BigFrames, Spark, and Python pipelines stream columnar Arrow batches directly over gRPC.

## Module 07 Lesson Alignment

| Lesson Directory | Architectural Responsibility |
| :--- | :--- |
| `07.1_colab_enterprise_data_science_agent_and_apps` | BigQuery Studio notebooks, scheduling, Colab Data Science Agent, geospatial visualization, Colab Data Apps |
| `07.2_biglake_storage_api_transfers_and_spark_procs` | BigLake GCS tables (`Parquet`/`Avro`/`ORC`/`CSV`/`JSON`), Storage Read/Write API, Blob/Storage Transfers, `INFORMATION_SCHEMA.TABLE_STORAGE*`, Spark Stored Procedures |
| `07.3_cross_engine_and_graphrag_bridge` | Cross-engine routing framework + `VECTOR_SEARCH` / ISO GQL `GRAPH_TABLE` GraphRAG bridge to [BigQuery Graph](../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/) and [`demos/da-unstructured-insights/`](../../../demos/da-unstructured-insights/) |

## Official Documentation References

- [Create and Manage BigQuery Studio Notebooks](https://docs.cloud.google.com/bigquery/docs/create-notebooks)
- [Colab Enterprise Data Science Agent](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent)
- [Build Colab Data Apps](https://docs.cloud.google.com/bigquery/docs/colab-data-apps)
- [Create BigLake Tables for Cloud Storage](https://docs.cloud.google.com/bigquery/docs/create-cloud-storage-table-biglake)
- [BigQuery Storage API Overview](https://docs.cloud.google.com/bigquery/docs/reference/storage)
- [BigQuery Stored Procedures for Apache Spark](https://docs.cloud.google.com/bigquery/docs/spark-procedures)
- [Cloud Storage Transfers Overview](https://docs.cloud.google.com/bigquery/docs/cloud-storage-transfer-overview)
- [INFORMATION_SCHEMA.TABLE_STORAGE View](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage)
- [BigQuery Graph Search and GraphRAG](https://docs.cloud.google.com/bigquery/docs/graph-search)
