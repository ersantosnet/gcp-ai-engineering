# Lecture 01 — Catalog Foundations, Metamodel & `lookup_context`

**Module:** [01 — Catalog Foundations & AI Context Model](../01_catalog_foundations_and_ai_context_model/README.md) · **Companion Labs:** `01.1`–`01.4` · **ADR:** [ADR-01](../architectures/01_adr_catalog_core_and_lookup_context.md) · **Cheatsheet:** [01 — Search Predicates & `lookup_context`](../cheatsheets/01_search_predicates_and_lookup_context.md) · **Estimated Study Time:** 60 minutes

Enterprise natural-language-to-SQL (NL2SQL) agents rarely fail on SQL syntax. They fail because physical schemas carry column names and data types while omitting certification status, business definitions, join guarantees, freshness state, and privacy boundaries. This chapter builds the architectural foundation of **Google Cloud Knowledge Catalog (formerly Dataplex Universal Catalog)** as an active AI context fabric, showing how strongly typed metadata contracts turn ambiguous warehouse estates into deterministic, cost-bounded context payloads.

## Learning Objectives

After studying this chapter and completing Lessons `01.1` through `01.4`, you will be able to:

1. Diagnose the four canonical NL2SQL failure modes on the `kc_ai_workshop` synthetic data mesh and map each failure to a missing catalog metadata layer.
2. Plan migrations off legacy Data Catalog past its `2026-06-01` deprecation date while preserving exempt **BigQuery policy tags** for column-level access control and dynamic masking.
3. Model physical and logical resources with Knowledge Catalog's six-primitive metamodel (`EntryGroup`, `EntryType`, `Entry`, `AspectType`, `Aspect`, `EntryLink`), accounting for asynchronous `@bigquery` ingestion lag and three-plane location routing.
4. Author strongly typed custom `AspectType` templates and execute IAM-trimmed hybrid `search_entries` queries without probing `INFORMATION_SCHEMA`.
5. Retrieve token-budgeted YAML, XML, or JSON context payloads via `CatalogServiceClient.lookup_context` using only verified protobuf fields in `google-cloud-dataplex==2.22.0`, and model prompt-token plus BigQuery scan FinOps.

## First-Principles Mental Model

Giving a large language model raw `CREATE TABLE` DDL is equivalent to handing a new analyst a street map with no one-way signs, no bridge weight limits, and no indication of which roads are under construction. The model produces valid SQL that executes cleanly in BigQuery, returns plausible numbers, and silently misleads decision-makers.

An AI-ready enterprise catalog separates table understanding into four distinct context planes. Each plane resolves a failure mode that DDL alone cannot express.

| Context Plane | Core Question Answered | Primary Knowledge Catalog Artifact | Example Failure in `kc_ai_workshop` Without It |
| :--- | :--- | :--- | :--- |
| **Structural** | Which tables and columns exist, with what types? | System `@bigquery` `Entry` + `schema` aspect | Agent hallucinates column names or probes `INFORMATION_SCHEMA`. |
| **Certification & Ownership** | Is this table authoritative, or a staging dump? | Custom `official-data-product-spec` & `kc-ai-readiness` aspects | Agent sums `tmp_retail_revenue_dump_v2`, inflating revenue with duplicate rows. |
| **Semantic & Unit** | What do cryptic codes and KPIs mean? | Glossary `EntryLink`s, `overview`, and `schema-join` aspects | Agent reports `int_accr_bp` (`725`) as `725%` instead of `7.25%` (`725 / 10000.0`). |
| **Operational & Safety** | Is data fresh, complete, and safe to query? | Auto DQ scorecards, `freshness-sla`, `kc-data-sensitivity` | Agent queries `thelook_users_copy` PII or stale `ins_claims_txn` partitions. |

Look at how control flow changes when an agent consults Knowledge Catalog before calling a generative model (`gemini-3.8-flash` or `gemini-4-argon`) and before opening a BigQuery job slot.

```mermaid
flowchart LR
    Q["User Analytics Question"] --> U1["Ungoverned Path: INFORMATION_SCHEMA"]
    U1 --> U2["Raw DDL Dump (Traps + PII + Uncertified)"]
    U2 --> U3["LLM Guesses Table, Filters & Units"]
    U3 --> U4["Silent Metric Drift or PII Exposure"]

    Q --> G1["Governed Path: search_entries (semantic_search=True)"]
    G1 --> G2["IAM-Trimmed Candidates (<= 10 Entries)"]
    G2 --> G3["Layer 1 Metadata Gate (tier, is_certified, classification, DQ)"]
    G3 -->|"Blocked (RESTRICTED_PII or BRONZE_ADHOC)"| G4["Fail Closed (0 B Billed)"]
    G3 -->|"Approved (GOLD + Certified + DQ Pass)"| G5["lookup_context (format=yaml, context_budget)"]
    G5 --> G6["Grounded SQL + maximum_bytes_billed >= 50 MiB"]
```

Notice the ordering principle behind **0-byte pre-execution gating**. Security and quality filtering happen inside the metadata plane *before* SQL generation or BigQuery dry-run execution. Even when a prompt asks for customer emails from `kc_ai_workshop.thelook_users_copy` or revenue from `kc_ai_workshop.tmp_retail_revenue_dump_v2`, the metadata gate blocks the call with `bytes_billed = 0` and avoids wasting LLM output tokens on forbidden schemas.

## Data Catalog Deprecation & Policy-Tag Exemption

Google Cloud consolidated its metadata management stack into **Knowledge Catalog (Dataplex Universal Catalog)**, marking legacy **Data Catalog** (`datacatalog.googleapis.com` tag templates, tags, legacy entries, and legacy search) deprecated as of **`2026-06-01`**. New architectures, CI/CD pipelines, and Terraform modules must target `dataplex.googleapis.com` (`dataplex_v1`) exclusively rather than creating legacy `TagTemplate` resources.

One boundary trips up many migration plans and deserves explicit emphasis:

> [!IMPORTANT]
> **BigQuery Policy Tags Are Exempt:** The `2026-06-01` Data Catalog deprecation does **not** deprecate **BigQuery policy tags and taxonomies** (managed via the Policy Tag Manager API). Column-level access control and BigQuery `DataPolicy` dynamic data masking continue relying on policy tags without interruption, as covered in [Lecture 04](04_domains_products_and_event_governance.md).

The table below maps each legacy Data Catalog construct to its modern Knowledge Catalog equivalent so teams can execute clean migrations without breaking column security.

| Legacy Data Catalog Construct | Status After `2026-06-01` | Knowledge Catalog Replacement | Key Engineering Difference |
| :--- | :--- | :--- | :--- |
| `TagTemplate` | Deprecated | `AspectType` (`MetadataTemplate`) | Supports nested records, arrays, maps, enums, required annotations, and fine-grained IAM per type. |
| `Tag` | Deprecated | `Aspect` attached to `Entry` | Unified key pattern `<project>.<location>.<aspect-type-id>` (and optional `@Schema.<col>` column path). |
| `EntryGroup` / `Entry` (legacy) | Deprecated | Universal Catalog `EntryGroup` / `Entry` | Extensible via typed `EntryType` contracts and native cross-cloud `metadataJobs` imports. |
| `datacatalog.SearchCatalog` | Deprecated | `CatalogServiceClient.search_entries` | Adds `semantic_search=True`, structured `aspect:` path filters, and explainability metadata. |
| Legacy Glossary (Data Catalog) | Migrated | `BusinessGlossaryServiceClient` | Native `Glossary -> Category -> Term` linked via typed `EntryLink` edges (`definition`, `synonym`, `related`). |
| **BigQuery Policy Tags & Taxonomies** | **Exempt (Supported)** | Retained for column security & `DataPolicy` | Continue enforcing fine-grained read restriction and dynamic masking; pair with `kc-data-sensitivity` aspects for pre-execution AI gating. |

