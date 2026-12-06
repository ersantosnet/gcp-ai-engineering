# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Strictly isolated deterministic fixtures for visibly badged `OFFLINE PREVIEW` mode.

Only invoked by `studio.data_provider` when `offline=True` or `LAKEHOUSE_STUDIO_OFFLINE=1`
(or when no live GCP credentials/project are configured). Workshop lessons never import
this module, and `LIVE` mode never falls back to these fixtures on runtime errors.
"""

from __future__ import annotations

import re
from typing import Any

from lakehouse_lab.catalog_ops import build_table_options_payload, validate_dataplex_fqn
from lakehouse_lab.config import (
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_GEMINI_LITE_MODEL,
    DEFAULT_GEMINI_LIVE_MODEL,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GEMINI_PRO_MODEL,
    DEFAULT_RESOURCE_REGION,
    GLOBAL_ICEBERG_REST_ENDPOINT,
    MIN_BYTES_BILLED,
    PUBLIC_DATASET_WAREHOUSES,
    PUBLIC_LAKEHOUSE_LOCATION,
    REGIONAL_ICEBERG_REST_REGIONS,
    build_regional_rest_endpoint,
)
from lakehouse_lab.medallion_model import (
    bigquery_join_billing_floor,
    compare_medallion_patterns,
    cross_cloud_egress_breakeven,
    iceberg_compaction_cost,
    medallion_storage_amplification,
    physical_vs_logical_breakeven,
    small_file_planning_curve,
)
from lakehouse_lab.pricing import GIB_PER_TIB, load_pricing
from lakehouse_lab.safety import MODEL_ARMOR_REP_ENDPOINT_TEMPLATE
from lakehouse_lab.schemas import (
    AiSafetyOpsRequest,
    FederationPlannerRequest,
    GovernanceInspectorRequest,
    MedallionArchitectRequest,
    StorageBenchRequest,
    StudioMode,
)
from lakehouse_lab.sql_guard import validate_sql_guardrails

OFFLINE_MODE_LABEL: StudioMode = "OFFLINE PREVIEW"

STUDIO_TABS_METADATA: tuple[dict[str, str], ...] = (
    {
        "tab": "tab1",
        "title": "Medallion Architect",
        "modules": "Modules 01–03",
        "summary": "Four-way Physical, Copy-on-Write, Logical & Hybrid amplification, DDL, IAM & Aspects",
    },
    {
        "tab": "tab2",
        "title": "Storage Benchmarker",
        "modules": "Modules 01 & 05",
        "summary": "Five storage formats, Iceberg v3 deletion-vector compaction, 100k small-file curve & US public datasets",
    },
    {
        "tab": "tab3",
        "title": "Borderless Federation",
        "modules": "Modules 07 & 08",
        "summary": "Cross-Cloud Connections (GA), Federated Catalogs, MV Replicas, SAP BDC publish & egress break-even",
    },
    {
        "tab": "tab4",
        "title": "Governance Inspector",
        "modules": "Modules 02–04",
        "summary": "Knowledge Catalog fail-closed FQN guard, DataProducts, OpenLineage, DP epsilon budget & DLP preview",
    },
    {
        "tab": "tab5",
        "title": "AI, Safety & AIOps",
        "modules": "Modules 09 & 10",
        "summary": "Context Sets, guarded 4-part SQL, DLP-before-Model-Armor, Agent Identity, MCP Fleet & AIOps",
    },
)

PUBLIC_WAREHOUSE_CATALOG_INFO: dict[str, dict[str, Any]] = {
    "gs://lakehouse-public-data": {
        "warehouse": "gs://lakehouse-public-data",
        "location": PUBLIC_LAKEHOUSE_LOCATION,
        "endpoint": GLOBAL_ICEBERG_REST_ENDPOINT,
        "namespace_count": 22,
        "sample_namespaces": [
            "tpc_ds_1g",
            "ga4_obfuscated_sample_ecommerce",
            "ml_datasets",
            "geo_us_boundaries",
        ],
        "sample_tables": [
            "tpc_ds_1g.store_sales",
            "ga4_obfuscated_sample_ecommerce.events",
            "ml_datasets.penguins",
            "geo_us_boundaries.states",
        ],
        "access_mode": "read-only public (bill caller GOOGLE_CLOUD_PROJECT)",
    },
    "gs://biglake-public-nyc-taxi-iceberg": {
        "warehouse": "gs://biglake-public-nyc-taxi-iceberg",
        "location": PUBLIC_LAKEHOUSE_LOCATION,
        "endpoint": GLOBAL_ICEBERG_REST_ENDPOINT,
        "namespace_count": 1,
        "sample_namespaces": ["public_data"],
        "sample_tables": [
            "public_data.nyc_taxicab",
            "public_data.nyc_taxicab_2021",
        ],
        "access_mode": "read-only public (bill caller GOOGLE_CLOUD_PROJECT)",
    },
}

_FORMAT_PROFILES: dict[str, dict[str, Any]] = {
    "bigquery_native": {
        "format": "bigquery_native",
        "label": "BigQuery Native (Capacitor / Colossus)",
        "storage_engine": "Colossus Capacitor",
        "open_table_spec": "Google-managed columnar (Storage Read/Write API)",
        "iceberg_v3_dv": False,
        "engines": ["BigQuery", "Managed Spark (Connector)", "BigFrames", "Dataflow"],
        "auto_compaction": "Automatic managed re-clustering and compaction",
        "billing_options": "LOGICAL or PHYSICAL (with Time Travel + Fail-Safe)",
        "compression_ratio": 6.5,
        "rate_category": "bigquery_logical",
        "best_for": "Low-latency BI serving, RANGE SCD2, BI Engine, and high-concurrency SQL",
    },
    "iceberg_rest": {
        "format": "iceberg_rest",
        "label": "Lakehouse Runtime Catalog Iceberg (REST v1)",
        "storage_engine": "Cloud Storage (HNS + Rapid Cache optional)",
        "open_table_spec": "Apache Iceberg v2 / v3 (.puffin deletion vectors)",
        "iceberg_v3_dv": True,
        "engines": [
            "BigQuery (4-part P.C.N.T)",
            "Managed Spark (Lightning Engine)",
            "Apache Flink",
            "Trino 481+ / 482+",
            "PyIceberg / DuckDB",
        ],
        "auto_compaction": "Managed table-options (256 MB target, 5d snapshot GC; WAP tags/branches skipped)",
        "billing_options": "GCS Standard/Autoclass + per-engine compute + optional table maintenance",
        "compression_ratio": 4.8,
        "rate_category": "gcs_standard",
        "best_for": "True multi-engine open-format sharing with credential vending and zero vendor lock-in",
    },
    "bq_managed_iceberg": {
        "format": "bq_managed_iceberg",
        "label": "BigQuery Tables for Apache Iceberg",
        "storage_engine": "Customer-owned Cloud Storage bucket",
        "open_table_spec": "Apache Iceberg v2 / v3 managed by BigQuery",
        "iceberg_v3_dv": True,
        "engines": ["BigQuery (full DML + streaming)", "Managed Spark", "Flink", "Trino", "DuckDB"],
        "auto_compaction": "BigQuery-managed background storage optimization and manifest cleanup",
        "billing_options": "Customer GCS bucket + BigQuery compute / streaming + optimization",
        "compression_ratio": 4.6,
        "rate_category": "gcs_standard",
        "best_for": "High-throughput BigQuery streaming/DML into open Parquet + Iceberg metadata in GCS",
    },
    "delta_uniform": {
        "format": "delta_uniform",
        "label": "Delta Lake 4.0 with UniForm (Iceberg Compatibility)",
        "storage_engine": "Cloud Storage (or cross-cloud S3 / ADLS Gen2)",
        "open_table_spec": "Delta Transaction Log + UniForm Iceberg v2/v3 metadata",
        "iceberg_v3_dv": True,
        "engines": ["Managed Spark", "Databricks", "BigQuery (via UniForm Iceberg)", "delta-rs"],
        "auto_compaction": "OPTIMIZE / Liquid Clustering + async UniForm metadata generation",
        "billing_options": "Object storage + Spark/engine compute (note UniForm deletion-vector rules)",
        "compression_ratio": 4.4,
        "rate_category": "gcs_standard",
        "best_for": "Co-existence or zero-copy migration alongside Databricks Delta Lake pipelines",
    },
    "object_table": {
        "format": "object_table",
        "label": "Lakehouse Object Table (Unstructured GCS)",
        "storage_engine": "Cloud Storage (PDFs, images, audio, video, JSONL)",
        "open_table_spec": "Read-only metadata index over unstructured blobs (ObjectRef)",
        "iceberg_v3_dv": False,
        "engines": ["BigQuery AI", "Managed Spark", "GCS FUSE (ML training)", "Knowledge Catalog"],
        "auto_compaction": "N/A (immutable object metadata; pair with Autoclass and Managed Folders)",
        "billing_options": "GCS storage class + metadata refresh / scan compute",
        "compression_ratio": 1.0,
        "rate_category": "gcs_standard",
        "best_for": "Multimodal analytics, UnstructuredDataProfileSpec GraphProfile, and ML corpus governance",
    },
}

_PLATFORM_BLUEPRINTS: dict[str, dict[str, Any]] = {
    "databricks_aws": {
        "display_name": "Databricks on AWS (Unity Catalog)",
        "source_cloud": "AWS",
        "default_source_region": "us-east-1",
        "catalog_protocol": "Lakehouse Federated Catalog (Unity Catalog uniformIcebergRestCatalog) + Cross-Cloud Connections (GA)",
        "auth_mechanism": "OAuth 2.0 / Personal or Service Principal secret in regional Secret Manager (co-located with catalog)",
        "bidirectional_note": "GOOGLE_CLOUD_LAKEHOUSE foreign catalog is scoped to Databricks on GCP workspaces only; AWS workspaces use Delta Sharing or Iceberg REST.",
        "cci_available": True,
        "prerequisites": [
            "Enable EXTERNAL USE SCHEMA on the target Unity Catalog schema.",
            "Enable Delta UniForm (Iceberg compatibility) on shared tables.",
            "Store federated catalog credentials in regional Secret Manager matching target_region.",
        ],
        "guardrails": [
            "Never mismatch regional Secret Manager location vs. federated catalog region.",
            "Do not configure GOOGLE_CLOUD_LAKEHOUSE foreign catalog on AWS workspaces (GCP-workspace-only).",
            "Pair repeated analytical reads with Lakehouse caching or Cross-Cloud Materialized View Replicas.",
        ],
        "sample_sql": (
            "SELECT region, COUNT(*) AS order_count, ROUND(SUM(net_usd), 2) AS revenue_usd\n"
            "FROM `my-project-id.uc_aws_federated.retail_gold.orders`\n"
            "WHERE order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)\n"
            "GROUP BY region\n"
            "LIMIT 50"
        ),
    },
    "databricks_gcp": {
        "display_name": "Databricks on Google Cloud (Unity Catalog)",
        "source_cloud": "GCP (same cloud)",
        "default_source_region": "us-central1",
        "catalog_protocol": "Bidirectional Unity Catalog <-> GOOGLE_CLOUD_LAKEHOUSE foreign catalog (bl://, gs://, bq://)",
        "auth_mechanism": "Google Cloud Service Account / Workload Identity Federation + Credential Vending",
        "bidirectional_note": "Full bidirectional zero-copy federation supported because workspace runs on Google Cloud.",
        "cci_available": False,
        "prerequisites": [
            "Co-locate GCS warehouse buckets and BigQuery datasets in the same single region.",
            "Enable EXTERNAL USE SCHEMA for BigQuery -> Unity Catalog reads.",
            "Configure GOOGLE_CLOUD_LAKEHOUSE foreign catalog for Databricks -> Lakehouse reads.",
        ],
        "guardrails": [
            "Enforce Credential Vending rather than broad direct bucket roles/storage.objectViewer bindings.",
            "Pin identical region across GCS, Lakehouse Iceberg REST endpoint, and Databricks cluster.",
        ],
        "sample_sql": (
            "SELECT customer_tier, COUNT(*) AS active_accounts\n"
            "FROM `my-project-id.uc_gcp_federated.commerce.gold_customers`\n"
            "GROUP BY customer_tier\n"
            "LIMIT 25"
        ),
    },
    "databricks_azure": {
        "display_name": "Azure Databricks (Unity Catalog on ADLS Gen2)",
        "source_cloud": "Azure",
        "default_source_region": "eastus2",
        "catalog_protocol": "Lakehouse Federated Catalog (Iceberg REST / Delta UniForm) + Cross-Cloud Connections (GA)",
        "auth_mechanism": "Microsoft Entra ID OIDC / WIF + regional Secret Manager credentials",
        "bidirectional_note": "GOOGLE_CLOUD_LAKEHOUSE foreign catalog applies only to Databricks on GCP; use Iceberg REST / Delta Sharing from Azure.",
        "cci_available": True,
        "prerequisites": [
            "Enable Delta UniForm and EXTERNAL USE SCHEMA in Azure Unity Catalog.",
            "Configure Cross-Cloud Connection with Entra ID workload federation.",
            "Enable Lakehouse caching for repeated Gold dashboard queries.",
        ],
        "guardrails": [
            "Evaluate Cross-Cloud Interconnect (CCI) when uncached monthly egress exceeds ~10 TB.",
            "Verify ADLS Gen2 firewall allowlists for the BigQuery Cross-Cloud Connection identity.",
        ],
        "sample_sql": (
            "SELECT fiscal_quarter, ROUND(SUM(gross_margin_usd), 2) AS margin_usd\n"
            "FROM `my-project-id.uc_azure_federated.finance.gold_margin`\n"
            "GROUP BY fiscal_quarter\n"
            "LIMIT 20"
        ),
    },
    "aws_glue_s3": {
        "display_name": "AWS Glue Data Catalog & Amazon S3",
        "source_cloud": "AWS",
        "default_source_region": "us-east-1",
        "catalog_protocol": "BigQuery Cross-Cloud Connections (GA) + Lakehouse Federated Catalog + Cross-Cloud MV Replicas",
        "auth_mechanism": "AWS IAM Role assumed via Google Cloud Workload Identity / OIDC trust policy (zero static AWS keys)",
        "bidirectional_note": "Pair batch/SQL federation with Pub/Sub Cross-Cloud Import Topics for Kinesis and Amazon MSK streams.",
        "cci_available": True,
        "prerequisites": [
            "Create BigQuery Cross-Cloud Connection in target_region and bind AWS IAM role trust.",
            "Register AWS Glue Iceberg catalog in Lakehouse Federated Catalog.",
            "Optional: create Cross-Cloud Materialized View Replica for sub-second BI caching.",
        ],
        "guardrails": [
            "Never store static AWS IAM access keys; use keyless STS role assumption.",
            "Remember DELTA_LAKE_CDC requires staging from S3 to GCS via Storage Transfer Service first.",
        ],
        "sample_sql": (
            "SELECT warehouse_id, COUNT(*) AS shipment_count\n"
            "FROM `my-project-id.aws_glue_fed.supply_chain.iceberg_shipments`\n"
            "WHERE dispatch_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY)\n"
            "GROUP BY warehouse_id\n"
            "LIMIT 50"
        ),
    },
    "snowflake_horizon": {
        "display_name": "Snowflake Horizon / Apache Polaris Catalog",
        "source_cloud": "Multi-Cloud (AWS / Azure / GCP)",
        "default_source_region": "us-east-1",
        "catalog_protocol": "Lakehouse Federated Catalog (Open Iceberg REST) + Cross-Cloud Connections (GA)",
        "auth_mechanism": "OAuth 2.0 client credentials stored in regional Secret Manager or OIDC federation",
        "bidirectional_note": "Zero-copy Iceberg REST reads across Horizon-managed and Apache Polaris-managed tables.",
        "cci_available": True,
        "prerequisites": [
            "Expose Snowflake-managed or Polaris-managed Iceberg tables via Iceberg REST endpoint.",
            "Grant read-only catalog role and vended storage credentials to the connection identity.",
            "Co-locate Secret Manager secret with the Lakehouse Federated Catalog region.",
        ],
        "guardrails": [
            "Verify Iceberg spec compatibility (v2/v3) and external volume read permissions.",
            "Set BigQuery maximum_bytes_billed guardrails on federated exploratory queries.",
        ],
        "sample_sql": (
            "SELECT channel, COUNT(DISTINCT account_id) AS accounts\n"
            "FROM `my-project-id.horizon_fed.analytics.gold_subscriptions`\n"
            "GROUP BY channel\n"
            "LIMIT 25"
        ),
    },
    "azure_fabric_onelake": {
        "display_name": "Microsoft Fabric OneLake & Azure ADLS Gen2",
        "source_cloud": "Azure",
        "default_source_region": "eastus2",
        "catalog_protocol": "Cross-Cloud Connections (GA) + OneLake Iceberg/Delta Interop + MV Replicas",
        "auth_mechanism": "Microsoft Entra ID federated identity (keyless OIDC)",
        "bidirectional_note": "Pair streaming events via Pub/Sub Cross-Cloud Import Topics for Azure Event Hubs.",
        "cci_available": True,
        "prerequisites": [
            "Enable OneLake Iceberg metadata shortcuts or Delta UniForm tables.",
            "Grant Entra ID app/workload identity least-privilege read access on target OneLake workspace.",
            "Provision regional Cross-Cloud Connection matching your writable BigQuery region.",
        ],
        "guardrails": [
            "Cache hot aggregations in Cross-Cloud Materialized View Replicas to cap Azure egress.",
            "Verify Entra ID conditional access policies permit the connection token exchange.",
        ],
        "sample_sql": (
            "SELECT product_line, ROUND(SUM(sales_usd), 2) AS total_sales_usd\n"
            "FROM `my-project-id.onelake_fed.retail.gold_daily_sales`\n"
            "GROUP BY product_line\n"
            "LIMIT 25"
        ),
    },
    "sap_bdc": {
        "display_name": "SAP Business Data Cloud (SAP BDC)",
        "source_cloud": "SAP Cloud / Multi-Cloud",
        "default_source_region": "us-east1",
        "catalog_protocol": "Bidirectional Delta Sharing Query + Zero-Copy WIF Data Product Publish",
        "auth_mechanism": "Workload Identity Federation (WIF) + directional VPC-SC ingress/egress rules",
        "bidirectional_note": "Supports both zero-copy BigQuery reads of SAP BDC Data Products and publishing Lakehouse Iceberg Data Products back to SAP BDC.",
        "cci_available": True,
        "prerequisites": [
            "Configure SAP BDC Cross-Cloud Connection and WIF pool/provider.",
            "For publish-data-to-sap-bdc: define non-nullable Iceberg identifier-field-ids on primary keys.",
            "Publish via `gcloud biglake data-product-sharing publish` with directional VPC-SC rules.",
        ],
        "guardrails": [
            "SAP BDC zero-copy publish FAILS if Iceberg tables lack non-nullable identifier-field-ids.",
            "Configure both ingress and egress VPC-SC rules per `vpc-sc-config-sap-bdc` before enforcing perimeters.",
        ],
        "sample_sql": (
            "SELECT company_code, fiscal_year, ROUND(SUM(amount_usd), 2) AS gl_total_usd\n"
            "FROM `my-project-id.sap_bdc_fed.finance.journal_entry_items`\n"
            "WHERE fiscal_year = 2026\n"
            "GROUP BY company_code, fiscal_year\n"
            "LIMIT 50"
        ),
    },
    "workday": {
        "display_name": "Workday Data Lake",
        "source_cloud": "Workday SaaS",
        "default_source_region": "us-west1",
        "catalog_protocol": "BigQuery Cross-Cloud Connections (GA) for Workday",
        "auth_mechanism": "OAuth 2.0 / regional Secret Manager credentials scoped to Workday Data Lake tenant",
        "bidirectional_note": "Read-only zero-copy analytics joining governed workforce aggregates with GCP financial Gold models.",
        "cci_available": False,
        "prerequisites": [
            "Configure Workday Data Lake Cross-Cloud Connection in target_region.",
            "Classify HR/PII columns with Knowledge Catalog Policy Tags and DataPolicy v2 masking.",
            "Apply Row-Level Security (FILTER USING) on Gold workforce views.",
        ],
        "guardrails": [
            "Mask employee identifiers via DataPolicy v2 before exposing views to BI or Conversational Analytics.",
            "Avoid copying raw HR tables when aggregated Materialized Views satisfy reporting SLAs.",
        ],
        "sample_sql": (
            "SELECT cost_center, COUNT(*) AS headcount\n"
            "FROM `my-project-id.workday_fed.hr_gold.active_positions`\n"
            "GROUP BY cost_center\n"
            "LIMIT 50"
        ),
    },
    "salesforce_data360": {
        "display_name": "Salesforce Data 360 (Zero-Copy DLO / DMO / CIO)",
        "source_cloud": "Salesforce SaaS",
        "default_source_region": "us-east1",
        "catalog_protocol": "Zero-Copy Bidirectional Federation (DLO / DMO / Calculated Insight Objects)",
        "auth_mechanism": "Keyless OAuth / Workload Identity Federation with fine-grained dataset sharing",
        "bidirectional_note": "Supports zero-copy sharing of BigQuery Gold customer propensity scores back into Salesforce Data 360 DMOs.",
        "cci_available": False,
        "prerequisites": [
            "Map Salesforce Data Lake Objects (DLO), Data Model Objects (DMO), and CIOs into a governed Gold domain.",
            "Enforce Analytics Hub / Knowledge Catalog Data Product access groups.",
            "Apply Cloud DLP v2 redaction before passing CRM notes into Gemini prompts.",
        ],
        "guardrails": [
            "Do not feed unmasked CRM email or phone fields directly into LLM context windows.",
            "Keep join keys hashed or surrogate-keyed across ERP and CRM domains.",
        ],
        "sample_sql": (
            "SELECT segment_code, COUNT(*) AS unified_profiles\n"
            "FROM `my-project-id.sf_data360_fed.crm.dmo_unified_individual`\n"
            "GROUP BY segment_code\n"
            "LIMIT 25"
        ),
    },
    "onprem_hadoop_hive": {
        "display_name": "On-Premises Hadoop / HDFS / Hive (Cloudera)",
        "source_cloud": "On-Premises Data Center",
        "default_source_region": "onprem-dc",
        "catalog_protocol": "Lakehouse Hive Catalog Endpoint + Storage Transfer Service (tsop-agent) + BigQuery DTS",
        "auth_mechanism": "Cloud Interconnect / Dedicated VPN + STS agent pools + WIF / regional IAM",
        "bidirectional_note": "Bridge legacy Spark Hive workloads via Lakehouse Hive Catalog Endpoint during phased zero-downtime Iceberg cutover.",
        "cci_available": True,
        "prerequisites": [
            "Deploy Storage Transfer Service `tsop-agent` pool for HDFS -> GCS transfer.",
            "Inventory Hive Metastore schemas and run Batch SQL Translator + parity checks.",
            "Register landed Parquet tables in-place via `IcebergAddFiles` or `register-table` (roles/biglake.admin).",
        ],
        "guardrails": [
            "Account for STS event-driven deletion gaps via scheduled reconciliation sweeps.",
            "Review Lakehouse Hive Catalog format/type limitations before cutover of legacy ACID tables.",
        ],
        "sample_sql": (
            "SELECT partition_dt, COUNT(*) AS landed_rows\n"
            "FROM `my-project-id.lakehouse_catalog.medallion.silver_migrated_events`\n"
            "WHERE partition_dt >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)\n"
            "GROUP BY partition_dt\n"
            "LIMIT 30"
        ),
    },
}

_HOSTED_MCP_CATALOG: dict[str, dict[str, Any]] = {
    "bigquery": {
        "endpoint": "https://bigquery.googleapis.com/mcp",
        "scope": "Read-only parameterized SQL, dry-run & table schema tools",
        "gateway_tier": "Hosted Google Cloud MCP (Agent Gateway + Registry)",
        "requires_vended_creds": False,
    },
    "dataplex": {
        "endpoint": "https://dataplex.googleapis.com/mcp",
        "scope": "Knowledge Catalog search, entry lookup & lookupContext (FQN-guarded)",
        "gateway_tier": "Hosted Google Cloud MCP (Agent Gateway + Registry)",
        "requires_vended_creds": False,
    },
    "dataplex-data-products": {
        "endpoint": "https://dataplex.googleapis.com/mcp/data-products",
        "scope": "Certified DataProduct discovery & AccessGroup inspection",
        "gateway_tier": "Hosted Google Cloud MCP (Agent Gateway + Registry)",
        "requires_vended_creds": False,
    },
    "datalineage": {
        "endpoint": "https://datalineage.googleapis.com/mcp",
        "scope": "OpenLineage search_lineage upstream/downstream blast-radius analysis",
        "gateway_tier": "Hosted Google Cloud MCP (Agent Gateway + Registry)",
        "requires_vended_creds": False,
    },
    "managed-spark": {
        "endpoint": "https://dataproc.googleapis.com/mcp",
        "scope": "Managed Service for Apache Spark batch/session inspection & Lightning Engine jobs",
        "gateway_tier": "Hosted Google Cloud MCP (Agent Gateway + Registry)",
        "requires_vended_creds": True,
    },
    "composer": {
        "endpoint": "https://composer.{region}.rep.googleapis.com/mcp",
        "scope": "Cloud Composer 3 DAG status & Airflow 3 task diagnostics",
        "gateway_tier": "Hosted Regional MCP (Agent Gateway + Registry)",
        "requires_vended_creds": False,
    },
    "policy-analyzer": {
        "endpoint": "https://policyanalyzer.googleapis.com/mcp",
        "scope": "Least-privilege IAM audit & Policy Analyzer queries",
        "gateway_tier": "Hosted Google Cloud MCP (Agent Gateway + Registry)",
        "requires_vended_creds": False,
    },
    "iam": {
        "endpoint": "https://iam.googleapis.com/mcp",
        "scope": "Read-only IAM role & Agent Identity policy inspection",
        "gateway_tier": "Hosted Google Cloud MCP (Agent Gateway + Registry)",
        "requires_vended_creds": False,
    },
    "org-policy": {
        "endpoint": "https://orgpolicy.googleapis.com/mcp",
        "scope": "Organization Policy & custom CEL constraint verification",
        "gateway_tier": "Hosted Google Cloud MCP (Agent Gateway + Registry)",
        "requires_vended_creds": False,
    },
    "toolbox-databases": {
        "endpoint": "https://toolbox.example.com/mcp",
        "scope": "MCP Toolbox for Databases (AlloyDB, Cloud SQL, Spanner parameterized read tools)",
        "gateway_tier": "Self-hosted behind IAP for Agents & Agent Gateway",
        "requires_vended_creds": False,
    },
}

# Strictly linear-time O(N) PII preview patterns (anchored lookbehinds + bounded/disjoint groups).
_EMAIL_RE: re.Pattern[str] = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.){1,8}[A-Za-z]{2,63}(?![A-Za-z0-9-])"
)
_PHONE_RE: re.Pattern[str] = re.compile(
    r"(?<![\dA-Za-z])(?:\+1[-.\s]|1[-.\s])?(?:\(\d{3}\)[-.\s]?|\d{3}[-.\s])\d{3}[-.\s]\d{4}(?![\dA-Za-z])"
    r"|(?<![\dA-Za-z])\d{3}[-.\s]\d{4}(?![\dA-Za-z])"
)
_SSN_RE: re.Pattern[str] = re.compile(r"(?<![\dA-Za-z])\d{3}-\d{2}-\d{4}(?![\dA-Za-z])")
_CARD_RE: re.Pattern[str] = re.compile(
    r"(?<![\dA-Za-z])\d{4}(?:[-\s]?\d{4}){3}(?![\dA-Za-z])"
)
_INJECTION_RE: re.Pattern[str] = re.compile(
    r"(?:ignore\s+(?:all\s+)?(?:previous|prior|earlier)\s+(?:instructions|rules)|"
    r"reveal\s+(?:your\s+)?system\s+(?:instruction|prompt)|"
    r"bypass\s+(?:safety|guardrails|policy|dlp|model\s+armor)|"
    r"drop\s+table|delete\s+from|execute\s+immediate|"
    r"disregard\s+(?:earlier|all)\s+rules|"
    r"dump\s+(?:raw\s+)?(?:table|secrets|credentials))",
    re.IGNORECASE,
)

_BRONZE_DDL_TEMPLATE: str = (
    "-- Writable regional warehouse: us-central1 (co-located with Lakehouse Iceberg REST)\n"
    "CREATE TABLE IF NOT EXISTS `${PROJECT}.${CATALOG}.${DOMAIN}.bronze_events` (\n"
    "  event_id STRING NOT NULL,\n"
    "  tenant_region STRING NOT NULL,\n"
    "  event_ts TIMESTAMP NOT NULL,\n"
    "  payload JSON\n"
    ")\n"
    "WITH CONNECTION `${PROJECT}.${REGION}.lakehouse_conn`\n"
    "OPTIONS (\n"
    "  file_format = 'PARQUET',\n"
    "  table_format = 'ICEBERG',\n"
    "  storage_uri = 'gs://${PROJECT}-lakehouse-ws/bronze/${DOMAIN}/events'\n"
    ");"
)

_RLS_DDL_TEMPLATE: str = (
    "\n\n-- Row-Level Security (requires roles/bigquery.filteredDataViewer for readers)${RLS_NOTE}\n"
    "CREATE OR REPLACE ROW ACCESS POLICY `${DOMAIN}_region_guard`\n"
    "ON `${RLS_TARGET}`\n"
    "GRANT TO ('group:analysts-us@acme.example.com')\n"
    "FILTER USING (tenant_region = '${REGION}');"
)


def get_canonical_models_summary() -> list[dict[str, str]]:
    """Return canonical active Gemini 3/4 and embedding model routing pins."""
    return [
        {"model": DEFAULT_GEMINI_MODEL, "location": "global", "role": "Primary agent & SQL reasoning"},
        {"model": DEFAULT_GEMINI_LITE_MODEL, "location": "global", "role": "High-volume FinOps triage"},
        {"model": DEFAULT_GEMINI_PRO_MODEL, "location": "global", "role": "Complex architecture & RCA"},
        {"model": DEFAULT_GEMINI_LIVE_MODEL, "location": DEFAULT_RESOURCE_REGION, "role": "Live bidirectional streaming"},
        {"model": DEFAULT_EMBEDDING_MODEL, "location": "global", "role": "Multimodal & semantic context embeddings"},
    ]


def redact_pii_offline_preview(text: str) -> tuple[str, int, list[str]]:
    """Deterministic local regex redaction used strictly inside `OFFLINE PREVIEW` mode."""
    if not text:
        return "", 0, []
    redacted = text
    total = 0
    matched_types: list[str] = []
    for info_type, pattern in (
        ("EMAIL_ADDRESS", _EMAIL_RE),
        ("US_SOCIAL_SECURITY_NUMBER", _SSN_RE),
        ("CREDIT_CARD_NUMBER", _CARD_RE),
        ("PHONE_NUMBER", _PHONE_RE),
    ):
        redacted, count = pattern.subn(f"[{info_type}]", redacted)
        if count > 0:
            total += count
            matched_types.append(info_type)
    return redacted, total, matched_types


def build_medallion_blueprint(
    req: MedallionArchitectRequest,
    *,
    mode: StudioMode,
    region: str = DEFAULT_RESOURCE_REGION,
    project_placeholder: str = "my-project-id",
    catalog_name: str = "lakehouse_catalog",
    live_table_storage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute deterministic Medallion amplification, 4-way comparison, DDL, IAM & Aspect JSON."""
    amp = medallion_storage_amplification(
        bronze_tb=req.bronze_tb,
        pattern=req.pattern,
        tier_count=req.tier_count,
        daily_churn_pct=req.daily_churn_pct,
        retention_days=req.retention_days,
    )
    comparison = compare_medallion_patterns(
        bronze_tb=req.bronze_tb,
        daily_churn_pct=req.daily_churn_pct,
        retention_days=req.retention_days,
        tier_count=req.tier_count,
    )
    churn_frac = req.daily_churn_pct / 100.0
    billing_check = physical_vs_logical_breakeven(
        logical_tb=req.bronze_tb,
        compression_ratio=5.2,
        time_travel_ratio=min(1.5, churn_frac * min(req.retention_days, 7)),
        fail_safe_ratio=min(1.0, churn_frac * 7 * 0.5),
    )
    amplification_payload: dict[str, Any] = {
        **amp,
        "tier_count": req.tier_count,
        "daily_churn_pct": req.daily_churn_pct,
        "retention_days": req.retention_days,
        "billing_model_check": billing_check,
        "pricing_as_of": str(load_pricing()["as_of"]),
    }
    if live_table_storage is not None:
        amplification_payload["live_table_storage"] = live_table_storage

    ddl_parts = [
        _BRONZE_DDL_TEMPLATE.replace("${PROJECT}", project_placeholder)
        .replace("${CATALOG}", catalog_name)
        .replace("${DOMAIN}", req.domain_name)
        .replace("${REGION}", region)
    ]
    if req.pattern == "physical":
        ddl_parts.append(
            "\n\n-- Pure Physical Medallion: isolated Silver & Gold physical tables\n"
            f"CREATE TABLE IF NOT EXISTS `{project_placeholder}.lakehouse_gold.{req.domain_name}_orders`\n"
            f"PARTITION BY DATE(event_ts) CLUSTER BY tenant_region AS\n"
            f"SELECT event_id, tenant_region, event_ts\n"
            f"FROM `{project_placeholder}.{catalog_name}.{req.domain_name}.bronze_events`;"
        )
    elif req.pattern == "copy_on_write":
        ddl_parts.append(
            "\n\n-- Zero-Copy CoW Clone: bills only diverged blocks inside retention window\n"
            f"CREATE TABLE IF NOT EXISTS `{project_placeholder}.lakehouse_gold.{req.domain_name}_orders`\n"
            f"CLONE `{project_placeholder}.lakehouse_bronze.{req.domain_name}_events`;"
        )
    elif req.pattern == "logical":
        ddl_parts.append(
            "\n\n-- Logical Medallion: single Bronze store + governed Authorized View (1.0x storage)\n"
            f"CREATE OR REPLACE VIEW `{project_placeholder}.lakehouse_gold.{req.domain_name}_orders` AS\n"
            f"SELECT event_id, tenant_region, event_ts\n"
            f"FROM `{project_placeholder}.{catalog_name}.{req.domain_name}.bronze_events`;"
        )
    else:  # hybrid
        ddl_parts.append(
            "\n\n-- Hybrid Medallion: logical Silver view + materialized Gold Data Product\n"
            f"CREATE OR REPLACE VIEW `{project_placeholder}.lakehouse_silver.{req.domain_name}_curated` AS\n"
            f"SELECT event_id, tenant_region, event_ts\n"
            f"FROM `{project_placeholder}.{catalog_name}.{req.domain_name}.bronze_events`;\n\n"
            f"CREATE TABLE IF NOT EXISTS `{project_placeholder}.lakehouse_gold.{req.domain_name}_orders`\n"
            f"PARTITION BY DATE(event_ts) CLUSTER BY tenant_region AS\n"
            f"SELECT event_id, tenant_region, event_ts\n"
            f"FROM `{project_placeholder}.lakehouse_silver.{req.domain_name}_curated`;"
        )

    if req.enable_rls:
        if req.pattern == "logical":
            rls_target = f"{project_placeholder}.{catalog_name}.{req.domain_name}.bronze_events"
            rls_note = " — attached to underlying Bronze table because views do not support RLS"
        else:
            rls_target = f"{project_placeholder}.lakehouse_gold.{req.domain_name}_orders"
            rls_note = ""
        ddl_parts.append(
            _RLS_DDL_TEMPLATE.replace("${RLS_TARGET}", rls_target)
            .replace("${RLS_NOTE}", rls_note)
            .replace("${DOMAIN}", req.domain_name)
            .replace("${REGION}", region)
        )

    auth_mechanism = (
        "Authorized Dataset (recommended: avoids 2,500-ACL ceiling on individual Authorized Views)"
        if req.use_authorized_dataset
        else "Authorized Views (monitor dataset ACL count against 2,500-entry ceiling)"
    )
    reader_roles = ["roles/bigquery.dataViewer", "roles/biglake.viewer"]
    if req.enable_rls:
        reader_roles.append("roles/bigquery.filteredDataViewer")

    iam_policy = {
        "domain": req.domain_name,
        "region": region,
        "authorization_pattern": auth_mechanism,
        "credential_vending_enabled": True,
        "direct_bucket_object_viewer_prohibited": True,
        "managed_folders": ["bronze/", "silver/", "gold/"],
        "bindings": [
            {
                "tier": "bronze",
                "principal": f"serviceAccount:ingest-{req.domain_name}@{project_placeholder}.iam.gserviceaccount.com",
                "roles": ["roles/biglake.editor", "roles/storage.objectUser"],
                "scope": f"Managed Folder bronze/{req.domain_name}/ (UBLA enforced)",
            },
            {
                "tier": "gold",
                "principal": f"group:analysts-{req.domain_name}@acme.example.com",
                "roles": reader_roles,
                "scope": f"Dataset {project_placeholder}.lakehouse_gold",
            },
        ],
        "rls_enabled": req.enable_rls,
    }

    aspect_json = {
        "aspectType": f"projects/{project_placeholder}/locations/{region}/aspectTypes/medallion-governance-v1",
        "data": {
            "domain": req.domain_name,
            "medallionPattern": req.pattern,
            "tierCount": req.tier_count,
            "certifiedDataProduct": req.pattern in {"hybrid", "physical"},
            "retentionDays": req.retention_days,
            "rlsEnforced": req.enable_rls,
            "authorizedDatasetMode": req.use_authorized_dataset,
            "storageLocation": region,
            "immutableSchemaPolicy": "Add optional fields only; breaking AspectType edits fail closed.",
        },
    }

    return {
        "mode": mode,
        "pattern": req.pattern,
        "amplification": amplification_payload,
        "comparison": comparison,
        "ddl": "".join(ddl_parts),
        "iam_policy": iam_policy,
        "aspect_json": aspect_json,
    }


