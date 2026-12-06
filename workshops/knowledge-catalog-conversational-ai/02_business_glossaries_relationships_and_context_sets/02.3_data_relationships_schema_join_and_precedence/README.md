# Lesson 02.3 — Data Relationships (`schema-join`) & Override Precedence

Multi-table questions are where most text-to-SQL benchmarks collapse. Even when an agent picks two certified `GOLD` tables and understands every business glossary term, guessing the wrong join key—or joining across an unverified many-to-many relationship—silently doubles revenue or drops valid claims. Knowledge Catalog **Data Relationships** (Preview) encode verified join predicates directly in the catalog graph using symmetric `entryLinkTypes/schema-join` edges backed by a strict single-aspect contract and a deterministic four-level override hierarchy.

**Foundations Bridge:** [04 · Relationships, correlation and leakage](../../../../learning/01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb) covers join cardinality, key alignment, and how accidental fan-out or cross-entity joins distort analytical summaries and ML features.

## 🧠 Intuition First

Analytical cloud warehouses like BigQuery commonly omit enforced foreign-key constraints because ETL jobs load partitions in parallel for throughput. As a result, schema inspection alone leaves three failure modes wide open:

1. **Silent Fan-Out (Join Multiplication):** Joining `ins_policy_master` (200 policies) to `ins_claims_txn` (240 claims) and then summing `p.earned_premium_usd` inside the same flat `SELECT` counts a policy's annual premium twice whenever it has two claims! You must aggregate `claims` per `policy_id` (or per `lob`) before dividing by earned premium—as shown in `demo.sql`.
2. **Coincidental Column Names Across Verticals:** Many tables expose generic `id`, `code`, or `tier_cd` columns that share data types (`STRING` or `INT64`) yet represent unrelated entities.
3. **Accidental PII Joins:** `fintech_acct_balances` shares `acct_id` with **both** `fintech_loan_ledger` (certified `GOLD`) and `kc_banking_customers_pii` (`RESTRICTED_PII`). Without explicit join governance, a helpful agent can follow `acct_id` straight into restricted customer records.

Data Relationships publish approved, machine-readable join paths (`fintech_loan_ledger.acct_id = fintech_acct_balances.acct_id`) so `lookup_context`, BigQuery Data Agents, and ADK agents pick the exact steward-approved join keys every time.

```mermaid
flowchart LR
    T1["fintech_loan_ledger (N rows, acct_id)"] <-->|"EntryLink: schema-join (Symmetric, UNSPECIFIED)"| T2["fintech_acct_balances (1 row/acct_id)"]
    T1 -.Required Single Aspect.-> ASP["dataplex-types.global.schema-join (joins[], userManaged=true)"]
    T2 -.Blocked by Layer 1 Policy.-> PII["kc_banking_customers_pii (RESTRICTED_PII)"]
    P1["1. USER"] --> P2["2. TABLE_CONSTRAINTS"]
    P2 --> P3["3. QUERY_HISTORY (<= 72h lag)"]
    P3 --> P4["4. AGENT"]
```

## Exact `entryLinkTypes/schema-join` Contract (Preview)

Unlike general custom `EntryLink` objects that may attach multiple custom aspects, Knowledge Catalog enforces a **strict single-aspect rule** on `projects/dataplex-types/locations/global/entryLinkTypes/schema-join`:

- **Symmetric Link:** Both `EntryReference` entries use `EntryReference.Type.UNSPECIFIED` (joins connect two tables symmetrically rather than enforcing `SOURCE -> TARGET` glossary directionality).
- **At Most 1 Aspect — and It Is REQUIRED:** The `EntryLink.aspects` mapping MUST contain **exact count = 1** aspect whose key is **`dataplex-types.global.schema-join`** and whose `aspectType` is **`projects/dataplex-types/locations/global/aspectTypes/schema-join`**.
- **Required Payload (`data`):** Must contain a non-empty `joins` array describing paired columns (`leftColumn` / `rightColumn`, plus optional cardinality/type metadata) and `"userManaged": true` when steward-authored.
- **Zero Extra Custom Aspects:** Adding a second custom aspect (for example `myproj.global.kc-ai-readiness`) onto a `schema-join` `EntryLink` is **disallowed** and rejected by `validate_schema_join_aspects()` and the Dataplex API.

```json
{
  "entryLinkType": "projects/dataplex-types/locations/global/entryLinkTypes/schema-join",
  "entryReferences": [
    {
      "name": "projects/PROJECT/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/PROJECT/datasets/kc_ai_workshop/tables/fintech_loan_ledger",
      "type": "UNSPECIFIED"
    },
    {
      "name": "projects/PROJECT/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/PROJECT/datasets/kc_ai_workshop/tables/fintech_acct_balances",
      "type": "UNSPECIFIED"
    }
  ],
  "aspects": {
    "dataplex-types.global.schema-join": {
      "aspectType": "projects/dataplex-types/locations/global/aspectTypes/schema-join",
      "data": {
        "joins": [
          {
            "sourceColumn": "acct_id",
            "targetColumn": "acct_id"
          }
        ],
        "userManaged": true
      }
    }
  }
}
```

