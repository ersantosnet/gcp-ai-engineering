# Sub-Module 05.1: Semantic Graph Search: Combining Vector Similarity & Full-Text Search with GRAPH_TABLE

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 05.1: Semantic Graph Search: Combining Vector Similarity & Full-Text Search with GRAPH_TABLE** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 05.1: Semantic Graph Search: Combining Vector Similarity & Full-Text Search with GRAPH_TABLE**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 05.1: Semantic Graph Search: Combining Vector Similarity & Full-Text Search with GRAPH_TABLE**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

> **Module:** [`05-graphrag-vector-search-and-lakehouse-graphs`](../README.md)  
> **Theme Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` & `P5: Core User Guides`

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
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Search a Property Graph with Vector & Full-Text Search (`graph-search`)](https://docs.cloud.google.com/bigquery/docs/graph-search) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Integrating `GRAPH_TABLE` with Standard SQL (`graph-sql-queries`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-sql-queries) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
