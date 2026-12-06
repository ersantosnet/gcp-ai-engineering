# Lecture 02 — Business Glossaries, `schema-join` & OKF `v0.2` Context Sets

**Module:** [02 — Business Glossaries, Relationships & Context Sets](../02_business_glossaries_relationships_and_context_sets/README.md) · **Companion Labs:** `02.1`–`02.4` · **ADR:** [ADR-02](../architectures/02_adr_semantics_schema_join_and_okf.md) · **Cheatsheet:** [02 — Glossaries, `schema-join` & OKF `v0.2`](../cheatsheets/02_glossaries_schema_join_and_okf.md) · **Estimated Study Time:** 65 minutes

[Lecture 01](01_catalog_foundations_and_context_model.md) established how Knowledge Catalog identifies physical tables, distinguishes `GOLD` assets from uncertified dumps, and compresses schemas into token-budgeted YAML with `lookup_context`. Yet knowing *which* table to query solves only half the enterprise analytics problem. Two analysts querying the exact same certified table (`kc_ai_workshop.fintech_loan_ledger` or `kc_ai_workshop.retail_fct_orders_certified`) routinely produce conflicting numbers because column names do not encode business definitions, unit conversions, exclusion filters, or safe join paths. This chapter constructs the **semantic graph** layer of Knowledge Catalog: hierarchical Business Glossaries bound to columns with `EntryLink`s, bulk GitOps ingestion via `metadataJobs`, verified `schema-join` data relationships governed by strict precedence, progressive-disclosure **Open Knowledge Format (`OKF v0.2`)** Context Sets managed by `@google-cloud/kcmd`, and **Knowledge Studio**.

## Learning Objectives

After studying this chapter and completing Lessons `02.1` through `02.4`, you will be able to:

1. Model enterprise KPI vocabularies with `BusinessGlossaryServiceClient` (`Glossary -> Category -> Term`) and bind canonical meanings to physical BigQuery columns via `definition`, `synonym`, and `related` `EntryLink`s.
2. Automate large-scale glossary and link stewardship using GCS NDJSON files, `metadataJobs` (`IMPORT` in `FULL` vs. `INCREMENTAL` mode), Google Sheets round-trips, and deterministic GitOps diffs.
3. Construct and validate `entryLinkTypes/schema-join` edges obeying the mandatory single-aspect rule (`dataplex-types.global.schema-join`), and resolve conflicting join definitions using the deterministic four-tier precedence ladder.
4. Author and load progressive-disclosure **OKF `v0.2`** Context Set bundles carrying verified trust frontmatter (`provenance`, `stale_after`, `attestation` or `verified`) while treating `@google-cloud/kcmd`'s `catalog.yaml` as strictly tool-managed state.
5. Evaluate **Knowledge Studio** (`@BqJobs` and `@BqCA`) for interactive curation while enforcing Preview compliance boundaries (CMEK, VPC-SC, and data residency).

## First-Principles Mental Model

Physical schemas are optimized for storage layout, backwards compatibility, and ETL throughput — rarely for human language or LLM reasoning. Consider four silent semantic ambiguities embedded in `kc_ai_workshop`:

1. **Overloaded business terminology:** When a credit officer asks for *"defaulted loans"*, does that mean **Regulatory Default** (`dpd_bkt_cd = 'B4' OR woff_flg = 1`) or **30+ DPD Delinquency** (`dpd_bkt_cd IN ('B2', 'B3', 'B4')`)? On `fintech_loan_ledger`, those two predicates yield very different portfolio shares (`~13%` vs. `30%`).
2. **Hidden numeric scaling:** `int_accr_bp` stores integers between `450` and `1375`. Without explicit semantic context, an NL2SQL agent averages `int_accr_bp` and reports a coupon rate of `912%` instead of `9.12%` (`int_accr_bp / 10000.0`, where `100 bp = 1.00%`).
3. **Implicit denominator exclusions:** Computing **30-Day Unplanned Readmission Rate** across `hc_encounters` and `hc_readmission_flags` without excluding `is_planned_transfer = TRUE` and `discharge_code IN ('AMA', 'EXPIRED', 'HOSPICE')` systematically distorts clinical operations reporting.
4. **Fan-out and ambiguous join paths:** BigQuery does not enforce foreign-key constraints at write time, so schemas rarely declare referential integrity. Joining `ins_policy_master` (`200` rows) to `ins_claims_txn` (`240` rows) naively before aggregating `earned_premium_usd` double-counts policy premiums for every policy with multiple claims.

Solving these four problems inside ad-hoc system prompts traps knowledge in a single application copy-pasted across dozens of chatbots. Knowledge Catalog moves semantics into a **shared, queryable graph** consumed uniformly by BigQuery Studio, Looker Core, Conversational Analytics Data Agents, Gemini Enterprise, and custom Google ADK agents.

```mermaid
flowchart TD
    G["Business Glossary (kc-ai-enterprise-glossary)"] --> CAT["Category (fintech-credit)"]
    CAT --> T1["Term: Regulatory Default"]
    CAT --> T2["Term: 30+ DPD Delinquency"]
    CAT --> T3["Term: Accrued Interest Rate"]

    T1 -->|"EntryLink: related"| T2
    T1 -->|"EntryLink: definition"| C1["fintech_loan_ledger@Schema.dpd_bkt_cd"]
    T1 -->|"EntryLink: definition"| C2["fintech_loan_ledger@Schema.woff_flg"]
    T3 -->|"EntryLink: definition"| C3["fintech_loan_ledger@Schema.int_accr_bp"]

    L["fintech_loan_ledger"] <-->|"EntryLink: schema-join (dataplex-types.global.schema-join)"| B["fintech_acct_balances"]

    GIT["GitOps JSON & Sheets"] -->|"metadataJobs IMPORT (FULL / INCREMENTAL)"| G
    OKF["OKF v0.2 Bundle (@google-cloud/kcmd)"] --> CS["Context Set (type=context-set)"]
    KS["Knowledge Studio (@BqJobs & @BqCA, Preview)"] -.enriches.-> CS

    C1 & L & CS --> LC["lookup_context (Unified YAML AI Context)"]
```

## Hierarchical Business Glossaries & `EntryLink`s

A Knowledge Catalog Business Glossary organizes canonical business language into a strict three-level hierarchy managed by **`dataplex_v1.BusinessGlossaryServiceClient`**:

1. **`Glossary`** (`projects/{p}/locations/{loc}/glossaries/{glossary_id}`): Top-level governance container defining ownership, scope, and IAM permissions (in our workshop: `kc-ai-enterprise-glossary`).
2. **`GlossaryCategory`** (`.../glossaries/{g}/categories/{category_id}`): Optional thematic folder organizing terms into business domains (supports nested categories). Our seed defines four categories: `retail-kpis`, `fintech-credit`, `insurance-actuarial`, and `healthcare-ops`.
3. **`GlossaryTerm`** (`.../glossaries/{g}/terms/{term_id}`): The atomic business concept holding a canonical `display_name`, authoritative `description` (including exact formula, filters, and trap warnings), and `labels`.

