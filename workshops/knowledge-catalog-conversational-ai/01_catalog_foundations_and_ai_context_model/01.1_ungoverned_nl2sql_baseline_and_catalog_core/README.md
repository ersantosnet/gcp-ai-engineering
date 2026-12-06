# Lesson 01.1 — Ungoverned NL2SQL Baseline & Knowledge Catalog Core

Schema-only text-to-SQL fails silently on realistic enterprise warehouses because column types cannot tell a language model which table is certified, which order statuses count toward revenue, or what legacy abbreviations like `int_accr_bp` measure. In this lesson you reproduce those failure modes on `kc_ai_workshop`, map every BigQuery asset onto Google Cloud Knowledge Catalog's core object model (`EntryGroup`, `EntryType`, `Entry`, and fully qualified names), handle asynchronous `@bigquery` ingestion lag with exponential backoff, and review the `2026-06-01` Data Catalog deprecation rules.

**Foundations Bridge:** [06 · From EDA to data contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) explains how data contracts formalize grain, freshness, and schema invariants before downstream consumers depend on them.

## 🧠 Intuition First

Imagine handing a newly hired analyst a map showing 15 warehouse tables with zero documentation and asking: *"What was our total retail revenue and average loan interest rate last quarter?"* The analyst spots `tmp_retail_revenue_dump_v2` because the word `revenue` jumps off the page, sums `revenue_usd`, and averages `int_accr_bp` on `fintech_loan_ledger`. Both SQL queries compile cleanly, return zero database errors, and hand executives two wildly wrong numbers.

1. **Duplicate Staging Trap (`tmp_retail_revenue_dump_v2`):** In [`seed_kc_mesh.sql`](../../data/seed_kc_mesh.sql), `thelook_orders_copy` holds 500 base orders, while `tmp_retail_revenue_dump_v2` unions those 500 rows with every third order (`MOD(order_id, 3) = 0`), producing 666 rows and inflating gross revenue by roughly 33%.
2. **Unfiltered Status Trap (`Cancelled` and `Returned`):** Every tenth order with `MOD(order_id, 10) = 0` is `Cancelled` (50 rows) and `MOD(order_id, 10) = 1` is `Returned` (50 rows). Summing without `WHERE status NOT IN ('Cancelled', 'Returned')` overstates active realized orders by another 25% over the 400 valid orders.
3. **Cryptic Column & Unit-Scale Trap (`fintech_loan_ledger`):** Three legacy columns hide business rules behind short codes:
   - `dpd_bkt_cd`: days-past-due bucket (`B0` = current, `B1` = 1–29, `B2` = 30–59, `B3` = 60–89, `B4` = 90+ DPD).
   - `int_accr_bp`: accrued annual interest rate stored in **basis points** (100 bp = 1.00%), so averaging raw values reports `~900` instead of `~0.09` (9.0%).
   - `woff_flg`: charge-off indicator (`1` = written off, `0` = active). Regulatory Default requires `dpd_bkt_cd = 'B4' OR woff_flg = 1`, whereas 30+ DPD delinquency includes `B2`, `B3`, and `B4`.

Computing the inflation factor directly in Python makes the compounding error concrete:

```python
base_orders = 500
duplicated_rows = base_orders + (base_orders // 3)  # 666 rows in tmp_retail_revenue_dump_v2
valid_orders = sum(1 for i in range(1, 501) if i % 10 not in (0, 1))  # 400 Complete + Processing
row_inflation_ratio = duplicated_rows / valid_orders  # 1.665x (+66.5% extra rows)
```

Notice that no prompt wording trick can reliably fix missing warehouse truth when table names mislead and units live only in tribal knowledge. Google Cloud Knowledge Catalog (formerly Dataplex Universal Catalog) solves this by storing durable, typed metadata alongside the physical asset so both humans and agents retrieve the same source of truth before generating SQL.

## Universal Catalog Object Model

Knowledge Catalog organizes every technical and business asset using four interlocking abstractions, shown below for a BigQuery table in `kc_ai_workshop`.

