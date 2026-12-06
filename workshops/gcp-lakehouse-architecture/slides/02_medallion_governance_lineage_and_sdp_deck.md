---
marp: true
theme: default
paginate: true
---

# Deck 02 — Four-Way Medallion, Knowledge Catalog, OpenLineage & SDP

**Google Cloud Lakehouse Architecture Mastery (`Modules 03–04`)**

- **Scope:** Physical, Copy-on-Write, Logical & Hybrid Medallion + Privacy-Preserving Sharing (`03.1`–`03.4`) · Knowledge Catalog, Quality, OpenLineage, Remote MCP & SDP (`04.1`–`04.4`)
- **Break-It Labs:** `#5` (Logical Medallion Traps) · `#6` (RLS Side-Channel -> DP Budget) · `#7` (`INFORMATION_SCHEMA` FQN & `PATCH` Replace) · `#8` (Cross-Location Policy Tag Drift)
- **Interactive Companion:** Lakehouse Architecture Studio Tabs **1** (Medallion Architect) & **4** (Governance Inspector) on `127.0.0.1:8092`
- **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) (`Apache-2.0` · `Copyright 2026 Eri Santos`)
- **Companions:** [Cheatsheet 03](../cheatsheets/03_medallion_patterns_and_sharing_decision_guide.md) · [Cheatsheet 04](../cheatsheets/04_knowledge_catalog_mcp_and_sdp_reference.md)

<!-- Speaker note: Frame Modules 03 and 04 around eliminating the 3x Medallion Hop Tax while turning governance from passive PDFs into executable APIs and MCP tools. -->

---

## Slide 2 — Ending the `3x` Hop Tax: Four-Way Medallion (`03.1`–`03.3`)

| Medallion Pattern | Physical Copies | Amplification (`3` tiers, `5%` churn, `30d`) | Query Compute | Sweet Spot |
| :--- | :--- | :---: | :--- | :--- |
| **Pure Physical** | Bronze + Silver + Gold | `~3.70x` | Lowest on Gold | Strict WORM replay, heavy dedup |
| **Zero-Copy CoW** | Base + delta blocks only | `~1.75x` (`1.0x` idle) | Low | QA clones, Iceberg WAP staging |
| **Pure Logical** | Bronze only (views/domains) | **`1.00x`** | Highest | Rapid iteration, moderate QPS |
| **Hybrid *(Default)*** | Physical Bronze + logical Silver + materialized Gold | `~1.65x` | Low on Gold | Enterprise multi-domain Lakehouse |

- **Formula #2 (`medallion_storage_amplification`):** Quantifies exact effective TB and monthly storage cost in Studio Tab 1 before approving new physical Silver tables.

<!-- Speaker note: Emphasize that Hybrid is the recommended default: immutable WORM Bronze, zero-copy logical Silver transforms, and materialized Gold Data Products. -->

---

## Slide 3 — Physical Medallion, CoW Clones & Iceberg WAP (`03.1`)

```mermaid
flowchart LR
    B["WORM Bronze<br/>Immutable GCS / BQ"] -->|"CREATE TABLE CLONE"| C["Zero-Copy CoW Clone<br/>Delta Blocks Only"]
    B -->|"Iceberg Branch"| W["WAP Branch: audit_2026_12"]
    W -->|"DQ Assertions Pass"| P["Fast-Forward Publish -> main"]
    W -->|"DQ Fails"| R["Discard Branch<br/>Zero Gold Pollution"]
```

- **BigQuery `CREATE TABLE CLONE`:** Independent writable copy billed only for diverged/mutated blocks (same location required).
- **BigQuery Table Snapshots:** Read-only retention past 7-day Time Travel; always set `expiration_timestamp`.
- **Iceberg WAP Caveat:** Automatic GC **skips** snapshots referenced by active branches or tags — automate branch cleanup post-publish!

