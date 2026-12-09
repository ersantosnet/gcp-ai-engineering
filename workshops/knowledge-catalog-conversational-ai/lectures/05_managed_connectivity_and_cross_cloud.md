# Lecture 05 — Cross-Cloud Managed Connectivity & Looker Core Bridge

**Module:** [05 — Managed Connectivity & Cross-Cloud Federation](../05_managed_connectivity_and_cross_cloud_federation/README.md) · **Companion Labs:** `05.1`–`05.4` · **ADR:** [ADR-05](../architectures/05_adr_cross_cloud_and_looker_bridge.md) · **Cheatsheet:** [05 — Cross-Cloud & Looker Sync](../cheatsheets/05_cross_cloud_and_looker_sync.md) · **Estimated Study Time:** 65 minutes

Real enterprises almost never store every analytical table and metric definition inside a single cloud warehouse. SQL transformation models and MetricFlow definitions live in **dbt Core**, multi-cloud lakehouse tables reside in **Databricks Unity Catalog** and **Snowflake Horizon**, core ERP finance records sit inside **SAP Business Data Cloud (BDC)**, and executive BI dashboards run on **Looker Core**. If each platform maintains an isolated metadata silo, conversational AI agents either miss half the enterprise estate or emit conflicting numbers across business units. This chapter closes Part I by showing how **Knowledge Catalog Managed Connectivity** unifies external metadata, normalized sensitivity aspects, and cross-system lineage into one catalog graph — **without duplicating raw data or exporting static credentials**.

## Learning Objectives

After studying this chapter and completing Lessons `05.1` through `05.4`, you will be able to:

1. Extract `dbt Core` transformation semantics (`manifest.json`, `catalog.json`, and MetricFlow definitions) into Knowledge Catalog `metadataJobs` JSONL payloads and size-guarded (`< 5 MB`) **OpenLineage v1** `RunEvent`s.
2. Design **BigQuery Data Transfer Service (`BigQuery DTS`)** managed metadata transfers for **Databricks Unity Catalog** (OAuth M2M in Secret Manager) and **Snowflake Horizon** (key-pair in Secret Manager, including **Semantic Views**), normalizing vendor tags into canonical `official-data-product-spec`, `kc-data-sensitivity`, and `kc-ai-readiness` aspects.
3. Architect zero-copy **SAP Business Data Cloud (BDC)** federation (Preview) combining **Open Resource Discovery (`ORD`)**, **Core Schema Notation (`CSN`)**, **BigLake Delta Sharing**, bidirectional lineage, and **Workload Identity Federation (`WIF`)** with **zero static service account JSON keys**.
4. Configure **Looker Core** managed metadata auto-sync (`manage-looker-core-metadata`, `~4h` cadence) with bidirectional lineage, curate AI-ready LookML (`label`, `description`, `synonyms`, `hidden`, `allowed_value`, `filters`), bound Explore Data Agents to **`<= 5` Explores**, and embed agents inside dashboards via the LookML **`agent:`** parameter.

## First-Principles Mental Model

Cross-cloud federation fails whenever teams confuse **metadata centralization** with **data centralization**. Copying petabytes out of Databricks, Snowflake, or SAP into BigQuery solely so an analyst can *discover* what exists multiplies storage bills, egress fees, stale copies, and privacy blast radius.

Knowledge Catalog enforces a clean **two-plane separation**:

1. **Centralized Control & Metadata Plane (Lightweight, Typed):** Harvest table schemas, column descriptions, semantic views, ERP domain definitions, tags, and lineage edges into dedicated, vendor-scoped `EntryGroup`s (`databricks-unity-federated`, `snowflake-horizon-federated`, `sap-bdc-csn`, plus native Looker Core entries). Normalize every vendor's proprietary tag vocabulary onto the *same* enterprise `AspectType`s defined in [Lecture 01](01_catalog_foundations_and_context_model.md) so `check_metadata_gate()` works identically regardless of where bytes reside.
2. **Federated / Zero-Copy Data Plane (In-Place):** Leave raw operational and external lakehouse data inside its owning engine, accessing it on demand via zero-copy protocols (**BigLake Delta Sharing** for SAP BDC, BigLake Iceberg/Delta tables, or Looker Core query delegation) under least-privilege, keyless or Secret Manager-backed authentication.

```mermaid
flowchart LR
    subgraph Sources["External & BI Semantic Sources"]
        DBT["dbt Core (manifest.json + catalog.json + MetricFlow)"]
        UC["Databricks Unity Catalog (OAuth M2M / Secret Mgr)"]
        SF["Snowflake Horizon + Semantic Views (Key-Pair / Secret Mgr)"]
        SAP["SAP BDC (ORD + CSN, WIF Keyless, Preview)"]
        GCS["Cloud Storage Buckets (DataDiscoverySpec)"]
        LK["Looker Core (LookML Views, Explores, Dashboards)"]
    end

    subgraph Transport["Managed Ingestion & Zero-Copy Bridges"]
        MJ["metadataJobs JSONL + OpenLineage v1 (< 5 MB)"]
        DTS["BigQuery DTS (every 6h)"]
        DS["BigLake Delta Sharing (Zero-Copy)"]
        SYNC["~4h Managed Auto-Sync (Bidirectional Lineage)"]
    end

    subgraph Fabric["Knowledge Catalog Unified Fabric"]
        EG["Typed EntryGroups + Normalized Aspects (kc-data-sensitivity)"]
        LIN["Data Lineage Graph (datalineage.googleapis.com)"]
        BQ["BigQuery Mesh (kc_ai_workshop)"]
    end

    subgraph Agents["AI Consumption Plane"]
        CA["Conversational Analytics (DataChatService.Chat v1, <= 5 Explores)"]
        GE["Gemini Enterprise & Dashboard agent:"]
    end

    DBT --> MJ --> EG & LIN
    UC & SF --> DTS --> EG & LIN
    SAP -->|"ORD + CSN"| EG & LIN
    SAP --> DS --> BQ
    GCS --> EG
    BQ <--> SYNC <--> LK
    LK --> EG & LIN
    EG --> CA --> GE
    LK -->|"Explore Data Agent"| CA
```

### Cross-Cloud Connector Matrix

