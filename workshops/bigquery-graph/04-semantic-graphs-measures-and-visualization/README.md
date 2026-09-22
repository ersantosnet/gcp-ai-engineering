# Module 04: Semantic Graphs, Measures (GRAPH_EXPAND) & Graph Visualization (`04-semantic-graphs-measures-and-visualization`)

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P3: REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference (Part 1/2) | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Module 04: Semantic Graphs, Measures (GRAPH_EXPAND) & Graph Visualization (`04-semantic-graphs-measures-and-visualization`)** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Module 04: Semantic Graphs, Measures (GRAPH_EXPAND) & Graph Visualization (`04-semantic-graphs-measures-and-visualization`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 04: Semantic Graphs, Measures (GRAPH_EXPAND) & Graph Visualization (`04-semantic-graphs-measures-and-visualization`)**.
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

Build Semantic Graphs enriched with grain-locked `MEASURE(...)` definitions and `OPTIONS(description, synonyms)`, query flattened tree hierarchies using `GRAPH_EXPAND` + `AGG()` without fan-out overcounting, render interactive topologies with `TO_JSON(p)` and `%%bigquery --graph`, and integrate GPU visual analytics tools (`Graphistry`, `G.V()`, `GraphXR`, `Linkurious`).

---

## Sub-Modules in This Module

| Sub-Module | Directory | Focus Area | Primary Deliverables |
| :---: | :--- | :--- | :--- |
| **04.1** | [`01_semantic_graphs_measures_and_metadata_options/`](./01_semantic_graphs_measures_and_metadata_options/) | Semantic Graphs: Defining MEASURE Aggregations, Synonyms & Descriptions in DDL | [`demo.ipynb`](./01_semantic_graphs_measures_and_metadata_options/demo.ipynb) · [`demo.sql`](./01_semantic_graphs_measures_and_metadata_options/demo.sql) |
| **04.2** | [`02_flattening_hierarchies_with_graph_expand_and_agg/`](./02_flattening_hierarchies_with_graph_expand_and_agg/) | Querying Flattened Hierarchies with GRAPH_EXPAND & Grain-Locked AGG() | [`demo.ipynb`](./02_flattening_hierarchies_with_graph_expand_and_agg/demo.ipynb) · [`demo.sql`](./02_flattening_hierarchies_with_graph_expand_and_agg/demo.sql) |
| **04.3** | [`03_interactive_graph_visualization_to_json_and_notebooks/`](./03_interactive_graph_visualization_to_json_and_notebooks/) | Interactive Graph Visualization: TO_JSON(p), BigQuery Studio & %%bigquery --graph | [`demo.ipynb`](./03_interactive_graph_visualization_to_json_and_notebooks/demo.ipynb) · [`demo.sql`](./03_interactive_graph_visualization_to_json_and_notebooks/demo.sql) |
| **04.4** | [`04_enterprise_graph_visualization_integrations/`](./04_enterprise_graph_visualization_integrations/) | Enterprise Graph Visualization & Investigation Integrations (Graphistry, G.V(), GraphXR, Linkurious) | [`demo.ipynb`](./04_enterprise_graph_visualization_integrations/demo.ipynb) · [`demo.sql`](./04_enterprise_graph_visualization_integrations/demo.sql) |
