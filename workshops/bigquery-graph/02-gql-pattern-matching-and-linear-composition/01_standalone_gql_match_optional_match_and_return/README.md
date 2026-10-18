# Sub-Module 02.1: Standalone GQL: MATCH, OPTIONAL MATCH, Equijoin Patterns & RETURN DISTINCT

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 02.1: Standalone GQL: MATCH, OPTIONAL MATCH, Equijoin Patterns & RETURN DISTINCT** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 02.1: Standalone GQL: MATCH, OPTIONAL MATCH, Equijoin Patterns & RETURN DISTINCT**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 02.1: Standalone GQL: MATCH, OPTIONAL MATCH, Equijoin Patterns & RETURN DISTINCT**.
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
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Query a Property Graph Overview (`graph-query-overview`)](https://docs.cloud.google.com/bigquery/docs/graph-query-overview) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Graph Patterns (`MATCH`, `OPTIONAL MATCH`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-patterns) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Data Types in GQL (`graph-data-types`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-data-types) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
