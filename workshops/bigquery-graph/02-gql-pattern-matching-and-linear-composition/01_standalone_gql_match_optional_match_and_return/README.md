# Sub-Module 02.1: Standalone GQL: MATCH, OPTIONAL MATCH, Equijoin Patterns & RETURN DISTINCT

> **Module:** [`02-gql-pattern-matching-and-linear-composition`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Construct standalone GQL queries using `GRAPH <project>.<dataset>.<graph>`, filter node and edge patterns via property maps `{risk_tier: 'High'}` or `WHERE` clauses, preserve unmatched left entities with `OPTIONAL MATCH`, and perform multi-branch equijoins.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    A["MATCH (p:Person)-[:Owns]->(a:Account)"] --> B["OPTIONAL MATCH (a)-[pm:PaidMerchant]->(m:Merchant)"]
    B --> C["RETURN DISTINCT p.full_name, a.account_id, COALESCE(m.merchant_name, 'No Merchant Payments')"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Standalone GQL (`GRAPH` + `RETURN`) vs. `GRAPH_TABLE`
- Whenever you are writing pure graph queries without relational table joins, use standalone GQL starting with `GRAPH <project>.<dataset>.<graph>` and ending with `RETURN`.

### 2. `MATCH` vs. `OPTIONAL MATCH`
- `MATCH` acts like an inner topological join: if a `Person` owns an `Account` that has never paid a `Merchant`, matching `(p)-[:Owns]->(a)-[:PaidMerchant]->(m)` drops that `Account`.
- `OPTIONAL MATCH` acts like a `LEFT OUTER JOIN` in SQL: if the optional pattern has no match, variables bound exclusively inside `OPTIONAL MATCH` (`m`) evaluate to `NULL` while preserving the upstream working table row!

### 3. Comma-Separated Patterns & Automatic Equijoins
- Separating two patterns with a comma (`MATCH (p:Person)-[:Owns]->(a:Account), (p)-[:UsesDevice]->(d:Device)`) performs an **automatic equijoin** on the shared variable `p`.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Standalone GQL: MATCH, OPTIONAL MATCH, Equijoin Patterns & RETURN DISTINCT`. |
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
| [Query a Property Graph Overview (`graph-query-overview`)](https://docs.cloud.google.com/bigquery/docs/graph-query-overview) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Graph Patterns (`MATCH`, `OPTIONAL MATCH`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-patterns) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Data Types in GQL (`graph-data-types`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-data-types) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