### Validating Locally with `kc_ai_lab.catalog_ops.validate_schema_join_aspects`

Always run `validate_schema_join_aspects(aspects)` before issuing `create_entry_link` so empty aspects, wrong keys, empty `joins`, or disallowed extra custom aspects fail fast locally:

```python
from kc_ai_lab.catalog_ops import (
    SCHEMA_JOIN_ASPECT_RESOURCE,
    SCHEMA_JOIN_ASPECT_TYPE,
    validate_schema_join_aspects,
)

aspects = {
    SCHEMA_JOIN_ASPECT_TYPE: {
        "aspectType": SCHEMA_JOIN_ASPECT_RESOURCE,
        "data": {
            "joins": [{"sourceColumn": "acct_id", "targetColumn": "acct_id"}],
            "userManaged": True,
        },
    }
}
validate_schema_join_aspects(aspects)  # Passes only with exact 1 system aspect & non-empty joins
```

## Automated Inference (`<= 72h` Lag) & Four-Level Override Precedence

You do not need to hand-author every single join in a 5,000-table warehouse. Knowledge Catalog automatically discovers join candidates from BigQuery table constraints, repeated historical BigQuery SQL joins (query history), and structured **Data Insights** scans—expect up to **`<= 72` hours of propagation lag** after new query history accumulates before inferred relationships appear in the catalog.

When multiple signals propose competing join definitions for the same pair of tables, Knowledge Catalog resolves conflicts using strict four-tier precedence:

**`USER` > `TABLE_CONSTRAINTS` > `QUERY_HISTORY` > `AGENT`**

| Rank | Source Tier | How It Originates | Typical Latency | Operational Role |
| :---: | :--- | :--- | :--- | :--- |
| **1 (Highest)** | `USER` | Explicitly authored or approved steward `schema-join` (`userManaged: true`) | Immediate | Gold-standard override when legacy queries use wrong keys or PK/FK constraints are absent. |
| **2** | `TABLE_CONSTRAINTS` | BigQuery unenforced `PRIMARY KEY (...) NOT ENFORCED` / `FOREIGN KEY (...) NOT ENFORCED` DDL | Near-real-time ingestion | Declarative engineering contract maintained alongside dbt / Terraform DDL. |
| **3** | `QUERY_HISTORY` | Automatically mined from repeated BigQuery join execution logs & Data Insights | Up to `<= 72h` lag | High-coverage baseline across legacy datasets without declared constraints. |
| **4 (Lowest)** | `AGENT` | AI-suggested join candidates (e.g., Data Insights / Knowledge Studio enrichment) | Post-scan | Discovery accelerator requiring human review before promotion to `USER`. |

> [!NOTE]
> **Preview Note:** `entryLinkTypes/schema-join` Data Relationships are in **Preview**. Always guard live creation and `lookup_entry_links` calls targeting `schema-join` against `PermissionDenied`, `InvalidArgument`, or `NotFound` when operating in newly provisioned projects, and keep your verified join definitions versioned in Git alongside `TABLE_CONSTRAINTS` DDL (`NOT ENFORCED`).

## Verified Four-Vertical Join Graph (`kc_ai_workshop`)

| Vertical | Left Table (Grain) | Right Table (Grain) | Join Key | Cardinality | Fan-Out Guard |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **Retail** | `thelook_orders_copy` (`order_id`, 500) | `thelook_products_copy` (`product_id`, 60) | `product_id = product_id` | `N : 1` | Right key unique (60 distinct); row count stays 500. |
| **FinTech** | `fintech_loan_ledger` (`loan_id`, 300) | `fintech_acct_balances` (`acct_id`, 150) | `acct_id = acct_id` | `N : 1` | Right key unique (150 distinct); row count stays 300. |
| **Insurance** | `ins_claims_txn` (`claim_id`, 240) | `ins_policy_master` (`policy_id`, 200) | `policy_id = policy_id` | `N : 1` | Pre-aggregate claims before summing `earned_premium_usd`! |
| **Healthcare Ops** | `hc_encounters` (`encounter_id`, 300) | `hc_readmission_flags` (`encounter_id`, 300) | `encounter_id = encounter_id` | `1 : 1` | Both keys unique; row count stays 300. |
| **Healthcare Ops** | `hc_encounters` (`encounter_id`, 300) | `hc_provider_dim` (`provider_id`, 30) | `provider_id = provider_id` | `N : 1` | Right key unique (30 distinct); row count stays 300. |

### Declaring Complementing `TABLE_CONSTRAINTS` (`NOT ENFORCED`)