```mermaid
flowchart TD
    P["GCP Project & Location (projects/PROJECT/locations/us)"] --> EG["System EntryGroup (@bigquery)"]
    ET["System EntryType (bigquery-table)"] -.defines schema contract.-> E["Entry (retail_fct_orders_certified)"]
    EG --> E
    E --> FQN["FQN (bigquery:PROJECT.kc_ai_workshop.retail_fct_orders_certified)"]
    E --> SA["System Aspects (schema, overview, storage, bigquery-table)"]
    E --> CA["Custom Aspects (official-data-product-spec, kc-ai-readiness)"]
    P --> CEG["Custom EntryGroup (for external or custom assets)"]
```

Understanding the distinction between resource names and fully qualified names (FQNs) eliminates the most common `404 NotFound` bugs when calling `CatalogServiceClient`:

| Concept | Exact Identifier Pattern | Role in Knowledge Catalog |
| :--- | :--- | :--- |
| **System `EntryGroup`** | `projects/{project}/locations/{loc}/entryGroups/@bigquery` | Managed container holding automatically ingested BigQuery entries. Location is lowercase (`us`, `eu`, `us-central1`). |
| **System `EntryType`** | `projects/dataplex-types/locations/global/entryTypes/bigquery-table` | Contract declaring what an entry represents and which system aspects are required. Views use `bigquery-view`. |
| **`Entry` Resource Name** | `projects/{project}/locations/{loc}/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/{project}/datasets/{dataset}/tables/{table}` | Canonical URI passed to `lookup_entry`, `update_entry`, and `lookup_context`. Built by `build_bigquery_entry_name()`. |
| **Fully Qualified Name (FQN)** | `bigquery:{project}.{dataset}.{table}` | System-prefixed cross-tool identifier used in lineage graphs, search queries, and connector mappings. |
| **BigQuery SQL Identifier** | `` `{project}.{dataset}.{table}` `` | Physical table reference inside GoogleSQL `FROM` and `JOIN` clauses. |

### Handling Asynchronous `@bigquery` Ingestion Lag

BigQuery emits metadata change events asynchronously into the `@bigquery` system entry group. When a CI job or bootstrap script runs `CREATE OR REPLACE TABLE` and calls `CatalogServiceClient.lookup_entry` 200 milliseconds later, Knowledge Catalog can briefly return `404 NotFound` while ingestion completes.

`kc_ai_lab.catalog_ops.wait_for_bigquery_entry` resolves this race cleanly using bounded exponential backoff on `404 NotFound` while failing immediately on `403 PermissionDenied` or `400 InvalidArgument`:

```python
from kc_ai_lab.catalog_ops import (
    build_bigquery_entry_name,
    get_catalog_client,
    wait_for_bigquery_entry,
)

entry_name = build_bigquery_entry_name(
    project_id=cfg.project_id,
    bq_location=cfg.bq_location,  # "US" -> normalized to "us"
    dataset=cfg.bq_dataset,
    table="retail_fct_orders_certified",
)
client = get_catalog_client(cfg)
entry = wait_for_bigquery_entry(client, entry_name, max_attempts=6, base_delay_s=1.5)
print(entry.fully_qualified_name, sorted(entry.aspects.keys()))
```

With `max_attempts=6` and `base_delay_s=1.5`, total sleep time across five retries is `1.5 * (2**5 - 1) = 46.5` seconds—long enough to absorb typical cross-service propagation spikes without hanging batch jobs indefinitely.

## Data Catalog `2026-06-01` Deprecation & Policy Tag Exemption

Google Cloud deprecated legacy **Data Catalog** APIs effective **`2026-06-01`**, consolidating catalog functionality into **Knowledge Catalog (Dataplex Universal Catalog)**. Teams maintaining legacy governance scripts should migrate each artifact type cleanly:

| Legacy Data Catalog Concept | Knowledge Catalog Replacement | Migration Note |
| :--- | :--- | :--- |
| Tag Template | `AspectType` (`dataplex_v1`) | Supports nested records, maps, arrays, and fine-grained IAM per type. |
| Tag | `Aspect` (table or `@Schema.<col>`) | Attached inside `Entry.aspects` via `CatalogServiceClient.update_entry`. |
| Custom Entry / Entry Group | `Entry` / `EntryGroup` (`dataplex_v1`) | Backed by explicit `EntryType` contracts and managed connectors. |
| Search API (`datacatalog.search_catalog`) | `CatalogServiceClient.search_entries` | Adds `semantic_search=True` and unified `aspect:` predicate syntax. |
| **BigQuery Policy Tags & Taxonomies** | **Exempt (remains active)** | Column-level access control and BigQuery Dynamic Data Masking keep using policy tags directly. |

