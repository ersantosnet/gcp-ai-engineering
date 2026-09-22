# Module 01: Property Graph Architecture, DDL & Schema Modeling (`01-property-graph-ddl-and-schema-modeling`)

> **NotebookLM Grounding Sources:** BigQuery Documentation Partitions `P2` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`), `P5` (`8cba0931-7d32-44cc-860f-b097c9749084`), and `P3` (`0b2c12b0-128c-46e7-9bf9-ab6234f1bbad`) + **`bigquery-graph` Skill**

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
