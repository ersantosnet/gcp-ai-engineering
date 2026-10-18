# Sub-Module 03.4: GRAPH_TABLE SQL Integration: Explicit COLUMNS Projections & Correlated Relational Joins

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 03.4: GRAPH_TABLE SQL Integration: Explicit COLUMNS Projections & Correlated Relational Joins** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 03.4: GRAPH_TABLE SQL Integration: Explicit COLUMNS Projections & Correlated Relational Joins**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 03.4: GRAPH_TABLE SQL Integration: Explicit COLUMNS Projections & Correlated Relational Joins**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

> **Module:** [`03-multi-hop-paths-quantifiers-and-graph-table`](../README.md)  
> **Theme Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` & `P5: Core User Guides`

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
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [GQL Reference: `GRAPH_TABLE` Operator in Standard SQL (`graph-sql-queries`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-sql-queries) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