> [!IMPORTANT]
> **Policy Tags Are Exempt:** Do not dismantle BigQuery taxonomies, policy tags, or `DataPolicy` bindings during a Data Catalog migration. Only metadata tagging, legacy glossaries, and Data Catalog search move to `dataplex_v1`.

## Lesson Files & Hands-On Workflow

| File | Role |
| :--- | :--- |
| [`demo.sql`](./demo.sql) | GoogleSQL contrasting the `tmp_retail_revenue_dump_v2` duplicate/status trap against certified `retail_fct_orders_certified`, plus naive vs properly decoded `fintech_loan_ledger` KPIs. |
| [`demo.py`](./demo.py) | CLI script supporting `--print-plan`, `--dry-run`, and live BigQuery + `lookup_entry` inspection with `wait_for_bigquery_entry`. |
| [`demo.ipynb`](./demo.ipynb) | Five-runtime interactive notebook executing the trap-vs-certified comparison and inspecting live `@bigquery` entry metadata. |
| [`exercise.py`](./exercise.py) | Learner stubs for computing inflation drift, constructing `@bigquery` entry names, and summarizing Data Catalog migration targets. |
| [`solution.py`](./solution.py) | Reference implementation of all exercise functions plus `--print-plan`, `--dry-run`, and live verification. |

Run the offline dry-run first, then execute live once `kc_ai_workshop` is seeded:

```bash
uv run python -B 01_catalog_foundations_and_ai_context_model/01.1_ungoverned_nl2sql_baseline_and_catalog_core/demo.py --print-plan
uv run python -B 01_catalog_foundations_and_ai_context_model/01.1_ungoverned_nl2sql_baseline_and_catalog_core/demo.py --dry-run
uv run python -B 01_catalog_foundations_and_ai_context_model/01.1_ungoverned_nl2sql_baseline_and_catalog_core/demo.py
```

### Four-Vertical Synthetic Data Mesh Map (`kc_ai_workshop`)

Every module in this workshop runs against the same 7-day-TTL dataset seeded by [`data/seed_kc_mesh.sql`](../../data/seed_kc_mesh.sql) (100% synthetic non-PHI, each table at most 500 rows):

| Vertical | Certified Tables (`GOLD`) | Deliberate Trap / Restricted Assets | Primary Failure Mode Exposed |
| :--- | :--- | :--- | :--- |
| **Retail** | `retail_fct_orders_certified`, `thelook_products_copy` | `tmp_retail_revenue_dump_v2` (duplicate trap), `thelook_users_copy` (`RESTRICTED_PII`) | Inflated duplicate revenue, unfiltered `Cancelled`/`Returned` orders, PII exposure |
| **FinTech** | `fintech_loan_ledger`, `fintech_acct_balances`, `fintech_merchant_risk` | `kc_banking_customers_pii` (`RESTRICTED_PII`), `stg_pii_leak_demo` (lineage leak view) | Cryptic codes (`dpd_bkt_cd`, `int_accr_bp` / `10000.0`, `woff_flg`) and PII join traps |
| **Insurance** | `ins_policy_master` | `ins_claims_txn` (NULL `paid_loss_usd` & stale `loss_date`) | Silent NULL dropping and stale partitions in Incurred Loss Ratio |
| **Healthcare Ops** | `hc_encounters`, `hc_readmission_flags`, `hc_provider_dim` | None (synthetic non-PHI only) | Missing planned-transfer and `AMA`/`EXPIRED`/`HOSPICE` exclusions |

### Key Takeaways from the SQL Baseline

Running [`demo.sql`](./demo.sql) against `kc_ai_workshop` produces three diagnostic tables:

