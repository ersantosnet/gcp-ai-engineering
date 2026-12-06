# Lesson 05.2 — Databricks Unity Catalog & Snowflake Horizon Federation

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [From EDA to Data Contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb)

This lesson validates **BigQuery Data Transfer Service (DTS)** managed connectivity blueprints for **Databricks Unity Catalog** and **Snowflake Horizon** (including Snowflake Semantic Views), builds a **Cloud Storage (`DataDiscoverySpec`)** metadata discovery scan configuration, and normalizes disparate vendor tags into canonical **Knowledge Catalog** aspects (`kc-data-sensitivity`, `official-data-product-spec`, and `kc-ai-readiness`). Live third-party calls gate strictly on `DATABRICKS_HOST` and `SNOWFLAKE_ACCOUNT`, while unlicensed environments run deterministic blueprint and schema validation cleanly.

## 🧠 Intuition First

Suppose your enterprise runs data engineering in Databricks, financial reporting in Snowflake, raw landing files in Cloud Storage, and AI analytics in BigQuery. Each platform labels sensitive columns differently:

- Databricks Unity Catalog attaches `unity.tags.sensitivity = "pii_restricted"`.
- Snowflake Horizon attaches `horizon.tag.DATA_CLASS = "HIGHLY_CONFIDENTIAL_PII"`.
- Cloud Storage buckets carry raw Parquet and CSV drops with no catalog schema until a discovery scan registers them.

If an AI agent or security engineer searches only BigQuery tables, cross-cloud assets stay invisible. Worse, if you copy raw vendor tag names into Knowledge Catalog without normalization, every downstream guardrail has to maintain an ad-hoc dictionary of vendor synonyms—and one missed synonym leaks a restricted table into an NL2SQL prompt!

**Managed Connectivity** solves the ingestion side by scheduling serverless metadata transfers on **BigQuery Data Transfer Service (DTS)**—harvesting schemas, comments, tags, Snowflake Semantic Views, and table lineage into isolated `EntryGroup` resources without copying raw data rows. **Canonical aspect mapping** solves the governance side by translating every source platform's tag taxonomy into one shared Knowledge Catalog vocabulary (`PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED_PII`), so a single safety policy works uniformly across clouds.

## Cross-Cloud Metadata Federation Architecture

Each external catalog lands in its own dedicated `EntryGroup` inside `us-central1`, while credentials remain isolated in **Secret Manager** and never appear inline inside transfer configs or Git.

```mermaid
flowchart LR
    UC["Databricks Unity Catalog (enterprise_gold)"] -->|"OAuth M2M (Secret Manager)"| DTS1["BigQuery DTS Transfer (every 6 hours)"]
    SF["Snowflake Horizon + Semantic Views (ANALYTICS_PROD)"] -->|"Key-Pair Auth (Secret Manager)"| DTS2["BigQuery DTS Transfer (every 6 hours)"]
    GCS["Cloud Storage Bucket (Parquet / CSV / JSON)"] -->|"DataDiscoverySpec"| DISC["Knowledge Catalog Discovery Scan"]
    DTS1 -->|"aspect_mapping"| EG1["EntryGroup: databricks-unity-federated"]
    DTS2 -->|"aspect_mapping"| EG2["EntryGroup: snowflake-horizon-federated"]
    DISC -->|"BigLake / BQ Publish"| EG3["EntryGroup: @bigquery + @cloudstorage"]
    EG1 --> NORM["Canonical Aspects (kc-data-sensitivity, official-data-product-spec, kc-ai-readiness)"]
    EG2 --> NORM
    EG3 --> NORM
    NORM --> CA["Unified Search & AI Governance Gate"]
```

## Connector Blueprint & Sync Cadence Sizing

Both repository blueprints (`data/connector_specs/databricks_unity_transfer.json` and `data/connector_specs/snowflake_horizon_transfer.json`) schedule incremental metadata harvesting every `6` hours. Two practical quantities guide connector planning: **worst-case metadata staleness** (`T_stale`) and **tag normalization coverage** (`C_tag`, the fraction of harvested vendor tags mapped to canonical Knowledge Catalog enum values).