<!-- Speaker note: Demo how Write-Audit-Publish isolates broken ingestion runs from downstream BI dashboards and AI agents without duplicating terabytes of Parquet. -->

---

## Slide 4 — Logical Medallion: Domains, Aspects & Authorized Assets (`03.2`)

- **Knowledge Catalog Domains & Subdomains:** Organize business capabilities logically (`DataDomainBinding`) without relocating buckets or datasets.
- **`AspectTypes` & Governance Tags:** Attach typed, searchable ownership, SLA, PII-tier, and Medallion-stage contracts directly to catalog entries.
- **Choosing the Right Authorized Primitive:**
  - **Authorized Views:** Per-view ACL — hits the source dataset's **`2,500`-entry** access ceiling at scale.
  - **Authorized Datasets:** Authorizes an entire view dataset in **1** ACL entry — lock down `bigquery.tables.create` in that target dataset!
  - **Authorized Routines:** Parameterized UDFs / TVFs encapsulating reusable row/aggregate logic.
- **Row-Level Security (`RLS`):** `CREATE ROW ACCESS POLICY ... FILTER USING (...)` paired with `roles/bigquery.filteredDataViewer`.

<!-- Speaker note: Highlight the governance trade-off of Authorized Datasets: they eliminate the 2,500-ACL ceiling, so write access to the authorized dataset equals read access to the source dataset. -->

---

## Slide 5 — Break-It `#5`: Three Logical Medallion Traps (`03.2`)

| Trap | What Breaks in Production | Production Fix |
| :--- | :--- | :--- |
| **1. `DataDomainBinding` Removal** | Unbinding a table from a domain **does not revoke** separately granted BigQuery/GCS IAM roles. | Pair domain unbinding with automated IAM reconciliation or `DataProduct` `AccessGroups`. |
| **2. Immutable `AspectType` Edit** | Changing an existing field's type or required constraint fails validation on published schemas. | Add backward-compatible optional fields only, or create a versioned `AspectType` (`_v2`). |
| **3. Authorized Routine Expiry** | Dropping/recreating or altering signatures breaks existing routine authorization on the source dataset. | Verify and re-apply dataset `authorized_routine` entries in Terraform / CI right after DDL. |

<!-- Speaker note: Walk learners through all three real-world governance bugs that frequently cause silent access leaks or broken dashboards during refactors. -->

---

## Slide 6 — Hybrid `DataProducts`, Approvals & Gold Modeling (`03.3`)

- **Certified `DataProducts`:** Package up to **`50` assets** with up to **`3` `AccessGroups`** (e.g., `readers`, `analysts`, `stewards`), docs, contracts, and Auto-DQ scores into one consumable unit.
- **`ApprovalWorkflowService` (`changeRequests`):**
  - Batch cap: **`<= 250` operations** · TTL: **`90` days** · States: `NEW` -> `APPROVED` / `REJECTED` / `EXPIRED` / `REVOKED`.
  - **No automatic rollback** on partial apply — validate payloads and prepare compensating forward changes before approving!
- **Gold Modeling Selector:**
  - **Star Schema** (`tpc_ds_1g`): Conformed BI semantics (LookML / MetricFlow).
  - **One Big Table (`OBT`):** High-QPS BI Engine & ML training (nested `STRUCT`/`ARRAY`).
  - **Data Vault 2.0:** Multi-ERP auditability · **`RANGE` SCD2:** Exact temporal point-in-time joins.
  - **Zone 0 / Platinum:** Quarantine landing vs. curated external/AI publishing tier.

<!-- Speaker note: Stress that Data Products bridge technical tables and business ownership, turning ad-hoc ticket queues into auditable approval workflows. -->

---

## Slide 7 — Data Sharing, DP Clean Rooms & Confidential Space (`03.4` · Break-It `#6`)