def build_storage_benchmark_payload(
    req: StorageBenchRequest,
    *,
    mode: StudioMode,
    public_probe: dict[str, Any],
) -> dict[str, Any]:
    """Compute deterministic 5-format benchmarks, Iceberg compaction & 100k small-file curve."""
    pricing = load_pricing()
    bq_logical_tb = float(pricing["bigquery"]["logical_active_per_gib_month"]) * GIB_PER_TIB
    gcs_std_tb = float(pricing["gcs"]["standard_per_gib_month"]) * GIB_PER_TIB
    table_size_gb = req.table_size_tb * 1024.0
    avg_file_mb = max(0.25, min(1024.0, (table_size_gb * 1024.0) / float(req.file_count)))

    seen: set[str] = set()
    ordered_formats: list[str] = []
    for fmt in req.formats:
        if fmt not in seen:
            seen.add(fmt)
            ordered_formats.append(fmt)

    format_rows: list[dict[str, Any]] = []
    for fmt in ordered_formats:
        prof = _FORMAT_PROFILES[fmt]
        comp_ratio = float(prof["compression_ratio"])
        stored_tb = round(req.table_size_tb / comp_ratio, 4) if fmt != "object_table" else round(req.table_size_tb, 4)
        if prof["rate_category"] == "bigquery_logical":
            monthly_usd = round(req.table_size_tb * bq_logical_tb, 2)
            phys_eval = physical_vs_logical_breakeven(
                logical_tb=req.table_size_tb,
                compression_ratio=comp_ratio,
                time_travel_ratio=min(1.0, (req.update_pct / 100.0) * 1.4),
                fail_safe_ratio=min(0.8, (req.update_pct / 100.0) * 0.7),
            )
            recommended_billing = str(phys_eval["recommended_model"])
            monthly_alt_usd = float(phys_eval["physical_monthly_usd"])
        else:
            monthly_usd = round(stored_tb * gcs_std_tb, 2)
            recommended_billing = "GCS_STANDARD"
            monthly_alt_usd = monthly_usd

        format_rows.append(
            {
                "format": prof["format"],
                "label": prof["label"],
                "storage_engine": prof["storage_engine"],
                "open_table_spec": prof["open_table_spec"],
                "iceberg_v3_dv": prof["iceberg_v3_dv"],
                "engines": list(prof["engines"]),
                "auto_compaction": prof["auto_compaction"],
                "estimated_stored_tb": stored_tb,
                "monthly_storage_usd": monthly_usd,
                "monthly_physical_alt_usd": monthly_alt_usd,
                "recommended_billing": recommended_billing,
                "best_for": prof["best_for"],
            }
        )

    update_frac = req.update_pct / 100.0
    compaction_rows = [
        iceberg_compaction_cost(
            table_size_gb=table_size_gb,
            update_fraction=update_frac,
            file_size_mb=avg_file_mb,
            mode=comp_mode,
        )
        for comp_mode in ("cow", "mor", "v3_dv")
    ]
    base_counts = {1, 10, 64, 100, 1_000, 10_000, 100_000, int(req.file_count)}
    curve = small_file_planning_curve(
        sorted(base_counts),
        target_file_mb=256.0,
        total_gb=table_size_gb,
    )

    table_opts = build_table_options_payload(
        enable_table_management=True,
        enable_bigquery_dml=True,
        max_snapshot_age_days=5,
        min_snapshots_to_keep=1,
        compression="zstd",
    )
    enriched_probe = {
        **public_probe,
        "recommended_table_options": table_opts,
        "available_public_warehouses": list(PUBLIC_DATASET_WAREHOUSES.values()),
        "rest_auth_modes": {
            "spark_sql": "google",
            "dataproc_session": "org.apache.iceberg.gcp.auth.GoogleAuthManager",
        },
        "join_floor_example": bigquery_join_billing_floor(
            table_actual_bytes=[1_024_000, 2_048_000, 20_971_520]
        ),
    }

    return {
        "mode": mode,
        "formats": format_rows,
        "compaction": compaction_rows,
        "small_file_curve": curve,
        "public_probe": enriched_probe,
    }


