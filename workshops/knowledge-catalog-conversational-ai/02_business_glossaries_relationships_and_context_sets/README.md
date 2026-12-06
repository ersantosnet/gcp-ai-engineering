# Module 02 — Business Glossaries, Data Relationships & Context Sets

Module 01 solved *which* tables exist, whether they are certified, and how to compress their schemas within a token budget. Module 02 adds the **semantic graph** that prevents KPI drift, fan-out join bugs, and undocumented prompt hacks: hierarchical Business Glossaries bound to BigQuery columns via `EntryLink`, bulk GitOps/Sheets stewardship with `metadataJobs`, verified `schema-join` Data Relationships with deterministic precedence, and progressive-disclosure Open Knowledge Format (`OKF v0.2`) Context Sets plus Knowledge Studio.

## Semantic Graph Architecture

```mermaid
flowchart TD
    G["Business Glossary (Glossary -> Category -> Term)"] -->|"EntryLink: definition"| COL["BigQuery Column (@Schema.col)"]
    G -->|"EntryLink: synonym / related"| G2["Related Glossary Term"]
    T1["Table A (fintech_loan_ledger)"] <-->|"EntryLink: schema-join (dataplex-types.global.schema-join)"| T2["Table B (fintech_acct_balances)"]
    GIT["GitOps JSON & Sheets Round-Trip"] -->|"metadataJobs IMPORT (FULL / INCREMENTAL)"| G
    OKF["OKF v0.2 Context Set (@google-cloud/kcmd)"] --> CS["Context Set (type=context-set)"]
    KS["Knowledge Studio (@BqJobs & @BqCA, Preview)"] -.enriches.-> CS
    COL --> LC["lookup_context (Unified AI Context)"]
    T1 --> LC
    CS --> LC
```

## Module Lessons

Every lesson provides an intuition-first guide (`README.md`), a live-first five-runtime notebook (`demo.ipynb`), offline-verifiable CLI scripts (`demo.py`, `solution.py` with `--print-plan` and `--dry-run`), and a learner exercise (`exercise.py`). Lessons `02.1` and `02.3` include runnable GoogleSQL (`demo.sql`).

| Lesson | Topic | Core APIs & Concepts | SQL Included |
| :--- | :--- | :--- | :---: |
| [02.1 — Business Glossaries & Column EntryLinks](./02.1_business_glossaries_and_column_entry_links/README.md) | Canonical KPI taxonomy bound to physical columns | `BusinessGlossaryServiceClient`, `EntryLink` (`synonym`, `related`, `definition`), `lookup_entry_links` (`SOURCE`/`TARGET`), `data/glossary_seed.json` | Yes (`demo.sql`) |
| [02.2 — Bulk Glossary Import/Export & GitOps Stewardship](./02.2_bulk_glossary_import_export_and_gitops_stewardship/README.md) | Scalable glossary automation & stewardship diffs | GCS NDJSON + `metadataJobs` (`IMPORT`, `FULL` vs `INCREMENTAL`), Google Sheets round-trip, deterministic GitOps diffs | No |
| [02.3 — Data Relationships (`schema-join`) & Precedence](./02.3_data_relationships_schema_join_and_precedence/README.md) | Verified join graph & conflict resolution | `entryLinkTypes/schema-join` (Preview), mandatory single aspect `dataplex-types.global.schema-join`, `<= 72h` inference lag, `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT` | Yes (`demo.sql`) |
| [02.4 — Context Sets, OKF v0.2 & Knowledge Studio](./02.4_context_sets_okf_v02_and_knowledge_studio/README.md) | Curated agent context bundles & visual curation | `type="context-set"`, `OKF v0.2` (`provenance`, `stale_after`, `attestation`/`verified`), `@google-cloud/kcmd`, tool-managed `catalog.yaml`, Knowledge Studio (`@BqJobs`, `@BqCA`, Preview compliance caveat) | No |

## Quick Verification Commands

Run these commands from `workshops/knowledge-catalog-conversational-ai/`. Every `--dry-run` finishes with exit code `0` and zero network calls.

```bash
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.1_business_glossaries_and_column_entry_links/demo.py --dry-run
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.2_bulk_glossary_import_export_and_gitops_stewardship/demo.py --dry-run
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.3_data_relationships_schema_join_and_precedence/demo.py --dry-run
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/demo.py --dry-run
```

## Shared Assets & Prerequisites

- **Glossary Seed:** [`data/glossary_seed.json`](../data/glossary_seed.json) (4 categories, 7 KPI terms, and 2 cross-term links across Retail, FinTech, Insurance, and Healthcare Ops).
- **OKF v0.2 Context Set Bundle:** [`data/okf_context_set/`](../data/okf_context_set/) (`catalog.yaml`, `agents.md`, `assets/`, `documents/concepts/`, `query-templates/`, `learnings/`).
- **Shared Helpers Reused:** `kc_ai_lab.datasets.load_glossary_seed`, `kc_ai_lab.catalog_ops.validate_schema_join_aspects`, `kc_ai_lab.okf`, `kc_ai_lab.ledger`, and `kc_ai_lab.teardown`.
- **Related Foundations:** [04 · Context Engineering](../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb), [06 · From EDA to data contracts](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb), and [04 · Relationships, correlation and leakage](../../../learning/01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb).

## Official Documentation

| Guide | Purpose |
| :--- | :--- |
| [Manage Glossaries](https://docs.cloud.google.com/knowledge-catalog/docs/manage-glossaries) | Create and maintain glossaries, categories, and terms |
| [Manage Entry Links](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-links) | Link columns to terms (`definition`) and terms to terms (`synonym`, `related`) |
| [Import & Export Glossaries Overview](https://docs.cloud.google.com/knowledge-catalog/docs/import-export-glossaries-entrylinks-overview) | Bulk GCS JSON `metadataJobs` and Google Sheets stewardship |
| [Data Relationships](https://docs.cloud.google.com/knowledge-catalog/docs/data-relationships) | `schema-join` links, automated inference, and precedence rules |
| [Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) | Curated Context Sets and Open Knowledge Format bundles |
| [Knowledge Studio](https://docs.cloud.google.com/knowledge-catalog/docs/knowledge-studio) | Interactive context graph and `@BqJobs` / `@BqCA` enrichment |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
