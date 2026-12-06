# Google Cloud Lakehouse Architecture — Blueprint & ADR Hub

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop README](../README.md) | [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures Hub](../lectures/README.md) | [Cheatsheets Hub](../cheatsheets/README.md) | [Slides Hub](../slides/README.md) | [Official References](../references/README.md)

This directory holds the master workshop reference blueprint (`00`) and ten module Architecture Decision Records (`01`–`10`) for [`workshops/gcp-lakehouse-architecture/`](../README.md). Each ADR documents the production engineering problem, architectural decision, rejected alternatives, Mermaid system topology, 7-dimension Physical vs. Logical vs. Copy-on-Write vs. Hybrid placement, capacity limits, IAM and VPC Service Controls invariants, and natural links to official Google Cloud documentation.

## Blueprint and ADR Directory

Blueprint `00` and all ten module ADRs (`01`–`10`) are linked below alongside their companion module and lecture chapter:

| Document | Module Scope | Core Architectural Decision | Companion Lecture |
| :--- | :--- | :--- | :--- |
| [Blueprint 00 — Gold Standard Workshop Blueprint](./00_gold_standard_workshop_blueprint.md) | Workshop-Wide (`00`–`10`) | Three-layer topology, dual-location strategy (`us-central1` writable + `US` read-only public datasets), 7-dimension spine, JVM-free `lakehouse_lab/`, Org-Policy Terraform, `fcntl.flock` ledger, and Studio (`127.0.0.1:8092`) | [Lectures Hub](../lectures/README.md) |
| [`01_storage_formats_gcs_physics_and_dual_location_adr.md`](./01_storage_formats_gcs_physics_and_dual_location_adr.md) | [`Module 01`](../01_lakehouse_foundations_and_storage_physics/README.md) | Five Lakehouse archetypes, regional Iceberg REST endpoints, GCS HNS / Managed Folders / Rapid Cache / WORM, Capacitor `LOGICAL` vs. `PHYSICAL`, Iceberg v3 `.puffin` deletion vectors, `table-options`, `table-rules`, and `US` public vs. `us-central1` writable placement | [Lecture 01](../lectures/01_lakehouse_foundations_and_storage_physics.md) |
| [`02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md`](./02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md) | [`Module 02`](../02_resource_hierarchy_iam_finops_and_zero_trust/README.md) | Compute-vs.-Storage project split, Shared VPC / PSC / SWP, UAP, IAM Agent Identity (SPIFFE/3LO/PAB), CAA (`mTLS`/`DPoP`), IAP for Agents, Credential Vending, VPC-SC Dry-Run, KMS Autokey / EKM, Secret Manager backup drift, SecOps Log Analytics, `FOCUS` FinOps, and Managed DR | [Lecture 02](../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md) |
| [`03_four_way_medallion_clean_rooms_and_data_products_adr.md`](./03_four_way_medallion_clean_rooms_and_data_products_adr.md) | [`Module 03`](../03_medallion_architecture_physical_logical_and_hybrid/README.md) | Physical WORM Bronze vs. CoW clones/WAP vs. Logical domains/aspects/Authorized Datasets (`2,500`-ACL cap) vs. Hybrid certified `DataProducts`, `ApprovalWorkflowService` `changeRequests`, Differential Privacy Clean Rooms, and Confidential Space | [Lecture 03](../lectures/03_medallion_architecture_physical_logical_and_hybrid.md) |
| [`04_knowledge_catalog_openlineage_and_sdp_adr.md`](./04_knowledge_catalog_openlineage_and_sdp_adr.md) | [`Module 04`](../04_knowledge_catalog_governance_quality_and_lineage/README.md) | Automated discovery, Glossaries, `DataDocumentationSpec`, `schema-join` links, Metadata Change Feeds, `UnstructuredDataProfileSpec` (`GraphProfile`), Auto-DQ, OpenLineage, 3 Remote MCPs, fail-closed FQN guard, SDP multi-cloud discovery, and `DataPolicy` v2 | [Lecture 04](../lectures/04_knowledge_catalog_governance_quality_and_lineage.md) |
| [`05_multi_engine_streaming_cdc_and_serving_adr.md`](./05_multi_engine_streaming_cdc_and_serving_adr.md) | [`Module 05`](../05_multi_engine_processing_streaming_and_serving/README.md) | Managed Spark + Lightning Engine, Cloud Run Jobs micro-ETL, Flink/Trino concurrency, Pub/Sub BQ->Iceberg + SMTs + Import Topics, Managed Kafka Connect, Dataflow `Managed.ICEBERG` + Beam YAML tuning, Datastream `blmtConfig`, Zero-ETL, and MV Replicas | [Lecture 05](../lectures/05_multi_engine_processing_streaming_and_serving.md) |
| [`06_orchestration_eventarc_and_keyless_cicd_adr.md`](./06_orchestration_eventarc_and_keyless_cicd_adr.md) | [`Module 06`](../06_orchestration_composer_pipelines_and_cicd/README.md) | Dataform 3.0 (`defaultIcebergConfig` + blocking assertions), BQ Studio Native Pipelines, Cloud Composer 3 (Airflow 2.11 / 3 + Remote MCP), Orchestration Pipelines YAML, Eventarc + Cloud Workflows recursion prevention, and keyless Cloud Build WIF / SLSA Level 3 | [Lecture 06](../lectures/06_orchestration_composer_pipelines_and_cicd.md) |
| [`07_borderless_cross_cloud_federation_and_sap_bdc_adr.md`](./07_borderless_cross_cloud_federation_and_sap_bdc_adr.md) | [`Module 07`](../07_borderless_cross_cloud_lakehouse_federation/README.md) | BigQuery Cross-Cloud Connections (GA), Lakehouse Federated Catalogs, Cross-Cloud MV Replicas, Cross-Cloud Interconnect, AWS Glue/S3, bidirectional Databricks Unity Catalog, Snowflake Horizon / Polaris, Fabric OneLake, SAP BDC zero-copy publish (WIF), Workday, and Salesforce Data 360 | [Lecture 07](../lectures/07_borderless_cross_cloud_lakehouse_federation.md) |
| [`08_zero_downtime_cdc_migration_and_cutover_adr.md`](./08_zero_downtime_cdc_migration_and_cutover_adr.md) | [`Module 08`](../08_lakehouse_migration_and_zero_downtime_cutover/README.md) | SQL Translator and parity gates, Dataflow `ICEBERG_CDC` and `DELTA_LAKE_CDC` (GCS-staging contract), `IcebergAddFiles`, `register-table`, Lakehouse Hive Catalog Endpoint, Storage Transfer Service, BigQuery DTS, and egress break-even cutover | [Lecture 08](../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) |
| [`09_unified_semantic_layer_conversational_bi_and_ge_adr.md`](./09_unified_semantic_layer_conversational_bi_and_ge_adr.md) | [`Module 09`](../09_semantic_layer_conversational_bi_and_gemini_enterprise/README.md) | Unified LookML + dbt MetricFlow + Knowledge Studio `Context Sets`, `geminidataanalytics.googleapis.com` Conversational Analytics over `P.C.N.T`, Looker Agentic Workflows, Gemini Enterprise Federated Query Mode, and Studio Prep / Canvas / Connected Sheets | [Lecture 09](../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md) |
| [`10_lakehouse_mlops_agentops_aiops_and_studio_adr.md`](./10_lakehouse_mlops_agentops_aiops_and_studio_adr.md) | [`Module 10`](../10_lakehouse_mlops_agentops_aiops_and_capstone/README.md) | Snapshot-pinned ML reproducibility, GCS FUSE + HNS + Rapid Cache, `FeatureOnlineStore`, ADK `2.15` `Workflow`, IAM Agent Identity + CAA/IAP, Hosted MCP Fleet + MCP Toolbox, 5-layer prompt-injection defense, DLP-before-Armor, AIOps rollback, and Studio `:8092` | [Lecture 10](../lectures/10_lakehouse_mlops_agentops_aiops_and_capstone.md) |

