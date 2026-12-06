# Google Cloud Lakehouse Architecture — Official Reference Documentation Index

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop README](../README.md) | [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) | [Lectures Hub](../lectures/README.md) | [Architectures Hub](../architectures/README.md) | [Cheatsheets Hub](../cheatsheets/README.md) | [Slides Hub](../slides/README.md)

Complete official documentation hub for `workshops/gcp-lakehouse-architecture/`, organized naturally by curriculum module and companion cross-product platform family and backed by the verified manifest in [`data/lakehouse_docs_urls.json`](../data/lakehouse_docs_urls.json).

## Google Cloud Lakehouse Documentation by Module

### Module 01 — Foundations, Catalogs, Regional Endpoints, Storage Physics & Iceberg

Paired with [Module 01](../01_lakehouse_foundations_and_storage_physics/README.md), [Lecture 01](../lectures/01_lakehouse_foundations_and_storage_physics.md), [ADR 01](../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md), and [Cheatsheet 01](../cheatsheets/01_lakehouse_archetypes_storage_and_iceberg_matrix.md).

| Documentation Page | Primary Scope & Usage |
| :--- | :--- |
| [Google Cloud Lakehouse Documentation](https://docs.cloud.google.com/lakehouse/docs) | Root documentation portal for catalogs, Iceberg tables, multi-engine support, governance, and borderless federation. |
| [Lakehouse Introduction](https://docs.cloud.google.com/lakehouse/docs/introduction) | Platform architecture overview supporting Compass (`00`) and Lesson `01.1`. |
| [Key Concepts](https://docs.cloud.google.com/lakehouse/docs/key-concepts) | Core terminology across catalogs, namespaces, tables, storage layers, and credential delegation. |
| [Lakehouse Basics](https://docs.cloud.google.com/lakehouse/docs/lakehouse-basics) | Foundational workflow for building an open multi-engine Lakehouse on Google Cloud. |
| [Release Notes](https://docs.cloud.google.com/lakehouse/docs/release-notes) | Chronological record of GA features, preview launches, and behavioral updates. |
| [Quotas and Limits](https://docs.cloud.google.com/lakehouse/docs/quotas) | Service quotas for catalogs, namespaces, tables, REST API throughput, and request sizes. |
| [About Lakehouse Catalogs](https://docs.cloud.google.com/lakehouse/docs/about-lakehouse-catalogs) | Four-part `P.C.N.T` runtime catalog model and catalog type distinctions. |
| [About the Iceberg REST Catalog Endpoint](https://docs.cloud.google.com/lakehouse/docs/about-iceberg-rest-catalog-endpoint) | Open Apache Iceberg REST (`v1/restcatalog`) protocol surface for multi-engine interoperability. |
| [About Custom Iceberg Catalog Endpoints](https://docs.cloud.google.com/lakehouse/docs/about-custom-iceberg-catalog-endpoint) | Configuring custom catalog endpoints alongside standard Lakehouse endpoints. |
| [Lakehouse Catalog Features](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-features) | Feature matrix comparing Lakehouse catalog capabilities and supported table operations. |
| [Lakehouse Tables](https://docs.cloud.google.com/lakehouse/docs/lakehouse-tables) | Open-format table storage concepts over Cloud Storage buckets. |
| [Lakehouse Catalog Tables](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-tables) | Table registration, metadata pointers, and lifecycle inside Lakehouse catalogs. |
| [Regional Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints) | Single-region Iceberg REST endpoints (`biglake.{region}.rep.googleapis.com`) anchoring the `us-central1` writable spine. |
| [Borderless Lakehouse Public Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets) | Zero-setup read-only `US` warehouses (`gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`). |
| [Table Options](https://docs.cloud.google.com/lakehouse/docs/table-options) | Configuration keys including `gcp.biglake.table-management.enabled`, `gcp.biglake.bigquery-dml.enabled`, auto-GC, and compression. |
| [Table Rules](https://docs.cloud.google.com/lakehouse/docs/table-rules) | Namespace path governance rules, nested directory layout, and suffix enforcement (Break-It `#2`). |
| [Use Iceberg v3 Binary Deletion Vectors](https://docs.cloud.google.com/lakehouse/docs/use-iceberg-v3-binary-deletion-vectors) | Enabling Roaring-bitmap `.puffin` deletion vectors for low-overhead Merge-on-Read DML (`01.4`). |
| [Create a Catalog](https://docs.cloud.google.com/lakehouse/docs/create-catalog) | Provisioning `CATALOG_TYPE_BIGLAKE` and `CATALOG_TYPE_GCS_BUCKET` catalogs. |
| [Get Catalog Details](https://docs.cloud.google.com/lakehouse/docs/get-catalog-details) | Inspecting catalog configuration, region, default location, and credential mode. |
| [Update a Catalog](https://docs.cloud.google.com/lakehouse/docs/update-catalog) | Modifying mutable catalog attributes safely. |
| [Delete a Catalog](https://docs.cloud.google.com/lakehouse/docs/delete-catalog) | Clean catalog removal integrated into `lakehouse_lab.teardown`. |
| [Manage Catalogs](https://docs.cloud.google.com/lakehouse/docs/manage-catalogs) | End-to-end catalog administration patterns across CLI, REST, and Console. |
| [Manage Lakehouse Catalog Resources](https://docs.cloud.google.com/lakehouse/docs/manage-lakehouse-catalog-resources) | Hierarchy lifecycle operations spanning catalogs, namespaces, and tables. |
| [Create a Namespace](https://docs.cloud.google.com/lakehouse/docs/create-namespace) | Creating logical Iceberg namespaces such as `medallion` inside a catalog. |
| [Delete a Namespace](https://docs.cloud.google.com/lakehouse/docs/delete-namespace) | Removing empty namespaces during automated environment teardown. |
| [Create a Table](https://docs.cloud.google.com/lakehouse/docs/create-table) | Creating Iceberg tables through SQL, Spark, and Iceberg REST APIs. |
| [Get Table Details](https://docs.cloud.google.com/lakehouse/docs/get-table-details) | Inspecting schema, partition spec, snapshots, and table properties. |
| [List Tables](https://docs.cloud.google.com/lakehouse/docs/list-tables) | Enumerating Iceberg tables within a namespace. |
| [Alter a Table](https://docs.cloud.google.com/lakehouse/docs/alter-table) | Schema evolution, partition changes, and table property updates. |
| [Update Tables](https://docs.cloud.google.com/lakehouse/docs/update-tables) | Updating catalog table metadata and properties programmatically. |
| [Delete a Table](https://docs.cloud.google.com/lakehouse/docs/delete-table) | Dropping table metadata and managing underlying GCS file cleanup. |
| [Manage Tables](https://docs.cloud.google.com/lakehouse/docs/manage-tables) | Day-2 table maintenance, snapshot management, and compaction workflows. |
| [Set Up the Lakehouse Iceberg REST Catalog](https://docs.cloud.google.com/lakehouse/docs/set-up-lakehouse-iceberg-rest-catalog) | Initial API, IAM, bucket, and client setup guide for Iceberg REST. |
| [Configure Lakehouse Catalog for Iceberg 1.9](https://docs.cloud.google.com/lakehouse/docs/configure-lakehouse-catalog-iceberg-1-9) | Client JARs, `rest.auth.type`, and Spark configuration for Apache Iceberg `1.9`. |
| [Configure Lakehouse Catalog for Iceberg 1.10](https://docs.cloud.google.com/lakehouse/docs/configure-lakehouse-catalog-iceberg-1-10) | Client configuration and authentication settings for Apache Iceberg `1.10`. |
| [Insert Data](https://docs.cloud.google.com/lakehouse/docs/insert-data) | Appending rows into Lakehouse Iceberg tables from BigQuery and open engines. |
| [Modify Data with DML](https://docs.cloud.google.com/lakehouse/docs/modify-data-dml) | Running `UPDATE`, `DELETE`, and `MERGE` statements on Iceberg catalog tables. |
| [Query a Table](https://docs.cloud.google.com/lakehouse/docs/query-table) | Reading Lakehouse tables using 4-part `P.C.N.T` identifiers. |
| [Query Iceberg Tables in the Console](https://docs.cloud.google.com/lakehouse/docs/query-iceberg-tables-console) | Interactive BigQuery Studio Console exploration of Iceberg tables. |
| [Query Iceberg Tables with Lakehouse](https://docs.cloud.google.com/lakehouse/docs/query-iceberg-tables-with-lakehouse) | Cross-engine query patterns against Lakehouse Iceberg tables. |
| [Troubleshooting Lakehouse](https://docs.cloud.google.com/lakehouse/docs/troubleshooting) | Resolving catalog, endpoint, permission, and table maintenance errors. |

### Module 02 — Resource Hierarchy, IAM, Credential Vending, Audit Logs, Terraform & Managed DR

Paired with [Module 02](../02_resource_hierarchy_iam_finops_and_zero_trust/README.md), [Lecture 02](../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md), [ADR 02](../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md), and [Cheatsheet 02](../cheatsheets/02_iam_agent_identity_vpc_sc_and_security_checklist.md).

| Documentation Page | Primary Scope & Usage |
| :--- | :--- |
| [Authentication](https://docs.cloud.google.com/lakehouse/docs/authentication) | ADC, OAuth 2.0, Workload Identity Federation, and `x-goog-user-project` caller billing headers. |
| [IAM and Access Control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control) | Fine-grained catalog, namespace, and table authorization architecture. |
| [IAM Roles](https://docs.cloud.google.com/lakehouse/docs/iam-roles) | Predefined `roles/biglake.*` roles and minimum permission sets. |
| [Credential Vending](https://docs.cloud.google.com/lakehouse/docs/credential-vending) | How `X-Iceberg-Access-Delegation: vended-credentials` issues short-lived table-scoped GCS tokens. |
| [Enable Credential Vending](https://docs.cloud.google.com/lakehouse/docs/enable-credential-vending) | Configuring `CREDENTIAL_MODE_VENDED_CREDENTIALS` and eliminating direct bucket backdoors (Break-It `#3`). |
| [Manage Table ACLs](https://docs.cloud.google.com/lakehouse/docs/manage-tables-acl) | Setting table-level IAM bindings safely with optimistic concurrency `etag` checks. |
| [View Audit Logs](https://docs.cloud.google.com/lakehouse/docs/view-audit-logs) | Inspecting Admin Activity and Data Access audit trails for Lakehouse operations. |
| [Terraform Support](https://docs.cloud.google.com/lakehouse/docs/terraform-support) | Provisioning Lakehouse catalogs and namespaces declaratively (`infra/main.tf`). |
| [About Managed Disaster Recovery](https://docs.cloud.google.com/lakehouse/docs/about-managed-disaster-recovery) | Cross-region catalog replication architecture, soft vs. hard failover concepts (`02.4`). |
| [Use Managed Disaster Recovery](https://docs.cloud.google.com/lakehouse/docs/use-managed-disaster-recovery) | Executing failover procedures and `conditionalFailoverReplicationTime` alignment (Break-It `#4b`). |

### Module 04 — Knowledge Catalog Insights Integration

Paired with [Module 04](../04_knowledge_catalog_governance_quality_and_lineage/README.md), [Lecture 04](../lectures/04_knowledge_catalog_governance_quality_and_lineage.md), [ADR 04](../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md), and [Cheatsheet 04](../cheatsheets/04_knowledge_catalog_mcp_and_sdp_reference.md).

| Documentation Page | Primary Scope & Usage |
| :--- | :--- |
| [Knowledge Catalog Insights Support](https://docs.cloud.google.com/lakehouse/docs/dataplex-insights-support) | Generating automated `DataDocumentationSpec` descriptions and sample SQL over Lakehouse tables (`04.1`). |

### Module 05 — Multi-Engine Compute, Storage API & Streaming CDC

Paired with [Module 05](../05_multi_engine_processing_streaming_and_serving/README.md), [Lecture 05](../lectures/05_multi_engine_processing_streaming_and_serving.md), [ADR 05](../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md), and [Cheatsheet 05](../cheatsheets/05_streaming_cdc_beam_yaml_and_serving_tuning.md).

| Documentation Page | Primary Scope & Usage |
| :--- | :--- |
| [Apache Spark Support](https://docs.cloud.google.com/lakehouse/docs/spark-support) | Connecting Managed Service for Apache Spark and OSS Spark to Lakehouse Iceberg REST catalogs. |
| [Apache Flink Support](https://docs.cloud.google.com/lakehouse/docs/flink-support) | Streaming Iceberg reads and writes from Apache Flink engines (`05.1`). |
| [Trino Support](https://docs.cloud.google.com/lakehouse/docs/trino-support) | Multi-engine Trino queries including Credential Vending (`481+`) and Iceberg Views (`482+`). |
| [Lakehouse Catalog Stored Procedures](https://docs.cloud.google.com/lakehouse/docs/lakehouse-catalog-stored-procedures) | Running Spark Stored Procedures over Lakehouse runtime catalog tables. |
| [Use Spark with Delta Tables](https://docs.cloud.google.com/lakehouse/docs/use-spark-delta-tables) | Operating Delta Lake tables and UniForm interoperability from Spark. |
| [BigQuery Storage API](https://docs.cloud.google.com/lakehouse/docs/bigquery-storage-api) | High-throughput parallel Storage Read and Write APIs for Lakehouse engines. |
| [Change Data Capture (CDC)](https://docs.cloud.google.com/lakehouse/docs/change-data-capture) | Streaming upsert/delete patterns into open Lakehouse tables (`05.2`). |

### Module 07 — Borderless Cross-Cloud Federation & SAP Business Data Cloud

Paired with [Module 07](../07_borderless_cross_cloud_lakehouse_federation/README.md), [Lecture 07](../lectures/07_borderless_cross_cloud_lakehouse_federation.md), [ADR 07](../architectures/07_borderless_cross_cloud_federation_and_sap_bdc_adr.md), and [Cheatsheet 07](../cheatsheets/07_borderless_federation_and_migration_matrix.md).

| Documentation Page | Primary Scope & Usage |
| :--- | :--- |
| [About Cross-Cloud Data Access](https://docs.cloud.google.com/lakehouse/docs/about-cross-cloud-data-access) | Borderless Lakehouse architecture combining BigQuery Cross-Cloud Connections and Federated Catalogs. |
| [Cross-Cloud Data Access Codelab](https://docs.cloud.google.com/lakehouse/docs/cross-cloud-data-access-codelab) | Guided end-to-end walkthrough of zero-copy cross-cloud table queries. |
| [Query Remote Data](https://docs.cloud.google.com/lakehouse/docs/query-remote-data) | Running GoogleSQL across remote federated tables with pruning and caching. |
| [Regions and Capabilities for Cross-Cloud Connections](https://docs.cloud.google.com/lakehouse/docs/regions-capabilities-cross-cloud-connections) | Supported region pairings and capability matrix across external clouds. |
| [Set Up Cross-Cloud Connection: AWS Glue](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-aws-glue) | Keyless IAM / regional secret setup for Amazon S3 & AWS Glue Iceberg catalogs (`07.1`, Break-It `#12a`). |
| [Set Up Cross-Cloud Connection: Databricks](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-databricks) | Unity Catalog (`uniformIcebergRestCatalog`) and Delta UniForm federation (`07.2`, Break-It `#12b`). |
| [Set Up Cross-Cloud Connection: Snowflake](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-snowflake) | Snowflake Horizon / Apache Polaris Iceberg REST catalog federation (`07.3`). |
| [Set Up Cross-Cloud Connection: Workday](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-workday) | Zero-copy federation into Workday Data Lake (`07.4`). |
| [Set Up Cross-Cloud Connection: SAP BDC](https://docs.cloud.google.com/lakehouse/docs/set-up-cross-cloud-connection-sap-bdc) | Connecting BigQuery to SAP Business Data Cloud over Delta Sharing (`07.4`). |
| [SAP BDC Overview](https://docs.cloud.google.com/lakehouse/docs/sap-bdc-overview) | Architectural overview of bidirectional Google Cloud and SAP BDC interoperability. |
| [Query SAP Data](https://docs.cloud.google.com/lakehouse/docs/query-sap-data) | Querying SAP BDC shared data products directly from BigQuery. |
| [Publish Data to SAP BDC](https://docs.cloud.google.com/lakehouse/docs/publish-data-to-sap-bdc) | Zero-copy publish via keyless WIF and non-nullable `identifier-field-ids` (Break-It `#12c`). |
| [VPC-SC Configuration for SAP BDC](https://docs.cloud.google.com/lakehouse/docs/vpc-sc-config-sap-bdc) | Directional VPC Service Controls ingress and egress rules for SAP BDC sharing. |
| [Troubleshoot Borderless Lakehouse for Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-borderless-lakehouse-databricks) | Resolving Unity Catalog bidirectional catalog and workspace-scope failures. |
| [Troubleshoot Cross-Cloud Data Access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access) | General diagnostics for connection auth, region mismatches, and network access. |
| [Troubleshoot Cross-Cloud Data Access: Databricks](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-databricks) | Debugging `EXTERNAL USE SCHEMA`, OAuth, and UniForm sync issues. |
| [Troubleshoot Cross-Cloud Data Access: Snowflake](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-cross-cloud-data-access-snowflake) | Diagnosing Horizon / Polaris token, role, and external-volume errors. |
| [Troubleshoot SAP BDC Access](https://docs.cloud.google.com/lakehouse/docs/troubleshoot-sap-bdc-access) | Resolving Delta Sharing, WIF, primary-key identifier, and VPC-SC errors with SAP BDC. |

### Module 08 — Migration, CDC Cutover & Spark Hive Catalog Endpoint

Paired with [Module 08](../08_lakehouse_migration_and_zero_downtime_cutover/README.md), [Lecture 08](../lectures/08_lakehouse_migration_and_zero_downtime_cutover.md), [ADR 08](../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md), and [Cheatsheet 07](../cheatsheets/07_borderless_federation_and_migration_matrix.md).

| Documentation Page | Primary Scope & Usage |
| :--- | :--- |
| [Register an Existing Table](https://docs.cloud.google.com/lakehouse/docs/register-table) | In-place zero-copy registration of existing GCS Iceberg metadata (`roles/biglake.admin`). |
| [Import Parquet Tables](https://docs.cloud.google.com/lakehouse/docs/import-parquet-tables) | Bringing Parquet directories into Lakehouse Iceberg tables. |
| [Import Iceberg Tables](https://docs.cloud.google.com/lakehouse/docs/import-iceberg-tables) | Importing existing Apache Iceberg tables into the Lakehouse runtime catalog. |
| [Import Delta Lake Tables](https://docs.cloud.google.com/lakehouse/docs/import-delta-lake-tables) | Importing Delta Lake datasets into Lakehouse storage and catalog. |
| [Migrate Iceberg with CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-iceberg-cdc) | Continuous/incremental Dataflow `ICEBERG_CDC` migration pipeline (`08.2`). |
| [Migrate Delta Lake with CDC](https://docs.cloud.google.com/lakehouse/docs/migrate-delta-lake-cdc) | Batch Dataflow `DELTA_LAKE_CDC` sync requiring GCS staging and CDF enabled (Break-It `#13`). |
| [Migrate Dataproc Metastore](https://docs.cloud.google.com/lakehouse/docs/migrate-dataproc-metastore) | Managed migration from Dataproc Metastore (`gcloud beta metastore services migrations`). |
| [External Metastore Migration](https://docs.cloud.google.com/lakehouse/docs/external-metastore-migration) | Migrating on-prem or third-party Hive metastores into Lakehouse catalog. |
| [About the Spark Hive Metastore Endpoint](https://docs.cloud.google.com/lakehouse/docs/about-spark-hive-metastore) | Architecture of the Lakehouse Hive-compatible catalog endpoint (`08.3`). |
| [Use the Spark Hive Metastore Endpoint](https://docs.cloud.google.com/lakehouse/docs/use-spark-hive-metastore) | Configuring Spark workloads to read/write via the Hive catalog endpoint. |
| [Spark Hive Formats and Types](https://docs.cloud.google.com/lakehouse/docs/spark-hive-formats-types) | Supported file formats, SerDes, and data-type mappings during Hadoop/Hive modernization. |
| [Spark Hive Limitations](https://docs.cloud.google.com/lakehouse/docs/spark-hive-limitations) | Known behavioral boundaries and migration prerequisites for Hive tables. |

### Module 09 — Conversational Analytics over Lakehouse

Paired with [Module 09](../09_semantic_layer_conversational_bi_and_gemini_enterprise/README.md), [Lecture 09](../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md), [ADR 09](../architectures/09_unified_semantic_layer_conversational_bi_and_ge_adr.md), and [Cheatsheet 08](../cheatsheets/08_semantic_layer_mlops_agentops_and_aiops_reference.md).

| Documentation Page | Primary Scope & Usage |
| :--- | :--- |
| [Lakehouse Conversational Analytics](https://docs.cloud.google.com/lakehouse/docs/conversational-analytics) | Grounded natural-language querying over Lakehouse `P.C.N.T` Iceberg tables (`09.2`). |

### Module 10 — End-to-End Lakehouse MLOps Tutorial

Paired with [Module 10](../10_lakehouse_mlops_agentops_aiops_and_capstone/README.md), [Lecture 10](../lectures/10_lakehouse_mlops_agentops_aiops_and_capstone.md), [ADR 10](../architectures/10_lakehouse_mlops_agentops_aiops_and_studio_adr.md), and [Cheatsheet 08](../cheatsheets/08_semantic_layer_mlops_agentops_and_aiops_reference.md).

| Documentation Page | Primary Scope & Usage |
| :--- | :--- |
| [Forecast Demand and Analyze Customer Feedback Tutorial](https://docs.cloud.google.com/lakehouse/docs/forecast-demand-customer-feedback-tutorial) | Reference end-to-end Lakehouse forecasting and unstructured feedback analytics workflow (`10.1`). |

## Curated Cross-Product & Open-Standard Documentation

### Knowledge Catalog, Data Products, Context & OpenLineage

- [About Knowledge Catalog Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) — Architectural guide to structured grounding context for BI and AI agents.
- [Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) — Authoring `EntryGroup.type = "context-set"` bundles consumed by `lookupContext` (`09.1`).
- [About Data Lineage](https://docs.cloud.google.com/knowledge-catalog/docs/about-data-lineage) — Automated lineage tracking and OpenLineage ingestion across engines (`04.3`).
- [Auto Data Quality Overview](https://docs.cloud.google.com/knowledge-catalog/docs/auto-data-quality-overview) — Managed serverless `DataScan` validation rules and alerting (`04.2`).
- [Build a Policy-as-Code Data Quality Workflow](https://docs.cloud.google.com/knowledge-catalog/docs/build-policy-as-code-data-quality-workflow) — Git-driven YAML data quality checks for CI/CD and orchestration pipelines.
- [Data Domains Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-overview) — Organizing logical Medallion tiers by business domain (`03.2`).
- [Data Domain Bindings Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-domains-binding-overview) — Binding assets to domains and understanding non-revocation of separate IAM grants (Break-It `#5`).
- [Data Products Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview) — Packaging certified Gold assets and `AccessGroups` for self-service discovery (`03.3`).
- [Data Profiling Overview](https://docs.cloud.google.com/knowledge-catalog/docs/data-profiling-overview) — Running `STANDARD` and `LIGHTWEIGHT` serverless profiling scans (`04.2`).
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) — Remote MCP endpoints (`dataplex.googleapis.com/mcp` and `/mcp/data-products`).
- [Metadata Change Feeds Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview) — Event-driven Pub/Sub notifications for catalog mutations (`04.1`, `06.4`).
- [Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows) — Governed approvals via `ApprovalWorkflowService` `changeRequests` (`03.3`).
- [Business Glossary Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary) — Building glossaries, categories, terms, and metadata job imports (`04.1`).
- [Data Lineage Remote MCP Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp) — Endpoint setup and authorization for `datalineage.googleapis.com/mcp`.
- [Data Lineage MCP: `search_lineage` Tool](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp/tools_list/search_lineage) — Upstream provenance and downstream blast-radius lookups (`04.3`, `10.3`).

### BigQuery Storage, Governance, Privacy & Open Table Format Specs

- [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview) — Capacitor columnar layout and `LOGICAL` vs. `PHYSICAL` storage billing (`01.3`).
- [Table Clones Introduction](https://docs.cloud.google.com/bigquery/docs/table-clones-intro) — Zero-copy writable Copy-on-Write `CREATE TABLE CLONE` (`03.1`).
- [Create Table Snapshots](https://docs.cloud.google.com/bigquery/docs/table-snapshots-create) — Read-only point-in-time table snapshots beyond Time Travel (`03.1`).
- [Authorized Views](https://docs.cloud.google.com/bigquery/docs/authorized-views) — Per-view dataset delegation and dataset ACL scaling limits (`03.2`).
- [Authorized Datasets](https://docs.cloud.google.com/bigquery/docs/authorized-datasets) — Scaling logical Medallion authorization past the `2,500`-ACL ceiling (`03.2`).
- [Authorized Routines](https://docs.cloud.google.com/bigquery/docs/authorized-routines) — Parameterized SQL UDFs/TVFs and re-authorization hygiene (Break-It `#5`).
- [Row-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro) — Defining `ROW ACCESS POLICY` filters and `filteredDataViewer` bindings (`03.2`).
- [Column-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro) — Location-scoped Policy Tag taxonomies and fine-grained column access (`04.4`).
- [Analytics Hub Custom Organization Policy Constraints](https://docs.cloud.google.com/bigquery/docs/analytics-hub-custom-constraints) — Governing `DataExchange` and `Listing` egress via CEL policies (`03.4`).
- [Data Clean Rooms](https://docs.cloud.google.com/bigquery/docs/data-clean-rooms) — Privacy-preserving cross-organization analytics and egress controls (`03.4`).
- [Differential Privacy](https://docs.cloud.google.com/bigquery/docs/differential-privacy) — `WITH DIFFERENTIAL_PRIVACY`, clamping, `max_groups_contributed`, and privacy budgets (Break-It `#6`).
- [Apache Iceberg Puffin Specification](https://iceberg.apache.org/puffin-spec) — Open binary specification for Iceberg v3 deletion vectors and table statistics (`01.4`).
- [Delta Lake UniForm](https://docs.delta.io/delta-uniform) — Generating universal Iceberg metadata over Delta Lake tables (`01.4`, `07.2`).
- [Delta Lake Change Data Feed](https://docs.delta.io/delta-change-data-feed) — Enabling `delta.enableChangeDataFeed` for incremental CDC migration (`08.2`).

### Multi-Engine Spark, Streaming, Dataflow, Transfer & Gold Serving

- [Managed Spark Lightning Engine](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine) — Native vectorized query execution powered by Apache Gluten and Meta Velox (`05.1`).
- [Lightning Engine for Serverless for Apache Spark](https://docs.cloud.google.com/managed-spark/docs/guides/lightning-engine-serverless) — Running Lightning Engine on serverless Spark batches and sessions.
- [Run the Native Query Execution Qualification Tool (`run-nqe-tool`)](https://docs.cloud.google.com/managed-spark/docs/guides/run-nqe-tool) — Qualifying Spark workloads for native acceleration prior to rollout.
- [Use the Managed Spark MCP Server](https://docs.cloud.google.com/managed-spark/docs/guides/use-dataproc-mcp) — Agentic Spark job discovery, submission, and diagnostics (`10.2`).
- [Pub/Sub BigQuery Subscriptions](https://docs.cloud.google.com/pubsub/docs/bigquery) — Zero-compute streaming writes into BigQuery and Iceberg tables (`05.2`).
- [Pub/Sub AI Inference SMT](https://docs.cloud.google.com/pubsub/docs/smts/ai-inference-smt) — Inline Gemini Single Message Transforms during stream ingestion (`05.2`).
- [Managed Service for Apache Kafka Documentation](https://docs.cloud.google.com/managed-service-for-apache-kafka/docs) — KRaft clusters, Kafka Connect sinks, MirrorMaker 2.0, and Schema Registry (`05.2`).
- [Dataflow Managed I/O for Apache Iceberg](https://docs.cloud.google.com/dataflow/docs/guides/managed-io-iceberg) — Streaming and batch `Managed.ICEBERG` sinks and sharding tuning (Break-It `#9`).
- [Dataflow Job Builder YAML](https://docs.cloud.google.com/dataflow/docs/guides/job-builder-save-load-yaml) — Declarative Beam YAML pipelines for streaming and CDC migration (`05.2`, `08.2`).
- [Datastream Overview](https://docs.cloud.google.com/datastream/docs/overview) — Serverless database CDC (`Merge` and `blmtConfig` modes, `05.2`).
- [Storage Transfer Service Overview](https://docs.cloud.google.com/storage-transfer/docs/overview) — High-throughput cloud and on-prem `tsop-agent` transfers (`08.3`, Break-It `#14`).
- [BigQuery Change History](https://docs.cloud.google.com/bigquery/docs/change-history) — Reading incremental changes via `APPENDS` and `CHANGES` TVFs (`05.2`).
- [BigQuery Continuous Queries Introduction](https://docs.cloud.google.com/bigquery/docs/continuous-queries-introduction) — Real-time SQL stream processing and Reverse ETL (`05.3`).
- [BigQuery Materialized Views](https://docs.cloud.google.com/bigquery/docs/materialized-views) — Smart Tuning, bounded staleness, and cross-cloud replicas (`05.4`).
- [BigQuery BI Engine Introduction](https://docs.cloud.google.com/bigquery/docs/bi-engine-intro) — In-memory acceleration for sub-second governed BI dashboards (`05.4`).

### Orchestration & Declarative Pipelines

- [Dataform Overview](https://docs.cloud.google.com/dataform/docs/overview) — SQLX transformations, `workflow_settings.yaml`, Iceberg defaults, and blocking assertions (`06.1`).
- [Cloud Composer 3 Overview](https://docs.cloud.google.com/composer/docs/composer-3/composer-overview) — Gen 3 Managed Service for Apache Airflow supporting Airflow `2.11` and `3.x` (`06.2`).
- [Cloud Composer Remote MCP Reference](https://docs.cloud.google.com/composer/docs/reference/mcp) — Regional remote MCP endpoint for Managed Airflow diagnostics (`06.2`, `10.3`).
- [Google Cloud Orchestration Pipelines Overview](https://docs.cloud.google.com/orchestration-pipelines/docs/overview) — Declarative multi-engine YAML pipelines compiling to Airflow DAGs (`06.3`).

### Zero-Trust Security, Identity, Privacy, Safety & SecOps

- [Compare Agent Identity and Service Accounts](https://docs.cloud.google.com/iam/docs/compare-agent-identity-service-accounts) — First-class SPIFFE Agent Identity, 3LO Auth Manager, and dual attribution (`02.2`, `10.2`).
- [Unified Access Policies (UAP)](https://docs.cloud.google.com/iam/docs/unified-access-policies) — Centralized allow/deny access policies across identity and context (`02.2`).
- [Privileged Access Manager (PAM) Overview](https://docs.cloud.google.com/iam/docs/pam-overview) — Just-in-time approver-gated admin elevation (`02.2`).
- [Context-Aware Access for Agent Security](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security) — Workload `mTLS` and RFC 9449 DPoP sender-constrained tokens (`02.2`, `10.2`).
- [Identity-Aware Proxy (IAP) for Agents Overview](https://docs.cloud.google.com/iap/docs/agent-overview) — Zero-trust ingress and egress policies for agent-to-MCP traffic (`02.2`, `10.2`).
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview) — Dry-Run and Enforced service perimeters preventing data exfiltration (`02.3`).
- [Cloud KMS Autokey Overview](https://docs.cloud.google.com/kms/docs/autokey-overview) — Automated CMEK key provisioning with separation of duties (`02.3`).
- [Secret Manager Documentation](https://docs.cloud.google.com/secret-manager/docs) — Regional secrets, rotation, and backup/restore lifecycle (`02.3`, Break-It `#4a`).
- [Confidential Space Documentation](https://docs.cloud.google.com/confidential-computing/confidential-space/docs) — Attested hardware TEE enclaves (`AMD SEV` / `Intel TDX`) for multi-party workloads (`03.4`).
- [Sensitive Data Protection Data Profiles](https://docs.cloud.google.com/sensitive-data-protection/docs/data-profiles) — Automated PII discovery across BigQuery, GCS, Agent Platform, and Amazon S3 (`04.4`).
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview) — Regional prompt-injection and safety screening paired strictly after Cloud DLP v2 (`10.2`).
- [Sanitize Prompts and Responses with Model Armor](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) — Calling `sanitizeUserPrompt` and `sanitizeModelResponse` on regional endpoints (`10.2`).
- [Security Command Center Documentation](https://docs.cloud.google.com/security-command-center/docs) — DSPM, posture templates, and Agent Platform Threat Detection (`02.3`).
- [Google SecOps UDM Overview](https://docs.cloud.google.com/chronicle/docs/event-processing/udm-overview) — Unified Data Model schema powering Security Data Lakehouse analytics (`02.3`).
- [Google SecOps BigQuery Export](https://docs.cloud.google.com/chronicle/docs/reports/bigquery-export) — BYOBQ (`udm_events`) and Enterprise Plus Advanced Linked Export (`secops_linked_datalake.events`).

### Unified Semantics, BI, Gemini Enterprise & Agent Registry

- [Looker Introduction](https://docs.cloud.google.com/looker/docs/intro) — Governed BI platform, Connected Sheets, Data Agents, and Agentic Workflows (`09.1`–`09.4`).
- [What Is LookML?](https://docs.cloud.google.com/looker/docs/what-is-lookml) — Modeling dimensions, measures, Explores, PDTs, and datagroups (`09.1`).
- [BigQuery Conversational Analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics) — Programmatic `geminidataanalytics.googleapis.com` API and verified golden queries (`09.2`).
- [Gemini Enterprise Agents Overview](https://docs.cloud.google.com/gemini/enterprise/docs/agents-overview) — Enterprise agent orchestration, Agent Gallery, and Workflow Builder (`09.3`).
- [Connect BigQuery to Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-bigquery) — Federated Query Mode over BigQuery and Lakehouse tables with workforce ACLs (`09.3`).
- [Import and Govern Custom MCP Servers via Agent Registry](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/import-govern-mcp-server-agent-registry) — Registering and enforcing policies on custom MCP tools (`09.3`, `10.2`).
- [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview) — Centralized catalog, four-layer identity model, bindings, and skill scanning (`10.2`).
- [Manage MCP Tools in Agent Registry](https://docs.cloud.google.com/agent-registry/manage-mcp-tools) — Writable `Service` resources, `toolspec.json` updates, and `roles/mcp.toolUser` (`10.2`).

### FinOps, BigQuery Editions, `FOCUS` Billing & Budget Automation

- [BigQuery Editions Introduction](https://docs.cloud.google.com/bigquery/docs/editions-intro) — Comparing Standard, Enterprise, and Enterprise Plus compute editions (`02.4`).
- [BigQuery Reservations Introduction](https://docs.cloud.google.com/bigquery/docs/reservations-intro) — Slot autoscaling, baseline commitments, and workload isolation (`02.4`).
- [`INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION`](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs-by-organization) — Organization-wide query chargeback and slot-utilization telemetry (`02.4`).
- [Set Up Cloud Billing `FOCUS` Export to BigQuery](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-focus-setup) — Enabling immutable zero-storage-fee `FOCUS` datasets (`02.4`).
- [Cloud Billing `FOCUS` Export Schema](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export) — Querying normalized multi-cloud FinOps Open Cost and Usage Specification tables (`02.4`).
- [FinOps Hub](https://docs.cloud.google.com/billing/docs/how-to/finops-hub) — FinOps score, idle/right-sizing recommenders, utilization insights, and CUD optimization (`02.4`).
- [Programmatic Budget Notifications](https://docs.cloud.google.com/billing/docs/how-to/budgets-programmatic-notifications) — Pub/Sub budget alerts and automated spend-control circuit breakers (`02.4`).

## Companion Repository Resources

- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md) — Intuition-first derivations paired with the workshop's five operational sizing formulas.
- [BigQuery AI, ML & BigFrames Workshop](../../bigquery-ai-ml-bigframes/README.md) · [Apache Spark ML Workshop](../../apache-spark-ml/README.md) · [BigQuery Graph Workshop](../../bigquery-graph/README.md) · [Agent Platform MLOps Workshop](../../agent-platform-mlops/README.md) · [Google Cloud Model Armor Workshop](../../model-armor/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
