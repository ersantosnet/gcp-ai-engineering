# Google Cloud Lakehouse Architecture — Reference Cheatsheets

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop README](../README.md) | [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architectures Hub](../architectures/README.md) | [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) | [Lectures Hub](../lectures/README.md) | [Slides Hub](../slides/README.md) | [Official References](../references/README.md)

Production quick-reference matrices, operational checklists, and a one-page architecture discovery canvas for [`workshops/gcp-lakehouse-architecture/`](../README.md). Every CLI flag, REST header, SQL contract, and operational limit maps directly to the `us-central1` writable regional spine, read-only `US` Borderless Lakehouse Public Datasets, and `lakehouse_lab/` guardrails.

## Cheatsheet Index

Open any field sheet below during labs, design reviews, or live customer discovery sessions:

| # | Cheatsheet File | Primary Engineering Focus | Target Modules |
| :---: | :--- | :--- | :---: |
| **01** | [`01_lakehouse_archetypes_storage_and_iceberg_matrix.md`](./01_lakehouse_archetypes_storage_and_iceberg_matrix.md) | Five Lakehouse archetypes (incl. Hudi row), regional Iceberg REST endpoints, GCS HNS / Managed Folders / Rapid Cache / WORM, `LOGICAL` vs. `PHYSICAL` break-even, `RANGE` SCD2, Iceberg v3 `.puffin` deletion vectors, `table-options`, `table-rules`, and `US` public datasets (`rest.auth.type` split) | [Module `01`](../01_lakehouse_foundations_and_storage_physics/README.md) |
| **02** | [`02_iam_agent_identity_vpc_sc_and_security_checklist.md`](./02_iam_agent_identity_vpc_sc_and_security_checklist.md) | Org hierarchy, Compute-vs.-Storage split, Shared VPC / PSC / SWP, UAP, IAM Agent Identity (SPIFFE/3LO/PAB), CAA (`mTLS`/`DPoP`), IAP for Agents, Credential Vending, PAM JIT, VPC-SC Dry-Run caveats, KMS Autokey / EKM, Secret Manager backup drift, SecOps `_AllLogs` / `udm_events`, `FOCUS` FinOps, and Managed DR | [Module `02`](../02_resource_hierarchy_iam_finops_and_zero_trust/README.md) |
| **03** | [`03_medallion_patterns_and_sharing_decision_guide.md`](./03_medallion_patterns_and_sharing_decision_guide.md) | Four-way Medallion selector (Physical, Copy-on-Write, Logical, Hybrid), `CREATE TABLE CLONE` / WAP caveats, Authorized Views vs. Datasets (`2,500`-ACL cap) vs. Routines, RLS, `DataProducts`, `ApprovalWorkflowService` (`250`-op / `90d` TTL), Analytics Hub, Differential Privacy Clean Rooms, and Confidential Space | [Module `03`](../03_medallion_architecture_physical_logical_and_hybrid/README.md) |
| **04** | [`04_knowledge_catalog_mcp_and_sdp_reference.md`](./04_knowledge_catalog_mcp_and_sdp_reference.md) | Discovery, Glossaries, `DataDocumentationSpec`, `data-relationships` (`schema-join`), Metadata Change Feeds, `UnstructuredDataProfileSpec` (`140`/day cap), Auto-DQ, OpenLineage, 3 Remote MCP endpoints, fail-closed `INFORMATION_SCHEMA` guard, SDP multi-cloud discovery, `DataPolicy` v2, and Policy Tag `taxonomies:import` | [Module `04`](../04_knowledge_catalog_governance_quality_and_lineage/README.md) |
| **05** | [`05_streaming_cdc_beam_yaml_and_serving_tuning.md`](./05_streaming_cdc_beam_yaml_and_serving_tuning.md) | Managed Spark + Lightning Engine (`run-nqe-tool`, C4A Axion), Cloud Run micro-ETL, Pub/Sub BQ->Iceberg + SMTs + Import Topics, Managed Kafka Connect + MirrorMaker 2.0 + Schema Registry, Dataflow `Managed.ICEBERG` + Beam YAML (`autosharding=false`, `bucket(id, 64)`), Datastream `blmtConfig`, Zero-ETL, MV Replicas, BI Engine, `GEOGRAPHY`, and `JSON` `SEARCH INDEX` | [Module `05`](../05_multi_engine_processing_streaming_and_serving/README.md) |
| **06** | [`06_orchestration_dataform_composer_and_eventarc_guide.md`](./06_orchestration_dataform_composer_and_eventarc_guide.md) | Dataform 3.0 (`workflow_settings.yaml`, `defaultIcebergConfig`, `dependOnDependencyAssertions`), BQ Studio Native Pipelines, Cloud Composer 3 (Airflow 2.11 / 3 + Remote MCP), Orchestration Pipelines YAML, Eventarc + Workflows idempotency, and keyless Cloud Build WIF / Binary Authorization / SLSA Level 3 | [Module `06`](../06_orchestration_composer_pipelines_and_cicd/README.md) |
| **07** | [`07_borderless_federation_and_migration_matrix.md`](./07_borderless_federation_and_migration_matrix.md) | BigQuery Cross-Cloud Connections (GA), Federated Catalogs, MV Replicas, CCI, AWS Glue/S3, Databricks Unity Catalog, Snowflake Horizon / Polaris, Fabric OneLake, SAP BDC bidirectional query + WIF publish, Workday, Salesforce Data 360, Dataflow `ICEBERG_CDC` / `DELTA_LAKE_CDC`, Hive Catalog Endpoint, STS, DTS, and egress break-even | [Modules `07`](../07_borderless_cross_cloud_lakehouse_federation/README.md), [`08`](../08_lakehouse_migration_and_zero_downtime_cutover/README.md) |
| **08** | [`08_semantic_layer_mlops_agentops_and_aiops_reference.md`](./08_semantic_layer_mlops_agentops_and_aiops_reference.md) | LookML + dbt MetricFlow + `Context Sets`, `geminidataanalytics.googleapis.com` Conversational Analytics, Looker Agentic Workflows, Gemini Enterprise Federated Query, Studio Prep / Canvas / Connected Sheets, GCS FUSE + Rapid Cache, `FeatureOnlineStore`, ADK `2.15` `Workflow`, Hosted MCP Fleet, DLP-before-Armor, and AIOps playbooks | [Modules `09`](../09_semantic_layer_conversational_bi_and_gemini_enterprise/README.md), [`10`](../10_lakehouse_mlops_agentops_aiops_and_capstone/README.md) |
| **09** | [`09_lakehouse_architecture_decision_canvas.md`](./09_lakehouse_architecture_decision_canvas.md) | One-page print/workshop-ready customer architecture discovery sheet structured around the 7-dimension spine, dual-location residency, security/compliance gates, TCO sizing inputs, and cutover sign-off | Modules `01`–`10` |

## Cross-Hub Navigation

- [Setup & Lakehouse Architecture Compass (`../00_setup_and_gcp_lakehouse_compass.ipynb`)](../00_setup_and_gcp_lakehouse_compass.ipynb)
- [Master Workshop Blueprint (`../architectures/00_gold_standard_workshop_blueprint.md`)](../architectures/00_gold_standard_workshop_blueprint.md)
- [Architecture Decision Records (`../architectures/README.md`)](../architectures/README.md)
- [Theoretical Lectures Hub (`../lectures/README.md`)](../lectures/README.md)
- [Marp Presentation Decks (`../slides/README.md`)](../slides/README.md)
- [Official Documentation Reference Hub (`../references/README.md`)](../references/README.md)
- [Math for AI Concept Index (`../../../learning/00-math-for-ai/concept_index.md`)](../../../learning/00-math-for-ai/concept_index.md)

## Official Google Cloud Portals

- [Google Cloud Lakehouse Documentation](https://docs.cloud.google.com/lakehouse/docs)
- [Lakehouse Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints)
- [Borderless Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Knowledge Catalog Documentation](https://docs.cloud.google.com/dataplex/docs)
- [BigQuery Data Governance Overview](https://docs.cloud.google.com/bigquery/docs/data-governance)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