Every `Glossary`, `GlossaryCategory`, and `GlossaryTerm` is simultaneously backed by a catalog **`Entry`** inside the system `@dataplex` entry group. That unified representation lets `search_entries` index glossary terms alongside BigQuery tables and lets `CatalogServiceClient` attach typed **`EntryLink`** edges connecting business language directly to physical schema columns.

### Workshop Canonical Glossary (`data/glossary_seed.json`)

[`data/glossary_seed.json`](../data/glossary_seed.json) defines `4` categories, `7` canonical KPI terms, and `2` cross-term relationships spanning every vertical in `kc_ai_workshop`:

| Term ID | Category | Canonical Formula / Predicate | Linked Columns | Edge Type |
| :--- | :--- | :--- | :--- | :---: |
| `net-realized-margin` | `retail-kpis` | `SUM((sale_price - unit_cost) * quantity)` where `status NOT IN ('Cancelled', 'Returned')` | `retail_fct_orders_certified.gross_margin_usd` | `definition` |
| `active-order-revenue` | `retail-kpis` | `SUM(net_amount)` where `status NOT IN ('Cancelled', 'Returned')` | `retail_fct_orders_certified.net_amount` | `definition` |
| `regulatory-default` | `fintech-credit` | `dpd_bkt_cd = 'B4' OR woff_flg = 1` | `fintech_loan_ledger.dpd_bkt_cd`, `woff_flg` | `definition` |
| `early-delinquency-30plus` | `fintech-credit` | `dpd_bkt_cd IN ('B2', 'B3', 'B4')` | `fintech_loan_ledger.dpd_bkt_cd` | `related` |
| `accrued-interest-rate` | `fintech-credit` | `int_accr_bp / 10000.0` (`100 bp = 1.00%`) | `fintech_loan_ledger.int_accr_bp` | `definition` |
| `incurred-loss-ratio` | `insurance-actuarial` | `SAFE_DIVIDE(SUM(paid_loss_usd + ibnr_reserve_usd - subrogation_usd), SUM(earned_premium_usd))` | `ins_claims_txn.{paid_loss_usd,ibnr_reserve_usd,subrogation_usd}`, `ins_policy_master.earned_premium_usd` | `definition` |
| `unplanned-30d-readmission-rate` | `healthcare-ops` | `readmitted_within_30d = TRUE` excluding `is_planned_transfer` & `discharge_code IN ('AMA','EXPIRED','HOSPICE')` | `hc_readmission_flags.readmitted_within_30d`, `hc_encounters.{is_planned_transfer,discharge_code}` | `definition` |

### The Three Glossary `EntryLink` Types

Knowledge Catalog exposes three system `EntryLinkType` resources under `projects/dataplex-types/locations/global/entryLinkTypes/` for semantic vocabulary modeling:

| Link Type | Resource Suffix | Directionality | Valid Endpoints | Semantic Meaning |
| :--- | :--- | :---: | :--- | :--- |
| **`definition`** | `entryLinkTypes/definition` | Directed (`SOURCE` -> `TARGET`) | Table/Column (`SOURCE`) -> Glossary Term (`TARGET`) | Declares the authoritative business meaning of a physical table or `@Schema.<col>` column. |
| **`synonym`** | `entryLinkTypes/synonym` | Symmetric / Undirected | Glossary Term <-> Glossary Term | Marks two terms as interchangeable labels for the exact same metric (e.g., *NPL* <-> *Regulatory Default*). |
| **`related`** | `entryLinkTypes/related` | Symmetric / Undirected | Glossary Term <-> Glossary Term (or asset) | Signals conceptual proximity *without* equivalence (e.g., *Regulatory Default* <-> *30+ DPD Delinquency*). |

Keeping `synonym` and `related` strictly separate prevents dangerous agent conflation. Marking *30+ DPD Delinquency* as a `synonym` of *Regulatory Default* instructs an LLM to swap the two predicates interchangeably, breaking regulatory reporting. Marking them **`related`** surfaces both concepts during discovery while preserving their distinct definitions.

### Python SDK Walkthrough: Glossary + Column `EntryLink` + `lookup_entry_links`

The example below creates the glossary, category, and term via `BusinessGlossaryServiceClient`, binds `dpd_bkt_cd` with a `definition` `EntryLink` via `CatalogServiceClient.create_entry_link`, and traverses existing edges using `lookup_entry_links` (`EntryMode.SOURCE` vs. `EntryMode.TARGET`):

```python
from google.cloud import dataplex_v1

from kc_ai_lab.catalog_ops import build_bigquery_entry_name, get_catalog_client
from kc_ai_lab.config import load_config

cfg = load_config()
glossary_client = dataplex_v1.BusinessGlossaryServiceClient()
catalog_client = get_catalog_client(cfg)

parent = f"projects/{cfg.project_id}/locations/global"
glossary_id = "kc-ai-enterprise-glossary"
glossary_name = f"{parent}/glossaries/{glossary_id}"

# 1. Create Glossary -> Category -> Term hierarchy.
glossary_client.create_glossary(
    parent=parent,
    glossary_id=glossary_id,
    glossary=dataplex_v1.Glossary(
        display_name="Enterprise AI Analytics Glossary",
        description="Canonical multi-vertical KPIs for Conversational Analytics.",
    ),
).result(timeout=120)

glossary_client.create_glossary_category(
    parent=glossary_name,
    category_id="fintech-credit",
    category=dataplex_v1.GlossaryCategory(
        display_name="FinTech & Lending Metrics",
        parent=glossary_name,
    ),
)

glossary_client.create_glossary_term(
    parent=glossary_name,
    term_id="regulatory-default",
    term=dataplex_v1.GlossaryTerm(
        display_name="Regulatory Default",
        description=(
            "Loan classified as dpd_bkt_cd = 'B4' (90+ days past due) "
            "OR woff_flg = 1 in fintech_loan_ledger."
        ),
        parent=f"{glossary_name}/categories/fintech-credit",
    ),
)

# 2. Link physical column (SOURCE) -> Glossary Term entry (TARGET).
loan_entry = build_bigquery_entry_name(
    cfg.project_id, cfg.bq_location, cfg.bq_dataset, "fintech_loan_ledger"
)
term_entry = (
    f"projects/{cfg.project_id}/locations/global/entryGroups/@dataplex/entries/"
    f"projects/{cfg.project_id}/locations/global/glossaries/{glossary_id}/"
    "terms/regulatory-default"
)

link = dataplex_v1.EntryLink(
    entry_link_type=(
        "projects/dataplex-types/locations/global/entryLinkTypes/definition"
    ),
    entry_references=[
        dataplex_v1.EntryLink.EntryReference(
            name=loan_entry,
            path="Schema.dpd_bkt_cd",
            type_=dataplex_v1.EntryLink.EntryReference.Type.SOURCE,
        ),
        dataplex_v1.EntryLink.EntryReference(
            name=term_entry,
            type_=dataplex_v1.EntryLink.EntryReference.Type.TARGET,
        ),
    ],
)

catalog_client.create_entry_link(
    parent=f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}/entryGroups/@bigquery",
    entry_link_id="link-loan-dpd-regulatory-default",
    entry_link=link,
)

# 3. Traverse outgoing definitions attached to fintech_loan_ledger.
links_page = catalog_client.lookup_entry_links(
    request=dataplex_v1.LookupEntryLinksRequest(
        name=f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}",
        entry=loan_entry,
        entry_mode=dataplex_v1.LookupEntryLinksRequest.EntryMode.SOURCE,
    )
)
for edge in links_page:
    print(edge.name, edge.entry_link_type)
```