| Mechanism | Copy? | Privacy Layer | Best Fit |
| :--- | :---: | :--- | :--- |
| **Analytics Hub Linked Datasets** | Zero-copy | IAM, RLS, CLS + Custom Org Constraints (`DataExchange`/`Listing` CEL) | Internal cross-org, Stream Sharing, Marketplace |
| **Delta Sharing** | Zero-copy | Open protocol (OIDC / tokens) | SAP BDC and external Delta/Spark consumers |
| **DP Data Clean Rooms** | Zero-copy | `WITH DIFFERENTIAL_PRIVACY` + `(epsilon, delta)` cumulative budgets | Joint ad/retail/healthcare attribution without row leakage |
| **Confidential Space (TEE)** | Encrypted | `AMD SEV` / `Intel TDX` hardware enclave + signed image attestation | Multi-party ML & proprietary code execution |

- **Break-It `#6`:** Cross-org RLS allows differencing/single-row side-channel inference. Switching to a **Data Clean Room** enforces `max_groups_contributed`, value clamping, and halts queries once `epsilon_budget` / `delta_budget` is exhausted.

<!-- Speaker note: Note cautiously that anyone evaluating STET encryption helpers with Confidential Space should confirm current supported tooling in official Confidential Space documentation. -->

---

## Slide 8 — Knowledge Catalog Discovery, Insights & Change Feeds (`04.1`)

- **Automated Discovery:** Scans GCS & BigLake assets to register structured/unstructured Entries in regional `us-central1` EntryGroups.
- **Business Glossaries:** JSON `metadataJobs` bulk sync + **Google Sheets round-trip editing** for non-technical data stewards.
- **Managed Connectivity:** Zero-copy technical metadata ingestion from **`dbt`**, **Databricks Unity Catalog**, **SAP CSN**, Snowflake, and Hive.
- **AI Data Insights (`DataDocumentationSpec`):** Automated descriptions & sample SQL across BigQuery, Iceberg, Hive, and SAP BDC.
- **`data-relationships` (`schema-join`):** Strict precedence order: **`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`**.
- **Metadata Change Feeds:** **`10`-min activation** · **signature-only** payloads · **at-least-once** delivery (fetch live entry idempotently).

<!-- Speaker note: Call out the schema-join precedence rule: human steward annotations always beat inferred query history and AI agent guesses. -->

---

## Slide 9 — Profiling, `GraphProfile`, Auto-DQ & Custom Constraints (`04.2`)

| Capability | Configuration | Hard Limit / Contract |
| :--- | :--- | :--- |
| **Serverless Data Profiling** | `STANDARD` vs. `LIGHTWEIGHT` | Run `LIGHTWEIGHT` on Silver, `STANDARD` on certified Gold |
| **Unstructured `GraphProfile`** | `UnstructuredDataProfileSpec` | **REST-only** · **`140` scans/day** cap |
| **Auto Data Quality (`DataScan`)** | Policy-as-Code YAML rules | Row-level failure exports, Pub/Sub alerts, blocking CI/DAG gates |
| **AI Metadata Enrichment** | `build-agent-to-enrich-metadata` | Route agent proposals through `ApprovalWorkflowService` |
| **Custom Org Constraints** | `dataplex` & `datalineage` CEL | Up to **`20` custom constraints per resource** |
| **Metadata Export** | `export-metadata` batch job | Hive-partitioned `.jsonl`, up to **`1M` entries/file** |

<!-- Speaker note: Explain why GraphProfile is huge for multimodal lakehouses: it extracts structured entity relationships from unstructured GCS corpora before RAG or GraphRAG indexing. -->

---

## Slide 10 — OpenLineage, 3 Remote MCPs & FQN Guard (`04.3` · Break-It `#7`)