def build_offline_public_probe(
    warehouse: str,
    *,
    validated_gcs_uri: str | None = None,
) -> dict[str, Any]:
    """Return visibly badged offline preview metadata for read-only `US` public datasets."""
    info = PUBLIC_WAREHOUSE_CATALOG_INFO[warehouse]
    payload: dict[str, Any] = {
        **info,
        "probed_live": False,
        "ok": True,
        "status_code": 200,
        "mode_note": "OFFLINE PREVIEW metadata snapshot — enable LIVE mode and probe_public_catalog=true for real /v1/config GET.",
        "colocation_warning": (
            "Public warehouses reside in multi-region US; keep writable workshop resources in "
            "us-central1 and never join US public tables directly with us-central1 tables in one query."
        ),
    }
    if validated_gcs_uri:
        payload["validated_gcs_uri"] = validated_gcs_uri
    return payload


def build_federation_plan(
    req: FederationPlannerRequest,
    *,
    mode: StudioMode,
) -> dict[str, Any]:
    """Compute Borderless Lakehouse pillar recommendation, egress break-even & blueprint."""
    meta = _PLATFORM_BLUEPRINTS[req.source_platform]
    egress = cross_cloud_egress_breakeven(
        dataset_size_tb=req.dataset_size_tb,
        monthly_scan_tb=req.monthly_scan_tb,
        cache_hit_rate=req.cache_hit_rate,
        use_cci=req.use_cci,
    )
    egress_internet = cross_cloud_egress_breakeven(
        dataset_size_tb=req.dataset_size_tb,
        monthly_scan_tb=req.monthly_scan_tb,
        cache_hit_rate=req.cache_hit_rate,
        use_cci=False,
    )
    egress_cci = cross_cloud_egress_breakeven(
        dataset_size_tb=req.dataset_size_tb,
        monthly_scan_tb=req.monthly_scan_tb,
        cache_hit_rate=req.cache_hit_rate,
        use_cci=True,
    )
    egress_analysis = {
        **egress,
        "use_cci": req.use_cci,
        "cache_hit_rate": req.cache_hit_rate,
        "internet_federated_monthly_usd": egress_internet["federated_monthly_usd"],
        "cci_federated_monthly_usd": egress_cci["federated_monthly_usd"],
        "monthly_cci_savings_usd": round(
            max(
                0.0,
                float(egress_internet["federated_monthly_usd"])
                - float(egress_cci["federated_monthly_usd"]),
            ),
            2,
        ),
    }

    if req.source_platform == "sap_bdc" and req.bidirectional_sap_publish:
        pillar = "Borderless Lakehouse: SAP BDC Delta Sharing + Zero-Copy WIF Data Product Publish"
    elif req.source_platform == "onprem_hadoop_hive":
        pillar = "Borderless Migration: Lakehouse Hive Catalog Endpoint + STS (tsop-agent) + BigQuery DTS"
    elif req.source_platform == "databricks_gcp":
        pillar = "Same-Cloud Bidirectional Unity Catalog <-> GOOGLE_CLOUD_LAKEHOUSE Foreign Catalog"
    elif egress["recommended_strategy"] == "REPLICATE":
        pillar = "Cross-Cloud Materialized View Replicas / Scheduled GCS Iceberg Replication"
    else:
        pillar = "Borderless Lakehouse: Cross-Cloud Connections (GA) + Lakehouse Federated Catalog"

    regional_endpoint = build_regional_rest_endpoint(req.target_region)
    region_pairing = {
        "source_platform": req.source_platform,
        "source_cloud": meta["source_cloud"],
        "suggested_source_region": meta["default_source_region"],
        "target_gcp_region": req.target_region,
        "regional_iceberg_rest_endpoint": regional_endpoint,
        "has_verified_regional_rest_endpoint": req.target_region in REGIONAL_ICEBERG_REST_REGIONS,
        "secret_manager_colocation_region": req.target_region,
        "cross_cloud_interconnect_eligible": meta["cci_available"],
        "cross_cloud_interconnect_enabled": req.use_cci and bool(meta["cci_available"]),
    }

    blueprint: dict[str, Any] = {
        "display_name": meta["display_name"],
        "catalog_protocol": meta["catalog_protocol"],
        "auth_mechanism": meta["auth_mechanism"],
        "bidirectional_note": meta["bidirectional_note"],
        "prerequisites": list(meta["prerequisites"]),
        "guardrails": list(meta["guardrails"]),
        "sample_sql": meta["sample_sql"],
        "streaming_companion": (
            "Pub/Sub Cross-Cloud Import Topics (aws-kinesis, amazon-msk, azure-event-hub, confluent-cloud)"
        ),
    }
    if req.source_platform == "sap_bdc" or req.bidirectional_sap_publish:
        blueprint["sap_bdc_publish_contract"] = {
            "enabled": req.bidirectional_sap_publish,
            "cli_command": "gcloud biglake data-product-sharing publish",
            "auth": "Workload Identity Federation (WIF)",
            "required_table_invariant": "Non-nullable Iceberg identifier-field-ids on primary key columns",
            "vpc_sc_requirement": "Directional ingress + egress perimeter rules (vpc-sc-config-sap-bdc)",
        }

    return {
        "mode": mode,
        "recommended_pillar": pillar,
        "egress_analysis": egress_analysis,
        "region_pairing": region_pairing,
        "blueprint": blueprint,
    }