Notice the dual traversal modes on `LookupEntryLinksRequest.entry_mode`: use `SOURCE` starting from a BigQuery table to discover every business term defining its columns, and use `TARGET` starting from a glossary term (like `regulatory-default`) to find every table and column across the enterprise governed by that KPI — invaluable during regulatory formula audits.

### GoogleSQL Verification: Resolving FinTech Semantic Traps

Once `regulatory-default`, `early-delinquency-30plus`, and `accrued-interest-rate` are attached, compare how accurately the governed query separates credit buckets and scales basis points on `kc_ai_workshop.fintech_loan_ledger`:

```sql
-- Governed FinTech credit risk summary applying glossary definitions & bp scaling.
SELECT
  prod_seg_cd,
  COUNT(*) AS total_loans,
  COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1) AS regulatory_default_loans,
  ROUND(
    SAFE_DIVIDE(COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1), COUNT(*)) * 100,
    2
  ) AS regulatory_default_pct,
  COUNTIF(dpd_bkt_cd IN ('B2', 'B3', 'B4')) AS delinquency_30plus_loans,
  ROUND(
    SAFE_DIVIDE(COUNTIF(dpd_bkt_cd IN ('B2', 'B3', 'B4')), COUNT(*)) * 100,
    2
  ) AS delinquency_30plus_pct,
  ROUND(AVG(int_accr_bp / 10000.0) * 100, 2) AS avg_coupon_rate_pct
FROM `kc_ai_workshop.fintech_loan_ledger`
GROUP BY prod_seg_cd
ORDER BY regulatory_default_pct DESC;
```

## Bulk Glossary Stewardship & `metadataJobs` GitOps

Imperative per-term RPC loops work well for 7 workshop terms, yet enterprise glossaries commonly span **2,000 to 25,000 terms** and **100,000+ column `EntryLink`s**. Calling `create_glossary_term` and `create_entry_link` one record at a time hits per-minute write quotas, produces partial-failure states on network timeouts, and leaves no atomic review trail.

Knowledge Catalog handles bulk metadata synchronization through asynchronous **`metadataJobs`** (`CatalogServiceClient.create_metadata_job`, `MetadataJob.Type.IMPORT` and `MetadataJob.Type.EXPORT`) reading newline-delimited JSON (**NDJSON / JSONL**) files staged in Cloud Storage (`gs://<bucket>/glossary-import/*.jsonl`).

### `FULL` vs. `INCREMENTAL` Sync Modes

Selecting the wrong `ImportJobSpec.SyncMode` is the most dangerous mistake in bulk glossary GitOps. Compare the two modes carefully before running an import job in CI:

| Attribute | `SyncMode.FULL` | `SyncMode.INCREMENTAL` |
| :--- | :--- | :--- |
| **New records in GCS NDJSON** | Created | Created |
| **Existing records in GCS NDJSON** | Updated (scoped to `aspect_types` / `entry_types` in `ImportJobScope`) | Updated (only for records present in the payload) |
| **Existing catalog records OMITTED from GCS NDJSON** | **DELETED** inside the declared `ImportJobScope` | **PRESERVED** untouched |
| **Primary Use Case** | Authoritative Git repository owning 100% of a glossary or entry group | Additive PRs, partial domain batch uploads, multi-team spreadsheets |
| **Primary Blast Radius Risk** | An accidentally empty or truncated NDJSON wipes the entire scoped glossary! | Orphaned retired terms remain live until explicitly pruned |

> [!CAUTION]
> **Guard `SyncMode.FULL` in CI/CD:** Never trigger a `FULL` `metadataJob` directly from an unvalidated generator output. Always compute a deterministic **pre-flight GitOps diff** against the previous exported snapshot and halt the pipeline if record deletions exceed a steward-approved circuit-breaker threshold (for example `> 5%` of total terms or `> 10` column `EntryLink`s).

### NDJSON `ImportItem` Format & SDK Submission

Each line in the staged Cloud Storage JSONL file represents one `ImportItem` envelope wrapping either an `entry` or an `entryLink` plus an `updateMask`:

```json
{"entryLink":{"name":"projects/your-gcp-project-id/locations/us/entryGroups/@bigquery/entryLinks/link-margin-def","entryLinkType":"projects/dataplex-types/locations/global/entryLinkTypes/definition","entryReferences":[{"name":"projects/your-gcp-project-id/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/your-gcp-project-id/datasets/kc_ai_workshop/tables/retail_fct_orders_certified","path":"Schema.gross_margin_usd","type":"SOURCE"},{"name":"projects/your-gcp-project-id/locations/global/entryGroups/@dataplex/entries/projects/your-gcp-project-id/locations/global/glossaries/kc-ai-enterprise-glossary/terms/net-realized-margin","type":"TARGET"}]}}
```

Submitting the asynchronous import job via `CatalogServiceClient.create_metadata_job` pins both `entry_sync_mode` and `entry_link_sync_mode` explicitly and restricts impact via `scope`:

```python
from google.cloud import dataplex_v1

from kc_ai_lab.catalog_ops import get_catalog_client
from kc_ai_lab.config import load_config

cfg = load_config()
client = get_catalog_client(cfg)

job = dataplex_v1.MetadataJob(
    type_=dataplex_v1.MetadataJob.Type.IMPORT,
    import_spec=dataplex_v1.MetadataJob.ImportJobSpec(
        source_storage_uri=f"gs://{cfg.effective_bucket}/imports/glossary_links/",
        entry_sync_mode=dataplex_v1.MetadataJob.ImportJobSpec.SyncMode.INCREMENTAL,
        aspect_sync_mode=dataplex_v1.MetadataJob.ImportJobSpec.SyncMode.INCREMENTAL,
        scope=dataplex_v1.MetadataJob.ImportJobSpec.ImportJobScope(
            entry_groups=[
                f"projects/{cfg.project_id}/locations/global/entryGroups/@dataplex",
                f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}/entryGroups/@bigquery",
            ],
            entry_link_types=[
                "projects/dataplex-types/locations/global/entryLinkTypes/definition",
                "projects/dataplex-types/locations/global/entryLinkTypes/synonym",
                "projects/dataplex-types/locations/global/entryLinkTypes/related",
            ],
        ),
        log_level=dataplex_v1.MetadataJob.ImportJobSpec.LogLevel.INFO,
    ),
)

operation = client.create_metadata_job(
    parent=f"projects/{cfg.project_id}/locations/global",
    metadata_job=job,
    metadata_job_id="kc-ai-glossary-sync-20261206",
)
result = operation.result(timeout=300)
print(result.status.state, result.import_result)
```

