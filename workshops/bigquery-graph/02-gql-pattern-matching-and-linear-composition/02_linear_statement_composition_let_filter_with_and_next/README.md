# Sub-Module 02.2: Linear Statement Composition: LET, FILTER, WITH & Multi-Stage NEXT Pipelines

> **Module:** [`02-gql-pattern-matching-and-linear-composition`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Build multi-stage analytical pipelines in GQL using `LET` to compute intermediate variables, `FILTER` to prune the working table, `WITH` to scope projections, and `NEXT` to pipe the output of one linear GQL query statement directly into the next.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    S1["Stage 1 (Before NEXT)<br/>MATCH (:Account)-[t:Transfers]->(dst:Account)<br/>RETURN dst, SUM(t.amount) AS inbound_usd, COUNT(*) AS tx_cnt<br/>GROUP BY dst"] --> NEXT["NEXT<br/>(Working Table Pipe)"]
    NEXT --> S2["Stage 2 (After NEXT)<br/>MATCH (dst)<-[:Owns]-(owner:Person)<br/>FILTER inbound_usd >= 100000<br/>RETURN owner.full_name, dst.account_id, inbound_usd, tx_cnt"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Sequential Working-Table Clauses (`LET`, `FILTER`, `WITH`)
- **`LET var = expr`:** Appends a derived variable column to every row of the current working table without altering row cardinality.
- **`FILTER bool_expr`:** Filters rows in the working table based on variables computed in `MATCH`, `LET`, or prior `RETURN` stages.
- **`WITH var1, var2`:** Projects and scopes specific variables forward before sorting or limiting.

### 2. Chaining Multi-Linear Statements with `NEXT`
- The `NEXT` keyword connects multiple linear query statements into a single compound pipeline.
- Whatever columns/elements are projected in `RETURN` at the end of Stage 1 become the **incoming working table** for Stage 2 after `NEXT`!

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Linear Statement Composition: LET, FILTER, WITH & Multi-Stage NEXT Pipelines`. |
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
| [GQL Reference: Linear Query Statements (`LET`, `FILTER`, `RETURN`, `NEXT`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-query-statements) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Operators (`NEXT`, Set Operators)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-operators) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