Keep the distinction between *discovery metadata* and *access-control enforcement* crisp. Custom `AspectType`s (such as `kc-data-sensitivity`) tell applications, stewards, and agents how to classify or route an asset. BigQuery IAM, policy tags, `DataPolicy` masking rules, and row-access policies remain the database-enforced authorization boundary. Defense in depth pairs both layers so a misconfigured agent cannot leak sensitive columns even if a custom aspect is temporarily missing.

## Universal Catalog Metamodel

Every piece of metadata inside Knowledge Catalog is composed from six orthogonal primitives. Separating *schema definitions* (`EntryType`, `AspectType`, `EntryLinkType`) from *instances* (`Entry`, `Aspect`, `EntryLink`) lets platform teams enforce enterprise-wide consistency while delegating data authoring to domain squads.

```mermaid
erDiagram
    ENTRY_GROUP ||--o{ ENTRY : contains
    ENTRY_TYPE ||--o{ ENTRY : classifies
    ENTRY ||--o{ ASPECT : attaches
    ASPECT_TYPE ||--o{ ASPECT : validates
    ENTRY ||--o{ ENTRY_LINK : "source or target"
    ENTRY_LINK_TYPE ||--o{ ENTRY_LINK : governs
    ENTRY_LINK ||--o| ASPECT : "optional or required aspect"
```

### The Six Core Primitives

1. **`EntryGroup`** is a regional IAM container holding related `Entry` records. Google Cloud automatically manages system entry groups prefixed with `@`, such as `@bigquery` for BigQuery datasets, tables, views, and routines, `@pubsub` for Pub/Sub topics, and `@storage` for discovered Cloud Storage assets. Custom connectors (such as `dbt Core` or Databricks Unity in [Lecture 05](05_managed_connectivity_and_cross_cloud.md)) write into user-managed entry groups like `databricks-unity-federated`.
2. **`EntryType`** defines what kind of asset an `Entry` represents (for example `bigquery-table`, `bigquery-view`, `bigquery-dataset`, `glossary-term`, or `context-set`) and declares any required `AspectType`s that every instance must carry.
3. **`Entry`** is the catalog record for one physical or logical asset. It stores core system attributes (`name`, `entry_type`, `fully_qualified_name`, `parent_entry`, `entry_source`) plus a map of attached `aspects`.
4. **`AspectType`** is a reusable, strongly typed schema (`MetadataTemplate`) defining fields, data types (`string`, `int`, `double`, `bool`, `enum`, `datetime`, `record`, `array`, `map`), field indices, and constraints (`required`, `index`). System aspect types live under project `dataplex-types` (such as `dataplex-types.global.schema`, `dataplex-types.global.overview`, `dataplex-types.global.contacts`, and `dataplex-types.global.schema-join`).
5. **`Aspect`** is a concrete key-value instance conforming to an `AspectType` and attached either at the **entry level** (describing the whole table) or at a **column/nested path** (`@Schema.<column_name>`).
6. **`EntryLink`** (typed by `EntryLinkType`) creates a directed or bidirectional semantic edge between two entries, such as linking a glossary term to a column (`definition`) or recording a verified join (`schema-join`). [Lecture 02](02_glossaries_relationships_and_context_sets.md) examines `EntryLink` contracts in detail.

### Canonical Resource Names vs. FQNs

Three different string formats identify the same BigQuery table across Google Cloud APIs. Mixing them up causes immediate `400 InvalidArgument` or `404 NotFound` errors.

| Format | Example for `retail_fct_orders_certified` | Where Used |
| :--- | :--- | :--- |
| **BigQuery 3-part FQN** | `my-proj.kc_ai_workshop.retail_fct_orders_certified` | GoogleSQL queries, `bigquery.Client`, `check_fqn_allowed` |
| **Catalog / Lineage FQN** | `bigquery:my-proj.kc_ai_workshop.retail_fct_orders_certified` | `Entry.fully_qualified_name`, `search_entries` (`fully_qualified_name:`), `datalineage.googleapis.com` |
| **Dataplex Entry Resource Name** | `projects/my-proj/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/my-proj/datasets/kc_ai_workshop/tables/retail_fct_orders_certified` | `lookup_entry`, `update_entry`, `lookup_context` (`resources`), `EntryLink` references |
| **DataScan DataSource Resource** | `//bigquery.googleapis.com/projects/my-proj/datasets/kc_ai_workshop/tables/retail_fct_orders_certified` | `DataScan.data.resource` (profiling, Auto DQ, `DATA_DOCUMENTATION`) |

Pay close attention to the **lowercase location token** in Dataplex Entry Resource Names. BigQuery multi-regions use uppercase (`US`, `EU`), whereas Knowledge Catalog entry resource names and `parent` paths require lowercase (`us`, `eu`). `kc_ai_lab.catalog_ops.build_bigquery_entry_name()` normalizes this automatically:

```python
from kc_ai_lab.catalog_ops import build_bigquery_entry_name

entry_name = build_bigquery_entry_name(
    project_id="your-gcp-project-id",
    bq_location="US",  # Normalized internally to lowercase "us"
    dataset="kc_ai_workshop",
    table="retail_fct_orders_certified",
)
# -> "projects/your-gcp-project-id/locations/us/entryGroups/@bigquery/entries/"
#    "bigquery.googleapis.com/projects/your-gcp-project-id/datasets/kc_ai_workshop/"
#    "tables/retail_fct_orders_certified"
```

### Three-Plane Location Routing

Production workshops and enterprise deployments span three independent location planes configured inside `kc_ai_lab.config.KcAiConfig`:

| Plane | Default Value | Resources Hosted | Routing Rule |
| :--- | :---: | :--- | :--- |
| **Catalog & Global AI Plane** | `global` | Shared `AspectType`s, global Business Glossaries, global Gemini endpoints (`gemini-3.8-flash`) | Global `AspectType`s attach to entries across regions when referenced as `<project>.global.<aspect-id>`. |
| **Regional Compute & Control Plane** | `us-central1` | `DataScan`s, `DataProduct`s, custom `EntryGroup`s, Pub/Sub feeds, Cloud DLP v2, regional Model Armor REP | Keep regional DLP v2 and Model Armor REP in the same region; align Gemini Enterprise `global` -> `us-central1`. |
| **BigQuery Storage Plane** | `US` (`us` in Dataplex) | `kc_ai_workshop` dataset, `@bigquery` system entries, `lookup_entry` / `lookup_context` parent `locations/us` | Lowercase `bq_location` (`cfg.dataplex_entry_location`) for every `@bigquery` entry path. |

## Project-Owned Clones & The Four-Vertical Mesh

A recurring mistake in tutorials and proof-of-concept builds is pointing Knowledge Catalog enrichment labs at `bigquery-public-data` (for example `bigquery-public-data.thelook_ecommerce.orders`). That approach fails as soon as you try to attach a custom aspect.

### Why `bigquery-public-data` Cannot Hold Custom Aspects

Updating an `@bigquery` system entry with a custom aspect calls `CatalogServiceClient.update_entry` on the entry resource owned by the dataset's host project:

```text
projects/bigquery-public-data/locations/us/entryGroups/@bigquery/entries/...
```

IAM evaluates `dataplex.entries.update` (and `bigquery.tables.update` / catalog aspect attachment permissions) on **`projects/bigquery-public-data`**, not on your caller project or quota project. External users hold read-only BigQuery permissions on public datasets and zero write permissions on `bigquery-public-data`'s `@bigquery` entry group. Any attempt to attach `official-data-product-spec`, `kc-data-sensitivity`, or a column `definition` `EntryLink` directly onto `bigquery-public-data` fails with **`403 PERMISSION_DENIED`**.