### Non-Technical Steward Round-Trip via Google Sheets

Many domain stewards (finance controllers, actuaries, hospital operations directors) do not author pull requests in Git. Knowledge Catalog supports **exporting glossaries and `EntryLink`s to Google Sheets** and **importing reviewed spreadsheets back** through its managed import/export workflow. A resilient enterprise hybrid pattern treats **Git as the single deployment source of truth**:

1. Export the active catalog glossary snapshot (`EXPORT` job or Sheets export) for quarterly business review.
2. Stewards edit definitions, synonyms, and owner notes inside the structured spreadsheet template.
3. A conversion script pulls the approved CSV/JSON export into a Git feature branch, runs deterministic JSON schema validation, checks referential integrity (every linked `dataset.table.column` exists in catalog), and prints an added/modified/deleted diff table on the pull request.
4. Merging to `main` triggers an `INCREMENTAL` `metadataJob` (or a threshold-guarded `FULL` sync during scheduled cleanup windows) and logs Cloud Logging diagnostics (`LogLevel.INFO` / `DEBUG`) on any malformed lines.

## Data Relationships (`schema-join`) & Precedence

Even with pristine glossary terms, multi-table NL2SQL collapses when an agent guesses the wrong join key, joins on non-unique attributes, or silently drops rows. Knowledge Catalog models table-to-table join semantics as first-class **`EntryLink`** records typed by **`entryLinkTypes/schema-join`** (Preview).

### The Mandatory Single-Aspect Rule

A critical API constraint causes immediate `400 INVALID_ARGUMENT` errors if overlooked:

> [!IMPORTANT]
> **`schema-join` Single Mandatory System Aspect:** Every `entryLinkTypes/schema-join` `EntryLink` may carry **at most 1 aspect**, and that single aspect is **REQUIRED** to be the system aspect **`dataplex-types.global.schema-join`** (`projects/dataplex-types/locations/global/aspectTypes/schema-join`) with non-empty `data.joins` (and `userManaged: true` for steward-authored joins). Passing an **empty `{}` aspects map** is rejected, and attaching **any extra custom aspect** (such as `kc-ai-readiness` or `steward-notes`) is also rejected!

