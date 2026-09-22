# Sub-Module 05.1: Semantic Graph Search: Combining Vector Similarity & Full-Text Search with GRAPH_TABLE

> **Module:** [`05-graphrag-vector-search-and-lakehouse-graphs`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

---

## 1. Executive Summary

Combine semantic vector similarity (`ML.DISTANCE` / `VECTOR_SEARCH`) on node embeddings with `GRAPH_TABLE` k-hop structural traversals (`graph-search`) to discover suppliers and counterparties connected to conceptually similar products.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    Q["Query Vector<br/>[0.87, 0.14, -0.03, 0.42]<br/>('Liquid Nitrogen Cryogenic Valve')"] --> VS["Vector Similarity Seed Lookup<br/>products_catalog_graph (Top-K Seed Nodes)"]
    VS --> GT["JOIN GRAPH_TABLE(bq_graph_workshop.CommerceGraph)<br/>MATCH (p:Product)-[:SuppliedBy]->(s:Supplier)"]
    GT --> OUT["Ranked Semantic + Topological Result<br/>(Matched Products + Certified Suppliers & Lead Times)"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Why Vector Search Alone Is Not Enough (`graph-search`)
- Standard Vector Search (`VECTOR_SEARCH`) retrieves isolated chunks or product rows based on text similarity (`Cryo-Shield Thermal Valve`), but cannot answer relational questions like *"Which ISO-certified European suppliers manufacture components compatible with cryogenic valves and also supply other products with <14 day lead times?"*
- Combining **Vector Similarity Seed Retrieval** with **`GRAPH_TABLE` Multi-Hop Expansion** anchors the graph traversal on semantically matched seed nodes and expands outward along explicit supply-chain edges!

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Semantic Graph Search: Combining Vector Similarity & Full-Text Search with GRAPH_TABLE`. |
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
| [Search a Property Graph with Vector & Full-Text Search (`graph-search`)](https://docs.cloud.google.com/bigquery/docs/graph-search) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: Integrating `GRAPH_TABLE` with Standard SQL (`graph-sql-queries`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-sql-queries) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
