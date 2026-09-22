# Sub-Module 03.2: Path Modes (WALK, TRAIL, ACYCLIC, IS_SIMPLE) & Circular Fraud Ring Detection

> **Module:** [`03-multi-hop-paths-quantifiers-and-graph-table`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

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
| [`exercise_and_solution.sql`](./exercise_and_solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation & NotebookLM References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [GQL Reference: Path Modes (`WALK`, `TRAIL`, `ACYCLIC`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-patterns#path_mode_prefix) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [GQL Reference: `IS_SIMPLE` & `IS_TRAIL` Path Predicates](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/graph-gql-functions) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
