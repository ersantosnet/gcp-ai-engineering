# Sub-Module 01.3: Self-Referential Hierarchies (Single Table as Node & Edge) & Multi-Label Schemas

> **Module:** [`01-property-graph-ddl-and-schema-modeling`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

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
| [`exercise_and_solution.sql`](./exercise_and_solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation & NotebookLM References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Property Graph Schema Overview: Shared Labels & Self-Referential Tables](https://docs.cloud.google.com/bigquery/docs/graph-schema-overview) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Pattern Matching: Label OR Expressions (`\|`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-patterns) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
