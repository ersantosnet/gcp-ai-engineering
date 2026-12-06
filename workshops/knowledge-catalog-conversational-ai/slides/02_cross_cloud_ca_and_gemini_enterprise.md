---
marp: true
theme: default
paginate: true
header: "Knowledge Catalog & Conversational AI — Deck 02"
footer: "Copyright 2026 Eri Santos · Apache-2.0"
---

# Cross-Cloud Federation, Conversational Analytics & Gemini Enterprise
### Modules 05–07: Publish Context Once, Consume Everywhere

**Author:** Eri Santos
**Scope:** Managed Connectivity & Looker Core · `geminidataanalytics` SDK · Gemini Enterprise, A2A & `CheckGrounding`

---

## Why Cross-Cloud Metadata Federation Matters

Enterprise AI questions rarely stay inside one warehouse:

- Transformations & MetricFlow specs live in **`dbt Core / Cloud`**.
- Curated lakehouse assets live in **Databricks Unity Catalog** and **Snowflake Horizon**.
- ERP finance models live in **SAP Business Data Cloud (BDC)**.
- Governed BI definitions live in **Looker Core (LookML)**.

Knowledge Catalog harvests technical + semantic metadata into **one searchable graph** without copying underlying data.

---

## Hands-On `dbt Core` Ingestion (Lesson 05.1)

- Parse `manifest.json` and `catalog.json` directly into:
  1. Knowledge Catalog `metadataJobs` JSONL import payloads (`Entry` + custom `Aspect` metadata).
  2. **OpenLineage v1** `RunEvent` edges (`< 5 MB` cap) preserving source-to-model provenance.
- Preserves MetricFlow filters (`status NOT IN ('Cancelled', 'Returned')`) and table tier tags (`GOLD`, `is_certified=true`).
- Runs 100% hands-on locally — zero external SaaS license required.

---

## Databricks Unity, Snowflake Horizon & SAP BDC

| Platform | Transport / Format | Key Pattern |
| :--- | :--- | :--- |
| **Databricks Unity** | BigQuery DTS managed connector | OAuth M2M in Secret Manager; harvests comments, tags & table lineage |
| **Snowflake Horizon** | BigQuery DTS managed connector | Harvests object tags, access-history lineage & Semantic Views |
| **SAP BDC (Preview)** | Core Schema Notation (`CSN`) + ORD | Zero-copy **BigLake Delta Sharing + Workload Identity Federation (WIF)** |

- Unlicensed external tenants stay safely gated behind deterministic schema/blueprint validators (`--dry-run`).

---

## Looker Core & LookML Auto-Sync Bridge (Lesson 05.4)

- `manage-looker-core-metadata` syncs LookML views, models, and Explores on a **`~4-hour` cadence** with bidirectional BigQuery lineage.
- High-signal LookML fields for Conversational Analytics:
  - `label`, `description`, `synonyms`, `allowed_value`, `filters`, and `hidden: yes` on surrogate keys.
- **Explore Data Agents:** Keep curated agents focused at **`<= 5` Explores** for sharp SQL accuracy.
- **Dashboard binding:** Attach curated agents directly in LookML via `agent: retail_margin_data_agent`.

---

## BigQuery Conversational Analytics: 3-Tier Context Priority

When generating SQL, Conversational Analytics resolves instructions in priority order:

1. **`P1` — Verified Parameterized SQL (`ExampleQuery`):** Highest leverage; eliminates joins and filter ambiguity.
2. **`P2` — Business Glossaries & Catalog Aspects:** Authoritative KPI definitions, units, and synonyms.
3. **`P3` — System Instructions:** Tone, formatting, and fallback behavior.

**Sizing & Cost Discipline:** **`<= 20` sources recommended** (`100` datasets / `100` projects hard cap) + `maximum_bytes_billed >= 50 MiB`.

---

## `google-cloud-geminidataanalytics` (`0.13.7`) SDK Contract

