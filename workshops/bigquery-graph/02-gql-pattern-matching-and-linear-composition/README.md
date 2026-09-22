# Module 02: Standalone GQL Pattern Matching, Functions & Linear Composition (`02-gql-pattern-matching-and-linear-composition`)

> **NotebookLM Grounding Sources:** BigQuery Documentation Partitions `P2` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`), `P5` (`8cba0931-7d32-44cc-860f-b097c9749084`), and `P3` (`0b2c12b0-128c-46e7-9bf9-ab6234f1bbad`) + **`bigquery-graph` Skill**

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
