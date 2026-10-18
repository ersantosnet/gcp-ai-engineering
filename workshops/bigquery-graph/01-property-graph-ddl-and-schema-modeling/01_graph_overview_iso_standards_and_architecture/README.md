# Sub-Module 01.1: BigQuery Graph Overview, ISO Standards (GQL & SQL/PGQ) & Spanner Graph Comparison

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 01.1: BigQuery Graph Overview, ISO Standards (GQL & SQL/PGQ) & Spanner Graph Comparison** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 01.1: BigQuery Graph Overview, ISO Standards (GQL & SQL/PGQ) & Spanner Graph Comparison**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 01.1: BigQuery Graph Overview, ISO Standards (GQL & SQL/PGQ) & Spanner Graph Comparison**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

> **Module:** [`01-property-graph-ddl-and-schema-modeling`](../README.md)  
> **Theme Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` & `P5: Core User Guides`

---

## 1. Executive Summary

Understand how BigQuery Graph models connected topologies as zero-copy logical views over existing BigQuery tables, implements ISO/IEC 39075:2024 (GQL) and ISO/IEC 9075-16:2023 (SQL/PGQ), and compares to Spanner Graph (OLTP point lookups vs. petabyte-scale OLAP graph analytics).

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    T["BigQuery Relational Tables<br/>persons, accounts, account_transfers"] --> PG["Zero-Copy Logical Graph View<br/>CREATE PROPERTY GRAPH bq_graph_workshop.FinGraph"]
    PG --> GQL["Standalone ISO GQL<br/>GRAPH bq_graph_workshop.FinGraph MATCH ... RETURN"]
    PG --> SQLPGQ["ISO SQL/PGQ Operator<br/>FROM GRAPH_TABLE(bq_graph_workshop.FinGraph ...)"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Zero-Copy Logical Graph Views over Relational Tables
- Creating a Property Graph in BigQuery (`CREATE PROPERTY GRAPH`) does **not** duplicate or move table storage. Instead, it creates a zero-copy metadata layer mapping existing tables/views to **Nodes** and **Edges**.
- Any DML (`INSERT`, `UPDATE`, `DELETE`, `MERGE`) or streaming write on the underlying BigQuery tables is **immediately visible** to subsequent GQL queries.

### 2. Dual ISO Standard Conformance (`SQL/PGQ` & `ISO GQL`)
- **ISO/IEC 9075-16:2023 (`SQL/PGQ`):** Embeds graph pattern matching inside Standard SQL via the `GRAPH_TABLE` table-valued operator (`G900`, `G924`, `G925`).
- **ISO/IEC 39075:2024 (`GQL`):** Standalone linear composable graph query language (`GRAPH <graph_name> MATCH ... LET ... FILTER ... NEXT ... RETURN`).
- **Critical Rule:** BigQuery exclusively implements **GoogleSQL GQL**. Never use Neo4j Cypher syntax (`MATCH (n) RETURN n` without `GRAPH` or `GRAPH_TABLE`).

### 3. BigQuery Graph (OLAP) vs. Spanner Graph (OLTP)
- **BigQuery Graph:** Built for global whole-graph scanning, multi-hop aggregations across hundreds of millions of edges, `GRAPH_EXPAND` BI reporting, and **GraphRAG** (`VECTOR_SEARCH` + `AI.GENERATE`).
- **Spanner Graph:** Built for sub-10ms transactional OLTP point lookups and local neighborhood serving. Both share identical GoogleSQL DDL and GQL syntax.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `BigQuery Graph Overview, ISO Standards (GQL & SQL/PGQ) & Spanner Graph Comparison`. |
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
| [BigQuery Graph Overview](https://docs.cloud.google.com/bigquery/docs/graph-overview) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [BigQuery Graph Conformance to ISO Standards (SQL/PGQ & GQL)](https://docs.cloud.google.com/bigquery/docs/graph-iso-standards) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [Compare BigQuery Graph and Spanner Graph](https://docs.cloud.google.com/bigquery/docs/graph-compare) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Introduction to Graph Query Language](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-intro) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
