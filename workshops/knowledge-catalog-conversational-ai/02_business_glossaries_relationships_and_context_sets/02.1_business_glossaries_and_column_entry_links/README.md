# Lesson 02.1 — Business Glossaries & Column `EntryLink`s

Custom aspects tell an analytics agent *whether* to trust a table, but they do not standardize what a company means when an executive says *"Net Realized Margin"*, *"NPL"*, *"ILR"*, or *"30-day readmission rate"*. When Finance defines default as `dpd_bkt_cd = 'B4' OR woff_flg = 1` and Product Analytics counts every loan in `B2`–`B4`, two teams querying the exact same certified `GOLD` table still disagree in the boardroom. Business Glossaries paired with column-level `EntryLink` edges turn shared business vocabulary into machine-readable catalog graph nodes.

**Foundations Bridge:** [04 · Context Engineering: Token Budgets, Pruning and Sub-Agent Isolation](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) shows why compact, canonical term definitions outperform sprawling ad-hoc system instructions.

## 🧠 Intuition First

Think of a Business Glossary as the canonical dictionary sitting beside your physical warehouse, and `EntryLink` records as the hyperlinked footnotes connecting specific table columns straight to their approved definitions.

Consider the four verticals seeded in [`data/glossary_seed.json`](../../data/glossary_seed.json):

1. **Retail (`Net Realized Margin` & `Active Order Revenue`):** Users ask for *"net profit dollars"* or *"net sales"*. Without a glossary link on `retail_fct_orders_certified.gross_margin_usd`, an agent might average `(sale_price - unit_cost)` without multiplying by `quantity`, or forget to exclude `status IN ('Cancelled', 'Returned')`.
2. **FinTech (`Regulatory Default`, `30+ DPD Delinquency`, `Accrued Interest Rate`):** Users say *"non-performing loan (NPL)"* or *"coupon rate"*. Glossary links distinguish `Regulatory Default` (`dpd_bkt_cd = 'B4' OR woff_flg = 1`) from `30+ DPD Delinquency` (`dpd_bkt_cd IN ('B2', 'B3', 'B4')`) via a `related` term link, while binding `int_accr_bp` to its exact `int_accr_bp / 10000.0` decimal scaling rule.
3. **Insurance (`Incurred Loss Ratio`):** Users ask for *"ILR"*. A single term links four columns across two tables (`paid_loss_usd`, `ibnr_reserve_usd`, `subrogation_usd` on `ins_claims_txn`, plus `earned_premium_usd` on `ins_policy_master`) and documents the exact Auto DQ freshness precondition.
4. **Healthcare Operations (`30-Day Unplanned Readmission Rate`, 100% synthetic non-PHI):** Links `readmitted_within_30d`, `is_planned_transfer`, and `discharge_code` so agents never forget to exclude `is_planned_transfer = TRUE` and `discharge_code IN ('AMA', 'EXPIRED', 'HOSPICE')`.

Unlike hardcoding 50 formulas into a single chatbot's system prompt, storing them in Knowledge Catalog means **every** consumer—BigQuery Data Agents, Looker stewards, ADK agents calling `lookup_context`, and human analysts—reads one centrally attested definition.

## Hierarchy & `EntryLink` Graph Model

`dataplex_v1.BusinessGlossaryServiceClient` manages the three-level taxonomy (`Glossary -> GlossaryCategory -> GlossaryTerm`), while `dataplex_v1.CatalogServiceClient` creates and queries the `EntryLink` edges that connect glossary term entries (automatically synced into the `@dataplex` entry group) to each other and to BigQuery columns.

```mermaid
flowchart TD
    GL["Glossary (kc-ai-enterprise-glossary)"] --> C1["Category (retail-kpis)"]
    GL --> C2["Category (fintech-credit)"]
    GL --> C3["Category (insurance-actuarial)"]
    GL --> C4["Category (healthcare-ops)"]
    C2 --> T1["Term (regulatory-default)"]
    C2 --> T2["Term (early-delinquency-30plus)"]
    T1 <-->|"EntryLink: related"| T2
    COL1["Column: fintech_loan_ledger@Schema.dpd_bkt_cd (SOURCE)"] -->|"EntryLink: definition"| T1
    COL2["Column: fintech_loan_ledger@Schema.woff_flg (SOURCE)"] -->|"EntryLink: definition"| T1
```

### Standard Glossary `EntryLink` Types

| Link Type Resource (`projects/dataplex-types/locations/global/entryLinkTypes/...`) | Directionality | Endpoints | When to Use |
| :--- | :--- | :--- | :--- |
| `definition` | Directed (`SOURCE` -> `TARGET`) | `SOURCE`: BigQuery table or column (`path="Schema.<col>"`); `TARGET`: Glossary term entry (`@dataplex`) | Declare the canonical business definition of a physical column or metric table. |
| `synonym` | Term-to-term | Glossary term entry <-> Glossary term entry | Assert two distinct glossary entries denote the exact same concept (e.g., *NPL* and *Regulatory Default*). |
| `related` | Term-to-term | Glossary term entry <-> Glossary term entry | Connect distinct, frequently confused terms (e.g., *Regulatory Default* vs *30+ DPD Delinquency*) so agents do not conflate them. |

