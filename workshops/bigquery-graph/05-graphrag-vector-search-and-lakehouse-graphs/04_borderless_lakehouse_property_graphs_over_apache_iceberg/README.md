# Sub-Module 05.4: Borderless Lakehouse Property Graphs over BigLake Apache Iceberg (`graph-iceberg`)

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 05.4: Borderless Lakehouse Property Graphs over BigLake Apache Iceberg (`graph-iceberg`)** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 05.4: Borderless Lakehouse Property Graphs over BigLake Apache Iceberg (`graph-iceberg`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 05.4: Borderless Lakehouse Property Graphs over BigLake Apache Iceberg (`graph-iceberg`)**.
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

Build zero-ETL `CREATE PROPERTY GRAPH` topologies that span native BigQuery tables and open-format **BigLake Apache Iceberg / Parquet** tables stored on Cloud Storage (`graph-iceberg`) without copying or moving lakehouse files.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    GCS["Cloud Storage Lakehouse<br/>BigLake Apache Iceberg / Parquet Tables"] --> PG["Zero-ETL Federated Property Graph<br/>CREATE PROPERTY GRAPH bq_graph_workshop.LakehouseGraph"]
    BQ["Native BigQuery Tables<br/>persons, accounts"] --> PG
    PG --> GQL["Unified ISO GQL Queries Across Native + Iceberg Storage"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. Zero-ETL Property Graphs over Apache Iceberg (`graph-iceberg`)
- Enterprise data often spans native BigQuery tables and open lakehouse tables (**BigLake Managed Apache Iceberg** or external Iceberg REST catalogs on GCS/S3).
- BigQuery Graph allows `NODE TABLES` and `EDGE TABLES` inside `CREATE PROPERTY GRAPH` to reference **BigLake Apache Iceberg tables** directly alongside native BigQuery tables!
- Queries written in ISO GQL (`GRAPH` or `GRAPH_TABLE`) automatically push predicate filters down into the Iceberg metadata manifest and Parquet row-groups via the BigLake connection.

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `Borderless Lakehouse Property Graphs over BigLake Apache Iceberg (`graph-iceberg`)`. |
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
| [Property Graphs on Apache Iceberg Tables (`graph-iceberg`)](https://docs.cloud.google.com/bigquery/docs/graph-iceberg) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [BigLake Managed Tables for Apache Iceberg](https://docs.cloud.google.com/bigquery/docs/iceberg-tables) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
