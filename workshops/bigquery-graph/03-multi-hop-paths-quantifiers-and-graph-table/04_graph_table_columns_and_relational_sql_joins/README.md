# Sub-Module 03.4: GRAPH_TABLE SQL Integration: Explicit COLUMNS Projections & Correlated Relational Joins

> **Module:** [`03-multi-hop-paths-quantifiers-and-graph-table`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Embed GQL pattern matching inside Standard SQL queries via `FROM GRAPH_TABLE(... COLUMNS(...))` to join graph topology metrics with external relational tables, window functions (`RANK() OVER`), and CTE pipelines.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    G["GRAPH_TABLE(bq_graph_workshop.FinGraph<br/>MATCH (p:Person)-[:Owns]->(a:Account)-[t:Transfers]->(dst:Account)<br/>COLUMNS(p.person_id, p.full_name, a.account_id, t.amount))"] --> J["Standard SQL JOIN & Window Analytics<br/>JOIN bq_graph_workshop.accounts + RANK() OVER (...)"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. When to Use `GRAPH_TABLE` Instead of Standalone GQL
- Use `GRAPH_TABLE` whenever you need to:
  1. Join graph traversal results with non-graph BigQuery tables, BigLake external tables, or `VECTOR_SEARCH` outputs.
  2. Apply Standard SQL analytic window functions (`SUM(...) OVER (PARTITION BY ...)`), `PIVOT`, or `MERGE` DML statements.

### 2. Rules for the `COLUMNS(...)` Clause
- Every expression in `COLUMNS(...)` that is not a bare column reference **must have an explicit `AS alias`** (e.g., `COLUMNS (p.person_id AS person_id, t.amount * 1.0 AS transfer_usd)`).

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `GRAPH_TABLE SQL Integration: Explicit COLUMNS Projections & Correlated Relational Joins`. |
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
| [GQL Reference: `GRAPH_TABLE` Operator in Standard SQL (`graph-sql-queries`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-sql-queries) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
