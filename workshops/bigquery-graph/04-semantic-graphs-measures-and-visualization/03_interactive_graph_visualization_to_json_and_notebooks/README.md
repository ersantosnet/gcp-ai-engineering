# Sub-Module 04.3: Interactive Graph Visualization: TO_JSON(p), BigQuery Studio & %%bigquery --graph

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 04.3: Interactive Graph Visualization: TO_JSON(p), BigQuery Studio & %%bigquery --graph** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 04.3: Interactive Graph Visualization: TO_JSON(p), BigQuery Studio & %%bigquery --graph**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 04.3: Interactive Graph Visualization: TO_JSON(p), BigQuery Studio & %%bigquery --graph**.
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
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Visualize Property Graphs in BigQuery Studio & Notebooks (`graph-visualization`)](https://docs.cloud.google.com/bigquery/docs/graph-visualization) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Serializing Graph Elements with `TO_JSON()`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-gql-functions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
