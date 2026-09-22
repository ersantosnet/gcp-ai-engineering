# Module 05: GraphRAG, Semantic Vector Search, Conversational Graph AI & Iceberg Graphs (`05-graphrag-vector-search-and-lakehouse-graphs`)

> **NotebookLM Grounding Sources:** BigQuery Documentation Partitions `P2` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`), `P5` (`8cba0931-7d32-44cc-860f-b097c9749084`), and `P3` (`0b2c12b0-128c-46e7-9bf9-ab6234f1bbad`) + **`bigquery-graph` Skill**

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
