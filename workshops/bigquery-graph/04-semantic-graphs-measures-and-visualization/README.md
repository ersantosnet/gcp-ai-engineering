# Module 04: Semantic Graphs, Measures (GRAPH_EXPAND) & Graph Visualization (`04-semantic-graphs-measures-and-visualization`)

> **NotebookLM Grounding Sources:** BigQuery Documentation Partitions `P2` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`), `P5` (`8cba0931-7d32-44cc-860f-b097c9749084`), and `P3` (`0b2c12b0-128c-46e7-9bf9-ab6234f1bbad`) + **`bigquery-graph` Skill**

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
