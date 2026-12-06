# Cheatsheet 05 — Cross-Cloud Managed Connectivity & Looker Core Sync

## Connector Comparison Matrix

| Source Platform | Ingestion Mechanism | Auth Pattern | Key Harvested Metadata |
| :--- | :--- | :--- | :--- |
| **`dbt Core / Cloud`** | `manifest.json` + `catalog.json` -> `metadataJobs` + OpenLineage v1 (`< 5 MB`) | Caller ADC (hands-on local) | Models, column descriptions, tier `meta`, MetricFlow filters, lineage |
| **Databricks Unity** | BigQuery DTS managed connector | OAuth M2M via Secret Manager | Catalogs, schemas, table/column comments, tags, lineage |
| **Snowflake Horizon** | BigQuery DTS managed connector | Key-pair via Secret Manager | Databases, object tags, access-history lineage, **Semantic Views** |
| **SAP BDC (Preview)** | Core Schema Notation (`CSN`) + ORD + **BigLake Delta Sharing** | **Workload Identity Federation (WIF)** | Zero-copy data products, bidirectional lineage (zero static SA JSON keys) |
| **Looker Core** | `manage-looker-core-metadata` (`~4h` auto-sync) | Managed Google Cloud integration | Models, Views, Explores, dashboards, bidirectional BigQuery lineage |

## High-Signal LookML AI Curation Fields

| LookML Parameter | Effect on Conversational Analytics |
| :--- | :--- |
| `label` | Friendly business display name for dimensions & measures |
| `description` | Authoritative semantic guidance injected into Explore agent context |
| `synonyms: [...]` | Maps user phrasing (`geo`, `NPL`, `net sales`) to exact LookML fields |
| `hidden: yes` | Hides surrogate/internal keys from Explore agent suggestions |
| `allowed_value:` | Constrains categorical filter values (`Complete`, `Cancelled`, `Returned`) |
| `filters:` | Embeds mandatory exclusions directly into measures (`-Cancelled, -Returned`) |
| `agent:` *(dashboard)* | Binds a curated Looker Conversational Analytics Data Agent to a LookML dashboard |

- **Sizing rule:** Scope each Looker Explore Data Agent to **`<= 5` curated Explores**.
- **Unlicensed-tenant pattern:** Leave `DATABRICKS_HOST`, `SNOWFLAKE_ACCOUNT`, `SAP_BDC_TENANT_URL`, and `LOOKER_INSTANCE_URI` empty in `.env` to run deterministic blueprint/LookML schema validation cleanly.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
