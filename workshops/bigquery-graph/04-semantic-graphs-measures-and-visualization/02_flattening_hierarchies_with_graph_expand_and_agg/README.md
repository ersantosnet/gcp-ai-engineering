# Sub-Module 04.2: Querying Flattened Hierarchies with GRAPH_EXPAND & Grain-Locked AGG()

> **Module:** [`04-semantic-graphs-measures-and-visualization`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Flatten tree-structured Semantic Graphs into a virtual One-Big-Table view using `FROM GRAPH_EXPAND('project.dataset.graph')` and evaluate grain-locked measures with `AGG(measure_col)` without 1:N fan-out overcounting.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    A["Tree-Structured Semantic Graph<br/>bq_graph_workshop.OrgHierarchyGraph"] --> B["FROM GRAPH_EXPAND('bq_graph_workshop.OrgHierarchyGraph')<br/>(Virtual Flattened View)"]
    B --> C["SELECT Department_dept_name,<br/>AGG(Department_total_division_budget_usd),<br/>AGG(Team_total_team_cloud_spend_usd)<br/>GROUP BY Department_dept_name"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Critical Rules for `GRAPH_EXPAND` and `AGG()`
1. **Never Query the Graph Directly as a Table:** Always wrap the graph identifier string inside `FROM GRAPH_EXPAND("project.dataset.graph")`.
2. **Always Wrap Measure Columns in `AGG()`:** Selecting `Department_total_division_budget_usd` directly without `AGG(...)` throws `Returning expressions of type MEASURE is not allowed`.
3. **Never Run Bare `SELECT *` Over Measures:** Because `SELECT *` tries to project raw `MEASURE` columns without `AGG()`, always specify explicit non-measure dimensions and `AGG(measure_col)` projections.
4. **Tree Topology Requirement:** `GRAPH_EXPAND` requires the graph schema to form a directed **Tree** (no cycles, self-loops, or diamonds).

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Querying Flattened Hierarchies with GRAPH_EXPAND & Grain-Locked AGG()`. |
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
| [Query Semantic Graphs with `GRAPH_EXPAND` & `AGG()` (`graph-measures`)](https://docs.cloud.google.com/bigquery/docs/graph-measures) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
