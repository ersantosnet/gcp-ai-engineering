# Module 05: GraphRAG, Semantic Vector Search, Conversational Graph AI & Iceberg Graphs (`05-graphrag-vector-search-and-lakehouse-graphs`)

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P3: REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference (Part 1/2) | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Module 05: GraphRAG, Semantic Vector Search, Conversational Graph AI & Iceberg Graphs (`05-graphrag-vector-search-and-lakehouse-graphs`)** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Module 05: GraphRAG, Semantic Vector Search, Conversational Graph AI & Iceberg Graphs (`05-graphrag-vector-search-and-lakehouse-graphs`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 05: GraphRAG, Semantic Vector Search, Conversational Graph AI & Iceberg Graphs (`05-graphrag-vector-search-and-lakehouse-graphs`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

## Module Overview

Unify BigQuery Vector Search (`VECTOR_SEARCH`, `ML.DISTANCE`), Full-Text `SEARCH`, and Gemini (`AI.GENERATE`) with `GRAPH_TABLE` multi-hop traversal to build production **GraphRAG** pipelines, configure **Chat with a Graph (`graph-chat`)** conversational data agents, and federate Property Graphs over **BigLake Apache Iceberg (`graph-iceberg`)** tables.

---

## Sub-Modules in This Module

| Sub-Module | Directory | Focus Area | Primary Deliverables |
| :---: | :--- | :--- | :--- |
| **05.1** | [`01_semantic_graph_search_embeddings_and_vector_search/`](./01_semantic_graph_search_embeddings_and_vector_search/) | Semantic Graph Search: Combining Vector Similarity & Full-Text Search with GRAPH_TABLE | [`demo.ipynb`](./01_semantic_graph_search_embeddings_and_vector_search/demo.ipynb) · [`demo.sql`](./01_semantic_graph_search_embeddings_and_vector_search/demo.sql) |
| **05.2** | [`02_end_to_end_enterprise_graphrag_with_gemini/`](./02_end_to_end_enterprise_graphrag_with_gemini/) | End-to-End Enterprise GraphRAG Pipeline: Vector Seed + GRAPH_TABLE Subgraph + AI.GENERATE | [`demo.ipynb`](./02_end_to_end_enterprise_graphrag_with_gemini/demo.ipynb) · [`demo.sql`](./02_end_to_end_enterprise_graphrag_with_gemini/demo.sql) |
| **05.3** | [`03_conversational_analytics_chat_with_a_graph_and_agents/`](./03_conversational_analytics_chat_with_a_graph_and_agents/) | Chat with a Graph (`graph-chat`): Gemini Conversational Analytics & Graph-Aware Data Agents | [`demo.ipynb`](./03_conversational_analytics_chat_with_a_graph_and_agents/demo.ipynb) · [`demo.sql`](./03_conversational_analytics_chat_with_a_graph_and_agents/demo.sql) |
| **05.4** | [`04_borderless_lakehouse_property_graphs_over_apache_iceberg/`](./04_borderless_lakehouse_property_graphs_over_apache_iceberg/) | Borderless Lakehouse Property Graphs over BigLake Apache Iceberg (`graph-iceberg`) | [`demo.ipynb`](./04_borderless_lakehouse_property_graphs_over_apache_iceberg/demo.ipynb) · [`demo.sql`](./04_borderless_lakehouse_property_graphs_over_apache_iceberg/demo.sql) |