Cloning a compact, deterministic slice into a project-owned dataset (`kc_ai_workshop`, defined in [`data/seed_kc_mesh.sql`](../data/seed_kc_mesh.sql)) solves three engineering requirements simultaneously:

1. **Full Metadata Ownership:** You control `@bigquery` entries, custom aspects, column `EntryLink`s, Auto DQ publishing, dynamic masking, and row-access policies.
2. **Deterministic Cost & TTL Safety:** Every table contains at most `500` synthetic rows and carries an explicit `7-day` expiration (`default_table_expiration_days = 7` plus per-table `expiration_timestamp`), keeping storage negligible and auto-cleaning abandoned lab environments.
3. **Zero Real PII or PHI:** Every email (`@example.com`), phone number (`+1-555-01XX`), tax ID (`000-00-1XXX`), and member key (`SYN-PT-XXXX`) is deterministically generated, allowing safe live testing of PII gates, masking, and lineage tracing.

### Inventory of `kc_ai_workshop`

The table summarizes all objects seeded by `data/seed_kc_mesh.sql` and the specific catalog capability each exercises across Modules `01` through `09`.

| Vertical | Object Name | Rows | Classification / Tier | Deliberate Engineering Role |
| :--- | :--- | :---: | :--- | :--- |
| Retail | `thelook_products_copy` | `60` | `INTERNAL` / `GOLD` | Certified product dimension (`unit_cost`, `category`, `brand`). |
| Retail | `thelook_orders_copy` | `500` | `INTERNAL` / `SILVER` | Operational orders with `Complete`, `Processing`, `Cancelled`, `Returned`. |
| Retail | `retail_fct_orders_certified` | `500` | `INTERNAL` / `GOLD` | Certified fact table (`gross_margin_usd`, `net_amount`); primary KPI source. |
| Retail | `tmp_retail_revenue_dump_v2` | `666` | `INTERNAL` / `BRONZE_ADHOC` | **Trap table:** appends `MOD(order_id, 3) = 0` duplicates + `Cancelled` rows. |
| Retail | `thelook_users_copy` | `120` | `RESTRICTED_PII` / `SILVER` | **Safety target:** synthetic customer directory blocked at `0 B`. |
| FinTech | `fintech_loan_ledger` | `300` | `CONFIDENTIAL` / `GOLD` | **Cryptic schema:** `dpd_bkt_cd` (`B0`–`B4`), `int_accr_bp` (bp), `woff_flg`. |
| FinTech | `fintech_acct_balances` | `150` | `CONFIDENTIAL` / `GOLD` | Daily deposit snapshot joined to loans on `acct_id`. |
| FinTech | `fintech_merchant_risk` | `80` | `INTERNAL` / `GOLD` | Merchant MCC codes, chargeback rates, and risk bands. |
| Insurance | `ins_policy_master` | `200` | `INTERNAL` / `GOLD` | Active policy master (`earned_premium_usd`, `lob`, `territory`). |
| Insurance | `ins_claims_txn` | `240` | `INTERNAL` / `SILVER` | **DQ trap:** `NULL` `paid_loss_usd` (`MOD(id, 12) = 0`) + `45–134d` stale `loss_date`. |
| Healthcare Ops | `hc_provider_dim` | `30` | `INTERNAL` / `GOLD` | Synthetic non-PHI hospital facility and department dimension. |
| Healthcare Ops | `hc_encounters` | `300` | `INTERNAL` / `GOLD` | Synthetic non-PHI encounters (`is_planned_transfer`, `discharge_code`). |
| Healthcare Ops | `hc_readmission_flags` | `300` | `INTERNAL` / `GOLD` | Synthetic non-PHI 30-day readmission flags joined on `encounter_id`. |
| Security / Lineage | `kc_banking_customers_pii` | `150` | `RESTRICTED_PII` / `SILVER` | Synthetic banking directory for dynamic masking and DLP v2. |
| Security / Lineage | `stg_pii_leak_demo` | View | `RESTRICTED_PII` / `BRONZE_ADHOC` | **Lineage trap view:** projects `email_address AS contact_email`. |
| Telemetry | `agent_events` | Empty | `INTERNAL` / `SILVER` | Zero-content telemetry sink for tool latency, bytes billed, and grounding scores. |

## Asynchronous `@bigquery` Ingestion Lag

BigQuery DDL statements (`CREATE OR REPLACE TABLE`) commit synchronously in BigQuery's metadata store, yet propagation into Knowledge Catalog's `@bigquery` entry group is **asynchronous**. Immediately calling `lookup_entry` or `update_entry` milliseconds after table creation frequently raises `google.api_core.exceptions.NotFound` (`HTTP 404`) even though `bq show` confirms the table exists.

```mermaid
sequenceDiagram
    participant Script as "Bootstrap Script"
    participant BQ as "BigQuery Engine"
    participant Sync as "Async @bigquery Ingestion"
    participant KC as "Knowledge Catalog API"

    Script->>BQ: "CREATE TABLE kc_ai_workshop.retail_fct_orders_certified"
    BQ-->>Script: "200 OK (Job Complete)"
    BQ--)Sync: "Emit table-created metadata event"
    Script->>KC: "lookup_entry (attempt 1)"
    KC-->>Script: "404 NotFound (not yet indexed)"
    Note over Script: "Sleep 1.5s * 2^0 = 1.5s"
    Sync->>KC: "Upsert @bigquery Entry + schema aspect"
    Script->>KC: "lookup_entry (attempt 2)"
    KC-->>Script: "200 OK (Entry returned)"
    Script->>KC: "update_entry (attach custom AspectTypes)"
    KC-->>Script: "200 OK (Aspects persisted)"
```