$$T_{\text{stale}} = \Delta t_{\text{schedule}} + t_{\text{transfer}}, \qquad C_{\text{tag}} = \frac{|T_{\text{mapped}}|}{|T_{\text{harvested}}|}$$

In Python, unmapped tags must fail closed to `CONFIDENTIAL` or raise a validation error rather than silently downgrading to `PUBLIC`:

```python
stale_hours = schedule_interval_hours + transfer_duration_hours
tag_coverage = len(mapped_tags) / max(1, len(harvested_tags))
```

A `6`-hour schedule with a `15`-minute transfer yields at most `6.25` hours of metadata lag for schemas and comments. For sensitive PII tables, pair scheduled metadata syncs with source-side RBAC/masking so data protection never depends solely on catalog sync latency.

## Comparing the Three Harvested Sources

Use the right managed mechanism for each external or lake storage surface rather than writing custom polling cron jobs.

| Dimension | Databricks Unity Catalog | Snowflake Horizon | Cloud Storage Discovery |
| :--- | :--- | :--- | :--- |
| **Blueprint / API** | `databricks_unity_transfer.json` (BigQuery DTS) | `snowflake_horizon_transfer.json` (BigQuery DTS) | `dataplex_v1.DataDiscoverySpec` (`DataScan`) |
| **Target EntryGroup** | `databricks-unity-federated` (`us-central1`) | `snowflake-horizon-federated` (`us-central1`) | System-managed storage / BigLake publishing |
| **Auth Mechanism** | `oauth_m2m_secret_manager` (OAuth M2M) | `key_pair_secret_manager` (RSA key pair) | Service agent IAM (`roles/storage.objectViewer`) |
| **Scoped Containers** | Catalog `enterprise_gold`; schemas `retail_curated`, `risk_curated` | Database `ANALYTICS_PROD` + Semantic Views | GCS prefix with explicit include/exclude globs |
| **Lineage Harvested** | Table-level Unity lineage (`harvest_table_lineage`) | `ACCESS_HISTORY` lineage (`harvest_access_history_lineage`) | Automatic on BigQuery / BigLake registration |
| **AI Semantics** | Table/column comments + governance tags | Object tags + **Snowflake Semantic Views** & verified queries | Inferred schemas, Hive partitions, CSV/JSON options |

### Canonical Cross-Cloud Aspect Mapping

Normalizing vendor metadata at ingestion time keeps downstream prompts, `lookup_context` filters, and ADK safety gates completely vendor-agnostic:

| Source Platform Key | Target Knowledge Catalog Aspect Field | Canonical Allowed Values / Type |
| :--- | :--- | :--- |
| `unity.table_properties.tier` | `official-data-product-spec.tier` | `GOLD`, `SILVER`, `BRONZE`, `BRONZE_ADHOC` |
| `unity.tags.sensitivity` | `kc-data-sensitivity.classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED_PII` |
| `horizon.tag.DATA_CLASS` | `kc-data-sensitivity.classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED_PII` |
| `horizon.semantic_view.verified_queries` | `kc-ai-readiness.verified_query_count` | Non-negative integer (`>= 0`) |

### Harvesting Snowflake Semantic Views

Snowflake Semantic Views encode logical tables, primary/foreign key joins, metrics, synonyms, and **verified queries** right beside warehouse objects. When `include_semantic_views: true` is enabled in `snowflake_horizon_transfer.json`, harvesting counts and extracts those curated definitions into `kc-ai-readiness.verified_query_count` (plus aspect metadata) so Knowledge Catalog ranks semantic-backed views ahead of raw staging tables during agent discovery.

### Cloud Storage Discovery Scanning (`DataDiscoverySpec`)

Unstructured or semi-structured landing buckets in Cloud Storage do not enter `@bigquery` automatically. A Knowledge Catalog **Data Discovery** scan (`dataplex_v1.DataDiscoverySpec`) inspects prefixes on a schedule, infers Parquet/Avro/ORC/CSV/JSON schemas, detects Hive-style partitions, and optionally publishes **BigLake** or external tables into BigQuery (`bigquery_publishing_config`). Always configure explicit `include_patterns` and `exclude_patterns` (such as excluding `_temporary/**` and `*.tmp`) so Spark/Dataflow staging artifacts never pollute the catalog.

