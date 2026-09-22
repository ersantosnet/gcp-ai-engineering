# Module 02: Standalone GQL Pattern Matching, Functions & Linear Composition (`02-gql-pattern-matching-and-linear-composition`)

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P3: REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference (Part 1/2) | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Module 02: Standalone GQL Pattern Matching, Functions & Linear Composition (`02-gql-pattern-matching-and-linear-composition`)** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Module 02: Standalone GQL Pattern Matching, Functions & Linear Composition (`02-gql-pattern-matching-and-linear-composition`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 02: Standalone GQL Pattern Matching, Functions & Linear Composition (`02-gql-pattern-matching-and-linear-composition`)**.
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

Write expressive ISO GQL queries using `MATCH`, `OPTIONAL MATCH`, comma-joined equijoin patterns, sequential working-table pipelines (`LET`, `FILTER`, `WITH`, `RETURN`), multi-linear statement chaining with `NEXT`, GQL built-in element functions (`LABELS`, `ELEMENT_ID`, `SAME`), `FILTER EXISTS { GRAPH ... }` subqueries, and performance optimization patterns.

---

## Sub-Modules in This Module

| Sub-Module | Directory | Focus Area | Primary Deliverables |
| :---: | :--- | :--- | :--- |
| **02.1** | [`01_standalone_gql_match_optional_match_and_return/`](./01_standalone_gql_match_optional_match_and_return/) | Standalone GQL: MATCH, OPTIONAL MATCH, Equijoin Patterns & RETURN DISTINCT | [`demo.ipynb`](./01_standalone_gql_match_optional_match_and_return/demo.ipynb) · [`demo.sql`](./01_standalone_gql_match_optional_match_and_return/demo.sql) |
| **02.2** | [`02_linear_statement_composition_let_filter_with_and_next/`](./02_linear_statement_composition_let_filter_with_and_next/) | Linear Statement Composition: LET, FILTER, WITH & Multi-Stage NEXT Pipelines | [`demo.ipynb`](./02_linear_statement_composition_let_filter_with_and_next/demo.ipynb) · [`demo.sql`](./02_linear_statement_composition_let_filter_with_and_next/demo.sql) |
| **02.3** | [`03_gql_functions_operators_subqueries_and_conditionals/`](./03_gql_functions_operators_subqueries_and_conditionals/) | GQL Element Functions (LABELS, ELEMENT_ID, SAME), Conditionals & FILTER EXISTS Subqueries | [`demo.ipynb`](./03_gql_functions_operators_subqueries_and_conditionals/demo.ipynb) · [`demo.sql`](./03_gql_functions_operators_subqueries_and_conditionals/demo.sql) |
| **02.4** | [`04_graph_query_optimization_and_anti_patterns/`](./04_graph_query_optimization_and_anti_patterns/) | Graph Query Optimization & Anti-Patterns: Low-Cardinality Anchors & Directional UNION ALL | [`demo.ipynb`](./04_graph_query_optimization_and_anti_patterns/demo.ipynb) · [`demo.sql`](./04_graph_query_optimization_and_anti_patterns/demo.sql) |