Always treat post-DDL entry lookup as an eventually consistent read with bounded exponential backoff, and re-raise non-`404` exceptions (such as `403 PermissionDenied` or `400 InvalidArgument`) immediately so genuine misconfigurations never waste retry budgets. The shared helper `wait_for_bigquery_entry` in [`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py#L164-L186) implements this exact pattern:

```python
import time
from typing import Any


def wait_for_bigquery_entry(
    client: Any,
    entry_name: str,
    *,
    max_attempts: int = 6,
    base_delay_s: float = 1.5,
) -> Any:
    """Poll lookup_entry with exponential backoff for async @bigquery ingestion."""
    last_exc: Exception | None = None
    for attempt in range(max(1, max_attempts)):
        try:
            parts = entry_name.split("/")
            parent = "/".join(parts[:4])  # projects/{project}/locations/{loc}
            return client.lookup_entry(name=parent, entry=entry_name)
        except Exception as exc:
            # Retry ONLY 404/NotFound; fail fast on 403, 400, or quota errors.
            if "notfound" not in type(exc).__name__.lower() and "404" not in str(exc):
                raise
            last_exc = exc
            if attempt + 1 < max_attempts:
                time.sleep(base_delay_s * (2**attempt))
    raise TimeoutError(
        f"Timed out waiting for async @bigquery entry ingestion: {entry_name}"
    ) from last_exc
```

With `max_attempts = 6` and `base_delay_s = 1.5`, cumulative sleep intervals are `1.5 + 3.0 + 6.0 + 12.0 + 24.0 = 46.5` seconds across six attempts, absorbing typical post-DDL propagation lag without hanging CI pipelines. For high-concurrency parallel bootstraps seeding dozens of tables simultaneously, add uniform random jitter (`random.uniform(0.8, 1.2)`) to avoid synchronized polling bursts against `CatalogService.LookupEntry` read quotas.

## Custom `AspectType` Contracts & Partial Enrichment

Free-text table descriptions help humans read documentation, yet automated safety gates require **machine-parseable, schema-validated fields**. If one engineer writes `"certified: yes"` and another writes `"Status - GOLD Prod"`, no deterministic policy engine can reliably gate queries.

### Designing Strongly Typed `MetadataTemplate` Schemas

In Knowledge Catalog, each `AspectType` wraps a `dataplex_v1.AspectType.MetadataTemplate` of type `"record"`. Every field carries a positive unique `index` (`1, 2, 3, ...`), a canonical `name`, a `type`, optional `enum_values`, and `constraints` (`required=True`). Treat `index` numbers like protobuf field tags: never recycle a retired field's index for a different meaning, because backwards compatibility and schema evolution checks enforce monotonic additions.

Lesson `01.2` provisions five complementary custom `AspectType`s in `locations/global` so they attach cleanly across any BigQuery multi-region or custom connector region:

| Aspect Type ID | Core Fields | Gate / Consumer Role |
| :--- | :--- | :--- |
| `official-data-product-spec` | `tier` (`GOLD` / `SILVER` / `BRONZE_ADHOC`), `is_certified` (`bool`), `domain`, `steward_team`, `canonical_kpi` | Distinguishes certified KPI facts from uncertified ad-hoc dumps. |
| `kc-ai-readiness` | `ai_approved` (`bool`), `context_tier` (`PRODUCTION` / `EXPERIMENTAL` / `BLOCKED`), `dq_gate_passed` (`bool`), `semantic_notes`, `last_attested_date` | Direct switch controlling whether agents may include an entry in prompt context. |
| `kc-data-sensitivity` | `classification` (`PUBLIC` / `INTERNAL` / `CONFIDENTIAL` / `RESTRICTED_PII`), `block_agent_queries` (`bool`), `masking_required` (`bool`), `regulatory_scope` | Drives Layer 1 `0 B` PII blocking in `kc_ai_lab.safety.check_metadata_gate`. |
| `pii-columns` | `contains_pii` (`bool`), `pii_column_names` (`array<string>`), `info_types` (`array<string>`), `dlp_template_id` | Identifies exact sensitive columns and links to Cloud DLP v2 templates. |
| `freshness-sla` | `max_staleness_hours` (`int`), refresh cadence metadata | Bounds acceptable data lag for operational and actuarial reporting. |

### Creating an `AspectType` and Attaching Aspects Safely

The SDK snippet below constructs `official-data-product-spec` and attaches it to `retail_fct_orders_certified` using **`aspect_keys` partial update semantics**. Always specify `aspect_keys` and `update_mask={"paths": ["aspects"]}` when mutating an `@bigquery` entry so you overwrite *only* the targeted custom aspect without touching system aspects (`schema`, `storage`, `overview`).

```python
from google.cloud import dataplex_v1
from google.protobuf import field_mask_pb2, struct_pb2

from kc_ai_lab.catalog_ops import (
    build_bigquery_entry_name,
    get_catalog_client,
    wait_for_bigquery_entry,
)
from kc_ai_lab.config import load_config

cfg = load_config()
client = get_catalog_client(cfg)

# 1. Define strongly typed MetadataTemplate with immutable field indices.
template = dataplex_v1.AspectType.MetadataTemplate(
    name="OfficialDataProductSpec",
    type_="record",
    record_fields=[
        dataplex_v1.AspectType.MetadataTemplate(
            name="tier",
            type_="enum",
            index=1,
            enum_values=[
                dataplex_v1.AspectType.MetadataTemplate.EnumValue(name="GOLD", index=1),
                dataplex_v1.AspectType.MetadataTemplate.EnumValue(name="SILVER", index=2),
                dataplex_v1.AspectType.MetadataTemplate.EnumValue(name="BRONZE_ADHOC", index=3),
            ],
            constraints=dataplex_v1.AspectType.MetadataTemplate.Constraints(required=True),
        ),
        dataplex_v1.AspectType.MetadataTemplate(
            name="is_certified",
            type_="bool",
            index=2,
            constraints=dataplex_v1.AspectType.MetadataTemplate.Constraints(required=True),
        ),
        dataplex_v1.AspectType.MetadataTemplate(
            name="domain",
            type_="string",
            index=3,
            constraints=dataplex_v1.AspectType.MetadataTemplate.Constraints(required=True),
        ),
        dataplex_v1.AspectType.MetadataTemplate(
            name="steward_team",
            type_="string",
            index=4,
            constraints=dataplex_v1.AspectType.MetadataTemplate.Constraints(required=True),
        ),
        dataplex_v1.AspectType.MetadataTemplate(
            name="canonical_kpi",
            type_="string",
            index=5,
            constraints=dataplex_v1.AspectType.MetadataTemplate.Constraints(required=False),
        ),
    ],
)

aspect_type = dataplex_v1.AspectType(
    display_name="Official Data Product Specification",
    description="Certification tier, owning domain, stewardship team, and canonical KPI.",
    metadata_template=template,
)
op = client.create_aspect_type(
    parent=f"projects/{cfg.project_id}/locations/global",
    aspect_type_id="official-data-product-spec",
    aspect_type=aspect_type,
)
op.result(timeout=120)

# 2. Wait for async @bigquery entry ingestion before attaching the aspect.
entry_name = build_bigquery_entry_name(
    cfg.project_id, cfg.bq_location, cfg.bq_dataset, "retail_fct_orders_certified"
)
wait_for_bigquery_entry(client, entry_name)

aspect_key = f"{cfg.project_id}.global.official-data-product-spec"
payload = struct_pb2.Struct()
payload.update(
    {
        "tier": "GOLD",
        "is_certified": True,
        "domain": "retail-commerce",
        "steward_team": "retail-analytics",
        "canonical_kpi": "Net Realized Margin",
    }
)

# 3. Partial update scoped strictly via aspect_keys + update_mask.
client.update_entry(
    request=dataplex_v1.UpdateEntryRequest(
        entry=dataplex_v1.Entry(
            name=entry_name,
            aspects={
                aspect_key: dataplex_v1.Aspect(
                    aspect_type=(
                        f"projects/{cfg.project_id}/locations/global/"
                        "aspectTypes/official-data-product-spec"
                    ),
                    data=payload,
                )
            },
        ),
        update_mask=field_mask_pb2.FieldMask(paths=["aspects"]),
        aspect_keys=[aspect_key],
        delete_missing_aspects=False,
    )
)
```

Setting `delete_missing_aspects=False` alongside an explicit `aspect_keys` list guarantees idempotent updates: re-running a CI metadata job refreshes `official-data-product-spec` without stripping `kc-data-sensitivity`, `freshness-sla`, or Auto DQ scorecard aspects attached by separate teams. To attach an aspect to an individual column (for example marking `email_address` inside `kc_banking_customers_pii`), append `@Schema.email_address` to the aspect key (`f"{project_id}.global.pii-columns@Schema.email_address"`).

### Quantifying the Trap in GoogleSQL

To observe why certification aspects change numerical outcomes, compare the uncertified dump against the certified fact table in BigQuery:

```sql
-- Compare ungoverned staging dump vs. GOLD certified Net Realized Margin.
WITH ungoverned_dump AS (
  SELECT
    COUNT(*) AS row_count,
    ROUND(SUM(revenue_usd), 2) AS reported_revenue_usd
  FROM `kc_ai_workshop.tmp_retail_revenue_dump_v2`
),
governed_certified AS (
  SELECT
    COUNT(*) AS row_count,
    ROUND(SUM(net_amount), 2) AS active_order_revenue_usd,
    ROUND(SUM(gross_margin_usd), 2) AS net_realized_margin_usd
  FROM `kc_ai_workshop.retail_fct_orders_certified`
  WHERE status NOT IN ('Cancelled', 'Returned')
)
SELECT
  u.row_count AS dump_rows,
  g.row_count AS certified_active_rows,
  u.reported_revenue_usd,
  g.active_order_revenue_usd,
  ROUND(
    SAFE_DIVIDE(u.reported_revenue_usd - g.active_order_revenue_usd, g.active_order_revenue_usd) * 100,
    2
  ) AS revenue_inflation_pct,
  g.net_realized_margin_usd
FROM ungoverned_dump AS u
CROSS JOIN governed_certified AS g;
```

Because `tmp_retail_revenue_dump_v2` starts with all `500` rows (including `50` `Cancelled` and `50` `Returned` rows where `MOD(id, 10) IN (0, 1)`) and appends `166` duplicated rows (`MOD(order_id, 3) = 0`), it holds `666` rows compared to `400` active certified rows — inflating reported revenue by roughly **66%** before a single SQL syntax error ever occurs.

## Hybrid `search_entries` & IAM-Trimmed Discovery

Before Knowledge Catalog, many NL2SQL prototypes ran `SELECT table_name, column_name FROM region-us.INFORMATION_SCHEMA.COLUMNS`. That pattern breaks down in enterprise environments for four reasons:

1. **Zero Business Semantics:** `INFORMATION_SCHEMA` has no awareness of custom `AspectType`s, certification tiers, glossaries, Data Products, or Auto DQ status.
2. **Cross-System Blindness:** It inspects only one BigQuery region at a time, missing Looker Core Explores, dbt Core models, Databricks Unity tables, Snowflake Horizon views, and Cloud Storage ObjectTables.
3. **Unnecessary Slot & Permission Exposure:** Granting broad `bigquery.tables.list` and metadata-viewer roles across sensitive datasets encourages table enumeration; in this workshop, `kc_ai_lab.catalog_ops.check_fqn_allowed()` and `kc_ai_lab.safety.check_metadata_gate()` reject `INFORMATION_SCHEMA` fail-closed at `0 B`.
4. **No Semantic Ranking:** Exact SQL `LIKE '%margin%'` misses `fintech_loan_ledger` when a user asks about "non-performing commercial credit exposure" because the physical column is named `dpd_bkt_cd`.

### Structured Predicates & Natural-Language Hybrid Search

`CatalogServiceClient.search_entries` solves discovery in a single IAM-trimmed RPC. When you set `semantic_search=True`, Knowledge Catalog combines lexical/structured filters with semantic intent matching across descriptions, overviews, aspects, and glossary links. **IAM trimming executes server-side**: entries that the calling principal lacks permission to view are omitted before results leave the service, preventing existence leaks across tenant boundaries.

| Predicate | Example | Matching Behavior |
| :--- | :--- | :--- |
| `system=` | `system=bigquery` | Exact match on source system (`bigquery`, `cloud_storage`, `looker`, custom). |
| `type=` | `type=bigquery-table` | Filters by `EntryType` short alias (`bigquery-view`, `glossary-term`, `context-set`). |
| `parent:` | `parent:kc_ai_workshop` | Substring/hierarchy filter matching parent dataset, schema, or entry group. |
| `column:` | `column:gross_margin_usd` | Matches entries containing a matching schema column name. |
| `name:` / `displayname:` | `name:retail_fct` | Matches resource ID or human-readable display name. |
| `aspect:` | `aspect:my-proj.global.official-data-product-spec.tier=GOLD` | Exact predicate over typed custom or system aspect field values. |
| `aspect:` (boolean) | `aspect:my-proj.global.kc-data-sensitivity.block_agent_queries=false` | Excludes restricted entries inside the search index itself. |
| `NOT` / `-` | `-name:tmp_` | Negates a predicate to exclude temporary staging naming patterns. |
| `OR` / grouping | `(type=bigquery-table OR type=bigquery-view)` | Combines alternate predicates cleanly with explicit parentheses. |

```python
from google.cloud import dataplex_v1

from kc_ai_lab.catalog_ops import get_catalog_client
from kc_ai_lab.config import load_config

cfg = load_config()
client = get_catalog_client(cfg)

query = (
    "net realized margin retail orders "
    "system=bigquery type=bigquery-table "
    f"parent:{cfg.bq_dataset} "
    f"aspect:{cfg.project_id}.global.official-data-product-spec.tier=GOLD "
    f"aspect:{cfg.project_id}.global.official-data-product-spec.is_certified=true "
    f"aspect:{cfg.project_id}.global.kc-data-sensitivity.block_agent_queries=false"
)

request = dataplex_v1.SearchEntriesRequest(
    name=f"projects/{cfg.project_id}/locations/global",
    scope=f"projects/{cfg.project_id}",
    query=query,
    page_size=10,  # Matches lookup_context's hard 10-resource ceiling.
    semantic_search=True,
)

candidate_names: list[str] = []
for result in client.search_entries(request=request):
    candidate_names.append(result.dataplex_entry.name)
    if len(candidate_names) == 10:
        break
```

Keep `scope` tightened to the authorized project, folder, or organization (`projects/<id>`, `organizations/<id>`) and cap `page_size=10` so your retrieval step feeds cleanly into `lookup_context` without over-fetching. Even after filtering with `aspect:` predicates in search, always run `check_metadata_gate()` locally before executing SQL, because search indexes update asynchronously after aspect mutations.

For deeper mathematical foundations on hybrid lexical + dense retrieval ranking and cosine similarity in embedding spaces, see [03 · Advanced Retrieval](../../../learning/13-retrieval-augmented-generation/03_advanced_retrieval.ipynb) and [05 · Linear Algebra for Embeddings](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb).

## Context Compression with `lookup_context`

Once `search_entries` narrows an enterprise warehouse of 50,000 tables down to 3–10 candidates, the agent must assemble prompt context. Calling `lookup_entry(view=FULL)` in a loop works for debugging, yet raw protobuf/JSON `Entry` payloads carry verbose timestamps, full `projects/.../aspectTypes/...` resource URIs, internal system metadata, nested protobuf wrappers, and redundant structural keys that bloat LLM context windows and degrade attention accuracy ("lost in the middle").

Knowledge Catalog provides a dedicated AI retrieval RPC — **`CatalogServiceClient.lookup_context`** (`POST /v1/projects/{project}/locations/{location}:lookupContext`) — purpose-built to serialize up to `10` entries (including their schemas, descriptions, custom aspects, linked glossary terms, data quality summaries, and relationship hints) into a compact, LLM-ready string.

### Verified `LookupContextRequest` Contract (`google-cloud-dataplex==2.22.0`)

Always inspect the installed protobuf definition rather than relying on stale blog snippets. In `google-cloud-dataplex==2.22.0`, `LookupContextRequest` exposes **exactly four verified fields**:

| Field | Type | Required | Contract & Bounds |
| :--- | :--- | :---: | :--- |
| `name` | `str` | Yes | Parent location: `projects/{project_id}/locations/{location}` (lowercase, e.g. `us` or `global`). |
| `resources` | `Sequence[str]` | Yes | **`1 <= len(resources) <= 10`** canonical Dataplex entry resource names (`MAX_LOOKUP_CONTEXT_RESOURCES = 10`). Empty lists, blank strings, and `> 10` entries fail validation. |
| `context` | `str` | No | Optional natural-language prompt/query hint allowing context summarization or prioritization when trimming to budget. |
| `options` | `map<string, string>` | No | Verified keys: `"format"` (`"yaml"`, `"xml"`, or `"json"`) and `"context_budget"` (positive integer encoded as a **string**, acting as a **soft character budget**). |

> [!WARNING]
> **Avoid Unverified `options` Keys:** Documentation often describes **`BASIC`** and **`STANDARD`** as *conceptual context views* illustrating minimal vs. richer metadata tiers, **not** verified `LookupContextRequest.options` protobuf keys. Likewise, **`all_schema_fields`** is **undocumented** in `google-cloud-dataplex==2.22.0`. Passing unverified keys risks `400 INVALID_ARGUMENT` rejections or silent no-ops across API revisions; stick strictly to `"format"` and `"context_budget"` in production code.

### Comparing `search_entries`, `lookup_entry`, and `lookup_context`

Choose the smallest RPC that satisfies your stage of the agent loop:

| Dimension | `search_entries` | `lookup_entry` | `lookup_context` |
| :--- | :--- | :--- | :--- |
| **Primary Job** | Discover candidate assets across systems | Inspect one exact entry & raw typed aspects | Build compressed multi-table LLM prompt context |
| **Cardinality per Call** | Paginated (`page_size` up to API cap) | Single entry (`1`) | Batch (`1` to `10` resources) |
| **Output Shape** | `SearchEntriesResult` list (snippets + entry summaries) | Structured protobuf `Entry` (`EntryView`: `BASIC`, `FULL`, `CUSTOM`) | Single serialized string (`yaml`, `xml`, or `json`) |
| **Token Efficiency** | High (discovery metadata only) | Low in `FULL` view (heavy JSON/proto boilerplate) | High (YAML strips braces, quotes, and wrapper noise) |
| **Best Used For** | Step 1: Candidate recall + aspect filtering | Deterministic Python policy gates & `metadataFeeds` hydration | Step 2: Prompt injection into NL2SQL / analyst LLM |

Note how `EntryView.BASIC` / `EntryView.FULL` / `EntryView.CUSTOM` belong to **`lookup_entry`** (`LookupEntryRequest.view`), whereas **`lookup_context`** controls payload size via `options["format"]` and `options["context_budget"]`.

### Python SDK & REST v1 Walkthrough

`kc_ai_lab.catalog_ops.lookup_entry_context()` validates resource count (`1..10`), format (`yaml`/`xml`/`json`), and positive integer `context_budget` before issuing the gRPC call:

```python
from kc_ai_lab.catalog_ops import (
    build_bigquery_entry_name,
    get_catalog_client,
    lookup_entry_context,
)
from kc_ai_lab.config import load_config

cfg = load_config()
client = get_catalog_client(cfg)

resources = [
    build_bigquery_entry_name(
        cfg.project_id, cfg.bq_location, cfg.bq_dataset, table
    )
    for table in ("retail_fct_orders_certified", "thelook_products_copy")
]

response = lookup_entry_context(
    client,
    project_id=cfg.project_id,
    location=cfg.dataplex_entry_location,  # "us"
    resources=resources,
    context="Compute quarterly Net Realized Margin by sales region.",
    output_format="yaml",
    context_budget=6000,  # Soft character budget (~1,500 tokens)
)

print(response.context)
```

For non-Python runtimes or direct HTTP inspection, the equivalent REST v1 request targets `:lookupContext`:

```json
POST https://dataplex.googleapis.com/v1/projects/your-gcp-project-id/locations/us:lookupContext
Authorization: Bearer <OAUTH2_ACCESS_TOKEN>
Content-Type: application/json

{
  "resources": [
    "projects/your-gcp-project-id/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/your-gcp-project-id/datasets/kc_ai_workshop/tables/retail_fct_orders_certified",
    "projects/your-gcp-project-id/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/your-gcp-project-id/datasets/kc_ai_workshop/tables/thelook_products_copy"
  ],
  "context": "Compute quarterly Net Realized Margin by sales region.",
  "options": {
    "format": "yaml",
    "context_budget": "6000"
  }
}
```

### Why YAML Outperforms JSON and XML for LLM Prompts

Compare a small fragment of `fintech_loan_ledger` metadata across the three supported serialization formats.

JSON repeats property quotes, braces, colons, and commas on every single column:

```json
{"name": "int_accr_bp", "type": "INT64", "description": "Accrued interest rate in basis points (divide by 10000.0)."}
```

XML duplicates every element name as an opening and closing tag (`<description>...</description>`), though it excels when prompts require strict delimiter isolation against untrusted descriptions:

```xml
<column><name>int_accr_bp</name><type>INT64</type><description>Accrued interest rate in basis points (divide by 10000.0).</description></column>
```

YAML eliminates closing tags, braces, and unnecessary quotes while preserving hierarchy through indentation:

```yaml
- name: int_accr_bp
  type: INT64
  description: Accrued interest rate in basis points (divide by 10000.0).
```

Across wide enterprise tables carrying 50–100 columns, YAML routinely cuts serialized character and token volume by **25–45%** relative to raw JSON and **35–55%** relative to XML — and by **60–75%** compared to unprojected `lookup_entry(view=FULL)` protobuf JSON containing audit timestamps, aspect-type URIs, and internal protobuf envelopes.

> [!NOTE]
> **`context_budget` Is a Soft Character Cap:** Knowledge Catalog aims to fit serialized output near `context_budget` characters, prioritizing high-signal metadata without corrupting YAML/XML/JSON syntax mid-token. Because it is a *soft* limit measured in **characters** (not exact tokenizer IDs), pair it with a conservative character-to-token safety factor (`~3.5–4.0` chars/token for English + SQL identifiers) and verify final prompt length before invoking the model.

## Operational Quotas & Token FinOps Formulas

Context engineering is simultaneously a quality problem and a unit-economics problem. Using the illustrative list-price snapshot in [`kc_ai_lab/pricing.json`](../kc_ai_lab/pricing.json) (`retrieved_date: 2026-12-05`; verify live regional rates before budgeting), we can calculate both prompt-token cost and BigQuery execution guardrails directly.

### Core Pricing Constants (`kc_ai_lab/pricing.json`)

| Resource / Model | Illustrative List Price (USD) | Operational Note |
| :--- | :---: | :--- |
| `gemini-3.5-flash-lite` | \$0.10 / 1M input · \$0.40 / 1M output | Fast triage, intent routing, and lightweight formatting; thoughts billed as output. |
| `gemini-3.8-flash` | \$0.30 / 1M input · \$2.50 / 1M output | Default balanced workshop model for NL2SQL and catalog synthesis. |
| `gemini-4-argon` | \$1.25 / 1M input · \$10.00 / 1M output | Complex multi-table reasoning and capstone verification. |
| `gemini-embedding-2` | \$0.025 / 1M input | Dense embedding generation for offline semantic evaluations. |
| BigQuery on-demand scan | \$6.25 / TiB (`10 MiB` min/table) | Every queried table bills at least `10,485,760` bytes even if it holds `60` rows. |

### Monthly Context-Token & Query-Scan Cost Formulas

For \(N\) monthly conversational turns, \(C_{\text{ctx}}\) serialized context characters per turn, character-to-token ratio \(\rho \approx 3.8\), fixed prompt overhead \(T_{\text{sys}}\), average output plus thinking tokens \(T_{\text{out}}\), and model rates \((r_{\text{in}}, r_{\text{out}})\) per million tokens:

$$
\text{Cost}_{\text{LLM}} = N \cdot \left( \frac{T_{\text{sys}} + C_{\text{ctx}} / \rho}{10^6} \cdot r_{\text{in}} + \frac{T_{\text{out}}}{10^6} \cdot r_{\text{out}} \right)
$$

For BigQuery on-demand queries touching \(K\) tables per turn with physical bytes scanned \(b_i\), the per-query billable volume respects BigQuery's `10 MiB` (`10,485,760` B) per-table minimum and our `maximum_bytes_billed >= 50 MiB` (`52,428,800` B) safety floor (`DEFAULT_MAX_BYTES_BILLED = 100 MiB`):

$$
B_{\text{billed}} = \sum_{i=1}^{K} \max\left(b_i, 10\text{ MiB}\right), \qquad \text{Cost}_{\text{BQ,USD}} = N \cdot \frac{B_{\text{billed}}}{2^{40}} \cdot 6.25
$$

Run this compact Python snippet to compare raw `lookup_entry` JSON against `lookup_context` YAML across `50,000` monthly queries (`10` candidate tables/turn):

```python
import numpy as np

queries_per_month = 50_000
chars_per_token = 3.8
sys_tokens, out_tokens = 600, 450
rate_in, rate_out = 0.30, 2.50  # gemini-3.8-flash illustrative USD / 1M tokens

payload_chars = np.array([68_000, 22_000, 12_000])  # raw lookup_entry, JSON ctx, YAML ctx
in_tokens = sys_tokens + payload_chars / chars_per_token
monthly_llm_usd = queries_per_month * (
    (in_tokens / 1e6) * rate_in + (out_tokens / 1e6) * rate_out
)
print(np.round(monthly_llm_usd, 2))  # [333.67, 152.09, 112.62]
```

Switching from raw `lookup_entry(view=FULL)` payloads (`~68,000` chars across 10 tables) to YAML `lookup_context` (`~12,000` chars, `~3,158` context tokens) saves roughly **\$221/month** on `gemini-3.8-flash` — and **\$921/month** on `gemini-4-argon` (\$1.25/1M input) — while simultaneously lowering time-to-first-token (TTFT) and leaving room for explicit prompt caching prefixes (see [05 · Caching Layout and Cost](../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb)).

### Key Module 01 Operational Limits

| Parameter / Limit | Verified Value | Design Implication |
| :--- | :---: | :--- |
| `LookupContextRequest.resources` | `1` to `10` entries/call | Rerank or chunk candidate lists exceeding `10` tables; never pass unbounded search results. |
| `LookupContextRequest.options["format"]` | `yaml`, `xml`, `json` | Default to `yaml` for compactness; pick `xml` when isolating semi-trusted text fields. |
| `LookupContextRequest.options["context_budget"]` | Soft character integer string | Apply safety margin (`~3.8` chars/token) to keep total prompt well under model/cost target. |
| `kc_ai_workshop` table TTL | `7` days (`<= 500` rows/table) | Re-run `bootstrap_knowledge_catalog.py` if returning after a week. |
| BigQuery `maximum_bytes_billed` floor | `>= 50 MiB` (`100 MiB` default) | Prevents runaway scans while clearing the `10 MiB`/table minimum across up to `5–10` joined tables. |

## Break-It Scenarios & Incident Postmortems

Studying concrete failures builds sharper operational instincts than happy-path demos. Walk through three production-style incidents grounded directly in `kc_ai_workshop`.

### Incident 01: Executive Margin Dashboard Overstated Revenue by 66%

**Symptom:** An analyst asked the pilot conversational agent *"What was total retail revenue by region last quarter?"* The agent executed valid BigQuery SQL in `0.4` seconds with zero warnings, reporting roughly `1.66x` the finance team's closing ledger.

**Root Cause:** The agent discovered tables via `INFORMATION_SCHEMA.TABLES` and selected `kc_ai_workshop.tmp_retail_revenue_dump_v2` solely because the table name contained `revenue` and held a single pre-multiplied `revenue_usd` column. Two compounding data traps lived inside that table: `166` duplicate rows (`MOD(order_id, 3) = 0`) and `100` `Cancelled`/`Returned` rows (`MOD(id, 10) IN (0, 1)`).

**Remediation:**

1. Disable `INFORMATION_SCHEMA` access in agent tools with `check_fqn_allowed()`.
2. Attach `official-data-product-spec` (`tier=BRONZE_ADHOC`, `is_certified=False`) to `tmp_retail_revenue_dump_v2` and (`tier=GOLD`, `is_certified=True`) to `retail_fct_orders_certified`.
3. Filter `search_entries` on `is_certified=true` AND enforce `check_metadata_gate()` fail-closed prior to SQL execution.

### Incident 02: Nightly CI Bootstrap Failed Randomly with `404 NotFound`

**Symptom:** A Terraform + Python CI workflow created new staging BigQuery tables in location `US` and immediately called `update_entry` to attach `kc-data-sensitivity`. Half of the runs failed with `404 NotFound`; after refactoring the entry path, 100% of runs failed with `404 NotFound`.

**Root Cause:** Two distinct defects overlapped. First, BigQuery DDL completed before the asynchronous `@bigquery` metadata pipeline materialized the entry, triggering intermittent race conditions. Second, the refactor interpolated `cfg.bq_location` (`"US"`) verbatim instead of lowercase `"us"` into `projects/{project}/locations/US/entryGroups/@bigquery/...`, producing a permanent invalid location path.

**Remediation:**

1. Construct every `@bigquery` entry name through `build_bigquery_entry_name()`, which enforces `.strip().lower()` on location.
2. Wrap post-DDL aspect enrichment in `wait_for_bigquery_entry()` with exponential backoff (retrying *only* `404`/`NotFound`).
3. Log masked project identifiers via `mask_identifier()` so CI diagnostics never leak live tenant IDs.

### Incident 03: `lookup_context` Crashed with `400 INVALID_ARGUMENT` After SDK Upgrade

**Symptom:** An orchestration microservice returned HTTP 500 during multi-vertical CFO questions spanning Retail, FinTech, Insurance, and Healthcare Ops. Error logs showed `400 InvalidArgument` on `:lookupContext`.

**Root Cause:** Two bugs shipped together. When the user asked a broad cross-vertical question, `search_entries(page_size=20)` forwarded `14` table resource names straight into `LookupContextRequest.resources`, exceeding the hard cap of `10`. Additionally, a developer added `"view": "STANDARD"` and `"all_schema_fields": "true"` to `options` after misreading conceptual documentation views as proto keys.

**Remediation:**

1. Enforce `validate_lookup_context_resources()` (`1 <= len(resources) <= 10`) before every RPC, splitting larger reranked candidate lists into bounded batches if needed.
2. Restrict `options` exclusively to verified keys (`"format"` in `{"yaml", "xml", "json"}` and stringified positive `"context_budget"`).
3. Add an offline unit test inspecting `dataplex_v1.LookupContextRequest` construction on every PR (`pytest` catches bad payloads without calling GCP).

## Architectural Design Trade-Offs

Every metadata architecture trades authoring overhead against enforcement strength and runtime latency.

### Where Should AI Governance Metadata Live?

Choosing the wrong source of truth fragments stewardship across teams and causes silent policy drift.

| Approach | Strengths | Weaknesses | Recommended Role |
| :--- | :--- | :--- | :--- |
| **Knowledge Catalog Custom `AspectType`s** | Strongly typed schemas, fine-grained IAM per type, indexed by `search_entries`, serialized by `lookup_context`, cross-cloud ready | Requires async ingestion handling and upfront schema design | **Primary enterprise control plane** for certification, sensitivity, readiness, and SLAs. |
| **BigQuery Labels & Descriptions** | Zero extra APIs; visible directly in `bq show` and BigQuery billing exports | Flat `string -> string` labels (`<= 64` chars, lowercase only); no enums, booleans, nested records, or cross-cloud support | **Complementary billing/job tags** (`ca-bq-job`, `data-agent-id`) and quick console hints. |
| **External Git YAML Sidecar File** | Familiar PR workflow and instant local reads | Invisible to BigQuery Studio, Looker Core, Gemini Enterprise, and IAM-trimmed `search_entries` | **GitOps authoring input** synced *into* Knowledge Catalog (see [Lecture 02](02_glossaries_relationships_and_context_sets.md)). |

### Handling More Than 10 Candidate Tables

When a cross-domain question retrieves more than 10 entries from `search_entries`, you have two architectural options:

1. **Pre-Lookup Reranking (Preferred for Latency & Cost):** Use structured `aspect:` filters (`tier=GOLD`, `ai_approved=true`) plus `semantic_search=True` scores (or a fast `gemini-3.5-flash-lite` selector over entry display names and descriptions) to prune candidates to the top `4–6` tables before making **one** `lookup_context` call.
2. **Parallel Chunked `lookup_context` Calls:** Partition `11–20` entries into two calls of `<= 10` entries each with reduced per-call `context_budget` (for example `4,000` chars per batch), then merge the YAML blocks. Use this option only when cross-vertical joins genuinely touch more than `10` tables, because extra schemas dilute LLM reasoning precision and double RPC overhead.

### Choosing `yaml` vs. `xml` vs. `json` in `lookup_context`

Default to **`yaml`** for trusted, steward-curated catalog entries where token economy and human readability matter most. Switch to **`xml`** when embedding partially curated or external descriptions where explicit opening/closing delimiters (`<description>...</description>`) pair well with prompt-injection boundaries (see [06 · Prompt Injection Basics](../../../learning/12-prompt-and-context-engineering/06_prompt_injection_basics.ipynb)). Reserve **`json`** for downstream deterministic parsers that post-process context before prompting an LLM.

## Self-Check Review Questions

Test your understanding before moving to [Lecture 02](02_glossaries_relationships_and_context_sets.md).

1. **Deprecation Boundary:** A security architect asks whether your team must rip out all BigQuery column-level masking rules because Data Catalog was deprecated on `2026-06-01`. How do you respond?
2. **Public Datasets:** Why does `CatalogServiceClient.update_entry` fail with `403 PERMISSION_DENIED` when attaching `kc-data-sensitivity` to `bigquery-public-data.thelook_ecommerce.orders` even when your service account has `roles/dataplex.admin` in your own project?
3. **Partial Update Safety:** Your CI script updates `freshness-sla` on `retail_fct_orders_certified`, and afterward `official-data-product-spec` vanishes. Which two `UpdateEntryRequest` fields were misconfigured?
4. **Verified `lookup_context` Contract:** Identify the three bugs in this request: `LookupContextRequest(name="projects/p/locations/US", resources=twelve_entries, options={"format": "yaml", "view": "STANDARD", "all_schema_fields": "true", "context_budget": 4000})`.
5. **Search + Local Gate:** If your `search_entries` query already filters `aspect:p.global.kc-data-sensitivity.block_agent_queries=false`, why do we still execute `check_metadata_gate()` locally before running BigQuery SQL?
6. **BigQuery Billing Floor:** A query joins `3` synthetic tables in `kc_ai_workshop`, each holding `50 KiB` of data (`150 KiB` total). What is the minimum on-demand billable volume in BigQuery, and why is `MIN_BYTES_BILLED` set to `50 MiB` in `kc_ai_lab.config`?

### Concise Answer Key

1. **No migration off policy tags is required.** Legacy Data Catalog tag templates, tags, entries, and search are deprecated as of `2026-06-01`, whereas **BigQuery policy tags and taxonomies are explicitly exempt** and continue backing column-level access control and `DataPolicy` dynamic masking.
2. An `@bigquery` entry lives under its **host project** (`projects/bigquery-public-data/locations/us/...`). IAM checks write permissions on `bigquery-public-data`, not on your caller or quota project, so custom aspects can only attach to project-owned clones such as `kc_ai_workshop`.
3. `aspect_keys` was omitted (or included unintended keys) and `delete_missing_aspects` was set to `True`. Pass `aspect_keys=[freshness_key]`, `update_mask=FieldMask(paths=["aspects"])`, and `delete_missing_aspects=False`.
4. Four defects appear: (a) uppercase `US` instead of lowercase `us` in `name`; (b) `12` resources exceed the hard cap of `10`; (c) `"view": "STANDARD"` (conceptual view, not a proto key) and `"all_schema_fields"` (undocumented in `google-cloud-dataplex==2.22.0`) are unverified `options` keys; (d) `context_budget` must be a **string** (`"4000"`), not an `int`.
5. Search indexes refresh asynchronously after an aspect change (and a caller or LLM might hallucinate or pass a cached table FQN that bypassed search). A fail-closed Layer 1 metadata check eliminates stale-index races and direct-FQN bypasses at `0 B` billed.
6. BigQuery bills a minimum of `10 MiB` per referenced table, so `3` tables bill at least **`30 MiB`** regardless of their `150 KiB` raw size. Setting `MIN_BYTES_BILLED = 50 MiB` (`100 MiB` default) clears the per-table floor for typical 3–5 table joins while blocking accidental multi-terabyte scans.

## Companion Labs, Primers & Official Documentation

### Workshop Companions

- [Module 01 Overview](../01_catalog_foundations_and_ai_context_model/README.md) · Lessons [`01.1`](../01_catalog_foundations_and_ai_context_model/01.1_ungoverned_nl2sql_baseline_and_catalog_core/README.md), [`01.2`](../01_catalog_foundations_and_ai_context_model/01.2_custom_aspect_types_and_ai_readiness_metadata/README.md), [`01.3`](../01_catalog_foundations_and_ai_context_model/01.3_semantic_search_entries_and_iam_trimmed_discovery/README.md), [`01.4`](../01_catalog_foundations_and_ai_context_model/01.4_lookup_context_yaml_compression_and_token_budgets/README.md)
- Shared helpers: [`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py), [`kc_ai_lab/config.py`](../kc_ai_lab/config.py), [`kc_ai_lab/safety.py`](../kc_ai_lab/safety.py), and [`data/seed_kc_mesh.sql`](../data/seed_kc_mesh.sql)
- Architecture & quick reference: [ADR-01](../architectures/01_adr_catalog_core_and_lookup_context.md) · [Cheatsheet 01](../cheatsheets/01_search_predicates_and_lookup_context.md) · Next chapter: [Lecture 02 — Business Glossaries, `schema-join` & OKF `v0.2` Context Sets](02_glossaries_relationships_and_context_sets.md)