Compare authentication, transport, semantic depth, and external-tenant gating across all connectors covered in Module `05` (plus Google Cloud's broader managed relational connector catalog: PostgreSQL, MySQL, Oracle, and SQL Server):

| Source Platform | Transport / Sync Mechanism | Auth Pattern | Key Semantic Artifacts Harvested | Typical Cadence | Optional Live Env Gate |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **`dbt Core`** | `metadataJobs` JSONL + OpenLineage v1 | Caller ADC / CI WIF | Models, sources, column descriptions, `meta`, **MetricFlow** metrics, DAG lineage | Per CI/CD `dbt build` | Optional `GOOGLE_CLOUD_PROJECT` |
| **Databricks Unity Catalog** | **BigQuery DTS** connector | **OAuth M2M** via Secret Manager | Catalogs, schemas, tables, comments, tags, table lineage | Every `6h` (configurable) | `DATABRICKS_HOST` |
| **Snowflake Horizon** | **BigQuery DTS** connector | **Key-Pair** via Secret Manager | Databases, tables, object tags, **Semantic Views** (`verified_queries`), `ACCESS_HISTORY` lineage | Every `6h` (configurable) | `SNOWFLAKE_ACCOUNT` |
| **SAP BDC (Preview)** | Managed **ORD + CSN** + BigLake Delta Sharing | **Workload Identity Federation (WIF)** + Secret Manager share profile | Data Product ORD descriptors, **CSN** packages, zero-copy tables, bidirectional lineage | Scheduled / event sync | `SAP_BDC_TENANT_URL` |
| **Looker Core** | Native managed auto-sync (`manage-looker-core-metadata`) | Looker Core OAuth / IAM integration | LookML Views, Explores, fields, dashboards, bidirectional BigQuery lineage | **`~4h` auto-sync** | `LOOKER_INSTANCE_URI` |
| **Cloud Storage** | `DataDiscoverySpec` `DataScan` | `DataScan.execution_identity` | Inferred schemas for Parquet/Avro/CSV/JSON & BigLake tables | Scheduled / on-demand | `GOOGLE_CLOUD_PROJECT` |
| **RDBMS (PG, MySQL, Oracle, SQL Server)** | Managed Connectivity **BigQuery DTS** | Secret Manager credentials + private networking | Databases, schemas, tables, views, columns, constraints | Scheduled | Tenant-specific |

Every SaaS-gated script in Module `05` runs **deterministically offline** when its external tenant variable is unset by validating the real repository blueprints under `data/connector_specs/` and `data/lookml_sample/`, ensuring 100% reproducible CI checks without paid third-party licenses.

## `dbt Core`: `manifest.json`, `catalog.json`, MetricFlow & OpenLineage

Analytics engineering teams using **dbt Core** already maintain high-signal documentation, ownership tags, certification flags, tests, and MetricFlow semantic metrics in version-controlled YAML and SQL. Re-typing those descriptions inside the cloud console guarantees drift the very next sprint. Instead, treat `dbt build` / `dbt docs generate` output artifacts as an upstream **producer** feeding Knowledge Catalog automatically on every merge to `main`.

### Why Merge Both `manifest.json` and `catalog.json`?

Each dbt artifact captures a different half of the picture:

1. **`manifest.json`** (for example schema `v12`, `dbt_version: 1.9.0` in [`data/dbt_sample/manifest.json`](../data/dbt_sample/manifest.json)): Holds *declared design-time intent* — model descriptions, column descriptions, `tags` (`["gold", "certified", "retail"]`), custom `meta` (`owner`, `tier`, `is_certified`, `refresh_cadence`), `depends_on.nodes` DAG edges, `sources`, and **MetricFlow** `metrics` (`metric.kc_ai_retail_fintech.net_realized_margin` with its exact `filter: "status NOT IN ('Cancelled', 'Returned')"`).
2. **`catalog.json`** ([`data/dbt_sample/catalog.json`](../data/dbt_sample/catalog.json)): Generated by `dbt docs generate` against the live warehouse, holding *actual physical database facts* — column names and BigQuery types (`INT64`, `FLOAT64`, `STRING`), including columns projected via `SELECT *` that a developer forgot to list in `schema.yml`, plus table statistics (row count, bytes).

Merging `manifest.json` + `catalog.json` yields complete, drift-free `ImportItem` JSONL records for **`metadataJobs`** (`IMPORT`, `SyncMode.INCREMENTAL`) *and* exact upstream-to-downstream **OpenLineage v1** `RunEvent`s (`< 5 MB` hard cap per event).

### Python Extractor: dbt Artifacts -> `metadataJobs` JSONL + OpenLineage v1

Notice how the extractor below maps dbt `meta` keys onto our canonical `official-data-product-spec` aspect, encodes MetricFlow metrics into the entry's `overview` (or glossary links), and verifies the `5 MB` OpenLineage payload ceiling on every emitted model event:

```python
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from kc_ai_lab.catalog_ops import build_bigquery_entry_name

OPENLINEAGE_MAX_BYTES = 5 * 1024 * 1024  # 5 MB hard cap


def extract_dbt_to_catalog_and_lineage(
    manifest_path: Path,
    catalog_path: Path,
    *,
    project_id: str,
    bq_location: str = "US",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Merge dbt manifest.json + catalog.json into metadataJobs items & OpenLineage v1 events."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    catalog_nodes = catalog.get("nodes", {})
    sources = manifest.get("sources", {})
    metrics = manifest.get("metrics", {})

    import_items: list[dict[str, Any]] = []
    lineage_events: list[dict[str, Any]] = []
    aspect_key = f"{project_id}.global.official-data-product-spec"

    for node_id, node in manifest.get("nodes", {}).items():
        if node.get("resource_type") != "model":
            continue
        schema = node["schema"]
        table = node.get("alias") or node["name"]
        meta = node.get("meta", {})
        entry_name = build_bigquery_entry_name(project_id, bq_location, schema, table)

        # Merge declared descriptions with physical column types from catalog.json.
        physical_cols = catalog_nodes.get(node_id, {}).get("columns", {})
        col_summary = {
            col_name: {
                "type": physical_cols.get(col_name, {}).get("type", col.get("data_type", "STRING")),
                "description": col.get("description", ""),
            }
            for col_name, col in node.get("columns", {}).items()
        }

        # Attach matching MetricFlow definitions into the overview aspect payload.
        related_metrics = [
            f"{m['label']}: {m['description']} (filter: {m.get('filter', 'none')})"
            for m in metrics.values()
            if table == "retail_fct_orders_certified" and "margin" in m["name"]
        ]
        overview_md = node.get("description", "")
        if related_metrics:
            overview_md += "\n\nMetricFlow KPIs:\n- " + "\n- ".join(related_metrics)

        import_items.append(
            {
                "entry": {
                    "name": entry_name,
                    "entryType": "projects/dataplex-types/locations/global/entryTypes/bigquery-table",
                    "aspects": {
                        aspect_key: {
                            "aspectType": (
                                f"projects/{project_id}/locations/global/"
                                "aspectTypes/official-data-product-spec"
                            ),
                            "data": {
                                "tier": str(meta.get("tier", "SILVER")).upper(),
                                "is_certified": bool(meta.get("is_certified", False)),
                                "domain": str(meta.get("owner", "analytics")),
                                "steward_team": str(meta.get("owner", "analytics")),
                                "canonical_kpi": related_metrics[0].split(":")[0]
                                if related_metrics
                                else "",
                            },
                        },
                        "dataplex-types.global.overview": {
                            "aspectType": (
                                "projects/dataplex-types/locations/global/aspectTypes/overview"
                            ),
                            "data": {"content": overview_md},
                        },
                    },
                },
                "updateMask": {"paths": ["aspects"]},
                "aspectKeys": [aspect_key, "dataplex-types.global.overview"],
                "_verified_columns": len(col_summary),
            }
        )

        # Emit one compact OpenLineage v1 RunEvent per model (< 5 MB cap).
        inputs = []
        for dep_id in node.get("depends_on", {}).get("nodes", []):
            dep = sources.get(dep_id) or manifest.get("nodes", {}).get(dep_id)
            if dep:
                dep_tbl = dep.get("alias") or dep["name"]
                inputs.append({"namespace": "bigquery", "name": f"{project_id}.{dep['schema']}.{dep_tbl}"})

        if inputs:
            event = {
                "eventType": "COMPLETE",
                "eventTime": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "producer": f"dbt-core/{manifest['metadata'].get('dbt_version', '1.9.0')}",
                "schemaURL": "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent",
                "run": {"runId": str(uuid.uuid4())},
                "job": {"namespace": f"dbt://{manifest['metadata']['project_name']}", "name": node_id},
                "inputs": inputs,
                "outputs": [{"namespace": "bigquery", "name": f"{project_id}.{schema}.{table}"}],
            }
            payload_size = len(json.dumps(event, separators=(",", ":")).encode("utf-8"))
            if payload_size >= OPENLINEAGE_MAX_BYTES:
                raise ValueError(f"OpenLineage event for {node_id} is {payload_size} B (>= 5 MB).")
            lineage_events.append(event)

    return import_items, lineage_events
```

Note one important cleanup step before serializing `import_items` to GCS NDJSON for a live `metadataJob`: omit any local diagnostic keys (such as `_verified_columns`) because Knowledge Catalog validates every line strictly against the `ImportItem` protobuf schema. Note also that Google Cloud ships a managed **dbt transfer** guide (`dbt-transfer`) allowing direct automated ingestion alongside custom CI OpenLineage hooks.

### Verifying MetricFlow Alignment in GoogleSQL

Confirm that `kc_ai_workshop.retail_fct_orders_certified` computes the exact MetricFlow definition declared in `data/dbt_sample/manifest.json` (`metric.kc_ai_retail_fintech.net_realized_margin`):

```sql
-- Matches MetricFlow metric `net_realized_margin` (filter: status NOT IN ('Cancelled', 'Returned')).
SELECT
  region,
  COUNT(*) AS active_orders,
  ROUND(SUM(gross_margin_usd), 2) AS net_realized_margin_usd,
  ROUND(SUM(net_amount), 2) AS active_order_revenue_usd
FROM `kc_ai_workshop.retail_fct_orders_certified`
WHERE status NOT IN ('Cancelled', 'Returned')
GROUP BY region
ORDER BY net_realized_margin_usd DESC;
```

## Databricks Unity Catalog & Snowflake Horizon Federation

Multi-cloud enterprises commonly run machine learning or Spark engineering inside **Databricks Unity Catalog** and regional finance marts inside **Snowflake Horizon**, while centralizing AI search and conversational analytics on Google Cloud. Knowledge Catalog's **Managed Connectivity** runs scheduled metadata transfers over **BigQuery Data Transfer Service (`BigQuery DTS`)** — eliminating custom cron servers, unpatched VM scrapers, and ad-hoc REST polling scripts.

### Databricks Unity Catalog Transfer Blueprint

Inspect [`data/connector_specs/databricks_unity_transfer.json`](../data/connector_specs/databricks_unity_transfer.json):

```json
{
  "connector_type": "databricks_unity_catalog",
  "transport": "bigquery_data_transfer_service",
  "schedule": "every 6 hours",
  "target_entry_group": "projects/${PROJECT_ID}/locations/us-central1/entryGroups/databricks-unity-federated",
  "source_config": {
    "workspace_url": "${DATABRICKS_HOST}",
    "auth_mode": "oauth_m2m_secret_manager",
    "include_catalogs": ["enterprise_gold"],
    "include_schemas": ["retail_curated", "risk_curated"],
    "harvest_comments": true,
    "harvest_tags": true,
    "harvest_table_lineage": true
  },
  "aspect_mapping": {
    "unity.table_properties.tier": "official-data-product-spec.tier",
    "unity.tags.sensitivity": "kc-data-sensitivity.classification"
  }
}
```

Three production practices stand out in that blueprint:

1. **OAuth Machine-to-Machine (`OAuth M2M`) via Secret Manager:** Never store personal access tokens (PATs) tied to an employee account, which break when staff rotate and carry overly broad user scopes. Provision a dedicated Databricks service principal with read-only metadata privileges (`USE CATALOG`, `USE SCHEMA`, `SELECT` on Unity `system.access.table_lineage` where required), store its OAuth M2M client secret in **Cloud Secret Manager**, and grant `roles/secretmanager.secretAccessor` solely to the BigQuery DTS connector identity.
2. **Allowlist Scoping (`include_catalogs` / `include_schemas`):** Harvest curated catalogs (`enterprise_gold`) rather than pulling 20,000 developer sandbox schemas that pollute `search_entries` and waste transfer quota.
3. **Canonical Aspect Normalization:** Map `unity.table_properties.tier` -> `official-data-product-spec.tier` and `unity.tags.sensitivity` -> `kc-data-sensitivity.classification` so downstream AI safety gates inspect *one* uniform aspect vocabulary across BigQuery and Databricks!

### Snowflake Horizon & Semantic Views Blueprint

Inspect [`data/connector_specs/snowflake_horizon_transfer.json`](../data/connector_specs/snowflake_horizon_transfer.json):

```json
{
  "connector_type": "snowflake_horizon",
  "transport": "bigquery_data_transfer_service",
  "schedule": "every 6 hours",
  "target_entry_group": "projects/${PROJECT_ID}/locations/us-central1/entryGroups/snowflake-horizon-federated",
  "source_config": {
    "account_identifier": "${SNOWFLAKE_ACCOUNT}",
    "auth_mode": "key_pair_secret_manager",
    "include_databases": ["ANALYTICS_PROD"],
    "include_semantic_views": true,
    "harvest_object_tags": true,
    "harvest_access_history_lineage": true
  },
  "aspect_mapping": {
    "horizon.tag.DATA_CLASS": "kc-data-sensitivity.classification",
    "horizon.semantic_view.verified_queries": "kc-ai-readiness.verified_query_count"
  }
}
```

Two Snowflake-specific capabilities deserve close attention:

1. **Key-Pair Authentication in Secret Manager:** Prefer RSA key-pair authentication (`auth_mode: "key_pair_secret_manager"`) stored in Cloud Secret Manager with automated key rotation over static username/password credentials (which violate Snowflake's MFA enforcement policies for automated service users).
2. **Snowflake Semantic Views (`include_semantic_views: true`):** Beyond physical tables, object tags (`DATA_CLASS`), and `ACCOUNT_USAGE.ACCESS_HISTORY` lineage, harvesting **Semantic Views** preserves logical metrics, dimensions, relationships, and verified queries (`verified_query_count` mapped onto `kc-ai-readiness`) so Google Cloud analysts and agents discover *curated* Snowflake semantics instead of reverse-engineering raw staging schemas.

### Normalizing Cross-Cloud Sensitivity Tags Safely

Vendor tags rarely match character-for-character (`"pii-restricted"`, `"HIGHLY_CONFIDENTIAL"`, `"PII_HIGH"`, `"internal"`). Always normalize vendor classifications with a **fail-closed default**: any unknown or malformed sensitivity tag maps to `"RESTRICTED_PII"` (blocking agent access until a steward reviews the mapping) rather than silently downgrading to `"INTERNAL"`:

```python
VENDOR_SENSITIVITY_MAP: dict[str, str] = {
    "public": "PUBLIC",
    "internal": "INTERNAL",
    "confidential": "CONFIDENTIAL",
    "restricted": "RESTRICTED_PII",
    "restricted_pii": "RESTRICTED_PII",
    "pii_high": "RESTRICTED_PII",
    "pii-restricted": "RESTRICTED_PII",
    "highly_confidential": "RESTRICTED_PII",
    "phi": "RESTRICTED_PII",
}


def normalize_sensitivity_tag(raw_tag: str | None) -> str:
    """Fail-closed normalization of external Unity/Horizon/SAP tags."""
    if not raw_tag or not raw_tag.strip():
        return "RESTRICTED_PII"  # Missing classification blocks AI queries until attested
    key = raw_tag.strip().lower().replace(" ", "_")
    return VENDOR_SENSITIVITY_MAP.get(key, "RESTRICTED_PII")
```

### Extending Managed Connectivity: GCS Discovery & Custom Connectors

Pair cross-cloud SaaS transfers with two complementary patterns inside the same Knowledge Catalog instance:

- **Cloud Storage Discovery (`DataDiscoverySpec`):** Schedules serverless scans over raw GCS buckets (Parquet, Avro, ORC, CSV, JSON) to register table schemas automatically in `@storage` / BigLake without manual `CREATE EXTERNAL TABLE` maintenance.
- **Custom Connector Framework (`develop-custom-connector`):** For in-house registries or niche SaaS tools absent from the built-in BigQuery DTS catalog, package a containerized extractor (typically running on Dataproc Serverless or Cloud Workflows) that emits validated `ImportItem` NDJSON to GCS and triggers `metadataJobs` + OpenLineage v1.

## SAP Business Data Cloud (`CSN`, `ORD`, BigLake Delta Sharing & WIF)

SAP ERP systems (S/4HANA general ledger, order-to-cash, supply chain) hold an enterprise's most mission-critical financial metrics — accompanied by notoriously opaque physical SAP table and field codes (`BKPF`, `ACDOCA`, `BSEG`, `BUKRS`, `DMBTR`). Exporting raw SAP tables without their business metadata creates an NL2SQL nightmare and duplicates sensitive financial ledgers across clouds.

Knowledge Catalog's **SAP Business Data Cloud (BDC)** integration (Preview, [`manage-sap-bdc-metadata`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-sap-bdc-metadata)) solves both semantic preservation and data movement cleanly through three open standards and keyless authentication:

### 1. Metadata & Semantics: `ORD` + `CSN`

- **Open Resource Discovery (`ORD`):** Exposes a standardized JSON discovery catalog (`/open-resource-discovery/v1/documents/data-products`) advertising SAP BDC Data Products, owners, release status, APIs, and links to schema definitions.
- **Core Schema Notation (`CSN`):** SAP's rich semantic schema format (e.g. packages `sap.s4.finance.gl` and `sap.s4.supplychain.orders` in [`data/connector_specs/sap_bdc_csn_delta_sharing.json`](../data/connector_specs/sap_bdc_csn_delta_sharing.json)). Unlike flat DDL, `CSN` carries human-readable business labels, currency/unit associations (linking monetary columns like `DMBTR` to their ISO currency key), semantic hierarchies, primary/foreign key associations, and Data Product package metadata — all harvested into the `sap-bdc-csn` `EntryGroup`.

### 2. Data Access: Zero-Copy BigLake Delta Sharing

Rather than building fragile nightly SAP-to-BigQuery ETL pipelines, SAP BDC shares curated Parquet/Delta Data Products over the open **Delta Sharing** protocol. BigQuery mounts those shares directly as **zero-copy BigLake Delta Sharing** tables using a share profile secret stored in Secret Manager (`projects/${PROJECT_ID}/secrets/sap-bdc-delta-share/versions/latest`). Queries read fresh governed ERP data in place with **bidirectional lineage** linking SAP BDC Data Products <-> Knowledge Catalog entries <-> downstream BigQuery marts and Looker dashboards (and supporting publishing curated Google Cloud Data Products back to SAP via `publish-data-products-sap`).

### 3. Security: Workload Identity Federation (`WIF`), Zero Static SA JSON Keys

> [!IMPORTANT]
> **Zero Static Service Account JSON Keys:** Exported GCP service account private key JSON files never expire automatically, bypass short-lived session revocation, and represent one of the highest-impact cloud credential leak vectors (blocked in hardened GCP organizations by Organization Policy `constraints/iam.disableServiceAccountKeyCreation`). Always authenticate SAP BDC <-> Google Cloud integrations using **Workload Identity Federation (`WIF`)**, exchanging short-lived external OIDC/SAML assertions via Google's Security Token Service (`sts.googleapis.com`) for scoped, temporary IAM impersonation tokens!

```mermaid
sequenceDiagram
    participant SAP as "SAP BDC Runtime"
    participant STS as "Google STS (WIF Pool)"
    participant IAM as "IAM Credentials API"
    participant KC as "Knowledge Catalog (sap-bdc-csn)"
    participant BQ as "BigQuery / BigLake Delta Sharing"

    SAP->>STS: "Present signed OIDC token (no static JSON key!)"
    STS->>STS: "Verify issuer, audience & attribute condition"
    STS-->>SAP: "Short-lived federated STS token"
    SAP->>IAM: "Impersonate scoped connector SA (1h TTL)"
    IAM-->>SAP: "Short-lived OAuth2 access token"
    SAP->>KC: "Sync ORD + CSN metadata & bidirectional lineage"
    BQ->>SAP: "Zero-copy Delta Sharing read (profile in Secret Mgr)"
```

Always enforce an explicit **attribute condition** on the WIF provider (restricting `assertion.sub` or `assertion.tenant_id` to your exact corporate SAP BDC tenant!) so no other tenant hosted by the same multi-tenant SaaS issuer can exchange tokens into your Google Cloud project. Validate connector specs in CI to reject any `"type": "service_account"` / `"private_key"` JSON payloads immediately.

## Looker Core Auto-Sync, LookML AI Curation & Explore Data Agents

In organizations running **Looker Core**, data teams have already spent years encoding battle-tested joins, symmetric aggregates, fiscal calendars, row filters, and certified KPI measures inside version-controlled **LookML**. Re-authoring those exact formulas by hand inside standalone NL2SQL prompts undermines the single source of truth.

### Managed `~4-Hour` Auto-Sync & Bidirectional Lineage

Following [`manage-looker-core-metadata`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-looker-core-metadata), enabling Knowledge Catalog integration on a Looker Core instance triggers **automatic metadata synchronization roughly every `4` hours (`~4h` cadence)** with zero custom ingestion code:

- **Harvested Entries:** Looker Core projects/models, LookML Views, Explores, fields (dimensions and measures), and Dashboards appear natively inside Knowledge Catalog's `search_entries` results (`system=looker`), respecting IAM access controls.
- **Bidirectional Lineage:** Knowledge Catalog stitches end-to-end column and table lineage linking upstream BigQuery tables (`kc_ai_workshop.retail_fct_orders_certified`) -> LookML Views (`retail_fct_orders_certified`) -> Explores (`retail_analytics`) -> executive Dashboards (`executive_retail_margin`). When a data engineer inspects `gross_margin_usd` in BigQuery, they see every downstream Looker dashboard that depends on it; when an analyst inspects a Looker tile, they can trace straight back to its BigQuery source and Auto DQ scorecard!

### AI-Ready LookML Curation Parameters

Looker's semantic layer already generates deterministic, fan-out-safe SQL (via LookML `primary_key: yes` and symmetric aggregates). Adding **six targeted LookML curation parameters** transforms an existing view into a high-precision foundation for Conversational Analytics — inspect [`data/lookml_sample/retail_orders.view.lkml`](../data/lookml_sample/retail_orders.view.lkml):

| LookML Parameter | Example in `retail_orders.view.lkml` | Impact on Conversational Analytics |
| :--- | :--- | :--- |
| **`label`** | `label: "Sales Region"` | Aligns field names with executive business vocabulary instead of snake_case column IDs. |
| **`description`** | `description: "Total gross margin excluding Cancelled and Returned orders."` | Gives the LLM unambiguous semantic meaning and exclusion rules. |
| **`synonyms`** | `synonyms: ["geo", "market", "territory"]` | Maps colloquial user phrasing straight onto the canonical dimension or measure without hallucinating filters. |
| **`hidden`** | `hidden: yes` (on `internal_user_surrogate`) | Removes surrogate keys, helper flags, and deprecated fields from agent suggestions, shrinking prompt tokens and confusion. |
| **`allowed_value`** | `allowed_value: { label: "Complete" value: "Complete" }` | Prevents case/spelling mismatches in generated filters (e.g. prevents `'completed'` vs `'Complete'`). |
| **`filters`** | `filters: [status: "-Cancelled, -Returned"]` | **Deterministically compiles KPI exclusions** into generated SQL — the LLM literally cannot forget to exclude cancelled orders! |

```lookml
view: retail_fct_orders_certified {
  sql_table_name: `kc_ai_workshop.retail_fct_orders_certified` ;;
  label: "Certified Retail Orders"
  description: "GOLD certified order fact table synced to Knowledge Catalog (~4h Looker Core auto-sync)."

  dimension: internal_user_surrogate {
    type: number
    hidden: yes  # Excluded from Conversational Analytics Explore context
    sql: ${TABLE}.user_id ;;
  }

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
    label: "Sales Region"
    synonyms: ["geo", "market", "territory"]
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
    allowed_value: { label: "Complete" value: "Complete" }
    allowed_value: { label: "Processing" value: "Processing" }
    allowed_value: { label: "Cancelled" value: "Cancelled" }
    allowed_value: { label: "Returned" value: "Returned" }
  }

  measure: net_realized_margin {
    type: sum
    sql: ${TABLE}.gross_margin_usd ;;
    filters: [status: "-Cancelled, -Returned"]
    value_format_name: usd
    label: "Net Realized Margin"
    synonyms: ["realized margin", "net profit dollars"]
    description: "Total gross margin excluding Cancelled and Returned orders."
  }
}
```

### Bounding Explore Data Agents (`<= 5` Explores) & Dashboard `agent:` Binding

When wiring Looker Core into a Conversational Analytics **Explore Data Agent**, enforce three architectural rules:

1. **Keep Each Agent to `<= 5` Curated Explores:** Attaching 25 sprawling Explores containing 400 unhidden fields each floods the model's context window, causes ambiguous Explore selection when two Explores share a similar `revenue` measure, and degrades accuracy and latency. Create focused, domain-scoped Explore Data Agents (`retail_margin_data_agent`, `credit_risk_data_agent`) holding **at most `5` Explores** each, and orchestrate cross-domain questions via multi-agent routing ([Lecture 07](07_gemini_enterprise_federation_and_a2a.md) & [Lecture 08](08_adk_agents_hosted_mcp_and_safety.md)).
2. **Bind Agents Directly to LookML Dashboards (`agent:`):** Adding a single line — **`agent: retail_margin_data_agent`** — inside a LookML dashboard file ([`data/lookml_sample/executive_margin.dashboard.lkml`](../data/lookml_sample/executive_margin.dashboard.lkml)) pins the exact governed Data Agent to executive readers viewing that dashboard so follow-up questions obey identical LookML measures and access filters:

```yaml
- dashboard: executive_retail_margin
  title: Executive Retail Margin (Conversational Analytics Enabled)
  layout: newspaper
  agent: retail_margin_data_agent
  elements:
  - title: Net Realized Margin by Region
    name: Net Realized Margin by Region
    model: retail_analytics
    explore: retail_fct_orders_certified
    type: looker_column
    fields: [retail_fct_orders_certified.region, retail_fct_orders_certified.net_realized_margin]
```

3. **Route Looker Strictly Through `DataChatService.Chat` (`v1`), NOT `QueryData` (`v1beta`):** When calling the Conversational Analytics API (`geminidataanalytics.googleapis.com`) programmatically against Looker Explores, always target **`DataChatService.Chat` (`v1`)** with `LookerExploreReferences` (`looker_instance_uri`, `lookml_model`, `explore`). Never call `DataChatService.QueryData` (`v1beta`) for Looker — `QueryData` serves only the six operational database engines (detailed in [Lecture 06](06_conversational_analytics_and_data_agents.md)).

```python
from collections.abc import Sequence

MAX_LOOKER_EXPLORES_PER_AGENT = 5


def build_looker_explore_references(
    instance_uri: str,
    explores: Sequence[tuple[str, str]],
) -> dict:
    """Validate <= 5 Looker Explores and build a DataChatService.Chat v1 datasource config."""
    if not instance_uri.startswith("https://"):
        raise ValueError("Looker instance URI must use HTTPS.")
    if not (1 <= len(explores) <= MAX_LOOKER_EXPLORES_PER_AGENT):
        raise ValueError(
            f"Looker Explore Data Agents should bind 1..{MAX_LOOKER_EXPLORES_PER_AGENT} Explores; "
            f"received {len(explores)}."
        )
    return {
        "api_method": "DataChatService.Chat",  # v1 (QueryData does NOT support Looker)
        "datasource_references": {
            "looker": {
                "explore_references": [
                    {
                        "looker_instance_uri": instance_uri.rstrip("/"),
                        "lookml_model": model,
                        "explore": explore,
                    }
                    for model, explore in explores
                ]
            }
        },
    }
```

## Operational Quotas, Sync Latency & Federation Cost Formulas

Cross-cloud architectures fail silently when engineers ignore **sync-lag stacking** or compare zero-copy federation blindly against ETL copying without doing the egress arithmetic.

### End-to-End Freshness Lag Stacking

When a metric definition or table schema moves through chained metadata bridges, total catalog staleness is the **sum of sequential sync windows**:

$$
L_{\text{total}} = L_{\text{upstream build}} + L_{\text{connector sync}} + L_{\text{catalog index}} + L_{\text{cache ttl}}
$$

- For **`dbt Core` in CI/CD**: pushing `metadataJobs` + OpenLineage v1 right inside the post-`dbt build` job achieves `L_connector_sync ~ 1–3 min` (event-driven, zero schedule wait).
- For **Looker Core**: managed auto-sync runs at `~4h` cadence, so a newly added LookML `synonyms` entry takes up to `~4` hours to appear in Knowledge Catalog search (though Looker Explore Data Agents reading LookML directly see deployed production branches immediately).
- For **Unity Catalog & Snowflake Horizon (BigQuery DTS)**: a `6h` schedule means newly tagged PII tables on Databricks could remain untagged in Knowledge Catalog for up to `6` hours unless you shorten the DTS schedule for sensitive schemas *and* enforce the source engine's own native RBAC at query time!

### Zero-Copy Federation vs. Full ETL Copy Cost Model

Consider an SAP BDC or external lakehouse dataset of size \(S_{\text{total}}\) TiB where analytics queries read only a hot fraction \(f_{\text{hot}} \in (0, 1]\) across \(Q\) monthly queries, compared against copying the full table daily (\(30\) refreshes/month) with cross-cloud egress rate \(r_{\text{egress}}\) (illustrative example: \$0.08/GiB = \$81.92/TiB; always check live vendor egress tariffs) and BigQuery active storage \(r_{\text{stor}} \approx 20\) USD/TiB-month:

$$
\text{Cost}_{\text{zero-copy,USD}} = Q \cdot (S_{\text{total}} \cdot f_{\text{hot}}) \cdot (r_{\text{egress}} + 6.25), \qquad \text{Cost}_{\text{daily-copy,USD}} = 30 \cdot S_{\text{total}} \cdot r_{\text{egress}} + S_{\text{total}} \cdot r_{\text{stor}} + Q \cdot (S_{\text{total}} \cdot f_{\text{hot}}) \cdot 6.25
$$

```python
s_tib = 1.0            # 1 TiB SAP BDC finance table
f_hot = 0.02           # Typical filtered BI/agent query reads 2% (20 GiB) via partition pruning
r_egress_tib = 81.92   # Illustrative cross-cloud egress USD / TiB (verify live contract rate)
r_bq_scan_tib = 6.25   # BigQuery on-demand list rate from pricing.json
r_bq_stor_tib = 20.0   # Illustrative active storage USD / TiB-month

for q in (100, 500, 2_000):
    zero_copy = q * (s_tib * f_hot) * (r_egress_tib + r_bq_scan_tib)
    daily_full_copy = 30 * s_tib * r_egress_tib + s_tib * r_bq_stor_tib + q * (s_tib * f_hot) * r_bq_scan_tib
    print(f"Q={q:>4}/mo | Zero-copy: ${zero_copy:>8.2f} | Daily full copy: ${daily_full_copy:>8.2f}")
# Q= 100/mo | Zero-copy: $  176.34 | Daily full copy: $ 2490.10  (Zero-copy wins by 14x!)
# Q= 500/mo | Zero-copy: $  881.70 | Daily full copy: $ 2540.10  (Zero-copy wins!)
# Q=2000/mo | Zero-copy: $ 3526.80 | Daily full copy: $ 2727.60  (High-QPS favors incremental cache/materialization!)
```

Look at the crisp crossover insight: **zero-copy BigLake Delta Sharing** dominates overwhelmingly for low-to-moderate query volume, exploratory ERP lookups, and strict single-copy governance (`Q <= 1,500` in this example). Once an executive dashboard or conversational agent hits the exact same external slice thousands of times per month, combine zero-copy federation with **incremental** BigQuery materialized summaries (only transferring changed rows!) or **BI Engine** caching to prevent repeated cross-cloud egress.

## Break-It Scenarios & Incident Postmortems

### Incident 01: Static Service Account JSON Key Blocked & Leaked in Vendor Ticket

**Symptom:** An integration consultant attempted to connect SAP BDC to Google Cloud by running `gcloud iam service-accounts keys create sap-key.json`. In production, Org Policy `constraints/iam.disableServiceAccountKeyCreation` blocked the command; in an unhardened sandbox project, the key was generated and accidentally pasted into an external support ticket.

**Root Cause:** Relying on legacy static SA JSON private keys instead of keyless **Workload Identity Federation (`WIF`)** and short-lived STS tokens.

**Remediation:**

1. Immediately revoke/delete any leaked key (`gcloud iam service-accounts keys delete`) and rotate downstream Delta Share tokens in Secret Manager.
2. Enforce `constraints/iam.disableServiceAccountKeyCreation` at the Organization/Folder root.
3. Migrate SAP BDC federation strictly to **WIF** with a tenant-pinned OIDC attribute condition, storing only the Delta Sharing profile reference in Secret Manager.

### Incident 02: Unmapped Snowflake Tag Silently Exposed PII to AI Search

**Symptom:** A Snowflake data engineer tagged a new customer export table `DATA_CLASS = 'HIGHLY_SENSITIVE_GDPR'`. After the `6h` BigQuery DTS Horizon sync ran, the table appeared inside Knowledge Catalog with `classification = 'INTERNAL'` because the normalization script used `VENDOR_SENSITIVITY_MAP.get(tag, "INTERNAL")`!

**Root Cause:** **Fail-open** default tag mapping. Because `'highly_sensitive_gdpr'` was missing from the lookup dictionary, the mapper quietly downgraded a regulated table to `INTERNAL`.

**Remediation:**

1. Change the normalization mapper to **fail-closed** (`default="RESTRICTED_PII"`), logging an alert to data stewards whenever an unseen vendor tag appears.
2. Add a negative unit test asserting that `None`, `""`, and `"UNKNOWN_NEW_TAG"` all normalize to `"RESTRICTED_PII"`.

### Incident 03: Looker Explore Data Agent Hallucinated Filters & Called `QueryData`

**Symptom:** Two bugs crippled a Looker Conversational Analytics rollout: (1) users asking for *"US market realized profit"* got `0` rows because the agent queried `WHERE status = 'completed'` across a 14-Explore agent stuffed with 320 raw columns including `user_id` surrogate keys; (2) a custom Python backend calling `DataChatService.QueryData` against Looker returned an unsupported-datasource error.

**Root Cause:** Missing LookML curation (`allowed_value`, `synonyms`, `hidden: yes`, and measure-level `filters`), binding `14` Explores (nearly 3x the `<= 5` recommendation), and routing Looker to `QueryData` (`v1beta`, operational DBs only) instead of `DataChatService.Chat` (`v1`).

**Remediation:**

1. Curate `retail_orders.view.lkml` with `label`, `description`, `synonyms`, `hidden: yes` on surrogate keys, explicit `allowed_value` entries, and `filters: [status: "-Cancelled, -Returned"]` directly on `net_realized_margin`.
2. Split the 14-Explore monolith into focused agents holding **`<= 5` Explores** each and bind `agent: retail_margin_data_agent` in `executive_margin.dashboard.lkml`.
3. Route all Looker Core API calls strictly through **`DataChatService.Chat` (`v1`)**.

### Incident 04: `dbt Core` Catalog Drift When `catalog.json` Was Omitted

**Symptom:** After a dbt refactor added `discount_usd` via a macro-generated projection without updating `schema.yml`, the CI extractor reading only `manifest.json` stopped advertising `discount_usd`, causing NL2SQL queries referencing discounts to fail or ignore the column.

**Root Cause:** `manifest.json` contains only *declared* YAML column entries; it does not reflect unannotated physical columns produced at compile/runtime unless paired with `catalog.json` (from `dbt docs generate`) and BigQuery's native `@bigquery` `schema` aspect.

**Remediation:**

1. Run `dbt docs generate` in CI to produce fresh `catalog.json` alongside `manifest.json`, and let BigQuery's `@bigquery` system ingestion own the physical `schema` aspect while dbt `metadataJobs` update *only* custom governance aspects (`aspectKeys=[aspect_key, "dataplex-types.global.overview"]`) with `delete_missing_aspects=False`.
2. Add a CI completeness check failing PRs whenever a `GOLD` certified dbt model contains physical columns in `catalog.json` missing descriptions in `manifest.json`.

## Architectural Design Trade-Offs

### Where Should Business Metrics Live Across dbt, Looker & Knowledge Catalog?

Multi-tool stacks often have **three** places capable of defining *Net Realized Margin*: dbt MetricFlow, Looker LookML, and Knowledge Catalog Business Glossaries. Without a clear ownership rule, teams experience "semantic layer sprawl" where all three drift apart.

| Stack Pattern | Single Authoring Source of Truth | Sync Flow | Trade-Off |
| :--- | :--- | :--- | :--- |
| **Looker-First BI Enterprise** | **LookML** (`views` / `explores` / `measures`) | LookML -> `~4h` auto-sync -> Knowledge Catalog + Explore Data Agents | Strongest deterministic SQL & symmetric aggregates; requires Looker Core licensing. |
| **dbt-First Warehouse Stack** | **dbt Core** (`schema.yml` + MetricFlow) | `dbt build` CI -> `metadataJobs` + OpenLineage v1 -> Knowledge Catalog -> BQ Data Agents | Full GitOps engineering workflow; zero BI vendor lock-in; requires CI sync pipeline. |
| **Federated Multi-Cloud (Unity + Horizon + SAP + BQ)** | **Each source owns local schema; Knowledge Catalog owns global glossary & canonical aspects** | Managed DTS (`6h`) + ORD/CSN (`WIF`) + Looker (`~4h`) -> Knowledge Catalog | Preserves domain autonomy across clouds; adds `4–6h` metadata convergence latency. |

Never allow two-way uncoordinated human editing of the *same* field in two UIs. Pick **one authoring master per attribute** (for instance: dbt owns `retail_fct_orders_certified` column descriptions; Knowledge Catalog stewards own `kc-data-sensitivity` and cross-system Business Glossary terms; LookML owns BI measure `filters` and `synonyms`) and flow updates strictly one way via automated sync.

### Managed BigQuery DTS Connectors vs. Custom OpenLineage / `metadataJobs` Scripts

Prefer **managed BigQuery DTS connectors** whenever a first-party connector exists (Databricks Unity Catalog, Snowflake Horizon, PostgreSQL, MySQL, Oracle, SQL Server) because Google maintains schema mapping, retries, pagination, and Secret Manager integration with zero servers to patch. Build a **custom connector** (`metadataJobs` + OpenLineage v1) only for CI-native build artifacts (`dbt Core` `manifest.json` where immediate post-merge sync beats a 6-hour timer) or proprietary internal catalogs with no managed connector.

## Self-Check Review Questions

1. **dbt Artifacts & Scope:** What distinct information comes from `dbt Core`'s `manifest.json` versus `catalog.json`, and what happens if a single combined OpenLineage v1 event hits `5.4 MB`?
2. **Multi-Cloud Credential Hygiene:** Name the recommended authentication mechanism for (a) Databricks Unity Catalog DTS transfers, (b) Snowflake Horizon DTS transfers, and (c) SAP BDC federation — and state why exported GCP service account JSON keys must never be used.
3. **Snowflake Semantic Views & Tag Safety:** Why do we set `include_semantic_views: true` in `snowflake_horizon_transfer.json`, and what should `normalize_sensitivity_tag("NEW_FINRA_RESTRICTED")` return when that tag is not yet in `VENDOR_SENSITIVITY_MAP`?
4. **SAP BDC Standards:** Distinguish the roles of **`ORD`**, **`CSN`**, and **BigLake Delta Sharing** inside an SAP BDC federation blueprint.
5. **Looker Core AI Curation:** How does setting `filters: [status: "-Cancelled, -Returned"]` on a LookML `measure` improve NL2SQL reliability compared to writing *"remember to exclude cancelled orders"* in a free-text prompt, and what does `hidden: yes` accomplish?
6. **Looker Agent Limits & API Routing:** What is the recommended auto-sync cadence for Looker Core metadata, the maximum recommended number of Explores per Looker Explore Data Agent, the LookML dashboard binding key, and the required `geminidataanalytics` RPC?

### Concise Answer Key

1. `manifest.json` stores *declared intent* (model/column descriptions, `tags`, `meta`, `depends_on` DAG, and MetricFlow `metrics`); `catalog.json` stores *physical warehouse facts* (actual column names/types including unannotated `SELECT *` columns, plus stats). A `5.4 MB` OpenLineage v1 event is **rejected** for exceeding the **`5 MB` hard payload cap**; emit one event per model (or shard under `4 MB`) and omit huge raw SQL blobs.
2. (a) **OAuth M2M** client secret stored in Secret Manager; (b) **RSA key-pair** stored in Secret Manager; (c) **Workload Identity Federation (`WIF`)** exchanging short-lived external OIDC tokens via Google STS (plus Delta Share profile in Secret Manager). Static SA JSON keys never expire automatically and violate `constraints/iam.disableServiceAccountKeyCreation`.
3. `include_semantic_views: true` harvests Snowflake's curated logical metrics, relationships, and `verified_queries` instead of forcing agents to interpret raw tables. `normalize_sensitivity_tag("NEW_FINRA_RESTRICTED")` must **fail closed** and return **`"RESTRICTED_PII"`** until a steward maps it explicitly.
4. **`ORD`** (Open Resource Discovery) exposes the discoverable JSON catalog of SAP BDC Data Products and owners; **`CSN`** (Core Schema Notation) conveys rich ERP business labels, currency/unit semantics, hierarchies, and keys; **BigLake Delta Sharing** mounts the underlying Delta/Parquet data into BigQuery **zero-copy** without nightly ETL duplication.
5. LookML measure `filters` compile the exclusion predicate **deterministically** into every generated SQL query so the LLM cannot forget or misspell it. `hidden: yes` strips surrogate keys and helper columns (`internal_user_surrogate`) from Conversational Analytics context, reducing token usage and preventing bad field picks.
6. Looker Core metadata auto-syncs roughly every **`4` hours (`~4h`)** with bidirectional lineage; bind **`<= 5` Explores** per Explore Data Agent; attach an agent to a LookML dashboard using **`agent: <agent_name>`**; and invoke **`DataChatService.Chat` (`v1`)** (never `QueryData`, which supports only the six operational database engines).

## Companion Labs, Primers & Official Documentation

### Workshop Companions

- [Module 05 Overview](../05_managed_connectivity_and_cross_cloud_federation/README.md) · Lessons [`05.1`](../05_managed_connectivity_and_cross_cloud_federation/05.1_dbt_core_semantic_ingestion_and_openlineage/README.md), [`05.2`](../05_managed_connectivity_and_cross_cloud_federation/05.2_databricks_unity_and_snowflake_horizon_federation/README.md), [`05.3`](../05_managed_connectivity_and_cross_cloud_federation/05.3_sap_bdc_csn_and_biglake_delta_sharing/README.md), [`05.4`](../05_managed_connectivity_and_cross_cloud_federation/05.4_looker_core_lookml_autosync_and_explore_agents/README.md)
- Blueprints & samples: [`data/dbt_sample/manifest.json`](../data/dbt_sample/manifest.json) · [`data/connector_specs/databricks_unity_transfer.json`](../data/connector_specs/databricks_unity_transfer.json) · [`data/connector_specs/snowflake_horizon_transfer.json`](../data/connector_specs/snowflake_horizon_transfer.json) · [`data/connector_specs/sap_bdc_csn_delta_sharing.json`](../data/connector_specs/sap_bdc_csn_delta_sharing.json) · [`data/lookml_sample/retail_orders.view.lkml`](../data/lookml_sample/retail_orders.view.lkml) · [`data/lookml_sample/executive_margin.dashboard.lkml`](../data/lookml_sample/executive_margin.dashboard.lkml)
- Architecture & quick reference: [ADR-05](../architectures/05_adr_cross_cloud_and_looker_bridge.md) · [Cheatsheet 05](../cheatsheets/05_cross_cloud_and_looker_sync.md) · Previous: [Lecture 04](04_domains_products_and_event_governance.md) · Next (Part II): [Lecture 06 — Conversational Analytics & BigQuery Data Agents](06_conversational_analytics_and_data_agents.md)

### Foundational Repository Primers

- [06 · From EDA to Data Contracts](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) — cross-system schema contracts and canonical type normalization
- [04 · Context Engineering](../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) — reducing field-space noise and bounding semantic context
- [05 · GraphRAG and Structured Retrieval](../../../learning/13-retrieval-augmented-generation/05_graphrag_and_structured_retrieval.ipynb) — unified semantic graphs spanning heterogeneous sources
- [09 · Distributed Aggregation and Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) — trade-offs between in-place federated scans and materialized rollups

### Official Google Cloud Documentation

| Topic | Documentation |
| :--- | :--- |
| Managed Connectivity | [Managed connectivity overview](https://docs.cloud.google.com/knowledge-catalog/docs/managed-connectivity-overview) · [Metadata connectors](https://docs.cloud.google.com/knowledge-catalog/docs/connectors) · [Manage connector jobs](https://docs.cloud.google.com/knowledge-catalog/docs/manage-connector-jobs) · [Develop custom connector](https://docs.cloud.google.com/knowledge-catalog/docs/develop-custom-connector) |
| `dbt Core` & OpenLineage | [Import metadata from dbt](https://docs.cloud.google.com/knowledge-catalog/docs/dbt-transfer) · [Import metadata](https://docs.cloud.google.com/knowledge-catalog/docs/import-metadata) · [OpenLineage integration](https://docs.cloud.google.com/knowledge-catalog/docs/open-lineage) |
| Databricks & Snowflake | [Databricks Unity Catalog transfer](https://docs.cloud.google.com/knowledge-catalog/docs/databricks-unity-transfer) · [Snowflake Horizon transfer](https://docs.cloud.google.com/knowledge-catalog/docs/snowflake-horizon-transfer) · [Cloud Storage discovery](https://docs.cloud.google.com/knowledge-catalog/docs/cloud-storage-discovery) |
| SAP BDC (Preview) | [Manage SAP BDC metadata](https://docs.cloud.google.com/knowledge-catalog/docs/manage-sap-bdc-metadata) · [Publish Data Products to SAP](https://docs.cloud.google.com/knowledge-catalog/docs/publish-data-products-sap) |
| Looker Core & CA Bridge | [Manage Looker Core metadata](https://docs.cloud.google.com/knowledge-catalog/docs/manage-looker-core-metadata) · [Connect Looker (CA API)](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/connect-looker) · [Looker authored context](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-looker) · [Render Looker data](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/render-looker-data) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