### Creating Glossary Resources via `BusinessGlossaryServiceClient`

Notice that `Glossary` creation returns a long-running operation (`op.result()`), whereas `create_glossary_category` and `create_glossary_term` return the resource synchronously in `google-cloud-dataplex==2.22.0`:

```python
from google.api_core.client_options import ClientOptions
from google.cloud import dataplex_v1

opts = ClientOptions(quota_project_id=cfg.project_id)
bg_client = dataplex_v1.BusinessGlossaryServiceClient(client_options=opts)

glossary_parent = f"projects/{cfg.project_id}/locations/global"
glossary = bg_client.create_glossary(
    request=dataplex_v1.CreateGlossaryRequest(
        parent=glossary_parent,
        glossary_id="kc-ai-enterprise-glossary",
        glossary=dataplex_v1.Glossary(
            display_name="Enterprise AI Analytics Glossary",
            description="Canonical KPI definitions across four enterprise verticals.",
        ),
    )
).result(timeout=120)

category = bg_client.create_glossary_category(
    request=dataplex_v1.CreateGlossaryCategoryRequest(
        parent=glossary.name,
        category_id="fintech-credit",
        category=dataplex_v1.GlossaryCategory(
            display_name="FinTech & Lending Metrics",
            parent=glossary.name,
        ),
    )
)

term = bg_client.create_glossary_term(
    request=dataplex_v1.CreateGlossaryTermRequest(
        parent=glossary.name,
        term_id="regulatory-default",
        term=dataplex_v1.GlossaryTerm(
            display_name="Regulatory Default",
            description="dpd_bkt_cd = 'B4' (90+ DPD) OR woff_flg = 1 in fintech_loan_ledger.",
            parent=category.name,
        ),
    )
)
```

### Linking a BigQuery Column & Querying `lookup_entry_links`

Once a term is created, Knowledge Catalog exposes it as an entry under `@dataplex` (`projects/{project}/locations/global/entryGroups/@dataplex/entries/projects/{project}/locations/global/glossaries/{glossary_id}/terms/{term_id}`). You then bind a BigQuery column to that term with `CatalogServiceClient.create_entry_link` and traverse links in either direction with `lookup_entry_links`:

```python
link = dataplex_v1.EntryLink(
    entry_link_type="projects/dataplex-types/locations/global/entryLinkTypes/definition",
    entry_references=[
        dataplex_v1.EntryLink.EntryReference(
            name=bq_table_entry_name,
            path="Schema.gross_margin_usd",
            type_=dataplex_v1.EntryLink.EntryReference.Type.SOURCE,
        ),
        dataplex_v1.EntryLink.EntryReference(
            name=term_entry_name,
            type_=dataplex_v1.EntryLink.EntryReference.Type.TARGET,
        ),
    ],
)

# Traverse forward from a BigQuery table/column to its linked glossary terms:
resp_source = cat_client.lookup_entry_links(
    request=dataplex_v1.LookupEntryLinksRequest(
        name=f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}",
        entry=bq_table_entry_name,
        entry_mode=dataplex_v1.LookupEntryLinksRequest.EntryMode.SOURCE,
        entry_link_types=[
            "projects/dataplex-types/locations/global/entryLinkTypes/definition"
        ],
    )
)

# Traverse backward from a glossary term to every physical column using it (impact analysis):
resp_target = cat_client.lookup_entry_links(
    request=dataplex_v1.LookupEntryLinksRequest(
        name=f"projects/{cfg.project_id}/locations/global",
        entry=term_entry_name,
        entry_mode=dataplex_v1.LookupEntryLinksRequest.EntryMode.TARGET,
    )
)
```

Understanding `EntryMode.SOURCE` vs `EntryMode.TARGET` is crucial:

- **`EntryMode.SOURCE`** answers *"Given this BigQuery table/column, which glossary definitions govern it?"* (used during NL2SQL grounding).
- **`EntryMode.TARGET`** answers *"Given this KPI glossary term, which tables and columns across the company implement it?"* (used during metric governance and schema migration impact analysis).

## Seeded Four-Vertical Glossary Inventory

| Term ID (`data/glossary_seed.json`) | Category | Linked `kc_ai_workshop` Columns | Key Synonyms |
| :--- | :--- | :--- | :--- |
| `net-realized-margin` | `retail-kpis` | `retail_fct_orders_certified.gross_margin_usd` | `realized margin`, `net margin usd`, `net profit dollars` |
| `active-order-revenue` | `retail-kpis` | `retail_fct_orders_certified.net_amount` | `net sales`, `realized revenue` |
| `regulatory-default` | `fintech-credit` | `fintech_loan_ledger.dpd_bkt_cd`, `woff_flg` | `defaulted loan`, `non-performing loan`, `NPL` |
| `early-delinquency-30plus` | `fintech-credit` | `fintech_loan_ledger.dpd_bkt_cd` | `30+ DPD`, `delinquent loan`, `past due 30` |
| `accrued-interest-rate` | `fintech-credit` | `fintech_loan_ledger.int_accr_bp` | `interest rate`, `coupon rate` |
| `incurred-loss-ratio` | `insurance-actuarial` | `ins_claims_txn.{paid_loss_usd,ibnr_reserve_usd,subrogation_usd}`, `ins_policy_master.earned_premium_usd` | `ILR`, `loss ratio`, `actuarial loss ratio` |
| `unplanned-30d-readmission-rate` | `healthcare-ops` | `hc_readmission_flags.readmitted_within_30d`, `hc_encounters.{is_planned_transfer,discharge_code}` | `readmission rate`, `30d readmit rate` |

