# Sub-Module 02.3: GQL Element Functions (LABELS, ELEMENT_ID, SAME), Conditionals & FILTER EXISTS Subqueries

> **Module:** [`02-gql-pattern-matching-and-linear-composition`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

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
| [`exercise_and_solution.sql`](./exercise_and_solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation & NotebookLM References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [GQL Reference: Built-In GQL Functions (`LABELS`, `ELEMENT_ID`, `SAME`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-gql-functions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Conditional Expressions (`CASE`, `COALESCE`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-conditional-expressions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Graph Subqueries (`EXISTS`, `ARRAY`, `VALUE`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-subqueries) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
