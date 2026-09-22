# Sub-Module 02.4: Graph Query Optimization & Anti-Patterns: Low-Cardinality Anchors & Directional UNION ALL

> **Module:** [`02-gql-pattern-matching-and-linear-composition`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Optimize BigQuery GQL execution plans by anchoring traversals at low-cardinality filtered nodes, specifying explicit node/edge labels, combining patterns into a single `MATCH` statement, and replacing slow undirected (`-`) traversals with directional `UNION ALL`.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    BAD["Anti-Pattern (Slow):<br/>MATCH (a1:Account {account_id:'A102'})-[t:Transfers]-(a2:Account)"] -.->|"Rewrite to Directional UNION ALL"| GOOD["Optimized Pattern (Fast):<br/>MATCH (a1:Account {account_id:'A102'})-[t:Transfers]->(a2:Account)<br/>UNION ALL<br/>MATCH (a2:Account)-[t:Transfers]->(a1:Account {account_id:'A102'})"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Anchor Traversals on Low-Cardinality Filtered Nodes
- Always begin your `MATCH` pattern with the most selective entity filter (e.g., `MATCH (d:Device {is_emulator: TRUE})<-[:UsesDevice]-(p:Person)-[:Owns]->(a:Account)`) so Dremel prunes the initial working table before joining high-volume transfer edges.

### 2. Always Specify Node and Edge Labels Explicitly
- Omitting labels (`MATCH (a)-[e]->(b)`) forces BigQuery to union and scan **every** node table and **every** edge table in the property graph. Always write `(a:Account)-[t:Transfers]->(b:Account)`.

### 3. Replace Undirected Edges (`-`) with Directional `UNION ALL`
- Because BigQuery edge tables store explicit `SOURCE KEY` and `DESTINATION KEY` references, an undirected pattern `(a1)-[t:Transfers]-(a2)` triggers expensive bidirectional expansion. Rewriting into two explicit directional branches (`->` and `<-`) combined with `UNION ALL` enables direct key-join pushdown.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Graph Query Optimization & Anti-Patterns: Low-Cardinality Anchors & Directional UNION ALL`. |
| [`demo.py`](./demo.py) | Python CLI validator supporting `--dry-run` (offline GQL AST & fixture verification) and `--live --project <PROJECT_ID>`. |
| [`exercise_and_solution.sql`](./exercise_and_solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation & NotebookLM References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [BigQuery Graph Query Best Practices (`graph-query-best-practices`)](https://docs.cloud.google.com/bigquery/docs/graph-query-best-practices) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Set Operators (`UNION ALL`, `INTERSECT`, `EXCEPT`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-operators) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
