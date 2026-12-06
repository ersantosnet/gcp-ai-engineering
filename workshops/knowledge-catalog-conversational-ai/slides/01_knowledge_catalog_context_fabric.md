---
marp: true
theme: default
paginate: true
header: "Knowledge Catalog & Conversational AI — Deck 01"
footer: "Copyright 2026 Eri Santos · Apache-2.0"
---

# Knowledge Catalog Context Fabric
### Modules 01–04: Semantics, Quality, Lineage & Governance for AI

**Author:** Eri Santos
**Scope:** Universal Catalog Core · Business Glossaries & OKF `v0.2` · Auto DQ & Lineage · Domains, Products & Masking

---

## Why Raw Text-to-SQL Fails in Production

Schema names alone do not encode business truth:

- **Duplicate staging traps:** `tmp_retail_revenue_dump_v2` inflates sales with duplicate rows and `Cancelled`/`Returned` orders.
- **Cryptic legacy columns:** `dpd_bkt_cd`, `int_accr_bp` (basis points `/ 10000.0`), and `woff_flg` invite silent 100x errors.
- **Stale partitions:** `ins_claims_txn` carries NULL loss rows and stale dates — accurate SQL over bad data still lies.
- **Unchecked PII access:** Raw queries leak `thelook_users_copy`, `kc_banking_customers_pii`, or probe `INFORMATION_SCHEMA`.

---

## Four Measurable AI Outcomes of Knowledge Catalog

1. **Semantic Accuracy:** Pin KPI formulas via Business Glossaries, `schema-join`, OKF `v0.2`, and verified `ExampleQuery` SQL.
2. **Pre-Execution Safety (`0 B`):** Block PII, uncertified `BRONZE_ADHOC`, failing DQ, and `INFORMATION_SCHEMA` before execution.
3. **Token & Scan Discipline:** Compress metadata with `lookup_context` YAML (`<= 10` entries/call) and `>= 50 MiB` query caps.
4. **Publish Once, Consume Everywhere:** Serve BigQuery CA, Looker Core, Gemini Enterprise, Remote MCP, and ADK `2.15.0`.

---

## Our 4-Vertical Synthetic Enterprise Mesh (`kc_ai_workshop`)

Why project-owned tables (`7-day` TTL, `<= 500` rows)?
Read-only `bigquery-public-data` tables **cannot** attach custom `AspectType`s, `EntryLink`s, Glossaries, or Auto DQ scans.

| Vertical | Certified Anchor | Deliberate AI Trap |
| :--- | :--- | :--- |
| **Retail** | `retail_fct_orders_certified` | `tmp_retail_revenue_dump_v2` + `thelook_users_copy` |
| **FinTech** | `fintech_loan_ledger` | `dpd_bkt_cd`, `int_accr_bp`, `woff_flg` |
| **Insurance** | `ins_policy_master` + GCS SOPs | `ins_claims_txn` NULLs & stale partition |
| **Healthcare Ops** | `hc_encounters` (100% synthetic) | `stg_pii_leak_demo` <- `kc_banking_customers_pii` |

---

## Universal Catalog Core & Data Catalog Migration

- **Four primitives:** `EntryGroup` -> `Entry` (typed by `EntryType`) + structured `Aspect`s (validated by `AspectType`).
- **Async `@bigquery` ingestion lag:** New BigQuery tables register asynchronously — retry `lookup_entry` with exponential backoff (`wait_for_bigquery_entry`).
- **Data Catalog deprecation (`2026-06-01`):** Tag templates move to Knowledge Catalog `AspectType`s.
- **Important exemption:** **BigQuery policy tags remain exempt** from deprecation.

---

## Discovery & `lookup_context` Token Compression

- Replace `INFORMATION_SCHEMA` probing with `CatalogServiceClient.search_entries(semantic_search=True)` + IAM-trimmed predicates (`system=`, `type=`, `aspect:`, `column:`).
- Compress at most **`10` entries per call** with `lookup_context`:
  - Verified proto fields: `name`, `resources`, optional `context` prompt hint, and `options={"format": "yaml"|"xml"|"json", "context_budget": "..."}`.
  - Note: `BASIC` / `STANDARD` are conceptual guide views, not verified proto `options` keys in `google-cloud-dataplex==2.22.0`.