1. **Retail Revenue & Row Drift:** Compares `tmp_retail_revenue_dump_v2` (666 unfiltered rows) against `retail_fct_orders_certified` filtered to `status NOT IN ('Cancelled', 'Returned')` (400 rows), exposing both the duplicate-row error and the cancelled/returned status error separately.
2. **Retail Net Realized Margin:** Computes `ROUND(SUM(gross_margin_usd), 2)` by `region` and `category` using only valid orders, verifying equivalence to `SUM((sale_price - unit_cost) * quantity)`.
3. **FinTech Loan Ledger Decoding:** Contrasts raw `AVG(int_accr_bp)` against `ROUND(AVG(int_accr_bp) / 10000.0, 6)` and separates `Regulatory Default` (`dpd_bkt_cd = 'B4' OR woff_flg = 1`) from `30+ DPD Delinquency` (`dpd_bkt_cd IN ('B2', 'B3', 'B4')`).

### Checking Entry Views Before Lesson 01.4

When calling `CatalogServiceClient.lookup_entry`, select the narrowest `EntryView` your script needs:

- **`EntryView.BASIC`** — returns identity fields (`name`, `entry_type`, `fully_qualified_name`, `entry_source`) with zero aspect bodies; fastest for existence checks.
- **`EntryView.FULL`** — includes all public aspects (`schema`, `overview`, `storage`, and non-restricted custom aspects).
- **`EntryView.CUSTOM`** — returns only the explicit `aspect_types=[...]` list you pass (ideal for Layer 1 sensitivity gates).
- **`EntryView.ALL`** — returns both public and restricted aspects the caller has IAM permission to inspect.

## 💥 Break-It & Production Guardrails

Use these failure drills to verify how your catalog pipeline behaves under adverse inputs:

- **Case-Sensitive Location Mismatch (`US` vs `us`):** Passing uppercase `locations/US` in a Dataplex entry name causes `400 InvalidArgument` or `404 NotFound`, whereas BigQuery `bigquery.Client(location="US")` uses uppercase. Always normalize via `build_bigquery_entry_name()`, which calls `bq_location.strip().lower()`.
- **Retrying `403 PermissionDenied` Forever:** Naive retry loops catch bare `Exception` and mask missing `roles/dataplex.viewer` or missing `quota_project_id` headers behind slow timeouts. `wait_for_bigquery_entry` re-raises every non-`404` exception immediately on attempt 1.
- **Unbounded Baseline Queries:** Even diagnostic queries can explode costs if pointed at a multi-terabyte production dataset by mistake. Always attach `bigquery.QueryJobConfig(maximum_bytes_billed=cfg.max_bytes_billed)` (enforcing the 50 MiB floor in `kc_ai_lab.config`) and validate read-only intent through `validate_sql_guardrails()`.
- **Accidental PII Query During Discovery:** Notice `thelook_users_copy` and `kc_banking_customers_pii` sit right inside `kc_ai_workshop`. Pass `blocked_tables=RESTRICTED_TABLES` to `validate_sql_guardrails()` so agents reject those tables at `0 B` billed before touching BigQuery.
- **Missing Quota Project on User ADC:** Calling `dataplex_v1.CatalogServiceClient()` with local user ADC without `ClientOptions(quota_project_id=cfg.project_id)` triggers `403 SERVICE_DISABLED` against an unrelated default project. Always instantiate clients through `get_catalog_client(cfg)`.

## Official Knowledge Catalog Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Platform Introduction | [Knowledge Catalog Introduction](https://docs.cloud.google.com/knowledge-catalog/docs/introduction) |
| Core Object Model | [Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview) |
| Resource & FQN Rules | [Fully Qualified Names](https://docs.cloud.google.com/knowledge-catalog/docs/fully-qualified-names) |
| Foundational Context | [Establish Foundational Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/establish-foundational-data-context) |
| Data Catalog Transition | [Deprecations](https://docs.cloud.google.com/knowledge-catalog/docs/deprecations) |
| Upgrade Path | [Upgrade to Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/upgrade-dataplex-universal-catalog) |

## Next Lesson

Continue to [Lesson 01.2 — Custom Aspect Types & AI-Readiness Metadata](../01.2_custom_aspect_types_and_ai_readiness_metadata/README.md) to codify certification, sensitivity, PII columns, and freshness SLAs directly onto `kc_ai_workshop` entries.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
