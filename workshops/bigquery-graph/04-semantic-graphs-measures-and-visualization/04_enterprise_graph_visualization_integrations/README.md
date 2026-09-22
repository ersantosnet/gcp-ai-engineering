# Sub-Module 04.4: Enterprise Graph Visualization & Investigation Integrations (Graphistry, G.V(), GraphXR, Linkurious)

> **Module:** [`04-semantic-graphs-measures-and-visualization`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Export node-list and edge-list DataFrames from `GRAPH_TABLE` to power GPU-accelerated visual investigation platforms (`Graphistry` + Louie.ai, `G.V()`, `Kineviz GraphXR`, and `Linkurious Enterprise`).

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    BQ["BigQuery GRAPH_TABLE<br/>Node & Edge List Extraction"] --> GR["Graphistry (GPU WebGL + Louie.ai)"]
    BQ --> GV["G.V() Desktop Graph IDE"]
    BQ --> KXR["Kineviz GraphXR (3D Spatial Graph)"]
    BQ --> LK["Linkurious Enterprise (AML Case Investigation)"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Official Third-Party Visualization Integrations (`graph-visualization-integrations`)
- **Graphistry (with Louie.ai):** GPU-accelerated visual graph analytics capable of rendering millions of nodes/edges in Python notebooks (`graphistry.edges(df_edges, 'src_id', 'dst_id').plot()`).
- **G.V():** Native desktop IDE for BigQuery GQL with schema auto-complete and interactive neighborhood expansion.
- **Kineviz GraphXR & Linkurious Enterprise:** Enterprise fraud investigation and compliance alerting platforms that connect directly to BigQuery Property Graphs.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Enterprise Graph Visualization & Investigation Integrations (Graphistry, G.V(), GraphXR, Linkurious)`. |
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
| [Third-Party Graph Visualization Integrations (`graph-visualization-integrations`)](https://docs.cloud.google.com/bigquery/docs/graph-visualization-integrations) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
