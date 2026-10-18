# Sub-Module 02.3: GQL Element Functions (LABELS, ELEMENT_ID, SAME), Conditionals & FILTER EXISTS Subqueries

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 02.3: GQL Element Functions (LABELS, ELEMENT_ID, SAME), Conditionals & FILTER EXISTS Subqueries** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 02.3: GQL Element Functions (LABELS, ELEMENT_ID, SAME), Conditionals & FILTER EXISTS Subqueries**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 02.3: GQL Element Functions (LABELS, ELEMENT_ID, SAME), Conditionals & FILTER EXISTS Subqueries**.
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

Inspect runtime graph elements using `LABELS()`, `ELEMENT_ID()`, `SAME()`, `SOURCE_NODE_ID()`, and `DESTINATION_NODE_ID()`, author conditional `CASE` expressions, and follow the mandatory BigQuery GQL subquery rules (`FILTER EXISTS { GRAPH ... }`).

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart TD
    A["Outer Query: GRAPH bq_graph_workshop.FinGraph<br/>MATCH (p:Person)-[:Owns]->(a:Account)"] --> B["Mandatory FILTER Clause (NOT WHERE!)<br/>FILTER EXISTS { ... }"]
    B --> C["Mandatory Inner Graph Re-Declaration!<br/>GRAPH bq_graph_workshop.FinGraph<br/>MATCH (p)-[:UsesDevice]->(d:Device {is_emulator: TRUE})<br/>RETURN 1"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Native GQL Element Functions & Predicates
- **`LABELS(element)`:** Returns `ARRAY<STRING>` of labels bound to a node or edge.
- **`ELEMENT_ID(element)`:** Returns the internal `STRING` identifier of a node or edge.
- **`SAME(elem1, elem2)`:** Boolean predicate returning `TRUE` if `elem1` and `elem2` refer to the exact same graph element (`WHERE NOT SAME(a, b)`).
- **`SOURCE_NODE_ID(edge)` / `DESTINATION_NODE_ID(edge)`:** Extracts endpoint element IDs from an edge variable.

### 2. Critical Subquery Rules in BigQuery GQL (`FILTER EXISTS { GRAPH ... }`)
1. **Always Re-Declare the Graph Name Inside `{}`:** Every `EXISTS { ... }`, `ARRAY { ... }`, or `VALUE { ... }` subquery block **must** begin with `GRAPH <project>.<dataset>.<graph>`.
2. **Use `FILTER` Instead of `WHERE` for `EXISTS` / `IN` Subqueries:** Placing `EXISTS { ... }` inside a `WHERE` clause throws a query-planner decorrelation error in BigQuery GQL. Always write `FILTER EXISTS { GRAPH ... }`.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `GQL Element Functions (LABELS, ELEMENT_ID, SAME), Conditionals & FILTER EXISTS Subqueries`. |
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
| [GQL Reference: Built-In GQL Functions (`LABELS`, `ELEMENT_ID`, `SAME`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-gql-functions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Conditional Expressions (`CASE`, `COALESCE`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-conditional-expressions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Graph Subqueries (`EXISTS`, `ARRAY`, `VALUE`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-subqueries) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
