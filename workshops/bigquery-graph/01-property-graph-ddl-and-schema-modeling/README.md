# Module 01: Property Graph Architecture, DDL & Schema Modeling (`01-property-graph-ddl-and-schema-modeling`)

> **Theme:** BigQuery Docs — P2: Standard SQL, GQL & Query Syntax | BigQuery Docs — P3: REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference (Part 1/2) | BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in BigQuery Studio

## 💡 Why This Matters

Detecting multi-hop relationships—like fraud rings, supply-chain dependencies, or customer knowledge graphs—normally requires complex recursive SQL CTEs or exporting data to a separate graph database. **Module 01: Property Graph Architecture, DDL & Schema Modeling (`01-property-graph-ddl-and-schema-modeling`)** lets you query existing BigQuery tables directly as an ISO-standard Property Graph (`GQL`) with zero data duplication.

## 🎯 Learning Objectives

By completing **Module 01: Property Graph Architecture, DDL & Schema Modeling (`01-property-graph-ddl-and-schema-modeling`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 01: Property Graph Architecture, DDL & Schema Modeling (`01-property-graph-ddl-and-schema-modeling`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to verify ISO GQL queries and inspect simulated graph paths.
- **Live Google Cloud Mode (BigQuery Studio):**
  - A Google Cloud Project with **BigQuery** enabled (`roles/bigquery.dataEditor`, `roles/bigquery.jobUser`).
  - Run [`00_setup_graph_environment.ipynb`](../00_setup_graph_environment.ipynb) once to create the `bq_graph_workshop` dataset and property graphs.

---

## Module Overview

Master the architectural foundations of BigQuery Property Graphs, ISO/IEC 39075:2024 (GQL) & ISO/IEC 9075-16:2023 (SQL/PGQ) standards, `CREATE OR REPLACE PROPERTY GRAPH` DDL (`NODE TABLES`, `EDGE TABLES`, `SOURCE KEY`, `DESTINATION KEY`), PK/FK query optimization, safe alphanumeric aliases, explicit `PROPERTIES(...)` scoping, self-referential hierarchies, and `INFORMATION_SCHEMA.PROPERTY_GRAPHS` governance.

---

## Sub-Modules in This Module

| Sub-Module | Directory | Focus Area | Primary Deliverables |
| :---: | :--- | :--- | :--- |
| **01.1** | [`01_graph_overview_iso_standards_and_architecture/`](./01_graph_overview_iso_standards_and_architecture/) | BigQuery Graph Overview, ISO Standards (GQL & SQL/PGQ) & Spanner Graph Comparison | [`demo.ipynb`](./01_graph_overview_iso_standards_and_architecture/demo.ipynb) · [`demo.sql`](./01_graph_overview_iso_standards_and_architecture/demo.sql) |
| **01.2** | [`02_create_property_graph_ddl_nodes_edges_and_keys/`](./02_create_property_graph_ddl_nodes_edges_and_keys/) | CREATE PROPERTY GRAPH DDL: Nodes, Edges, Keys, Safe Aliases & Scoped Properties | [`demo.ipynb`](./02_create_property_graph_ddl_nodes_edges_and_keys/demo.ipynb) · [`demo.sql`](./02_create_property_graph_ddl_nodes_edges_and_keys/demo.sql) |
| **01.3** | [`03_self_referential_hierarchies_and_multi_label_schemas/`](./03_self_referential_hierarchies_and_multi_label_schemas/) | Self-Referential Hierarchies (Single Table as Node & Edge) & Multi-Label Schemas | [`demo.ipynb`](./03_self_referential_hierarchies_and_multi_label_schemas/demo.ipynb) · [`demo.sql`](./03_self_referential_hierarchies_and_multi_label_schemas/demo.sql) |
| **01.4** | [`04_visual_graph_modeler_and_information_schema_governance/`](./04_visual_graph_modeler_and_information_schema_governance/) | BigQuery Studio Visual Graph Modeler, INFORMATION_SCHEMA & Cloud Audit Logs | [`demo.ipynb`](./04_visual_graph_modeler_and_information_schema_governance/demo.ipynb) · [`demo.sql`](./04_visual_graph_modeler_and_information_schema_governance/demo.sql) |
