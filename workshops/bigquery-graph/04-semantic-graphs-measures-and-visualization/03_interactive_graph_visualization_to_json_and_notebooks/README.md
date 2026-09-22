# Sub-Module 04.3: Interactive Graph Visualization: TO_JSON(p), BigQuery Studio & %%bigquery --graph

> **Module:** [`04-semantic-graphs-measures-and-visualization`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Format GQL query outputs for interactive network visualization in BigQuery Studio and Colab Enterprise notebooks by wrapping nodes, edges, and path variables in `TO_JSON()` with `LIMIT 500` and using the `%%bigquery --graph` magic command.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    A["MATCH p = (src:Person)-[o:Owns]->(a:Account)-[t:Transfers]->(dst:Account)"] --> B["RETURN TO_JSON(p) AS full_path<br/>LIMIT 500"]
    B --> C["BigQuery Studio Graph Viewer &<br/>Colab Enterprise %%bigquery --graph Widget"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Visualization Intent Rule: Wrap Elements & Paths in `TO_JSON()`
- When rendering an interactive network graph in **BigQuery Studio** or a **Colab Enterprise Notebook (`%%bigquery --graph`)**, the UI requires the full element metadata (IDs, labels, source/destination pointers, and properties) serialized as `JSON`.
- Always assign your pattern to a path variable `p` (`MATCH p = ...`) and project `RETURN TO_JSON(p) AS full_path` (or `TO_JSON(src)`, `TO_JSON(e)`, `TO_JSON(dst)`) with **`LIMIT 500`** so the browser graph canvas remains responsive.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Interactive Graph Visualization: TO_JSON(p), BigQuery Studio & %%bigquery --graph`. |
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
| [Visualize Property Graphs in BigQuery Studio & Notebooks (`graph-visualization`)](https://docs.cloud.google.com/bigquery/docs/graph-visualization) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Serializing Graph Elements with `TO_JSON()`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-gql-functions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