While `USER` `schema-join` links sit at Precedence Rank 1, declaring unenforced primary and foreign keys directly in BigQuery DDL gives you Rank 2 coverage immediately—with zero 72-hour query-history lag and zero ETL write overhead:

```sql
ALTER TABLE `kc_ai_workshop.fintech_acct_balances`
  ADD PRIMARY KEY (acct_id) NOT ENFORCED;

ALTER TABLE `kc_ai_workshop.fintech_loan_ledger`
  ADD FOREIGN KEY (acct_id)
  REFERENCES `kc_ai_workshop.fintech_acct_balances`(acct_id) NOT ENFORCED;
```

Because `NOT ENFORCED` keys do not reject duplicate writes at ingest time, pair them with the grain-preservation check in [`demo.sql`](./demo.sql) and Auto Data Quality uniqueness rules (Module 03) so cardinality stays verified as data evolves.

## Lesson Files & Hands-On Workflow

| File | Role |
| :--- | :--- |
| [`demo.sql`](./demo.sql) | Verified joins across all four verticals with explicit pre-join vs post-join grain preservation checks, plus side-by-side demonstration of the Insurance flat-join premium-inflation trap vs pre-aggregated `LOB` rollup. |
| [`demo.py`](./demo.py) | Validates all five `schema-join` specs via `validate_schema_join_aspects`, verifies negative cases (0 aspects, extra custom aspect, empty `joins`, PII endpoint blocked), resolves precedence conflicts (`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`), and runs live read-only BigQuery join-grain verification + Preview `lookup_entry_links`. |
| [`demo.ipynb`](./demo.ipynb) | Five-runtime interactive notebook testing `schema-join` aspect validation, precedence conflict resolution, and live BigQuery join-grain checks. |
| [`exercise.py`](./exercise.py) | Learner stubs for implementing `resolve_join_precedence`, symmetric pair canonicalization, and fan-out ratio detection. |
| [`solution.py`](./solution.py) | Reference implementation supporting `--print-plan`, `--dry-run`, and live verification. |

```bash
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.3_data_relationships_schema_join_and_precedence/demo.py --print-plan
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.3_data_relationships_schema_join_and_precedence/demo.py --dry-run
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.3_data_relationships_schema_join_and_precedence/demo.py
```

## 💥 Break-It & Production Guardrails

- **Attaching a Second Custom Aspect to `schema-join`:** Trying to store owner or SLA metadata directly inside a `schema-join` `EntryLink.aspects` dict triggers a validation failure because `schema-join` permits **only** `dataplex-types.global.schema-join`. Store stewardship metadata on the two endpoint table entries instead (Lesson 01.2).
- **Expecting Instant Query-History Inference After Seeding:** Freshly executed joins do not appear as `QUERY_HISTORY` relationships immediately—allow up to **`<= 72` hours**. For new production launches or CI verification, publish explicit `TABLE_CONSTRAINTS` (`NOT ENFORCED`) or steward `USER` `schema-join` links right away.
- **Bad Historical Queries Polluting `QUERY_HISTORY`:** If analysts historically ran a buggy join (for example joining on `region` or a deprecated staging table), `QUERY_HISTORY` can infer it. Override buggy inferred links with a `USER` (`userManaged: true`) link because `USER` strictly outranks `QUERY_HISTORY`.
- **Creating a Duplicate Reversed Link (`B <-> A` vs `A <-> B`):** Because `schema-join` is symmetric, canonicalize table pairs alphabetically (`min(a, b), max(a, b)`) when generating deterministic `entry_link_id` slugs so GitOps runs stay idempotent.
- **Joining Through Restricted PII Endpoints:** Reject any `schema-join` candidate referencing `RESTRICTED_TABLES` (`thelook_users_copy`, `kc_banking_customers_pii`) or `TRAP_TABLES` (`tmp_retail_revenue_dump_v2`, `stg_pii_leak_demo`) before calling `create_entry_link`.

## Official Knowledge Catalog Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Data Relationships Guide | [Data Relationships](https://docs.cloud.google.com/knowledge-catalog/docs/data-relationships) |
| Entry Relationship Concepts | [Relationships Between Entries](https://docs.cloud.google.com/knowledge-catalog/docs/entries-relationship) |
| Managing `EntryLink`s | [Manage Entry Links](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-links) |
| `EntryLinkType` Rules | [Manage Entry Link Types](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-link-types) |
| Structured Data Insights | [Data Insights for Structured Data](https://docs.cloud.google.com/knowledge-catalog/docs/data-insights-structured-data) |
| Running Data Insights | [Use Data Insights](https://docs.cloud.google.com/knowledge-catalog/docs/use-data-insights-structured-data) |

## Next Lesson

Continue to [Lesson 02.4 — Context Sets, OKF v0.2 & Knowledge Studio](../02.4_context_sets_okf_v02_and_knowledge_studio/README.md) to package routing rules, assets, concepts, parameterized SQL templates, and feedback learnings into versioned `OKF v0.2` Context Sets.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
