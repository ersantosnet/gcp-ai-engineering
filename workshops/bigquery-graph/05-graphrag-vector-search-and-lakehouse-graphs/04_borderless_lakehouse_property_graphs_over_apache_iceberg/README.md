# Sub-Module 05.4: Borderless Lakehouse Property Graphs over BigLake Apache Iceberg (`graph-iceberg`)

> **Module:** [`05-graphrag-vector-search-and-lakehouse-graphs`](../README.md)  
> **NotebookLM Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) & `P5: Core User Guides` (`8cba0931-7d32-44cc-860f-b097c9749084`)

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
| [`exercise_and_solution.sql`](./exercise_and_solution.sql) | Guided hands-on graph exercise with `TODO` starter blocks and verified reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Graph Documentation & NotebookLM References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Property Graphs on Apache Iceberg Tables (`graph-iceberg`)](https://docs.cloud.google.com/bigquery/docs/graph-iceberg) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
| [BigLake Managed Tables for Apache Iceberg](https://docs.cloud.google.com/bigquery/docs/iceberg-tables) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` NotebookLM Grounded) |