- Top-level package defaults to **`v1`**:
  - `DataAgentServiceClient` (`create_data_agent`, `get_data_agent`, `list_data_agents`, `update_data_agent`, `delete_data_agent`).
  - `DataChatServiceClient.chat` (streaming `Message` responses + Vega-Lite charts).
  - `ExampleQuery` (`natural_language_question`, `sql_query`, `parameters: QueryParameter`).
  - `Context.SchemaRelationship` (nested directly on `Context`!).
  - `DatasourceReferences`: `bq`, `studio`, `looker`.
- Note: `VerifiedQuery` and `ParameterizedQuery` do **not** exist in the SDK.

---

## `Chat` (`v1`) vs `QueryData` (`v1beta`) — Critical Guardrail

| Capability | `DataChatService.Chat` (`v1`) | `DataChatService.QueryData` (`v1beta`/`v1alpha`) |
| :--- | :--- | :--- |
| **BigQuery & Looker** | **Supported (Required)** | **Explicitly Excluded (`ValueError` in `ca_client.py`)** |
| **6 Operational DBs** | — | AlloyDB (PG), Cloud SQL (PG & MySQL), Spanner (GoogleSQL), Bigtable, Firestore (MongoDB compat) |
| **Interaction** | Multi-turn streaming + Vega-Lite | Single-turn SQL generation & execution |

- Always attribute BigQuery spend with job labels: **`ca-bq-job: true`** and **`data-agent-id`**.

---

## Gemini Enterprise: Assistant Toggle & Auth Matrix (Lesson 07.1)

- **`Enable Knowledge Catalog`** is an **app-level Assistant toggle** (Preview) — **NOT a separate data store**.
- **Authentication split (do not conflate!):**
  - **1P Data Cloud MCP connectors:** per-user **IAM or `OAuth 2.1`**.
  - **3P connectors & A2A `Authorization` headers:** **`OAuth 2.0`**.
- **Org Policy allowlist:** `constraints/discoveryengine.managed.allowedDataSources` (`bigquery_mcp`, `spanner`, `cloudsql`, `alloydb`, `custom_mcp`).
- **Regional alignment:** `global -> us-central1`, `eu -> europe-west1` (enforced by `validate_regional_alignment`).

---

## The Dual-AlloyDB Connector Caveat

Two AlloyDB paths behave very differently for access control:

- **Console 1P federated connector:** Inherits per-user IAM identity and trimming.
- **API-only `v1alpha` connector:** Runs with shared service-account **`AUTH_MODE_SERVICE_ACCOUNT`** — requires explicit row/column governance before exposing to broad user groups.

Always audit which connector mode security approved before launch.

---

## Publishing via A2A, Registry & Gateway (Lessons 07.2–07.3)

- **A2A (`v0.3` compat):** Publish via `agents-cli publish gemini --gemini-app-id` (`agents-cli >= 1.15.0`).
- **Dual headers:** `X-Serverless-Authorization` (OIDC transport) vs end-user `OAuth 2.0` `Authorization`.
- **Agent Gallery:** States `Private` / `Enabled` / `Suspended` / `Disabled`; daily creation quota `Standard=1`, `Plus=10`, `Frontline=0`.
- **Direct-A2A bypass warning:** Calling an A2A endpoint directly (`GET /v1/card`, `POST /v1/message:send|stream`) **bypasses Agent Gateway policies** — route governed enterprise traffic through Agent Registry + Agent Gateway.

---

## `CheckGroundingClient` & A2UI (Lesson 07.4)

- Verify synthesized prose claims against BigQuery rows and Glossary definitions:
  - `google.adk.integrations.discovery_engine.CheckGroundingClient`
  - **Strictly keyword-only (`*`) constructor!**
  - `citation_threshold=0.6`, `enable_claim_level_score=True`, `GroundingLimits(max_facts=200)`, `4,096`-token cap.
- Pair verified facts with declarative **A2UI (`v0.8`/`v0.9`)** surfaces (cross-linked to `google-adk-advanced`).