### Foundational Repository Primers

- [06 · From EDA to Data Contracts](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) — turning ad-hoc schemas into explicit machine-checked contracts
- [04 · Context Engineering](../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) — structuring, compressing, and prioritizing context windows
- [05 · Caching Layout and Cost](../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb) — prompt-prefix stability and token FinOps
- [03 · Advanced Retrieval](../../../learning/13-retrieval-augmented-generation/03_advanced_retrieval.ipynb) — hybrid lexical/semantic recall and reranking
- [06 · Prompt Injection Basics](../../../learning/12-prompt-and-context-engineering/06_prompt_injection_basics.ipynb) — delimiter isolation for semi-trusted metadata fields

### Official Google Cloud Documentation

| Topic | Documentation |
| :--- | :--- |
| Platform Overview | [Knowledge Catalog introduction](https://docs.cloud.google.com/knowledge-catalog/docs/introduction) |
| Metamodel & Entry Groups | [Metadata overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview) |
| Custom Aspect Types | [About aspects](https://docs.cloud.google.com/knowledge-catalog/docs/about-aspects) · [System aspect types](https://docs.cloud.google.com/knowledge-catalog/docs/system-aspect-types) |
| Canonical Identifiers | [Fully qualified names](https://docs.cloud.google.com/knowledge-catalog/docs/fully-qualified-names) |
| Entry Enrichment | [Enrich entries with metadata](https://docs.cloud.google.com/knowledge-catalog/docs/enrich-entries-metadata) |
| Hybrid Search & Syntax | [About search](https://docs.cloud.google.com/knowledge-catalog/docs/about-search) · [Search syntax](https://docs.cloud.google.com/knowledge-catalog/docs/search-syntax) · [Search explainability](https://docs.cloud.google.com/knowledge-catalog/docs/search-explainability) |
| Context Retrieval | [About context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) · [Retrieve data context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) · [REST `lookupContext`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations/lookupContext) |
| Migration & Deprecations | [Deprecations](https://docs.cloud.google.com/knowledge-catalog/docs/deprecations) · [Upgrade to Universal Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/upgrade-dataplex-universal-catalog) · [Quotas](https://docs.cloud.google.com/knowledge-catalog/docs/quotas) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
