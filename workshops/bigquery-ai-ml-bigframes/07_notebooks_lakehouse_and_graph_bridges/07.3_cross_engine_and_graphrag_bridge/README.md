# Lesson 07.3 — Cross-Engine Decision Guide & ISO GQL GraphRAG Bridge

**Module:** [Module 07 — Notebooks, Lakehouse Storage, Spark Procedures & GraphRAG Bridges](../README.md)
**Industry Vertical:** Logistics Anti-Fraud Networks & Cross-Domain Entity Graphs (`bq_ai_workshop.logistics_shipments`, `bq_ai_workshop.capital_markets_filings`)
**Runtime Contract:** Google Cloud BigQuery (`US`), `VECTOR_SEARCH` + ISO GQL `GRAPH_TABLE` (`CREATE PROPERTY GRAPH`, `%%bigquery --graph`), BigQuery AI SQL (`AI.EMBED`, `AI.GENERATE`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 07](../../lectures/07_colab_enterprise_biglake_spark_and_graphrag.md) · [ADR 07](../../architectures/07_biglake_spark_procedures_and_graphrag_adr.md) · [Apache Spark ML Workshop](../../../apache-spark-ml/README.md) · [BigQuery Graph Module 05](../../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/README.md) · [Unstructured Insights Demo](../../../../demos/da-unstructured-insights/README.md)

## 💡 Why This Matters

Enterprise data platforms rarely rely on a single compute engine or a single data model. Logistics risk teams and equity-fraud investigators simultaneously combine structured shipment ledgers, marketing/partner transfer pipelines, partitioned DML updates, multi-cloud BigQuery Omni exports, unstructured filings, and multi-hop relational graphs. Two costly architectural mistakes show up again and again:

1. **Wrong Engine for the Job:** Writing imperative Python loops inside SQL, dragging multi-terabyte joins into single-node pandas, or spinning up Spark clusters for straightforward SQL aggregations wastes both compute budget and engineering maintenance.
2. **Vector-Only Retrieval Missing Multi-Hop Fraud Rings:** Dense semantic search (`VECTOR_SEARCH`) locates incident memos mentioning customs delays or cold-chain excursions, yet it cannot traverse 2-hop shared-hub carrier links connecting two seemingly unrelated shippers. Fusing `VECTOR_SEARCH` semantic seeds with **ISO GQL `GRAPH_TABLE`** over a zero-copy **BigQuery Property Graph** surfaces hidden counterparties deterministically inside one governed warehouse query.

This lesson equips you with a clear cross-engine routing rubric (BigQuery AI SQL vs. BigFrames vs. Managed Spark), covers BigQuery DML/Omni/Transfer transformation interoperability, and builds a live end-to-end **Vector + ISO GQL GraphRAG** pipeline bridging to [BigQuery Graph Module 05](../../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/README.md) and [`demos/da-unstructured-insights/`](../../../../demos/da-unstructured-insights/README.md).

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Select cleanly among **BigQuery AI SQL**, **BigFrames Python**, **Serverless Spark / Managed Spark**, and **BigQuery Graph** based on data locality, algorithmic complexity, and multi-cloud interoperability requirements.
2. Build a zero-copy **BigQuery Property Graph** (`CREATE OR REPLACE PROPERTY GRAPH`) directly over existing warehouse node and edge tables with scoped labels and properties.
3. Combine `VECTOR_SEARCH` semantic seed discovery (`AI.EMBED(..., endpoint => 'text-embedding-005')`) with **ISO GQL `GRAPH_TABLE(... MATCH ... COLUMNS (...))`** multi-hop traversals and `AI.GENERATE` synthesis in a single SQL pipeline.
4. Respect BigQuery's **Managed MCP GQL boundary**: because Managed BigQuery MCP's `execute_sql_readonly` does **not** support GQL, route GraphRAG queries through the `google-cloud-bigquery` client, `%%bigquery --graph` notebook magic, or an ADK `FunctionTool` backed by `bq_ai_lab.sql_runner`.

## 🧠 Intuition First

### Bounded $k$-Hop GraphRAG Expansion Over Semantic Vector Seeds

- **What it does:** Runs Stage 1 `VECTOR_SEARCH` to pick the top $S$ semantically relevant seed entities from unstructured risk memos, then expands $k$-hop relational paths inside `GRAPH_TABLE` to uncover shared hubs, carriers, or counterparties before grounding `AI.GENERATE`.
- **Why you care:** Joining all entity pairs blindly scales quadratically ($O(V^2)$) and floods LLM context windows with noise, whereas vector-only RAG misses counterparties whose memos use neutral language. Bounding seeds to $S \le 20$ and hops to $k = 2$ yields compact, high-precision subgraphs that capture indirect supply-chain concentration risk.
- **Knob to turn:** Control semantic breadth via `top_k` in `VECTOR_SEARCH` and structural fan-out via path length (`2` hops) and hub degree filters in the outer SQL join (keeping filter predicates outside `GRAPH_TABLE` to avoid unsupported GQL subquery clauses).
- **Formula:**

