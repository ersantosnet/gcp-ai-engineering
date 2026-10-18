# 📋 BigQuery Graph & ISO GQL Reference Cheatsheet (`bigquery-graph`)

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax

---

## 1. ISO GQL vs. SQL/PGQ (`GRAPH_TABLE`) Syntax Matrix

| Pattern | Correct GoogleSQL GQL Syntax | Anti-Pattern (Will Fail in BigQuery) |
| :--- | :--- | :--- |
| **Zero-Copy Property Graph DDL** | `CREATE OR REPLACE PROPERTY GRAPH bq_graph_workshop.FinGraph NODE TABLES (...) EDGE TABLES (...)` | Creating duplicate physical node/edge storage tables when relational tables already exist. |
| **Standalone ISO GQL Query** | `GRAPH bq_graph_workshop.FinGraph MATCH (a:Account)-[t:Transferred]->(b:Account) RETURN a.account_id, b.account_id` | Neo4j Cypher `MATCH (a)-[t]->(b) RETURN a` without a leading `GRAPH <name>` clause. |
| **Existential Subquery Filter** | `FILTER EXISTS { (a)-[:Flagged]->(:Alert) }` | `WHERE EXISTS { ... }` (use `FILTER EXISTS` in BigQuery GQL). |
| **Bounded Multi-Hop Quantifier** | `MATCH p = ANY SHORTEST (a:Account)-[t:Transferred]->{1,4}(b:Account)` | Unbounded `*` quantifiers without an upper hop bound (`{1,4}`). |
| **SQL Integration (`GRAPH_TABLE`)** | `SELECT * FROM GRAPH_TABLE(bq_graph_workshop.FinGraph MATCH ... COLUMNS (...))` | Referencing graph element variables outside `COLUMNS(...)`. |
| **Semantic Graph Rollups** | `GRAPH_EXPAND` + `AGG(...)` over defined `MEASURES` | Recursive SQL `WITH RECURSIVE` CTEs without cycle protection. |