```mermaid
flowchart LR
    Eng["BigQuery · Spark · Dataflow<br/>Dataform · Composer · Custom OL"] -->|"Auto + processOpenLineageRunEvent"| OL["Data Lineage API<br/>Multi-Region Graph"]
    OL --> M3["datalineage.googleapis.com/mcp<br/>search_lineage"]
    KC["Knowledge Catalog"] --> M1["dataplex.googleapis.com/mcp<br/>lookupContext & search"]
    KC --> M2["dataplex.googleapis.com/mcp/data-products"]
```

- **All 3 Remote MCPs:** Require `roles/mcp.toolUser` + data-plane IAM + `x-goog-user-project`.
- **Break-It `#7` — Two Runtime Defenses:**
  1. **Fail-Closed FQN Guard:** `validate_dataplex_fqn()` blocks `INFORMATION_SCHEMA` virtual views *before* `CatalogServiceClient.get_entry()` prevents `PermissionDenied` crashes (Studio Tab 4 returns `HTTP 200` with `fqn_guard_allowed: false`).
  2. **`UpdateEntryLink` `PATCH` Full-Replace Trap:** Always read-modify-write with explicit `update_mask` / `etag` so omitted fields are never wiped.

<!-- Speaker note: Demo Studio Tab 4 live with acme_prod.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS vs. a path-traversal ../ probe (HTTP 200 guard block vs. HTTP 422 validation reject). -->

---

## Slide 11 — SDP Multi-Cloud Discovery, `DataPolicy` v2 & Policy Tags (`04.4` · Break-It `#8`)

- **Multi-Cloud SDP Discovery:** Automated sensitivity/risk profiles across **BigQuery/BigLake**, **GCS**, **Agent Platform datasets**, and **Amazon S3** (up to **`30 GB`** sampling).
- **Dynamic Column Masking (`DataPolicy` v2):** `SHA256`, `EMAIL_MASK`, `FIRST_FOUR_CHARACTERS`, `LAST_FOUR_CHARACTERS`, `DATE_YEAR_MASK`, `ALWAYS_NULL`, custom routines + **`DLP_DETERMINISTIC_ENCRYPT`** for joinable pseudonymization.
- **Compute Delegation:** Spark-BigQuery Connector enforces Policy Tags, masking, and RLS through Storage Read API (never bypass via raw GCS reads!).
- **Break-It `#8` (Cross-Location Policy Tag Gap):** Policy Tag taxonomies are location-scoped (`us-central1` vs. `US` vs. `EU`). Running **`taxonomies:import`** preserves structure/IDs **without copying IAM bindings** — replicate `categoryFineGrainedReader` and `maskedReader` via Terraform immediately!

<!-- Speaker note: Remind engineers to sum Cloud DLP v2 finding counts across transformation_summaries[].results[].count — never len(summaries). -->

---

## Slide 12 — Module `03`–`04` Takeaways & Studio Checkpoints

1. **Default to Hybrid Medallion** (physical WORM Bronze + logical Silver + materialized Gold `DataProducts`) to avoid the `3x` Hop Tax.
2. **Use Authorized Datasets** to bypass the `2,500`-ACL view ceiling, while strictly locking down writers in the view dataset.
3. **Replace cross-org RLS with Differential Privacy Clean Rooms** (or Confidential Space TEEs for multi-party compute) to block differencing leaks.
4. **Harden Catalog & SDP Operations:** Fail closed on `INFORMATION_SCHEMA` FQNs, read-modify-write `UpdateEntryLink`, and sync IAM bindings after `taxonomies:import`.
5. **Run Next:** Complete Labs `03.1`–`04.4` and explore **Studio Tab 1** (4-way Medallion amplification) and **Studio Tab 4** (Governance Inspector + DP `epsilon_budget`).

**Next Deck:** [Deck 03 — Multi-Engine, Streaming, Orchestration & Borderless Federation](./03_engines_streaming_orchestration_and_federation_deck.md) · *Copyright 2026 Eri Santos (`Apache-2.0`)*

<!-- Speaker note: Transition into Labs 03.1 through 04.4 or take a scheduled break on 3-day / 5-day tracks. -->
