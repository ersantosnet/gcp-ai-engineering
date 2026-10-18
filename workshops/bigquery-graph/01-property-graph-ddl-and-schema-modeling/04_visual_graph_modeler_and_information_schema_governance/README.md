# Sub-Module 01.4: BigQuery Studio Visual Graph Modeler, INFORMATION_SCHEMA & Cloud Audit Logs

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Sub-Module 01.4: BigQuery Studio Visual Graph Modeler, INFORMATION_SCHEMA & Cloud Audit Logs** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Sub-Module 01.4: BigQuery Studio Visual Graph Modeler, INFORMATION_SCHEMA & Cloud Audit Logs**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 01.4: BigQuery Studio Visual Graph Modeler, INFORMATION_SCHEMA & Cloud Audit Logs**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

> **Module:** [`01-property-graph-ddl-and-schema-modeling`](../README.md)  
> **Theme Sources:** `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` & `P5: Core User Guides`

---

## 1. Executive Summary

Design and publish property graphs visually in BigQuery Studio's no-code Graph Modeler, inspect deployed graph DDLs via `INFORMATION_SCHEMA.PROPERTY_GRAPHS`, and monitor schema lifecycle events in Cloud Audit Logs.

---

## 2. Graph Topology & Execution Architecture

```mermaid
flowchart LR
    A["BigQuery Studio Visual Graph Modeler<br/>(Drag-and-Drop Nodes, Keys & Labels)"] --> B["Publish DDL to Dataset<br/>CREATE OR REPLACE PROPERTY GRAPH"]
    B --> C["Metadata Catalog Inspection<br/>INFORMATION_SCHEMA.PROPERTY_GRAPHS"]
    B --> D["Cloud Audit Logs<br/>PropertyGraphCreation / Change / Deletion"]
```

---

## 3. Technical Deep Dive & Best Practices (`bigquery-graph` Skill)

### 1. BigQuery Studio Visual Graph Modeler (`graph-modeler`)
- Provides an interactive canvas in BigQuery Studio where data architects select source tables, assign primary/foreign keys, configure custom node/edge labels, attach property descriptions/synonyms, and click **Publish** to generate and execute the underlying `CREATE PROPERTY GRAPH` DDL.

### 2. Catalog Governance via `INFORMATION_SCHEMA.PROPERTY_GRAPHS`
- Every property graph in a dataset is registered in `<dataset>.INFORMATION_SCHEMA.PROPERTY_GRAPHS`, exposing `property_graph_catalog`, `property_graph_schema`, `property_graph_name`, and the complete `ddl` creation string for automated CI/CD drift auditing.

### 3. Cloud Audit Logging (`BigQueryAuditMetadata`)
- BigQuery emits structured audit log payloads whenever a property graph is created (`PropertyGraphCreation.Reason`), modified (`PropertyGraphChange.Reason`), or dropped (`PropertyGraphDeletion.Reason`).

---

## 4. Hands-On 5-File Deliverable Bundle

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Unified BigQuery Studio / Colab Enterprise Interactive Notebook (`%%bigquery`, NetworkX/Matplotlib visualization, Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated GoogleSQL / ISO GQL script for `BigQuery Studio Visual Graph Modeler, INFORMATION_SCHEMA & Cloud Audit Logs`. |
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
| [Create a Graph Visually with the Graph Modeler (`graph-modeler`)](https://docs.cloud.google.com/bigquery/docs/graph-modeler) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [Inspect Property Graphs via `INFORMATION_SCHEMA.PROPERTY_GRAPHS`](https://docs.cloud.google.com/bigquery/docs/information-schema-property-graphs) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [Audit Log Reference: `PropertyGraphCreation.Reason`](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.PropertyGraphCreation.Reason) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [Audit Log Reference: `PropertyGraphChange.Reason`](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.PropertyGraphChange.Reason) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
| [Audit Log Reference: `PropertyGraphDeletion.Reason`](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.PropertyGraphDeletion.Reason) | Official BigQuery Graph Documentation (`P2`/`P5`/`P3` Theme Grounded) |