$$N_{\text{paths}} \le S \cdot \bar{d}^{k}$$

- **Python intuition:**

```python
# Compare brute-force all-pairs vs. bounded 2-hop GraphRAG from S=5 semantic seeds (avg degree 4)
entities, seeds, avg_degree, hops = 5_000, 5, 4, 2
all_pairs = entities * (entities - 1) // 2   # 12,497,500 pairs
bounded_paths = seeds * (avg_degree ** hops) #         80 candidate paths (156,000x smaller)
```

- **Worked example:** In a carrier network of `5,000` entities with average hub degree `4`, searching all pairs evaluates `12.5M` combinations. Seeding from `5` high-similarity incident memos (`VECTOR_SEARCH`) and traversing `2` hops (`(c1:Carrier)-[e1:SHIPS_THROUGH]->(h:Hub)<-[e2:SHIPS_THROUGH]-(c2:Carrier)`) examines at most `80` paths—compact enough for `STRING_AGG` and grounded `AI.GENERATE` executive risk briefs in milliseconds.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Retrieval-Augmented Generation & GraphRAG](../../../../learning/13-retrieval-augmented-generation/README.md) · [Distributed Aggregation & Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

## Cross-Engine Decision Guide & GraphRAG Architecture

```mermaid
flowchart TB
    subgraph Decide["1. Cross-Engine Compute Selection"]
        SQL["BigQuery AI SQL and ISO GQL - Zero Cluster Startup"]
        BF["BigFrames Python - Pandas and Sklearn Ergonomics"]
        SPK["Serverless Spark and Managed Spark - Complex PySpark and Iceberg WAP"]
    end

    subgraph Interop["2. Interoperability and Data Pipelines"]
        DML["Partitioned DML and Transfer Connector Transformations"]
        OMNI["BigQuery Omni Multi-Cloud Export and YAML Translation"]
    end

    subgraph GraphRAG["3. Hybrid Vector plus ISO GQL GraphRAG"]
        EMB["AI.EMBED plus VECTOR_SEARCH - Semantic Seed Carriers"]
        PG["CREATE PROPERTY GRAPH plus GRAPH_TABLE - 2-Hop Shared Hubs"]
        GEN["AI.GENERATE - Grounded Concentration Risk Brief"]
    end

    subgraph Bridges["4. Companion Deep-Dive Bridges"]
        B1["Apache Spark ML Workshop"]
        B2["BigQuery Graph Module 05"]
        B3["da-unstructured-insights Reference Demo"]
    end

    DML --> SQL
    OMNI --> SQL
    SQL --> EMB
    EMB --> PG
    PG --> GEN
    SPK -.-> B1
    PG -.-> B2
    GEN -.-> B3
```

### BigQuery AI SQL vs. BigFrames vs. Managed Spark vs. Graph

| Dimension | BigQuery AI SQL (`AI.*` / `BQML`) | BigFrames Python (`2.54.0`) | Serverless / Managed Spark | BigQuery Graph (`GRAPH_TABLE`) |
| :--- | :--- | :--- | :--- | :--- |
| **Best Workload** | Declarative GenAI SQL, hybrid RAG, `TabFM 1.1`, `TimesFM 3.0`, partitioned DML | Interactive pandas/sklearn pipelines, partial ordering, `bbq.ai` | Distributed PySpark/Scala ETL, Iceberg WAP, Lightning Engine, custom GPU ML | Multi-hop fraud rings, supply-chain dependency graphs, GraphRAG |
| **Cluster Overhead** | Zero (serverless slots) | Zero (compiles to GoogleSQL) | Seconds to minutes (Serverless batch / Spark procedure) | Zero (projects existing BigQuery tables) |
| **Multi-Cloud & Connectors** | BigQuery Omni Azure/AWS export, Data Transfer connector transforms, YAML translation | Reads BigLake & native BigQuery tables via Storage Read API | Cross-cloud Iceberg/Delta catalogs & BigLake federation | Native BigQuery & BigLake Iceberg node/edge tables |
| **MCP / Interactive Client** | Full SQL support (incl. Managed MCP `execute_sql_readonly`) | Python runtime / Colab Enterprise | Dataproc / Spark Stored Procedures | **BigQuery Python SDK or `%%bigquery --graph` only** (NOT Managed MCP) |

### Critical Execution Boundary: `%%bigquery --graph` vs. Managed BigQuery MCP

- **Interactive Graph Visualization:** In BigQuery Studio and Jupyter/Colab notebooks with `bigquery-magics` loaded, the `%%bigquery --graph` cell magic renders interactive force-directed node-edge visualizations directly from ISO GQL queries.
- **Managed BigQuery MCP Restriction:** Managed BigQuery MCP's `execute_sql_readonly` tool explicitly **does not support GQL queries**. When building AI agents (Module `09`), execute GraphRAG GQL queries through a dedicated ADK `FunctionTool` calling `bq_ai_lab.sql_runner.execute_query_guarded()` over `google-cloud-bigquery` rather than routing GQL to Managed MCP.
- **Companion Deep Dives:** Continue multi-hop GraphRAG, Iceberg Property Graphs, and graph visualization in [BigQuery Graph Module 05](../../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/README.md), distributed Spark ML & Iceberg WAP in [Apache Spark ML](../../../apache-spark-ml/README.md), and end-to-end unstructured multimodal insights in [`demos/da-unstructured-insights/`](../../../../demos/da-unstructured-insights/README.md).

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Unsupported Correlated `EXISTS` Inside GQL `WHERE`** | Embedding a correlated `EXISTS { ... }` pattern block directly inside a BigQuery GQL `WHERE` clause | Rejected by `tools/bq_dry_run.py` and the BigQuery GQL parser. Use `FILTER EXISTS` where supported or project `GRAPH_TABLE(... COLUMNS (...))` rows and join against `VECTOR_SEARCH` CTEs in outer GoogleSQL. |
| **Undeclared Property in `GRAPH_TABLE` Projection** | Projecting a column not declared in `PROPERTIES (...)` (for example `c.nonexistent_property_xyz`) inside `GRAPH_TABLE(... COLUMNS (...))` | `COLUMNS (...)` is the idiomatic SQL/PGQ projection syntax for `GRAPH_TABLE`, and BigQuery's Graph schema validator rejects undeclared node/edge properties with `400 BadRequest` at `$0` dry-run time. Declare all required columns explicitly in `CREATE OR REPLACE PROPERTY GRAPH`. |
| **Sending GQL to Managed BigQuery MCP** | Passing a `GRAPH` or `GRAPH_TABLE` query to `execute_sql_readonly` on Managed MCP | Managed MCP rejects GQL queries. Route GraphRAG queries through `google-cloud-bigquery`, `%%bigquery --graph`, or an ADK `FunctionTool`. |
| **Unpartitioned Full-Table DML Updates** | Running unguarded `UPDATE` / `MERGE` without partition pruning predicates | Violates partitioned-table FinOps discipline (`using-dml-with-partitioned-tables`). Always filter on the partition column in `WHERE` / `ON`. |
| **Full-Graph Cross Joins Without Seed Cap** | Joining all nodes before `VECTOR_SEARCH` filtering | Caps Stage 1 `VECTOR_SEARCH` (`top_k <= 20`) and enforces `c1.carrier_id != c2.carrier_id` so multi-hop joins stay compact and fast. |

### GraphRAG Governance, Cost Controls & Verification Checklist

Running GraphRAG inside BigQuery keeps both relational edges and vector embeddings under one IAM and billing envelope, provided you enforce three operational controls:

1. **Zero-Copy Graph Projections Without Duplication:** `CREATE OR REPLACE PROPERTY GRAPH` stores only graph schema metadata over your existing node and edge tables—zero duplicate row storage is billed, and updates to the underlying `logistics_shipments` ledger become visible to `GRAPH_TABLE` immediately.
2. **Pre-Filter Before Multi-Hop Expansion:** Always bound Stage 1 `VECTOR_SEARCH` with `top_k` (`2`–`20`) and join the resulting semantic seeds onto `GRAPH_TABLE(... COLUMNS (...))` in outer SQL so 2-hop traversals only expand around relevant entities instead of scanning all carrier pairs.
3. **Explicit Engine & MCP Routing Boundaries:** Document which queries run through Managed BigQuery MCP (`execute_sql_readonly` for standard SQL) versus dedicated ADK `FunctionTool` or `%%bigquery --graph` notebook magics (required for ISO GQL `GRAPH_TABLE` traversals). For cross-cloud exports via BigQuery Omni (`EXPORT DATA` to Azure/AWS storage), project only aggregated columns to avoid unnecessary cross-cloud egress fees.

Before advancing to Module `08`, verify these five checkpoints:

- [ ] `demo.py --print-plan` prints the cross-engine decision matrix and rendered `CREATE OR REPLACE PROPERTY GRAPH` + `GRAPH_TABLE` SQL offline.
- [ ] `demo.py --sql-dry-run` validates node/edge table creation and `VECTOR_SEARCH` + `GRAPH_TABLE` syntax for `USD 0.00`.
- [ ] Live `demo.py` creates `demo_logistics_fraud_graph`, returns 2-hop shared-hub carrier paths, and generates a grounded risk summary via `AI.GENERATE`.
- [ ] The Break-It check confirms that projecting an undeclared node property (`c.nonexistent_property_xyz`) inside `GRAPH_TABLE(... COLUMNS (...))` fails fast at `$0` dry-run time with `400 BadRequest`.
- [ ] `solution.py` builds `solution_logistics_graph` independently without colliding with `demo_` resources.

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook building a self-contained logistics carrier-hub Property Graph, running `AI.EMBED` + `VECTOR_SEARCH` -> ISO GQL `GRAPH_TABLE` 2-hop traversal + `AI.GENERATE` risk brief, and verifying Break-It GQL rules |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL + ISO GQL script (`demo_` prefixed node/edge tables and `demo_logistics_fraud_graph`) combining `VECTOR_SEARCH`, `GRAPH_TABLE`, and `AI.GENERATE` |
| [`demo.py`](./demo.py) | Live-first Python runner supporting `--print-plan`, `--sql-dry-run`, and guarded live GraphRAG execution with `bq_ai_lab.ledger` tracking |
| [`exercise.sql`](./exercise.sql) | Guided GraphRAG challenge to build `solution_filings_entity_graph` over `capital_markets_filings` and `logistics_shipments` and traverse shared hubs with `GRAPH_TABLE` |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the Property Graph DDL and hybrid `VECTOR_SEARCH` + `GRAPH_TABLE` TODOs are completed |
| [`solution.sql`](./solution.sql) | Complete SQL + ISO GQL reference solution (`solution_` prefixed tables and Property Graph) |
| [`solution.py`](./solution.py) | Complete Python reference solution with live BigQuery assertions verifying multi-hop carrier-hub matches and cross-engine routing decisions |

```bash
# 1. Inspect rendered Property Graph + GraphRAG SQL and cross-engine rubric offline
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.3_cross_engine_and_graphrag_bridge/demo.py \
  --print-plan

# 2. Estimate bytes scanned for USD 0.00 via live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.3_cross_engine_and_graphrag_bridge/demo.py \
  --sql-dry-run

# 3. Execute live Property Graph creation, VECTOR_SEARCH, and ISO GQL GRAPH_TABLE GraphRAG
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.3_cross_engine_and_graphrag_bridge/demo.py
```

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Graph Search & GraphRAG | [BigQuery Graph Search and Semantic GraphRAG](https://docs.cloud.google.com/bigquery/docs/graph-search) |
| GoogleSQL DML Syntax | [Data Manipulation Language (DML) Statements](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/dml-syntax) |
| Partitioned Table DML | [Using DML with Partitioned Tables](https://docs.cloud.google.com/bigquery/docs/using-dml-with-partitioned-tables) |
| BigQuery Omni Azure Export | [Export BigQuery Omni Query Results to Azure Storage](https://docs.cloud.google.com/bigquery/docs/omni-azure-export-results-to-azure-storage) |
| YAML SQL Translation Config | [Configure YAML-Based SQL Translation](https://docs.cloud.google.com/bigquery/docs/config-yaml-translation) |
| Google Ads Transformations | [Google Ads Transfer Schema & Transformations](https://docs.cloud.google.com/bigquery/docs/google-ads-transformation) |
| Google Analytics 4 Transforms | [Google Analytics 4 Export Transformations](https://docs.cloud.google.com/bigquery/docs/google-analytics-4-transformation) |
| Display & Video 360 Transforms | [Display & Video 360 Transfer Transformations](https://docs.cloud.google.com/bigquery/docs/display-video-transformation) |
| Campaign Manager Transforms | [Campaign Manager Transfer Transformations](https://docs.cloud.google.com/bigquery/docs/doubleclick-campaign-transformation) |
| Ad Manager Publisher Transforms | [Google Ad Manager Transfer Transformations](https://docs.cloud.google.com/bigquery/docs/doubleclick-publisher-transformation) |
| Meta Ads Transformations | [Facebook Ads Transfer Transformations](https://docs.cloud.google.com/bigquery/docs/facebook-ads-transformation) |
| Google Play Transformations | [Google Play Transfer Transformations](https://docs.cloud.google.com/bigquery/docs/play-transformation) |
| Search Ads 360 Transformations | [Search Ads 360 Transfer Transformations](https://docs.cloud.google.com/bigquery/docs/search-ads-transformation) |
| YouTube Channel Transforms | [YouTube Channel Transfer Transformations](https://docs.cloud.google.com/bigquery/docs/youtube-channel-transformation) |
| YouTube Content Owner Transforms | [YouTube Content Owner Transfer Transformations](https://docs.cloud.google.com/bigquery/docs/youtube-content-owner-transformation) |