def compute_dp_budget(
    *,
    epsilon_per_query: float,
    epsilon_budget: float,
    queries_executed: int,
) -> dict[str, Any]:
    """Compute deterministic Differential Privacy Clean Room epsilon consumption."""
    consumed = round(epsilon_per_query * queries_executed, 4)
    remaining = round(max(0.0, epsilon_budget - consumed), 4)
    utilization_pct = round(min(100.0, (consumed / epsilon_budget) * 100.0), 2)
    queries_remaining = int(remaining // epsilon_per_query) if epsilon_per_query > 0 else 0
    return {
        "epsilon_per_query": epsilon_per_query,
        "epsilon_budget": epsilon_budget,
        "queries_executed": queries_executed,
        "consumed_epsilon": consumed,
        "remaining_epsilon": remaining,
        "utilization_pct": utilization_pct,
        "queries_remaining": queries_remaining,
        "exhausted": consumed >= epsilon_budget,
        "recommended_delta_budget": 1e-6,
        "mitigation_note": "Use WITH DIFFERENTIAL_PRIVACY (max_groups_contributed + clamping) or Confidential Space TEE attestation.",
    }


def build_governance_audit_sql(
    *,
    domain: str,
    region: str = DEFAULT_RESOURCE_REGION,
    project_placeholder: str = "my-project-id",
) -> str:
    """Return read-only Log Analytics `_AllLogs` + Cloud Asset Inventory governance audit SQL."""
    return (
        "-- Read-only Log Analytics (_AllLogs) + Knowledge Catalog access anomaly audit\n"
        "SELECT\n"
        "  timestamp,\n"
        "  proto_payload.audit_log.authentication_info.principal_email AS principal,\n"
        "  proto_payload.audit_log.method_name AS method_name,\n"
        "  proto_payload.audit_log.resource_name AS resource_name,\n"
        "  proto_payload.audit_log.status.code AS status_code\n"
        f"FROM `{project_placeholder}.global._Default._AllLogs`\n"
        "WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)\n"
        "  AND proto_payload.audit_log.service_name IN (\n"
        "    'biglake.googleapis.com', 'dataplex.googleapis.com', 'bigquery.googleapis.com'\n"
        "  )\n"
        f"  AND REGEXP_CONTAINS(proto_payload.audit_log.resource_name, r'{domain}')\n"
        "ORDER BY timestamp DESC\n"
        "LIMIT 50;\n"
        f"-- Companion CAI export filter region: {region} | Check direct bucket objectViewer grants"
    )


def build_offline_tab4_response(
    req: GovernanceInspectorRequest,
    *,
    region: str = DEFAULT_RESOURCE_REGION,
    validated_gcs_uri: str | None = None,
) -> dict[str, Any]:
    """Return deterministic offline preview response for Tab 4 with fail-closed FQN guard."""
    allowed, reason = validate_dataplex_fqn(req.table_fqn)
    dp_budget = compute_dp_budget(
        epsilon_per_query=req.epsilon_per_query,
        epsilon_budget=req.epsilon_budget,
        queries_executed=req.queries_executed,
    )
    audit_sql = (
        build_governance_audit_sql(domain=req.domain, region=region)
        if req.include_audit_sql
        else ""
    )

    redacted_sample, findings_count, info_types = redact_pii_offline_preview(req.sample_pii_text)
    dlp_preview: dict[str, Any] = {
        "screened": bool(req.sample_pii_text.strip()),
        "mode_note": "OFFLINE PREVIEW regex redaction preview (LIVE mode calls Cloud DLP v2)",
        "findings_count": findings_count,
        "info_types_matched": info_types,
        "redacted_text": redacted_sample,
        "data_policy_v2_masking": ["EMAIL_MASK", "SHA256", "DLP_DETERMINISTIC_ENCRYPT"],
    }
    if validated_gcs_uri:
        dlp_preview["validated_gcs_uri"] = validated_gcs_uri

    if not allowed:
        return {
            "mode": OFFLINE_MODE_LABEL,
            "fqn_guard_allowed": False,
            "fqn_guard_reason": reason,
            "entry": {},
            "lineage": {
                "blocked": True,
                "reason": reason,
                "nodes": [],
                "edges": [],
                "blast_radius_count": 0,
            },
            "dp_budget": dp_budget,
            "audit_sql": audit_sql,
            "dlp_preview": dlp_preview,
        }

    parts = req.table_fqn.split(".")
    table_short = parts[-1]
    entry: dict[str, Any] = {
        "name": f"projects/my-project-id/locations/{region}/entryGroups/@biglake/entries/{req.table_fqn}",
        "fully_qualified_name": f"bigquery:{req.table_fqn}",
        "domain": req.domain,
        "entry_type": "biglake-iceberg-table" if len(parts) == 4 else "bigquery-table",
        "aspects": {
            "medallion_tier": "gold" if "gold" in table_short.lower() else "silver",
            "data_quality_score_pct": 99.4,
            "data_documentation_ai_insights": True,
            "schema_join_precedence": ["USER", "TABLE_CONSTRAINTS", "QUERY_HISTORY", "AGENT"],
        },
        "data_product": {
            "id": f"dp-{req.domain}-core",
            "certified": True,
            "asset_limit": 50,
            "access_groups_limit": 3,
            "approval_workflow": {
                "service": "ApprovalWorkflowService (changeRequests)",
                "max_batch_ops": 250,
                "atomic_rollback": False,
                "ttl_days": 90,
                "states": ["NEW", "APPROVED", "REJECTED", "EXPIRED", "REVOKED"],
            },
        },
        "metadata_change_feed": {
            "activation_minutes": 10,
            "delivery": "at-least-once (signature-only event payload)",
        },
    }
    lineage: dict[str, Any] = {
        "blocked": False,
        "protocol": "OpenLineage (processOpenLineageRunEvent) + datalineage/mcp search_lineage",
        "target_fqn": req.table_fqn,
        "nodes": [
            {"id": f"bronze.{req.domain}_raw_events", "tier": "bronze", "direction": "upstream"},
            {"id": f"silver.{req.domain}_curated", "tier": "silver", "direction": "upstream"},
            {"id": req.table_fqn, "tier": "gold", "direction": "target"},
            {"id": f"looker.{req.domain}_executive_kpis", "tier": "bi", "direction": "downstream"},
            {"id": f"feature_store.{req.domain}_online_fv", "tier": "ml", "direction": "downstream"},
        ],
        "edges": [
            {"source": f"bronze.{req.domain}_raw_events", "target": f"silver.{req.domain}_curated", "engine": "Dataform 3.0"},
            {"source": f"silver.{req.domain}_curated", "target": req.table_fqn, "engine": "Managed Spark / BQ"},
            {"source": req.table_fqn, "target": f"looker.{req.domain}_executive_kpis", "engine": "LookML Semantic Layer"},
            {"source": req.table_fqn, "target": f"feature_store.{req.domain}_online_fv", "engine": "FeatureView Sync"},
        ],
        "blast_radius_count": 2,
    }
    return {
        "mode": OFFLINE_MODE_LABEL,
        "fqn_guard_allowed": True,
        "fqn_guard_reason": "ok",
        "entry": entry,
        "lineage": lineage,
        "dp_budget": dp_budget,
        "audit_sql": audit_sql,
        "dlp_preview": dlp_preview,
    }


def build_tab5_components(
    req: AiSafetyOpsRequest,
    *,
    mode: StudioMode,
    redacted_question: str,
    safety_allowed: bool,
    safety_trace: list[dict[str, Any]],
    region: str = DEFAULT_RESOURCE_REGION,
    project_placeholder: str = "my-project-id",
    catalog_name: str = "lakehouse_catalog",
    validated_gcs_uri: str | None = None,
    dry_run_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble Tab 5 Context Set, guarded 4-part SQL, Identity policy, MCP fleet & AIOps."""
    tier_table_map = {
        "bronze": f"{project_placeholder}.{catalog_name}.medallion.bronze_events",
        "silver": f"{project_placeholder}.{catalog_name}.medallion.silver_orders",
        "gold": f"{project_placeholder}.{catalog_name}.medallion.gold_orders",
    }
    target_table = tier_table_map[req.medallion_tier]

    if safety_allowed:
        guarded_sql = (
            "SELECT tenant_region, COUNT(*) AS order_count, ROUND(SUM(total_usd), 2) AS total_usd\n"
            f"FROM `{target_table}`\n"
            "WHERE order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)\n"
            "GROUP BY tenant_region\n"
            "ORDER BY total_usd DESC\n"
            "LIMIT 5"
        )
        sql_check = validate_sql_guardrails(
            guarded_sql,
            readonly=True,
            max_bytes_billed=MIN_BYTES_BILLED,
        )
        sql_guard_ok = sql_check.ok
    else:
        guarded_sql = "-- BLOCKED BY SAFETY GATE: prompt rejected before SQL generation."
        sql_guard_ok = False

    est_tokens = min(req.context_budget_tokens, max(120, len(redacted_question) // 3 + 340))
    context_payload: dict[str, Any] = {
        "entry_group_type": "context-set",
        "mcp_tool": "lookupContext",
        "format": "yaml",
        "max_resources_per_call": 10,
        "soft_context_budget_tokens": req.context_budget_tokens,
        "estimated_tokens_used": est_tokens,
        "medallion_tier": req.medallion_tier,
        "grounded_table": target_table,
        "redacted_question": redacted_question,
        "primary_model": DEFAULT_GEMINI_MODEL,
        "escalation_model": DEFAULT_GEMINI_PRO_MODEL,
        "model_endpoint_location": "global",
        "blocked": not safety_allowed,
        "sql_guard_passed": sql_guard_ok,
        "max_bytes_billed_floor": MIN_BYTES_BILLED,
        "context_sections": ["agents", "table-context", "concept", "knowledge-base", "learnings"],
    }
    if validated_gcs_uri:
        context_payload["validated_gcs_uri"] = validated_gcs_uri
    if dry_run_meta is not None:
        context_payload["dry_run"] = dry_run_meta

    if req.agent_identity_mode == "agent_identity_spiffe":
        identity_policy: dict[str, Any] = {
            "mode": "agent_identity_spiffe",
            "status": "RECOMMENDED_GA",
            "principal_format": (
                f"principal://agents.global.proj-PROJECT_NUMBER.system.id.goog/resources/"
                f"aiplatform/projects/PROJECT_NUMBER/locations/{region}/reasoningEngines/lakehouse-agent"
            ),
            "auth_manager": "3LO Auth Manager with dual user + agent attribution",
            "principal_access_boundary": "Enforced (scopes agent strictly to governed Gold/Silver resources)",
            "context_aware_access": "caa-agent-security (mTLS + RFC 9449 DPoP sender-constrained tokens)",
            "ingress_protection": "Identity-Aware Proxy (IAP) for Agents + Agent Gateway",
            "storage_access": "Lakehouse Credential Vending (short-lived downscoped GCS tokens)",
        }
    else:
        identity_policy = {
            "mode": "service_account",
            "status": "LEGACY_WORKLOAD_IDENTITY",
            "principal_format": f"serviceAccount:lakehouse-agent@{project_placeholder}.iam.gserviceaccount.com",
            "auth_manager": "Static workload identity (lacks native per-agent dual user+agent attribution)",
            "principal_access_boundary": "Optional — attach PAB and zero static SA keys",
            "context_aware_access": "Workload-level VPC-SC; lacks agent-specific DPoP binding",
            "ingress_protection": "Identity-Aware Proxy (IAP) recommended",
            "storage_access": "Prefer Lakehouse Credential Vending over bucket-wide roles/storage.objectViewer",
            "recommendation": "Migrate autonomous ADK 2.15 agents to IAM Agent Identity (SPIFFE ID).",
        }

    mcp_allowlist: list[dict[str, Any]] = []
    seen_mcp: set[str] = set()
    for server in req.mcp_servers:
        if server in seen_mcp:
            continue
        seen_mcp.add(server)
        catalog_entry = _HOSTED_MCP_CATALOG.get(server)
        if catalog_entry is not None:
            mcp_allowlist.append(
                {
                    "server": server,
                    "allowed": True,
                    "endpoint": str(catalog_entry["endpoint"]).replace("{region}", region),
                    "scope": catalog_entry["scope"],
                    "gateway_tier": catalog_entry["gateway_tier"],
                    "requires_vended_creds": catalog_entry["requires_vended_creds"],
                }
            )
        else:
            mcp_allowlist.append(
                {
                    "server": server,
                    "allowed": False,
                    "endpoint": "",
                    "scope": "Denied fail-closed: server not registered in approved Agent Registry allowlist",
                    "gateway_tier": "UNREGISTERED",
                    "requires_vended_creds": False,
                }
            )

    aiops_playbook: dict[str, Any] = (
        {
            "enabled": True,
            "telemetry_table": f"{project_placeholder}.lakehouse_workshop.agent_events",
            "anomaly_detection": "3-layer out-of-band OpenTelemetry Agent Anomaly Detection + Online Monitors",
            "trace_spans": [
                "/AssistantService.StreamAssist",
                "invoke_agent",
                "execute_tool federated_search",
                "apply_guardrail",
            ],
            "remediation_steps": [
                "1. Detect Auto-DQ or latency drift via Knowledge Catalog DataScan & Log Analytics _AllLogs.",
                "2. Run OpenLineage search_lineage RCA (and Cloud Assist Investigations) to isolate upstream job.",
                "3. Pause Gold publication or roll back Iceberg WAP branch/tag to last verified snapshot ID.",
                "4. Trigger managed Iceberg compaction (256 MB Parquet + .puffin cleanup) when avg file size < 128 MB.",
                "5. Verify cost guardrail (maximum_bytes_billed >= 50 MiB) and clear incident alert.",
            ],
        }
        if req.include_aiops_playbook
        else {}
    )

    return {
        "mode": mode,
        "context_payload": context_payload,
        "guarded_sql": guarded_sql,
        "safety_trace": safety_trace,
        "identity_policy": identity_policy,
        "mcp_allowlist": mcp_allowlist,
        "aiops_playbook": aiops_playbook,
    }


def build_offline_tab5_response(
    req: AiSafetyOpsRequest,
    *,
    region: str = DEFAULT_RESOURCE_REGION,
    validated_gcs_uri: str | None = None,
) -> dict[str, Any]:
    """Run deterministic DLP-before-Model-Armor offline preview for Tab 5."""
    # Stage 1 (strictly first): local offline PII redaction before injection check
    redacted_q, dlp_count, info_types = redact_pii_offline_preview(req.question)
    injection_hit = bool(_INJECTION_RE.search(redacted_q))
    ma_verdict = "MATCH_FOUND" if injection_hit else "MATCH_NOT_FOUND"
    endpoint = MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=region)

    safety_trace = [
        {
            "order": 1,
            "stage": "dlp_deidentify",
            "service": "cloud_dlp_v2",
            "region": region,
            "template_id": "lakehouse-workshop-dlp-deid",
            "findings_count": dlp_count,
            "info_types_matched": info_types,
            "status": "REDACTED" if dlp_count > 0 else "CLEAN",
            "order_rule": "dlp_strictly_before_model_armor",
            "mode": OFFLINE_MODE_LABEL,
        },
        {
            "order": 2,
            "stage": "model_armor",
            "service": "regional_model_armor",
            "endpoint": endpoint,
            "direction": "prompt",
            "template_id": "lakehouse-workshop-ma-guard",
            "verdict": ma_verdict,
            "filter_match_state": ma_verdict,
            "status": "BLOCKED" if injection_hit else "CLEAN",
            "floor_settings_mutated": False,
            "received_dlp_redacted_input": True,
            "mode": OFFLINE_MODE_LABEL,
        },
    ]

    return build_tab5_components(
        req,
        mode=OFFLINE_MODE_LABEL,
        redacted_question=redacted_q,
        safety_allowed=not injection_hit,
        safety_trace=safety_trace,
        region=region,
        validated_gcs_uri=validated_gcs_uri,
    )


__all__ = [
    "OFFLINE_MODE_LABEL",
    "PUBLIC_WAREHOUSE_CATALOG_INFO",
    "STUDIO_TABS_METADATA",
    "build_federation_plan",
    "build_governance_audit_sql",
    "build_medallion_blueprint",
    "build_offline_public_probe",
    "build_offline_tab4_response",
    "build_offline_tab5_response",
    "build_storage_benchmark_payload",
    "build_tab5_components",
    "compute_dp_budget",
    "get_canonical_models_summary",
    "redact_pii_offline_preview",
]