---

## Business Glossaries & Column `EntryLink`s

- Hierarchy: `Glossary -> Category -> Term` (`BusinessGlossaryServiceClient`).
- Link types: `synonym`, `related`, and column-level `definition`.
- Resolves domain ambiguity before SQL synthesis:
  - *Regulatory Default* (`dpd_bkt_cd = 'B4' OR woff_flg = 1`) vs *30+ DPD* (`B2`/`B3`/`B4`).
  - *Net Realized Margin* excludes `Cancelled` and `Returned`.
- Scale via GCS + `metadataJobs` (`IMPORT`: `FULL` or `INCREMENTAL`) and GitOps PR diffs.

---

## `schema-join` Relationships & Precedence

- Symmetric `entryLinkTypes/schema-join` (Preview) locks join keys so LLMs stop inventing Cartesian joins.
- **Strict 1-aspect rule:** MUST attach **only** the mandatory system aspect `dataplex-types.global.schema-join` (`data.joins`, `userManaged: true`).
  - Empty `{}` -> rejected.
  - Extra custom aspect -> rejected.
- Inference runs from query history & insights (`<= 72h` lag).
- Override precedence: **`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`**.

---

## Context Sets, OKF `v0.2` & Knowledge Studio

- **Open Knowledge Format (`OKF v0.2`):** Markdown + YAML frontmatter organized for progressive disclosure:
  - `agents.md` -> `assets/*` -> `documents/concepts/*` -> `query-templates/*` -> `learnings/*`.
- **Mandatory trust signals:** `provenance`, ISO-8601 `stale_after`, and `attestation` or `verified`.
- **CLI workflow:** `@google-cloud/kcmd` (`init`, `pull`, `status`, `push --dry-run`). **Never hand-edit tool-managed `catalog.yaml`.**
- **Knowledge Studio:** Interactive context graph ingesting `@BqJobs` and `@BqCA` signals (Preview: no CMEK/VPC-SC/DRZ yet).

---

## Profiling, Auto DQ & Enrichment Tasks (Module 03)

- **Three profiling modes:**
  - `STANDARD` (GA)
  - `LIGHTWEIGHT` (Preview: `DataProfileSpec.Mode.LIGHTWEIGHT`)
  - `UNSTRUCTURED` (Preview: REST v1 fallback -> `graph-profile` over `obj_governance_sops`; absent from Python `2.22.0`).
- **Auto Data Quality:** `7` dimensions, up to `1,000` rules/scan, `${data()}` SQL assertions -> trips AI trust gate at `0 B` on failing `ins_claims_txn`.
- **Enrichment Tasks:** 4 tiers (*Basic -> Grounded -> Automated -> Self-learning*), `85%` confidence / `<= 5pp` accuracy guard.

---

## Data Lineage & PII Blast Radius

- `datalineage.googleapis.com` (`Process -> Run -> Event`): `30-day` retention, no CMEK.
- **`SearchLinks`** (single hop) vs **`SearchLineageStreaming`** (up to `100` hops).
- **OpenLineage v1:** `process_open_lineage_run_event` (`5 MB` payload cap).
- **Column-level leak trace:** `kc_banking_customers_pii.email_address` -> `stg_pii_leak_demo.contact_email` flagged as `EXACT_COPY` (vs `OTHER` for derived aggregates).

---

## Data Domains, Products, Feeds & Masking (Module 04)

- **Data Domains != Lake Zones:** Legacy `Zones` (`Raw`/`Curated`) describe storage layout; **Data Domains** (Preview, REST v1 fallback) model business ownership (`5` levels, `50` subdomains, `1,000`/region, `500` resources).
- **Data Products:** `<= 50` assets, `<= 3` access groups, `refresh-cadence`, plus Governance Workflow `changeRequests` (`90-day` TTL).
- **`metadataFeeds`:** Pub/Sub event stream (`10-min` activation lag, at-least-once **signature-only** payload -> hydrate via `lookup_entry`).
- **Fine-grained access:** BigQuery `DataPolicy` dynamic masking + row-access policies + documented Preview compliance boundaries.