## Lesson Files & Hands-On Workflow

| File | Role |
| :--- | :--- |
| [`demo.sql`](./demo.sql) | Runnable GoogleSQL verifying all seven canonical KPIs across Retail, FinTech, Insurance, and Healthcare Ops on `kc_ai_workshop`. |
| [`demo.py`](./demo.py) | Loads `data/glossary_seed.json` via `load_glossary_seed()`, builds `Glossary`, `GlossaryCategory`, `GlossaryTerm`, and `EntryLink` protos offline, and runs an ephemeral live create -> inspect -> `lookup_entry_links` -> reverse-order teardown cycle. |
| [`demo.ipynb`](./demo.ipynb) | Five-runtime interactive notebook loading `glossary_seed.json`, executing canonical KPI queries on BigQuery, and testing ephemeral glossary lifecycle with automatic `finally:` cleanup. |
| [`exercise.py`](./exercise.py) | Learner stubs for resolving synonym queries to canonical term IDs, building column `definition` `EntryLink` specs, and validating deletion ordering. |
| [`solution.py`](./solution.py) | Reference implementation supporting `--print-plan`, `--dry-run`, and live glossary inspection. |

```bash
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.1_business_glossaries_and_column_entry_links/demo.py --print-plan
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.1_business_glossaries_and_column_entry_links/demo.py --dry-run
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.1_business_glossaries_and_column_entry_links/demo.py
```

## 💥 Break-It & Production Guardrails

- **Deleting a Non-Empty Glossary Fails (`400 FailedPrecondition`):** You cannot delete a `Glossary` while categories, terms, or attached `EntryLink` objects still exist. `kc_ai_lab.teardown.TEARDOWN_ORDER` enforces strict reverse-dependency teardown: `entry_link` -> `glossary_term` -> `glossary_category` -> `glossary`.
- **Reversing `SOURCE` and `TARGET` on `definition` Links:** Putting the glossary term as `SOURCE` and the BigQuery column as `TARGET` violates the `definition` link contract and hides the definition when agents call `lookup_entry_links(entry_mode=SOURCE)` on a table. Always keep the physical table/column as `SOURCE` (`path="Schema.<col>"`) and the glossary term entry as `TARGET`.
- **Confusing `GlossaryTerm.name` with Its `@dataplex` Entry Name:** `create_glossary_term` returns `projects/{p}/locations/global/glossaries/{g}/terms/{t}`, whereas `EntryLink.EntryReference.name` expects the synced catalog entry path `projects/{p}/locations/global/entryGroups/@dataplex/entries/projects/{p}/locations/global/glossaries/{g}/terms/{t}`. Build it with a dedicated helper and retry briefly on async `@dataplex` sync lag.
- **Ambiguous Duplicate Synonyms Across Categories:** Assigning `"margin"` as a synonym on both a gross-margin term and a net-realized-margin term introduces retrieval ties. Enforce case-insensitive synonym uniqueness in CI before merging changes to `glossary_seed.json` (expanded in Lesson 02.2).
- **NULLs in `Incurred Loss Ratio` (`ins_claims_txn`):** Notice in `demo.sql` that `SUM(paid_loss_usd + ibnr_reserve_usd - subrogation_usd)` drops any row where `paid_loss_usd IS NULL` unless `COALESCE` is used—and silently coalescing missing claims understates actual loss! That is why the `incurred-loss-ratio` term requires an Auto DQ completeness gate (Module 03) rather than blindly masking NULLs.

## Official Knowledge Catalog Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Business Glossary Quickstart | [Business Glossary Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary) |
| Managing Glossaries & Terms | [Manage Glossaries](https://docs.cloud.google.com/knowledge-catalog/docs/manage-glossaries) |
| Managing `EntryLink`s | [Manage Entry Links](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-links) |
| `EntryLinkType` Contracts | [Manage Entry Link Types](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-link-types) |
| Entry Relationship Semantics | [Relationships Between Entries](https://docs.cloud.google.com/knowledge-catalog/docs/entries-relationship) |

## Next Lesson

Continue to [Lesson 02.2 — Bulk Glossary Import/Export & GitOps Stewardship](../02.2_bulk_glossary_import_export_and_gitops_stewardship/README.md) to scale glossary governance from single-item SDK calls to GCS `metadataJobs`, Google Sheets round-trips, and deterministic pull-request diffs.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
