# Sub-Module 04.4: Enterprise Graph Visualization & Investigation Integrations (Graphistry, G.V(), GraphXR, Linkurious)

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 04.4: Enterprise Graph Visualization & Investigation Integrations (Graphistry, G.V(), GraphXR, Linkurious)** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 04.4: Enterprise Graph Visualization & Investigation Integrations (Graphistry, G.V(), GraphXR, Linkurious)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 04.4: Enterprise Graph Visualization & Investigation Integrations (Graphistry, G.V(), GraphXR, Linkurious)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

> **Module:** [`04-semantic-graphs-measures-and-visualization`](../README.md)  
> **Theme Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` & `P5: Core User Guides`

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
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Third-Party Graph Visualization Integrations (`graph-visualization-integrations`)](https://docs.cloud.google.com/bigquery/docs/graph-visualization-integrations) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
