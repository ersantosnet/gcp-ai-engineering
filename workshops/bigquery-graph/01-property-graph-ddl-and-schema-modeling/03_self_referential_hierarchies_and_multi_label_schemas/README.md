# Sub-Module 01.3: Self-Referential Hierarchies (Single Table as Node & Edge) & Multi-Label Schemas

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 01.3: Self-Referential Hierarchies (Single Table as Node & Edge) & Multi-Label Schemas** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 01.3: Self-Referential Hierarchies (Single Table as Node & Edge) & Multi-Label Schemas**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 01.3: Self-Referential Hierarchies (Single Table as Node & Edge) & Multi-Label Schemas**.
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

Model parent-child hierarchies (such as organizational reporting trees or corporate parent-subsidiary structures) by reusing the same physical BigQuery table as both a `NODE TABLE` and a `NO PROPERTIES` logical `EDGE TABLE`, and query multi-label disjunctions (`|`).

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    T["Physical Table: org_teams<br/>(team_id, parent_dept_id, team_name)"] --> N["NODE TABLE: AS Team<br/>KEY(team_id) LABEL Team<br/>PROPERTIES(team_id, team_name)"]
    T --> E["EDGE TABLE: AS HasTeam<br/>SOURCE KEY(parent_dept_id) REFERENCES Department(dept_id)<br/>DESTINATION KEY(team_id) REFERENCES Team(team_id)<br/>NO PROPERTIES"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Reusing a Single Physical Table as Both Node and Edge
In organizational trees (`employees` with `manager_id`) or division-team hierarchies (`org_teams` with `parent_dept_id`), the relationship foreign key lives directly on the entity table rather than a separate junction table.
BigQuery Graph lets you reference `org_teams` twice in `CREATE PROPERTY GRAPH`:
1. In **`NODE TABLES`** (`AS Team`) exposing its entity attributes `PROPERTIES (team_id, team_name, headcount)`.
2. In **`EDGE TABLES`** (`AS HasTeam`) mapping `SOURCE KEY (parent_dept_id)` to `Department` and `DESTINATION KEY (team_id)` to `Team` with **`NO PROPERTIES`** (a logical/structural edge that avoids duplicate property columns in flattened views).

### 2. Multi-Label Disjunctions (`:Person|Account`)
- GQL supports matching multiple node or edge labels using the disjunction pipe `|` (e.g., `MATCH (entity:Person|Merchant)`).
- Note: Conjunction (`&`) is not used in label expressions; a node matches `LabelA|LabelB` if it carries either label.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Self-Referential Hierarchies (Single Table as Node & Edge) & Multi-Label Schemas`. |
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
| [Property Graph Schema Overview: Shared Labels & Self-Referential Tables](https://docs.cloud.google.com/bigquery/docs/graph-schema-overview) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Pattern Matching: Label OR Expressions (`\|`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-patterns) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