## Cross-Cutting System Map

The diagram connects Blueprint `00` to all ten module decision records across the storage, governance, processing, federation, and AI operational planes.

```mermaid
flowchart TB
    subgraph Entry["Entry and Showcase Plane"]
        C0["00_setup_and_gcp_lakehouse_compass.ipynb"]
        ST["Lakehouse Architecture Studio - 127.0.0.1:8092"]
    end

    subgraph Foundation["Runtime and Core IaC"]
        BP["Blueprint 00 - Dual-Location & 7-Dimension Spine"]
        LAB["lakehouse_lab - JVM-Free Runtime & fcntl.flock Ledger"]
    end

    subgraph Core["Storage, Security, Medallion & Governance ADRs"]
        A1["ADR 01 - Storage & Dual-Location"]
        A2["ADR 02 - Hierarchy, AgentID, VPC-SC & DR"]
        A3["ADR 03 - 4-Way Medallion & Clean Rooms"]
        A4["ADR 04 - Knowledge Catalog, Lineage & SDP"]
    end

    subgraph Scale["Engines, Orchestration, Federation & AI Ops ADRs"]
        A5["ADR 05 - Multi-Engine & Streaming CDC"]
        A6["ADR 06 - Orchestration & Keyless CI/CD"]
        A7["ADR 07 - Borderless Federation & SAP BDC"]
        A8["ADR 08 - Zero-Downtime CDC Migration"]
        A9["ADR 09 - Semantics, BI & Gemini Enterprise"]
        A10["ADR 10 - MLOps, AgentOps, AIOps & Studio"]
    end

    Entry --> Foundation
    Foundation --> Core
    Core --> Scale
    A10 --> ST
```

## Non-Negotiable Architecture Rules

1. **Dual-Location Separation:** Co-locate all writable workshop resources in `us-central1` (`biglake.us-central1.rep.googleapis.com`) and reserve `US` public datasets (`gs://lakehouse-public-data`, `gs://biglake-public-nyc-taxi-iceberg`) strictly for read-only multi-engine probes and Break-It `01.3`.
2. **DLP Strictly Before Model Armor:** Every RAG, conversational, and agentic payload passes through Cloud DLP v2 before Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`), never mutating project-wide floor settings.
3. **Org-Policy Compliance:** Core Terraform enforces `user_project_override = true`, `billing_project = var.project_id`, `hierarchical_namespace`, `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, `disable_on_destroy = false`, and zero static service account keys.
4. **Live-First Guardrails:** All BigQuery execution enforces `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default), `x-goog-user-project` caller billing, fail-closed `INFORMATION_SCHEMA` FQN checks, canonical active Gemini models, and zero fabricated cloud responses in lesson code.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
