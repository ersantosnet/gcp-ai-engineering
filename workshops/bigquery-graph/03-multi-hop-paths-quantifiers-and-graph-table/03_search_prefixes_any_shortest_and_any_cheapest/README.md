# Sub-Module 03.3: Search Prefixes (ANY, ANY SHORTEST, ANY CHEAPEST) & Path Extraction Functions

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 03.3: Search Prefixes (ANY, ANY SHORTEST, ANY CHEAPEST) & Path Extraction Functions** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 03.3: Search Prefixes (ANY, ANY SHORTEST, ANY CHEAPEST) & Path Extraction Functions**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 03.3: Search Prefixes (ANY, ANY SHORTEST, ANY CHEAPEST) & Path Extraction Functions**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

> **Module:** [`03-multi-hop-paths-quantifiers-and-graph-table`](../README.md)  
> **Theme Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` & `P5: Core User Guides`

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
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [GQL Reference: Path Search Prefixes (`ANY`, `ANY SHORTEST`, `ANY CHEAPEST`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-patterns#path_search_prefix) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: Path Extraction (`PATH_FIRST`, `PATH_LAST`, `PATH_LENGTH`, `NODES`, `EDGES`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-gql-functions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
