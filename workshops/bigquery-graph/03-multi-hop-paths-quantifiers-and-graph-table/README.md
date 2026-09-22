# Module 03: Multi-Hop Path Finding, Quantifiers & GRAPH_TABLE SQL Integration (`03-multi-hop-paths-quantifiers-and-graph-table`)

> **NotebookLM Grounding Sources:** BigQuery Documentation Partitions `P2` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`), `P5` (`8cba0931-7d32-44cc-860f-b097c9749084`), and `P3` (`0b2c12b0-128c-46e7-9bf9-ab6234f1bbad`) + **`bigquery-graph` Skill**

## Module Overview

Traverse multi-hop networks using bounded path quantifiers (`{m, n}`), aggregate group variables (`ARRAY_LENGTH(e)`, `SUM(e.amount)`), control circular loops with Path Modes (`WALK`, `TRAIL`, `ACYCLIC`, `IS_SIMPLE`), find optimal routes with Search Prefixes (`ANY SHORTEST`, `ANY CHEAPEST`), and join graph patterns with relational tables via `GRAPH_TABLE`.

---

## Sub-Modules in This Module

| Sub-Module | Directory | Focus Area | Primary Deliverables |
| :---: | :--- | :--- | :--- |
| **03.1** | [`01_quantified_path_patterns_and_group_variables/`](./01_quantified_path_patterns_and_group_variables/) | Quantified Path Patterns ({m, n}) & Horizontal Group Variable Aggregations | [`demo.ipynb`](./01_quantified_path_patterns_and_group_variables/demo.ipynb) · [`demo.sql`](./01_quantified_path_patterns_and_group_variables/demo.sql) |
| **03.2** | [`02_path_modes_walk_trail_simple_and_acyclic/`](./02_path_modes_walk_trail_simple_and_acyclic/) | Path Modes (WALK, TRAIL, ACYCLIC, IS_SIMPLE) & Circular Fraud Ring Detection | [`demo.ipynb`](./02_path_modes_walk_trail_simple_and_acyclic/demo.ipynb) · [`demo.sql`](./02_path_modes_walk_trail_simple_and_acyclic/demo.sql) |
| **03.3** | [`03_search_prefixes_any_shortest_and_any_cheapest/`](./03_search_prefixes_any_shortest_and_any_cheapest/) | Search Prefixes (ANY, ANY SHORTEST, ANY CHEAPEST) & Path Extraction Functions | [`demo.ipynb`](./03_search_prefixes_any_shortest_and_any_cheapest/demo.ipynb) · [`demo.sql`](./03_search_prefixes_any_shortest_and_any_cheapest/demo.sql) |
| **03.4** | [`04_graph_table_columns_and_relational_sql_joins/`](./04_graph_table_columns_and_relational_sql_joins/) | GRAPH_TABLE SQL Integration: Explicit COLUMNS Projections & Correlated Relational Joins | [`demo.ipynb`](./04_graph_table_columns_and_relational_sql_joins/demo.ipynb) · [`demo.sql`](./04_graph_table_columns_and_relational_sql_joins/demo.sql) |
