# Sub-Module 02.2: Linear Statement Composition: LET, FILTER, WITH & Multi-Stage NEXT Pipelines

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 02.2: Linear Statement Composition: LET, FILTER, WITH & Multi-Stage NEXT Pipelines** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 02.2: Linear Statement Composition: LET, FILTER, WITH & Multi-Stage NEXT Pipelines**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 02.2: Linear Statement Composition: LET, FILTER, WITH & Multi-Stage NEXT Pipelines**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

> **Module:** [`02-gql-pattern-matching-and-linear-composition`](../README.md)  
> **Theme Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` & `P5: Core User Guides`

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
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [GQL Reference: Linear Query Statements (`LET`, `FILTER`, `RETURN`, `NEXT`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-query-statements) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Operators (`NEXT`, Set Operators)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-operators) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