### Example Normalized Cross-Cloud Aspect Payload

Both Databricks Unity Catalog and Snowflake Horizon produce identical Knowledge Catalog sensitivity fields after `map_external_tags_to_aspects()` runs, so downstream ADK safety gates need only one policy rule:

```json
{
  "databricks": {
    "kc-data-sensitivity": {"classification": "RESTRICTED_PII"},
    "official-data-product-spec": {"tier": "GOLD"}
  },
  "snowflake": {
    "kc-data-sensitivity": {"classification": "RESTRICTED_PII"},
    "kc-ai-readiness": {"verified_query_count": 2}
  }
}
```

### Least-Privilege IAM & External Source Permissions

Keep source-cloud credentials strictly read-only for metadata catalogs—DTS managed connectivity never needs `SELECT` access on raw customer data rows inside Databricks or Snowflake:

| Platform / Layer | Required Permission / Role | Security Boundary |
| :--- | :--- | :--- |
| Databricks Unity Catalog | OAuth M2M service principal with `USE CATALOG`, `USE SCHEMA`, `BROWSE` + system lineage view read | Secret stored in Secret Manager (`oauth_m2m_secret_manager`) |
| Snowflake Horizon | Dedicated metadata role with `MONITOR` / `REFERENCES` on `ANALYTICS_PROD`, Semantic View read, and `ACCESS_HISTORY` | RSA key pair stored in Secret Manager (`key_pair_secret_manager`) |
| Google Cloud DTS & Catalog | `roles/secretmanager.secretAccessor` (per secret), `roles/dataplex.catalogEditor` on target `EntryGroup` | Scoped per entry group (`databricks-unity-federated`, `snowflake-horizon-federated`) |
| Cloud Storage Discovery | `roles/storage.objectViewer` on target bucket + BigLake connection IAM | Excludes `**/_temporary/**`, `**/_SUCCESS`, `**/*.tmp` |

## Key Files in This Lesson

| File | Purpose |
| :--- | :--- |
| [`demo.py`](demo.py) | Loads and validates both DTS connector blueprints, maps vendor tags to canonical aspects, constructs a real `dataplex_v1.DataDiscoverySpec`, normalizes Snowflake Semantic Views, and gates live tenants via `DATABRICKS_HOST` / `SNOWFLAKE_ACCOUNT` |
| [`demo.ipynb`](demo.ipynb) | Interactive 5-runtime notebook walking through blueprint verification, cross-cloud tag mapping, GCS `DataDiscoverySpec`, matplotlib readiness chart, and external-tenant gating |
| [`exercise.py`](exercise.py) | Hands-on learner template (`NotImplementedError` stubs) covering blueprint checks, fail-closed tag normalization, Semantic View aspect extraction, and GCS discovery specs |
| [`solution.py`](solution.py) | Complete self-contained reference solution with positive and negative guardrail checks (`--print-plan`, `--dry-run`) |

## Running the Lesson

Run offline blueprint validation and aspect normalization from `workshops/knowledge-catalog-conversational-ai/`:

```bash
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.2_databricks_unity_and_snowflake_horizon_federation/demo.py --print-plan
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.2_databricks_unity_and_snowflake_horizon_federation/demo.py --dry-run
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.2_databricks_unity_and_snowflake_horizon_federation/solution.py --dry-run
```

To inspect live tenant readiness when you have licensed Databricks or Snowflake environments, export `DATABRICKS_HOST` (HTTPS workspace URL) and/or `SNOWFLAKE_ACCOUNT` (account identifier) alongside `GOOGLE_CLOUD_PROJECT`, and store OAuth M2M or RSA key-pair credentials exclusively in **Secret Manager**. When either variable is unset, `demo.py` completes deterministic validation cleanly and exits `0`.

## Hands-On Exercise

Open [`exercise.py`](exercise.py) and implement the five functions raising `NotImplementedError`:

