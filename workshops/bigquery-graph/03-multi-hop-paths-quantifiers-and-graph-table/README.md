# Module 03: Multi-Hop Path Finding, Quantifiers & GRAPH_TABLE SQL Integration (`03-multi-hop-paths-quantifiers-and-graph-table`)

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P3: REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference (Part 1/2) | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Module 03: Multi-Hop Path Finding, Quantifiers & GRAPH_TABLE SQL Integration (`03-multi-hop-paths-quantifiers-and-graph-table`)** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Module 03: Multi-Hop Path Finding, Quantifiers & GRAPH_TABLE SQL Integration (`03-multi-hop-paths-quantifiers-and-graph-table`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 03: Multi-Hop Path Finding, Quantifiers & GRAPH_TABLE SQL Integration (`03-multi-hop-paths-quantifiers-and-graph-table`)**.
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

Traverse multi-hop networks using bounded path quantifiers (`{m, n}`), aggregate group variables (`ARRAY_LENGTH(e)`, `SUM(e.amount)`), control circular loops with Path Modes (`WALK`, `TRAIL`, `ACYCLIC`, `IS_SIMPLE`), find optimal routes with Search Prefixes (`ANY SHORTEST`, `ANY CHEAPEST`), and join graph patterns with relational tables via `GRAPH_TABLE`.

---

## Sub-Modules in This Module

| Sub-Module | Directory | Focus Area | Primary Deliverables |
| :---: | :--- | :--- | :--- |
| **03.1** | [`01_quantified_path_patterns_and_group_variables/`](./01_quantified_path_patterns_and_group_variables/) | Quantified Path Patterns ({m, n}) & Horizontal Group Variable Aggregations | [`demo.ipynb`](./01_quantified_path_patterns_and_group_variables/demo.ipynb) · [`demo.sql`](./01_quantified_path_patterns_and_group_variables/demo.sql) |
| **03.2** | [`02_path_modes_walk_trail_simple_and_acyclic/`](./02_path_modes_walk_trail_simple_and_acyclic/) | Path Modes (WALK, TRAIL, ACYCLIC, IS_SIMPLE) & Circular Fraud Ring Detection | [`demo.ipynb`](./02_path_modes_walk_trail_simple_and_acyclic/demo.ipynb) · [`demo.sql`](./02_path_modes_walk_trail_simple_and_acyclic/demo.sql) |
| **03.3** | [`03_search_prefixes_any_shortest_and_any_cheapest/`](./03_search_prefixes_any_shortest_and_any_cheapest/) | Search Prefixes (ANY, ANY SHORTEST, ANY CHEAPEST) & Path Extraction Functions | [`demo.ipynb`](./03_search_prefixes_any_shortest_and_any_cheapest/demo.ipynb) · [`demo.sql`](./03_search_prefixes_any_shortest_and_any_cheapest/demo.sql) |
| **03.4** | [`04_graph_table_columns_and_relational_sql_joins/`](./04_graph_table_columns_and_relational_sql_joins/) | GRAPH_TABLE SQL Integration: Explicit COLUMNS Projections & Correlated Relational Joins | [`demo.ipynb`](./04_graph_table_columns_and_relational_sql_joins/demo.ipynb) · [`demo.sql`](./04_graph_table_columns_and_relational_sql_joins/demo.sql) |
