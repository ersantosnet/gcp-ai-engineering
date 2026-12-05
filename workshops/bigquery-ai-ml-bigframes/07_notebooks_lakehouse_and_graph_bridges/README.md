# Module 07 — Notebooks, Lakehouse Storage, Spark Procedures & GraphRAG Bridges

**Industry Vertical:** Logistics Networks, Geospatial Urban Mobility & Anti-Fraud Entity Graphs (`bigquery-public-data.new_york_citibike`, `bq_ai_workshop.logistics_shipments`, `bq_ai_workshop.capital_markets_filings`, `gs://${GCS_BUCKET}/multimodal_samples/tabular/logistics_shipments.csv`)
**Runtime Contract:** Google Cloud BigQuery (`US`), Colab Enterprise & BigQuery Studio, BigLake External Tables, BigQuery Storage Read/Write API (`google-cloud-bigquery-storage`), Serverless Spark Stored Procedures (never local single-node Spark mode), ISO GQL `GRAPH_TABLE` + `VECTOR_SEARCH`, `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Workshop README](../README.md) · [Lecture 07](../lectures/07_colab_enterprise_biglake_spark_and_graphrag.md) · [ADR 07](../architectures/07_biglake_spark_procedures_and_graphrag_adr.md) · [Cheatsheet 06](../cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md) · [Slides Deck 03](../slides/03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md) · [References](../references/README.md)

## Overview

Module `07` connects interactive notebook workflows in BigQuery Studio and Colab Enterprise to BigLake open-format storage, high-throughput gRPC Storage Read/Write streams, Serverless Apache Spark Stored Procedures, and hybrid Vector + ISO GQL `GRAPH_TABLE` GraphRAG. Rather than copying logistics telemetry or corporate filings across disconnected tools, you treat BigQuery as a unified multi-engine control plane that keeps data in place while routing each workload to the right compute engine.

```mermaid
flowchart LR
    L1["07.1 Colab Enterprise, Data Science Agent and Geospatial Apps"] --> L2["07.2 BigLake, Storage API, Transfers and Spark Procedures"]
    L2 --> L3["07.3 Cross-Engine Routing and ISO GQL GraphRAG Bridge"]
```

## Lesson Progression

| Lesson | Focus & Key BigQuery / Lakehouse Primitives | Primary Data Sources |
| :--- | :--- | :--- |
| **[07.1 — Colab Enterprise, Data Science Agent & Geospatial Data Apps](./07.1_colab_enterprise_data_science_agent_and_apps/README.md)** | BigQuery Studio notebooks, scheduled notebook orchestration, `COLAB_ENTERPRISE` auth guards (`maybe_authenticate_colab`), Data Science Agent, `ST_GEOGPOINT`/`ST_DISTANCE`/`ST_CLUSTERDBSCAN` geospatial analytics, Colab Data Apps | `new_york_citibike`, `logistics_shipments` |
| **[07.2 — BigLake Tables, Storage API, Transfers & Spark Procedures](./07.2_biglake_storage_api_transfers_and_spark_procs/README.md)** | BigLake GCS tables (`Parquet`/`Avro`/`ORC`/`CSV`/`JSON`), BigQuery Storage Read/Write API (`BigQueryReadClient` Arrow streams), Cloud & Blob Storage Transfers, `INFORMATION_SCHEMA.TABLE_STORAGE*` compression audits, Serverless Spark Stored Procedures (`engine = 'SPARK'`, never local single-node Spark mode) | `logistics_shipments`, `gs://${GCS_BUCKET}/multimodal_samples/tabular/logistics_shipments.csv` |
| **[07.3 — Cross-Engine Decision Guide & ISO GQL GraphRAG Bridge](./07.3_cross_engine_and_graphrag_bridge/README.md)** | BigQuery AI SQL vs. BigFrames vs. Managed Spark routing, multi-cloud BigQuery Omni export, partitioned DML & connector transformations, `CREATE PROPERTY GRAPH`, `VECTOR_SEARCH` + ISO GQL `GRAPH_TABLE` (`graph-search`, `%%bigquery --graph`, BigQuery client vs. Managed MCP GQL caveat) | `logistics_shipments`, `capital_markets_filings` |

## Execution Quickstart

Every lesson ships an identical cloud-native, live-first bundle (`README.md`, `demo.ipynb`, `demo.sql`, `demo.py`, `exercise.sql`, `exercise.py`, `solution.sql`, `solution.py`):

```bash
# Offline rendered SQL + guardrail inspection (zero GCP credentials required)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.1_colab_enterprise_data_science_agent_and_apps/demo.py \
  --print-plan

# Free live BigQuery dry-run byte estimation (USD 0.00 billed)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.1_colab_enterprise_data_science_agent_and_apps/demo.py \
  --sql-dry-run

# Guarded live BigQuery execution (maximum_bytes_billed >= 50 MiB)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.1_colab_enterprise_data_science_agent_and_apps/demo.py
```

## Cross-Workshop & Foundational Engineering Bridges

- [Apache Spark ML Workshop (Iceberg WAP, Lightning Engine & Distributed ML)](../../apache-spark-ml/README.md)
- [BigQuery Graph Module 05 (GraphRAG, Vector Search & Lakehouse Graphs)](../../bigquery-graph/05-graphrag-vector-search-and-lakehouse-graphs/README.md)
- [Unstructured Insights Reference Demo (`demos/da-unstructured-insights`)](../../../demos/da-unstructured-insights/README.md)
- [Distributed Aggregation & Parallelism (`learning/00-math-for-ai/09`)](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)
- [Retrieval-Augmented Generation & GraphRAG (`learning/13-retrieval-augmented-generation`)](../../../learning/13-retrieval-augmented-generation/README.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
