# Sub-Module 03.2: Path Modes (WALK, TRAIL, ACYCLIC, IS_SIMPLE) & Circular Fraud Ring Detection

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 03.2: Path Modes (WALK, TRAIL, ACYCLIC, IS_SIMPLE) & Circular Fraud Ring Detection** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 03.2: Path Modes (WALK, TRAIL, ACYCLIC, IS_SIMPLE) & Circular Fraud Ring Detection**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 03.2: Path Modes (WALK, TRAIL, ACYCLIC, IS_SIMPLE) & Circular Fraud Ring Detection**.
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

Control how BigQuery GQL handles repeating edges and nodes during multi-hop traversals using `WALK`, `TRAIL`, `ACYCLIC`, and `IS_SIMPLE(p)`, and detect circular money-laundering round-trip rings (`A101 -> A102 -> A103 -> A104 -> A101`).

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    A101["Account A101"] -->|"TX1001: $125k"| A102["Account A102"]
    A102 -->|"TX1002: $120k"| A103["Account A103"]
    A103 -->|"TX1003: $118k"| A104["Account A104"]
    A104 -->|"TX1004: $115k<br/>Circular Round-Trip!"| A101
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. The Four Path Modes in ISO GQL
| Path Mode | Duplicate Edges Allowed? | Duplicate Nodes Allowed? | Best Use Case |
| :--- | :---: | :---: | :--- |
| **`WALK`** *(Default)* | Yes | Yes | Raw unconstrained walks (always pair with `{m, n}` bounds). |
| **`TRAIL`** | **No** | Yes (endpoints can close a loop!) | **Circular AML Round-Trip Detection** (`src = dst` with no repeated transfer edge). |
| **`ACYCLIC`** | No | **No** | Strictly forward supply-chain or lineage DAG traversals where no node may ever repeat. |
| **`IS_SIMPLE(p)`** | No | Only start & end node may match | Verifying a simple cycle or simple path without interior node loops. |

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Path Modes (WALK, TRAIL, ACYCLIC, IS_SIMPLE) & Circular Fraud Ring Detection`. |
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
| [GQL Reference: Path Modes (`WALK`, `TRAIL`, `ACYCLIC`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-patterns#path_mode_prefix) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [GQL Reference: `IS_SIMPLE` & `IS_TRAIL` Path Predicates](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-gql-functions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
