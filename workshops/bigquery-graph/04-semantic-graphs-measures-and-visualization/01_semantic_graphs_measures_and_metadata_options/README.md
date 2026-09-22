# Sub-Module 04.1: Semantic Graphs: Defining MEASURE Aggregations, Synonyms & Descriptions in DDL

> **Module:** [`04-semantic-graphs-measures-and-visualization`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Enrich Property Graphs into Semantic Graphs by declaring grain-locked `MEASURE(SUM(col)) AS alias` aggregations alongside their mandatory underlying dimension properties and attaching `OPTIONS(description = ..., synonyms = [...])` for AI/BI discovery.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart TD
    A["Parent Node: Department<br/>allocated_budget_usd = $5,000,000<br/>MEASURE(SUM(allocated_budget_usd)) AS total_division_budget_usd"] -->|"HasTeam (1:3 Fan-Out)"| B["3 Child Teams<br/>TEAM_GRAPH ($420k)<br/>TEAM_RAG ($680k)<br/>TEAM_MLOPS ($310k)"]
    B --> C["Naive SQL SUM(allocated_budget_usd) = $15,000,000 (3x Overcounted!)<br/>Semantic Graph AGG(Department_total_division_budget_usd) = $5,000,000 (Exact!)"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Why Semantic Measures Exist: Preventing Join Fan-Out Overcounting
When a `Department` (`allocated_budget_usd = $5M`) is joined to its `3` child `Team` rows, a standard SQL `SUM(allocated_budget_usd)` multiplies the parent budget by 3 (`$15M`!).
Declaring `MEASURE(SUM(allocated_budget_usd)) AS total_division_budget_usd` on the `Department` node table anchors the aggregation grain to `KEY (dept_id)` so `AGG()` always returns the true `$5,000,000` regardless of child fan-out!

### 2. Mandatory Dimension Property Rule for `MEASURE`
Every source column referenced inside `MEASURE(AGG_FUNC(col))` **must also be explicitly listed as a standard dimension property** inside the exact same `PROPERTIES(...)` block:
```sql
PROPERTIES (
  allocated_budget_usd, -- Mandatory underlying dimension property!
  MEASURE(SUM(allocated_budget_usd)) AS total_division_budget_usd
)
```

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Semantic Graphs: Defining MEASURE Aggregations, Synonyms & Descriptions in DDL`. |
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
| [Work with Semantic Measures in BigQuery Graph (`graph-measures`)](https://docs.cloud.google.com/bigquery/docs/graph-measures) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [CREATE PROPERTY GRAPH: `MEASURE` & `OPTIONS` Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-schema-statements) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
