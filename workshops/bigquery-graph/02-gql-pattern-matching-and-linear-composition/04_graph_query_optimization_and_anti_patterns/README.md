# Sub-Module 02.4: Graph Query Optimization & Anti-Patterns: Low-Cardinality Anchors & Directional UNION ALL

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 02.4: Graph Query Optimization & Anti-Patterns: Low-Cardinality Anchors & Directional UNION ALL** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 02.4: Graph Query Optimization & Anti-Patterns: Low-Cardinality Anchors & Directional UNION ALL**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 02.4: Graph Query Optimization & Anti-Patterns: Low-Cardinality Anchors & Directional UNION ALL**.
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
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [BigQuery Graph Query Best Practices (`graph-query-best-practices`)](https://docs.cloud.google.com/bigquery/docs/graph-query-best-practices) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Set Operators (`UNION ALL`, `INTERSECT`, `EXCEPT`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-operators) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