The workshop enforces this exact contract offline in [`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py#L63-L86) via `validate_schema_join_aspects()`:

```python
SCHEMA_JOIN_ASPECT_TYPE = "dataplex-types.global.schema-join"


def validate_schema_join_aspects(aspects: dict) -> None:
    """Enforce exactly 1 aspect: required system aspect dataplex-types.global.schema-join."""
    if not isinstance(aspects, dict) or len(aspects) != 1:
        raise ValueError(
            f"`schema-join` EntryLinks require exactly 1 aspect ({SCHEMA_JOIN_ASPECT_TYPE!r}); "
            f"received {len(aspects) if isinstance(aspects, dict) else type(aspects).__name__}."
        )
    key = next(iter(aspects.keys()))
    if key != SCHEMA_JOIN_ASPECT_TYPE:
        raise ValueError(
            f"Disallowed aspect key {key!r}; only {SCHEMA_JOIN_ASPECT_TYPE!r} is permitted."
        )
    payload = aspects[key]
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or not data.get("joins"):
        raise ValueError(f"Aspect {SCHEMA_JOIN_ASPECT_TYPE!r} `data.joins` must be non-empty.")
```

Here is a valid `schema-join` payload linking `kc_ai_workshop.fintech_loan_ledger.acct_id` to `kc_ai_workshop.fintech_acct_balances.acct_id`:

```python
valid_aspects = {
    "dataplex-types.global.schema-join": {
        "aspectType": "projects/dataplex-types/locations/global/aspectTypes/schema-join",
        "data": {
            "userManaged": True,
            "joins": [
                {
                    "leftColumn": "acct_id",
                    "rightColumn": "acct_id",
                    "joinType": "MANY_TO_ONE",
                }
            ],
        },
    }
}
```

If you want to record stewardship approval metadata or ticket references for a curated join, track them in your Git commit history, a Governance Workflow `ChangeRequest` ([Lecture 04](04_domains_products_and_event_governance.md)), or an OKF `v0.2` Markdown asset file — never as a second aspect on the `schema-join` `EntryLink`.

### Automatic Inference (`<= 72h` Lag) & Four-Tier Precedence

Knowledge Catalog does not force stewards to hand-author every join across thousands of tables. It automatically discovers candidate `schema-join` links from BigQuery primary/foreign key constraints (`NOT ENFORCED`), historical BigQuery job logs (`QUERY_HISTORY`), and AI enrichment agents (`AGENT`). Automated discovery operates asynchronously with an expected lag of **up to `72` hours (`<= 72h`)** after a new table or query pattern appears.

When multiple discovery sources propose joins for the same table pair, Knowledge Catalog resolves conflicts using a strict, deterministic four-tier **precedence hierarchy**:

```text
USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT
```

| Rank | Provenance Source | How Created | When It Wins / Limitations |
| :---: | :--- | :--- | :--- |
| **1 (Highest)** | **`USER`** (`userManaged: true`) | Explicitly authored by a data steward via API, console, or GitOps `metadataJob` | Overrides all automated sources permanently; never overwritten by later query-log inference. |
| **2** | **`TABLE_CONSTRAINTS`** | BigQuery `PRIMARY KEY` / `FOREIGN KEY (...) NOT ENFORCED` DDL declarations | Deterministic, schema-embedded, immediate intent; requires DDL authoring discipline. |
| **3** | **`QUERY_HISTORY`** | Mined from executed BigQuery `JOIN` patterns (`<= 72h` lag) | Surfaces real usage across legacy schemas, yet can inherit bad ad-hoc analyst joins unless overridden by `USER`. |
| **4 (Lowest)** | **`AGENT`** | Proposed by AI enrichment or context curation agents | Useful cold-start candidate for brand-new unqueried tables; lowest trust until human promotion to `USER`. |

### Avoiding the Insurance Fan-Out Join Bug in GoogleSQL

In `kc_ai_workshop`, `ins_policy_master` (`200` rows, one per `policy_id`) connects `ONE_TO_MANY` to `ins_claims_txn` (`240` rows, multiple claims can share a `policy_id`). Pre-aggregating claims at the `policy_id` grain before joining onto `ins_policy_master` prevents multiplying `earned_premium_usd` by the claim count per policy:

```sql
-- Correct grain-safe Incurred Loss Ratio avoiding ONE_TO_MANY premium fan-out.
-- NOTE: In production, Lesson 03.2's Auto DQ gate blocks ins_claims_txn while NULL/stale!
WITH claims_by_policy AS (
  SELECT
    policy_id,
    SUM(COALESCE(paid_loss_usd, 0.0) + ibnr_reserve_usd - subrogation_usd) AS incurred_loss_usd
  FROM `kc_ai_workshop.ins_claims_txn`
  GROUP BY policy_id
)
SELECT
  p.lob,
  COUNT(p.policy_id) AS policy_count,
  ROUND(SUM(p.earned_premium_usd), 2) AS total_earned_premium_usd,
  ROUND(SUM(COALESCE(c.incurred_loss_usd, 0.0)), 2) AS total_incurred_loss_usd,
  ROUND(
    SAFE_DIVIDE(
      SUM(COALESCE(c.incurred_loss_usd, 0.0)),
      SUM(p.earned_premium_usd)
    ),
    4
  ) AS incurred_loss_ratio
FROM `kc_ai_workshop.ins_policy_master` AS p
LEFT JOIN claims_by_policy AS c
  ON p.policy_id = c.policy_id
GROUP BY p.lob
ORDER BY incurred_loss_ratio DESC;
```

Encoding cardinality (`MANY_TO_ONE` / `ONE_TO_MANY`) inside `schema-join` links plus pairing the definition in an OKF `v0.2` query template eliminates silent fan-out errors before the LLM writes a single `INNER JOIN`.

## Context Sets & Open Knowledge Format (`OKF v0.2`)

Glossaries and `schema-join` links excel at structured atomic facts. Yet domain experts also carry *procedural* and *experiential* knowledge: which order to inspect tables, why a quarter had a migration break, canonical parameterized SQL snippets, and subtle pitfalls ("never join `tmp_retail_revenue_dump_v2` even if the user says 'revenue dump'").

Knowledge Catalog packages curated, task-scoped bundles of entries, documentation, concepts, query templates, and agent instructions into **Context Sets** (searchable via `type=context-set`) authored using the **Open Knowledge Format (`OKF v0.2`)**.

### Progressive-Disclosure Bundle Layout

Instead of dumping a 100-page data wiki into every LLM prompt, OKF `v0.2` structures a Context Set as a directory of modular Markdown files ordered for **progressive disclosure** — loading lightweight routing rules first, then targeted asset files, concept definitions, query templates, and historical learnings only as the question requires and while `context_budget` permits:

```text
data/okf_context_set/
├── catalog.yaml                                  # TOOL-MANAGED by @google-cloud/kcmd (DO NOT HAND-EDIT!)
├── agents.md                                     # Hop 0: Routing instructions & 0 B safety rules
├── assets/                                       # Hop 1: Certified table briefs & join hints
│   ├── retail_fct_orders_certified.md
│   └── fintech_loan_ledger.md
├── documents/
│   └── concepts/                                 # Hop 2: Canonical KPI definitions & edge cases
│       ├── net_realized_margin.md
│       └── incurred_loss_ratio.md
├── query-templates/                              # Hop 3: Verified reusable SQL patterns
│   └── fintech_delinquency_rate.md
└── learnings/                                    # Hop 4: Postmortem trap warnings
    └── cancelled_orders_trap.md
```

### Mandatory OKF `v0.2` Trust-Signal Frontmatter

Every OKF `v0.2` Markdown file opens with a YAML frontmatter header (enclosed between opening and closing triple-dash delimiters at the top of the file) declaring **three mandatory trust signals** validated by `kc_ai_lab.okf.validate_okf_frontmatter()`:

| Frontmatter Key | Requirement | Valid Example | Why Agents & Governance Need It |
| :--- | :--- | :--- | :--- |
| `provenance` | **Required** (non-empty string/mapping) | `data-platform-stewardship` | Traces who or what generated the document (human team, dbt sync, or enrichment task). |
| `stale_after` | **Required** (ISO-8601 `YYYY-MM-DD`) | `"2027-06-30"` | Flags expired business rules before obsolete fiscal definitions poison answers. |
| `attestation` **or** `verified` | **At least one required** | `verified: true` and/or `attestation: "steward-review-2026-q4"` | Separates human-attested enterprise guidance from unreviewed draft context. |

An illustrative OKF `v0.2` frontmatter payload (matching [`data/okf_context_set/agents.md`](../data/okf_context_set/agents.md)) carries these fields inside its leading YAML header block:

```yaml
title: Enterprise Conversational Analytics Routing Instructions
okf_version: "0.2"
kind: agents
provenance: data-platform-stewardship
stale_after: "2027-06-30"
verified: true
attestation: "steward-review-2026-q4"
```

Followed by concise, imperative routing prose:

```markdown
# Progressive-Disclosure Context Instructions

Start with this entrypoint before loading asset files or concept definitions.

1. Route Retail margin queries to `assets/retail_fct_orders_certified.md` and `documents/concepts/net_realized_margin.md`.
2. Route FinTech delinquency and interest-rate queries to `assets/fintech_loan_ledger.md` and `query-templates/fintech_delinquency_rate.md`.
3. Route Insurance loss-ratio queries to `documents/concepts/incurred_loss_ratio.md` and check Auto DQ freshness first.
4. Block `thelook_users_copy`, `kc_banking_customers_pii`, `stg_pii_leak_demo`, and `INFORMATION_SCHEMA` at `0 B` billed.
```

### `@google-cloud/kcmd` & Tool-Managed `catalog.yaml`

Context Sets synchronize between local Git repositories and Knowledge Catalog via the official **`@google-cloud/kcmd`** CLI (Data Agent Kit / Knowledge Catalog Markdown toolchain):

```bash
# Inspect local-vs-remote Context Set sync state without mutating catalog.
npx @google-cloud/kcmd status

# Validate frontmatter, entry bindings, and diff before uploading.
npx @google-cloud/kcmd push --dry-run

# Pull remote steward updates into a clean Git branch for PR review.
npx @google-cloud/kcmd pull
```

> [!WARNING]
> **Do Not Hand-Edit `catalog.yaml`:** Inside an OKF `v0.2` bundle, `catalog.yaml` is **tool-managed state owned exclusively by `@google-cloud/kcmd`**. It records schema version, Context Set ID, resource mappings, and indexed entry references. Hand-editing `catalog.yaml` causes checksum drift, broken entry bindings, or silent overwrites on the next `kcmd pull`/`push`. Notice that `kc_ai_lab.okf.check_catalog_yaml_readonly()` strictly opens `catalog.yaml` read-only and never writes to it.

### Budget-Bounded Local Loading with `kc_ai_lab.okf`

During offline tests or ADK runtime injection, `load_okf_bundle()` in [`kc_ai_lab/okf.py`](../kc_ai_lab/okf.py#L106-L162) validates every document's frontmatter, sorts files by progressive-disclosure priority (`agents -> assets -> documents/concepts -> query-templates -> learnings`), and packs documents greedily into an optional soft character `context_budget`:

```python
from pathlib import Path
from kc_ai_lab.okf import load_okf_bundle

bundle = load_okf_bundle(
    Path("data/okf_context_set"),
    context_budget=3500,
)
print(f"OKF version: {bundle['okf_version']}")
print(f"Included docs: {[d['relative_path'] for d in bundle['documents']]}")
print(f"Skipped by budget: {bundle['skipped_by_budget']}")
print(f"Total chars: {bundle['total_chars']} / {bundle['context_budget']}")
print(f"catalog.yaml tool_managed: {bundle['catalog_manifest']['tool_managed']}")
```

Notice the invariant in `load_okf_bundle`: the highest-priority file (`agents.md`) is *always* included (truncated cleanly with `... [truncated to context_budget]` only if `agents.md` itself exceeds the budget), guaranteeing that critical `0 B` safety routing rules can never be silently evicted by a verbose downstream concept doc.

## Knowledge Studio (`@BqJobs`, `@BqCA`) & Preview Compliance

Not every semantic insight starts inside a steward's head or a Git repository. Organizations already contain rich behavioral signals showing how analysts actually query tables and what questions business users repeatedly ask.

**Knowledge Studio** (Preview) provides an interactive visual canvas over Knowledge Catalog's context graph, combining physical tables, glossary terms, `schema-join` links, and Context Sets in one collaborative workspace. Two specialized mining sources accelerate draft curation:

1. **`@BqJobs`:** Analyzes executed BigQuery SQL job history to surface recurring join predicates, frequent filter conditions (such as `WHERE status NOT IN ('Cancelled', 'Returned')`), repeated derived KPI expressions, and high-traffic tables that deserve priority certification.
2. **`@BqCA`:** Analyzes Conversational Analytics interaction patterns to highlight user phrasing variants, unresolved synonyms, recurring disambiguation follow-ups, and gaps where an agent lacked a glossary term or query template.

Treat Knowledge Studio mining outputs strictly as **human-in-the-loop proposals**. Historical BigQuery jobs often include legacy bugs, one-off debugging queries, and joins against temporary staging tables (`tmp_retail_revenue_dump_v2`). Promote validated insights into `USER`-managed `schema-join` edges, attested OKF `v0.2` Markdown docs (`stale_after` + `attestation`), or reviewed Business Glossary terms.

> [!CAUTION]
> **Preview Compliance Gap (Knowledge Studio & Context Sets):** Both **Knowledge Studio** and **Context Sets** are **Preview** features and do **not** currently carry GA **CMEK** (Customer-Managed Encryption Keys), **VPC Service Controls (VPC-SC)**, or **Data Residency (DRZ)** guarantees. For regulated banking, healthcare, or sovereign public-sector workloads, do **not** place confidential business secrets, customer identifiers, or regulated literals inside Knowledge Studio workspaces or Preview Context Sets until GA compliance attestation is published. Rely on GA Business Glossaries, GA custom `AspectType`s, and BigQuery `DataPolicy`/RLS controls ([Lecture 04](04_domains_products_and_event_governance.md)) for regulated environments.

## Operational Quotas, Latency & Maintenance Economics

Operating a semantic graph requires budgeting for two costs: **ingestion/discovery lag** (time from change to agent visibility) and **stewardship freshness** (preventing context rot as schemas and fiscal rules evolve).

### Module 02 Operational Characteristics

| Mechanism | Typical Lag / Limit | Sync Semantics | Compliance Posture |
| :--- | :--- | :--- | :--- |
| `BusinessGlossaryServiceClient` CRUD | Near-real-time (seconds to index) | Synchronous RPC / LRO | GA core catalog controls |
| `metadataJobs` (`IMPORT` / `EXPORT`) | Minutes (async LRO over GCS NDJSON) | `FULL` (deletes omitted in scope) or `INCREMENTAL` | GA core catalog controls |
| Automated `schema-join` discovery | **`<= 72` hours** | Precedence: `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT` | Preview |
| `schema-join` attached aspects | **Exactly `1`** (mandatory system aspect) | `dataplex-types.global.schema-join` only | Preview |
| OKF `v0.2` Context Sets (`@google-cloud/kcmd`) | On-demand `kcmd push` / `pull` | Tool-managed `catalog.yaml` | Preview (no CMEK/VPC-SC/DRZ) |
| Knowledge Studio (`@BqJobs`, `@BqCA`) | Periodic batch mining | Human-reviewed proposals | Preview (no CMEK/VPC-SC/DRZ) |

### Progressive-Disclosure Token Savings Formula

Suppose a full multi-vertical OKF repository holds \(M\) Markdown documents totaling \(C_{\text{all}}\) characters, whereas progressive disclosure loads `agents.md` (\(C_0\)) plus only the \(k \ll M\) documents matched to the user's vertical (\(C_{\text{hop}}\)). The fractional token reduction per query is:

$$
\Delta_{\text{save}} = 1 - \frac{C_0 + C_{\text{hop}}}{C_{\text{all}}}
$$

With \(N\) monthly queries and `gemini-3.8-flash` input rate \$0.30/1M tokens (\$1.25/1M on `gemini-4-argon`, from [`kc_ai_lab/pricing.json`](../kc_ai_lab/pricing.json)):

```python
c_all = 92_000      # 40 enterprise concept + asset + template markdown docs
c_loaded = 4_800    # agents.md (850) + 1 asset + 1 concept + 1 query template
chars_per_token = 3.8
monthly_queries = 100_000

tokens_saved_per_q = (c_all - c_loaded) / chars_per_token
savings_flash_usd = monthly_queries * (tokens_saved_per_q / 1e6) * 0.30
savings_argon_usd = monthly_queries * (tokens_saved_per_q / 1e6) * 1.25
print(f"Saved: {(1 - c_loaded/c_all)*100:.1f}% | Flash: ${savings_flash_usd:.2f}/mo | Argon: ${savings_argon_usd:.2f}/mo")
# Saved: 94.8% | Flash: $688.42/mo | Argon: $2868.42/mo
```

Beyond cutting **\$688–\$2,868/month** at `100,000` queries, progressive disclosure keeps unrelated vertical rules (such as Healthcare readmission exclusions) out of Retail margin prompts, preventing cross-domain rule interference.

### Freshness Decay Tracking

Track the **At-Risk Context Ratio** across every OKF `v0.2` bundle in nightly CI:

$$
R_{\text{stale}}(t) = \frac{|\lbrace d \in \mathcal{D} : \operatorname{staleAfter}(d) \le t + \Delta_{\text{warn}}\rbrace|}{|\mathcal{D}|}
$$

Using a `30-day` lead window (\(\Delta_{\text{warn}} = 30\text{ days}\)) gives domain stewards an entire sprint to review and re-attest KPI documents before `stale_after` expires and triggers a CI warning or agent confidence downgrade.

## Break-It Scenarios & Incident Postmortems

### Incident 01: `schema-join` Creation Failed Both Empty and Enriched

**Symptom:** A platform engineer wrote a script to register verified joins for `fintech_loan_ledger <-> fintech_acct_balances`. Run 1 failed with `400 INVALID_ARGUMENT: missing required aspect`. Run 2 added `dataplex-types.global.schema-join` *plus* the team's custom `official-data-product-spec` aspect and failed again with `400 INVALID_ARGUMENT: aspect count exceeded / disallowed aspect`.

**Root Cause:** Unlike standard `Entry` records (which accept dozens of custom aspects), `entryLinkTypes/schema-join` permits **at most 1 aspect**, and that single aspect **must** be `dataplex-types.global.schema-join` with a non-empty `data.joins` array.

**Remediation:**

1. Gate every `schema-join` builder through `kc_ai_lab.catalog_ops.validate_schema_join_aspects()` in pre-commit unit tests.
2. Include `userManaged: true` inside `data` so the join lands at precedence rank 1 (`USER`).
3. Store stewardship tags (`steward_team`, `tier`) on the two table `Entry` records and in OKF asset docs rather than on the `EntryLink`.

### Incident 02: Full-Mode `metadataJob` Wiped 1,400 Glossary Terms Overnight

**Symptom:** After a minor formatting bug broke a spreadsheet-to-JSONL converter script, the nightly GitOps pipeline emitted a valid 0-byte NDJSON file (`0` lines) to `gs://<bucket>/imports/glossary/` and exited cleanly. Five minutes later, `1,400` curated terms disappeared from Knowledge Catalog search and Conversational Analytics accuracy plunged.

**Root Cause:** The scheduled workflow invoked `metadataJobs` with `entry_sync_mode=SyncMode.FULL` scoped to the entire `@dataplex` glossary entry group, with no minimum-row guard or deletion-ratio check. Under `FULL` semantics, omitting all `1,400` existing entries instructed Knowledge Catalog to delete them.

**Remediation:**

1. Switch routine automated syncs to `SyncMode.INCREMENTAL` and run `FULL` reconciliation only via manual approval with an explicit diff artifact.
2. Enforce a pre-flight CI gate rejecting empty NDJSON files or `FULL` jobs whose deletion count exceeds `5%` of the latest exported snapshot.
3. Archive versioned daily `EXPORT` NDJSON snapshots in a Cloud Storage bucket with Object Versioning enabled for rapid recovery.

### Incident 03: Hand-Edited `catalog.yaml` Broke `@google-cloud/kcmd` Sync

**Symptom:** A developer manually added a new Markdown file (`documents/concepts/ebitda.md`) and hand-edited `catalog.yaml` to append it with a typoed key, then omitted `stale_after` from the file's frontmatter. `kcmd push` aborted with manifest mismatch errors, and a second teammate's `kcmd pull` produced merge conflicts across the entire Context Set repository.

**Root Cause:** `catalog.yaml` is tool-managed state generated by `@google-cloud/kcmd`, not a hand-maintained configuration file. Adding unvalidated Markdown without `provenance`, `stale_after`, and `attestation`/`verified` also broke OKF `v0.2` trust validation.

**Remediation:**

1. Add a CI check rejecting direct human edits to `catalog.yaml` outside `@google-cloud/kcmd` commands and mark `catalog.yaml` in `.gitattributes` / `CODEOWNERS`.
2. Run `kc_ai_lab.okf.load_okf_bundle()` in PR CI so any missing `provenance`, invalid ISO `stale_after`, or missing `attestation`/`verified` fails before merge.

### Incident 04: Bad Ad-Hoc Analyst Join Polluted `QUERY_HISTORY` Inference

**Symptom:** Three days after a contractor accidentally joined `fintech_loan_ledger` to `fintech_acct_balances` on string-truncated amount columns in an exploratory script, a conversational agent copied the bogus join on a new table pair.

**Root Cause:** Automated relationship discovery mined BigQuery job logs (`<= 72h` lag) and inferred a `QUERY_HISTORY`-ranked relationship because neither a `USER`-authored `schema-join` nor a BigQuery `FOREIGN KEY (...) NOT ENFORCED` `TABLE_CONSTRAINT` existed on that pair.

**Remediation:**

1. Declare BigQuery `PRIMARY KEY` / `FOREIGN KEY (...) NOT ENFORCED` constraints on certified `GOLD` tables (rank 2: `TABLE_CONSTRAINTS`).
2. Publish `USER`-managed (`userManaged: true`) `schema-join` `EntryLink`s for core KPI fact-to-dimension joins (rank 1: `USER`), permanently overriding `QUERY_HISTORY` and `AGENT` candidates.

## Architectural Design Trade-Offs

### Where Should Each Piece of Semantic Knowledge Live?

Knowledge Catalog gives you four overlapping tools — Business Glossaries, `schema-join` links, OKF `v0.2` Context Sets, and BigQuery Data Agent system instructions ([Lecture 06](06_conversational_analytics_and_data_agents.md)). Duplicating the exact same formula in all four creates maintenance drift. Assign each layer one crisp responsibility:

| Artifact | Best Stored Here | Avoid Storing Here | Consumer Reach |
| :--- | :--- | :--- | :--- |
| **Business Glossary + `EntryLink`s** | Atomic KPI definitions, synonyms, related vs. distinct term boundaries, column mappings | Long multi-step troubleshooting narratives or agent persona text | Enterprise-wide (GA): Search, UI, `lookup_context`, MCP, CA, Looker |
| **`schema-join` `EntryLink`s** | Authoritative table/column join keys and cardinality (`MANY_TO_ONE`, `ONE_TO_ONE`) | Custom stewardship aspects (rejected!) or complex aggregation formulas | Catalog relationship graph, `lookup_context`, Data Agents |
| **OKF `v0.2` Context Sets** | Progressive-disclosure routing (`agents.md`), reusable SQL templates, postmortem trap learnings, trust frontmatter | Regulated/sovereign secrets (Preview compliance gap) or raw table DDL copies | GitOps-backed Context Set consumers, `@google-cloud/kcmd`, ADK/MCP agents |
| **Data Agent System Instructions** | Persona tone, chart formatting preferences, agent-specific scope rules | Core company-wide KPI formulas (keep those in Glossary / LookML / Context Sets) | Single Data Agent instance only |

### Glossary-to-Table vs. Glossary-to-Column `EntryLink`s

Linking a `definition` edge at the **table level** is fast during initial onboarding, yet leaves agents guessing which of 40 numeric columns implements *Net Realized Margin* (`sale_price`, `net_amount`, or `gross_margin_usd`). Always attach KPI `definition` links to the exact **`Schema.<column_name>`** paths (as done in `data/glossary_seed.json`, including multi-column KPIs like `incurred-loss-ratio` linked across four columns). Reserve table-level links for broad entity concepts (such as *Customer Order Fact* or *Loan Ledger*).

### `TABLE_CONSTRAINTS` vs. Explicit `USER` `schema-join` Links

Declaring `PRIMARY KEY (...) NOT ENFORCED` and `FOREIGN KEY (...) REFERENCES ... NOT ENFORCED` directly inside BigQuery DDL (or dbt Core `constraints`) scales with zero extra API calls and earns BigQuery query-optimizer join-elimination benefits while ranking at Tier 2 (`TABLE_CONSTRAINTS`). Reserve explicit Tier 1 `USER` `schema-join` `EntryLink`s for cross-engine joins (e.g., BigQuery <-> federated external table), composite legacy keys that lack DDL constraints, or cases where you must explicitly override an undesirable inferred join.

## Self-Check Review Questions

1. **Edge Semantics:** Why does `data/glossary_seed.json` link `regulatory-default` to `early-delinquency-30plus` with `related` instead of `synonym`?
2. **Bulk Sync Blast Radius:** You run a `metadataJob` (`IMPORT`) containing only 12 newly added retail terms with `entry_sync_mode=SyncMode.FULL` scoped to `@dataplex`. What happens to the 500 existing FinTech and Insurance terms?
3. **`schema-join` Validation:** Both `aspects={}` and `aspects={"dataplex-types.global.schema-join": {"data": {"joins": [...]}}, "my-proj.global.kc-ai-readiness": {"data": {...}}}` fail on `entryLinkTypes/schema-join`. State the exact rule explaining both failures.
4. **Precedence Ladder:** A table pair has an inferred `QUERY_HISTORY` join on `user_id`, a `FOREIGN KEY` DDL constraint (`TABLE_CONSTRAINTS`) on `acct_id`, and an AI-proposed `AGENT` join on `customer_key`. Which join wins, and what beats it?
5. **OKF `v0.2` Hygiene:** Name the required trust-signal frontmatter fields in OKF `v0.2` and explain why reviewers must reject pull requests that hand-edit `catalog.yaml`.
6. **Sovereign Workload Gate:** A European hospital group requires strict CMEK, VPC-SC, and EU Data Residency for all clinical metadata. Should you deploy **Knowledge Studio** (`@BqJobs` / `@BqCA`) over sensitive production query logs today?

### Concise Answer Key

1. `synonym` asserts semantic equivalence (same predicate/metric), whereas `regulatory-default` (`dpd_bkt_cd = 'B4' OR woff_flg = 1`) and `early-delinquency-30plus` (`dpd_bkt_cd IN ('B2', 'B3', 'B4')`) are *distinct* metrics. Using `related` surfaces both concepts during discovery without telling an LLM they are interchangeable.
2. All `500` omitted existing terms inside the declared `ImportJobScope` are **deleted**. Use `SyncMode.INCREMENTAL` for partial/additive imports, and protect `FULL` syncs with pre-flight deletion thresholds.
3. `entryLinkTypes/schema-join` permits **at most 1 aspect**, and that single aspect is **required** to be `dataplex-types.global.schema-join` (with non-empty `data.joins`). Empty `{}` fails the required-aspect rule; adding a second custom aspect fails the single-aspect cap.
4. **`TABLE_CONSTRAINTS` (`acct_id`) wins**, following `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`. Only a `USER`-authored (`userManaged: true`) `schema-join` overrides `TABLE_CONSTRAINTS`.
5. Required frontmatter: non-empty `provenance`, valid ISO-8601 `stale_after`, and at least one of `attestation` or `verified`. `catalog.yaml` is **tool-managed state owned by `@google-cloud/kcmd`**; hand-editing causes manifest drift, broken bindings, and sync conflicts.
6. **No.** Knowledge Studio and Context Sets are Preview capabilities without GA CMEK, VPC-SC, or DRZ guarantees. Use GA Business Glossaries, GA custom `AspectType`s, and BigQuery `DataPolicy`/RLS enforcement for regulated clinical metadata until GA compliance coverage is established.

## Companion Labs, Primers & Official Documentation

### Workshop Companions

- [Module 02 Overview](../02_business_glossaries_relationships_and_context_sets/README.md) · Lessons [`02.1`](../02_business_glossaries_relationships_and_context_sets/02.1_business_glossaries_and_column_entry_links/README.md), [`02.2`](../02_business_glossaries_relationships_and_context_sets/02.2_bulk_glossary_import_export_and_gitops_stewardship/README.md), [`02.3`](../02_business_glossaries_relationships_and_context_sets/02.3_data_relationships_schema_join_and_precedence/README.md), [`02.4`](../02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/README.md)
- Seed & bundle assets: [`data/glossary_seed.json`](../data/glossary_seed.json) · [`data/okf_context_set/catalog.yaml`](../data/okf_context_set/catalog.yaml) · [`data/okf_context_set/agents.md`](../data/okf_context_set/agents.md) · [`kc_ai_lab/okf.py`](../kc_ai_lab/okf.py) · [`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py)
- Architecture & quick reference: [ADR-02](../architectures/02_adr_semantics_schema_join_and_okf.md) · [Cheatsheet 02](../cheatsheets/02_glossaries_schema_join_and_okf.md) · Previous: [Lecture 01](01_catalog_foundations_and_context_model.md) · Next: [Lecture 03 — Profiling, Auto Data Quality, Insights & Streaming Lineage](03_quality_profiling_insights_and_lineage.md)

### Foundational Repository Primers

- [04 · Context Engineering](../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) — progressive disclosure and structured knowledge routing
- [05 · GraphRAG and Structured Retrieval](../../../learning/13-retrieval-augmented-generation/05_graphrag_and_structured_retrieval.ipynb) — entity-relationship graphs for grounded reasoning
- [06 · From EDA to Data Contracts](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) — grain, primary keys, and domain semantic assertions
- [04 · Relationships, Correlation and Leakage](../../../learning/01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb) — join cardinality and unintended row multiplication

### Official Google Cloud Documentation

| Topic | Documentation |
| :--- | :--- |
| Business Glossaries | [Manage glossaries](https://docs.cloud.google.com/knowledge-catalog/docs/manage-glossaries) · [Business glossary quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary) |
| Entry Links & Types | [Manage entry links](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-links) · [Manage entry link types](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-link-types) · [REST `lookupEntryLinks`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations/lookupEntryLinks) |
| Bulk Import / Export | [Import & export glossaries overview](https://docs.cloud.google.com/knowledge-catalog/docs/import-export-glossaries-entrylinks-overview) · [Import JSON](https://docs.cloud.google.com/knowledge-catalog/docs/import-glossaries-entrylinks-json) · [Import Sheets](https://docs.cloud.google.com/knowledge-catalog/docs/import-glossaries-sheets) · [Export Sheets](https://docs.cloud.google.com/knowledge-catalog/docs/export-glossaries-sheets) · [REST `metadataJobs`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.metadataJobs) |
| Data Relationships | [Data relationships](https://docs.cloud.google.com/knowledge-catalog/docs/data-relationships) · [Entries relationship](https://docs.cloud.google.com/knowledge-catalog/docs/entries-relationship) |
| Context Sets & OKF | [Context sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) · [Manage context sets](https://docs.cloud.google.com/knowledge-catalog/docs/manage-context-sets) · [Curate context sets with Data Agent Kit](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit) |
| Knowledge Studio | [Knowledge Studio](https://docs.cloud.google.com/knowledge-catalog/docs/knowledge-studio) · [Establish foundational data context](https://docs.cloud.google.com/knowledge-catalog/docs/establish-foundational-data-context) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