1. `validate_connector_blueprint`: Verify required blueprint fields, `bigquery_data_transfer_service` transport, Secret Manager-backed auth mode, valid schedule cadence, and absence of inline credential fields.
2. `map_external_tags_to_aspects`: Translate raw Unity Catalog or Snowflake Horizon tag dictionaries into canonical `kc-data-sensitivity`, `official-data-product-spec`, and `kc-ai-readiness` aspects, failing closed on unrecognized sensitivity values.
3. `extract_snowflake_semantic_view_aspect`: Compute `kc-ai-readiness` metrics (`verified_query_count`, `has_semantic_layer`, `metric_names`) from a Snowflake Semantic View descriptor.
4. `build_gcs_discovery_spec`: Construct a validated `dataplex_v1.DataDiscoverySpec` payload with explicit include/exclude patterns and optional BigQuery publishing connection.
5. `check_external_tenant_gate`: Inspect `DATABRICKS_HOST` and `SNOWFLAKE_ACCOUNT` without leaking secret values and return structured readiness statuses (`configured` vs `unconfigured_dry_run`).

Verify your answers against [`solution.py`](solution.py).

## 💥 Break-It & Production Guardrails

Harden multi-cloud connectors against these recurring enterprise incidents:

1. **Inline credentials leaked into Git blueprints:** Committing raw personal access tokens, passwords, or private keys inside transfer JSON specs exposes the entire external warehouse. *Guardrail:* Require `auth_mode` to reference Secret Manager (`oauth_m2m_secret_manager` or `key_pair_secret_manager`) and reject any blueprint containing forbidden inline credential keys before calling DTS.
2. **Fail-open tag normalization:** Mapping an unrecognized sensitivity tag (for example, a newly invented `GDPR_SPECIAL_CATEGORY` tag in Snowflake) to `PUBLIC` bypasses downstream AI safety gates. *Guardrail:* Enforce a strict allowlist (`PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED_PII`) and raise `ValueError`—or fail closed to `RESTRICTED_PII` when configured for quarantine—whenever an unmapped tag appears.
3. **Unscoped catalog harvesting blow-up:** Omitting `include_catalogs` / `include_schemas` (Databricks) or `include_databases` (Snowflake) pulls thousands of ephemeral dev/sandbox schemas into Knowledge Catalog, spiking catalog storage fees and burying certified `GOLD` tables under noisy search hits. *Guardrail:* Require explicit non-empty include lists targeting curated production containers.
4. **Cross-region EntryGroup mismatch:** Deploying a DTS transfer in `us-central1` while targeting an entry group in `europe-west1` fails job creation or violates data-residency policies. *Guardrail:* Match the DTS transfer region to `target_entry_group` location and verify with regional organization policies.
5. **Noisy GCS discovery scans:** Running `DataDiscoverySpec` across a bucket root without excluding `_temporary/**`, `_SUCCESS`, or raw staging folders creates hundreds of broken external tables and adds avoidable scan compute (for example, even small repeated scans multiply quickly across dozens of buckets, costing tens to hundreds of \$ per month in unnecessary discovery jobs). *Guardrail:* Always set `include_patterns` and `exclude_patterns` and inspect `DataDiscoveryResult` scan logs after the first run.

## Official Documentation Links

| Topic | Official Google Cloud Documentation |
| :--- | :--- |
| Managed Connectivity Overview | [Managed connectivity in Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/managed-connectivity-overview) |
| Supported Connectors Matrix | [Metadata connectors](https://docs.cloud.google.com/knowledge-catalog/docs/connectors) |
| Databricks Unity Catalog Connector | [Import metadata from Databricks Unity Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/databricks-unity-transfer) |
| Snowflake Horizon Connector | [Import metadata from Snowflake](https://docs.cloud.google.com/knowledge-catalog/docs/snowflake-horizon-transfer) |
| Managing Connector Jobs | [Manage connector transfer jobs](https://docs.cloud.google.com/knowledge-catalog/docs/manage-connector-jobs) |
| Enrichment Connectors | [Configure enrichment connectors](https://docs.cloud.google.com/knowledge-catalog/docs/configure-enrichment-connectors) |
| Cloud Storage Auto-Discovery | [Discover data in Cloud Storage](https://docs.cloud.google.com/knowledge-catalog/docs/cloud-storage-discovery) |
| `DataDiscoverySpec` REST Reference | [REST Resource: `DataDiscoverySpec`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/DataDiscoverySpec) |

## License

Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.
