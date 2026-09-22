# Sub-Module 03.3: Search Prefixes (ANY, ANY SHORTEST, ANY CHEAPEST) & Path Extraction Functions

> **Module:** [`03-multi-hop-paths-quantifiers-and-graph-table`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Eliminate redundant paths between endpoint pairs using `ANY`, `ANY SHORTEST`, and `ANY CHEAPEST` (with custom edge `COST` expressions), and inspect routes with `PATH_LENGTH()`, `PATH_FIRST()`, `PATH_LAST()`, `NODES()`, and `EDGES()`.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    A102["Account A102"] -->|"Direct Instant Transfer<br/>1 Hop, Fee = $95"| A104["Account A104"]
    A102 -->|"Via A103 (SWIFT)<br/>2 Hops, Total Fee = $15 + $10 = $25"| A104
    A104 --> S["ANY SHORTEST -> Picks 1-Hop Route (Fee $95)<br/>ANY CHEAPEST -> Picks 2-Hop Route (Fee $25)!"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Why Search Prefixes Matter (`ALL` vs. `ANY SHORTEST` vs. `ANY CHEAPEST`)
Notice in `FinGraph` there are two routes from `A102` to `A104`:
- **Route 1 (Direct):** `A102 -> A104` (`1 hop`, `fee_cost = $95.00`).
- **Route 2 (Via `A103`):** `A102 -> A103 -> A104` (`2 hops`, `fee_cost = $15.00 + $10.00 = $25.00`).
- **`MATCH ANY SHORTEST`** selects **Route 1** (minimum hop count = `1`).
- **`MATCH ANY CHEAPEST`** (weighted by `fee_cost`) selects **Route 2** (minimum total fee = `$25.00`)!

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Search Prefixes (ANY, ANY SHORTEST, ANY CHEAPEST) & Path Extraction Functions`. |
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
| [GQL Reference: Path Search Prefixes (`ANY`, `ANY SHORTEST`, `ANY CHEAPEST`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-patterns#path_search_prefix) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Path Extraction (`PATH_FIRST`, `PATH_LAST`, `PATH_LENGTH`, `NODES`, `EDGES`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-gql-functions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
