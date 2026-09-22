# Sub-Module 03.1: Quantified Path Patterns ({m, n}) & Horizontal Group Variable Aggregations

> **Module:** [`03-multi-hop-paths-quantifiers-and-graph-table`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Discover multi-hop money-laundering layering chains using bounded edge quantifiers (`-[e:Transfers]->{1,4}`) and compute horizontal aggregations (`ARRAY_LENGTH(e)`, `SUM(e.amount)`, `AVG(e.fee_cost)`) across group variables.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    A["Account A101"] -->|"t(0): $125k"| B["Account A102"]
    B -->|"t(1): $120k"| C["Account A103"]
    C -->|"t(2): $118k"| D["Account A104"]
    D --> E["Group Variable 'e' = ARRAY of Edges [t[0], t[1], t[2]]<br/>ARRAY_LENGTH(e) = 3 hops — SUM(e.amount) = $363k"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Bounded Quantifiers (`{m, n}` and `{n}`)
- Appending `{1, 3}` to an edge or subpath pattern (`(src:Account)-[e:Transfers]->{1,3}(dst:Account)`) matches paths repeating between 1 and 3 hops.
- Always specify a finite upper bound `n` to prevent unbounded combinatorial expansion.

### 2. Group Variables (`ARRAY` Semantics)
- Any variable `e` declared inside a quantified pattern (`-[e:Transfers]->{1,3}`) automatically becomes a **group variable** outside the pattern, representing an ordered `ARRAY` of the matched edges along that specific path.
- You can apply `ARRAY_LENGTH(e)` for hop count and horizontal aggregations like `SUM(e.amount)` or `MAX(e.fee_cost)` directly in `LET` or `RETURN`!

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Quantified Path Patterns ({m, n}) & Horizontal Group Variable Aggregations`. |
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
| [GQL Reference: Quantified Path Patterns & Group Variables](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-patterns#quantified_path_patterns) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Path Functions (`PATH_LENGTH`, `NODES`, `EDGES`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-gql-functions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
