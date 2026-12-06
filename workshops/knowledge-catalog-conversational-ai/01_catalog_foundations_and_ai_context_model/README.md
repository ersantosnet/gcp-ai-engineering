# Module 01 — Catalog Foundations & AI Context Model

Module 01 establishes the metadata backbone that separates accurate enterprise analytics agents from fragile schema-only text-to-SQL prompts. You will reproduce real NL2SQL failure modes across the `kc_ai_workshop` dataset, define custom `AspectType` contracts that distinguish certified assets from traps and PII, execute IAM-trimmed hybrid searches without touching `INFORMATION_SCHEMA`, and compress catalog context into token-budgeted YAML payloads with `lookup_context`.

## Architecture Flow

```mermaid
flowchart LR
    U["Analytics Question"] --> S["CatalogServiceClient.search_entries (semantic_search=True)"]
    S --> I["IAM-Trimmed Candidate Entries (at most 10)"]
    I --> A["Custom AspectType Gate (tier, is_certified, classification)"]
    A -->|Blocked: RESTRICTED_PII or BRONZE_ADHOC| X["Fail Closed (0 B Billed)"]
    A -->|Certified: GOLD| C["CatalogServiceClient.lookup_context (format=yaml, context_budget)"]
    C --> M["Grounded NL2SQL Generation"]
    M --> B["BigQuery Execution (maximum_bytes_billed >= 50 MiB)"]
```

## Module Lessons

Every lesson pairs an intuition-first guide (`README.md`), a live-first five-runtime notebook (`demo.ipynb`), CLI scripts supporting `--print-plan` and `--dry-run` (`demo.py`, `solution.py`), and a learner exercise (`exercise.py`). Lessons `01.1` and `01.2` also ship runnable GoogleSQL (`demo.sql`).

| Lesson | Topic | Core APIs & Concepts | SQL Included |
| :--- | :--- | :--- | :---: |
| [01.1 — Ungoverned NL2SQL Baseline & Catalog Core](./01.1_ungoverned_nl2sql_baseline_and_catalog_core/README.md) | Why schema-only SQL fails; Universal Catalog object model | `Entry`, `EntryGroup`, `EntryType`, FQNs, `wait_for_bigquery_entry`, Data Catalog `2026-06-01` deprecation | Yes (`demo.sql`) |
| [01.2 — Custom Aspect Types & AI-Readiness Metadata](./01.2_custom_aspect_types_and_ai_readiness_metadata/README.md) | Strongly typed governance schemas & entry enrichment | `AspectType`, `MetadataTemplate`, `update_entry`, `aspect_keys`, read-only `bigquery-public-data` limit | Yes (`demo.sql`) |
| [01.3 — Semantic Search Entries & IAM-Trimmed Discovery](./01.3_semantic_search_entries_and_iam_trimmed_discovery/README.md) | Structured + natural-language asset discovery | `search_entries`, `semantic_search=True`, `system=`/`type=`/`parent:`/`column:`/`aspect:`, zero `INFORMATION_SCHEMA` | No |
| [01.4 — Lookup Context YAML Compression & Token Budgets](./01.4_lookup_context_yaml_compression_and_token_budgets/README.md) | Budget-bounded context retrieval & token FinOps | `lookup_context` (`resources <= 10`, `format`, `context_budget`), `lookup_entry` comparison, Matplotlib chart | No |

## Quick Verification Commands

Run these commands from `workshops/knowledge-catalog-conversational-ai/` after completing [00_setup_and_knowledge_catalog_compass.ipynb](../00_setup_and_knowledge_catalog_compass.ipynb). Offline `--dry-run` runs require no cloud credentials or network access.

```bash
uv run python -B 01_catalog_foundations_and_ai_context_model/01.1_ungoverned_nl2sql_baseline_and_catalog_core/demo.py --dry-run
uv run python -B 01_catalog_foundations_and_ai_context_model/01.2_custom_aspect_types_and_ai_readiness_metadata/demo.py --dry-run
uv run python -B 01_catalog_foundations_and_ai_context_model/01.3_semantic_search_entries_and_iam_trimmed_discovery/demo.py --dry-run
uv run python -B 01_catalog_foundations_and_ai_context_model/01.4_lookup_context_yaml_compression_and_token_budgets/demo.py --dry-run
```

Omit `--dry-run` (after running `infra/bootstrap_knowledge_catalog.py` against a configured GCP project) to execute live BigQuery and Knowledge Catalog calls. All temporary resources created by mutating demos are tracked in `kc_ai_lab.ledger` and removed inside `finally:` via `kc_ai_lab.teardown`.

## Prerequisites & Data Mesh Scope

- **Project & Dataset:** Seeded `kc_ai_workshop` dataset (`US` location, 7-day table expiration) created from [`data/seed_kc_mesh.sql`](../data/seed_kc_mesh.sql).
- **APIs Enabled:** `dataplex.googleapis.com` and `bigquery.googleapis.com` (provisioned by [`infra/main.tf`](../infra/main.tf)).
- **Shared Helpers Reused:** `kc_ai_lab.config`, `kc_ai_lab.preflight`, `kc_ai_lab.catalog_ops`, `kc_ai_lab.sql_guard`, `kc_ai_lab.datasets`, `kc_ai_lab.pricing`, `kc_ai_lab.plots`, `kc_ai_lab.ledger`, and `kc_ai_lab.teardown`.
- **Related Foundations:** [06 · From EDA to data contracts](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb), [04 · Context Engineering](../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb), and [05 · Caching Layout and Cost](../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb).

## Official Documentation

| Guide | Purpose |
| :--- | :--- |
| [Knowledge Catalog Introduction](https://docs.cloud.google.com/knowledge-catalog/docs/introduction) | Platform architecture and Universal Catalog overview |
| [Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview) | Entry groups, entry types, aspects, and system ingestion |
| [About Aspects](https://docs.cloud.google.com/knowledge-catalog/docs/about-aspects) | Custom `AspectType` schemas and entry enrichment rules |
| [Search Syntax](https://docs.cloud.google.com/knowledge-catalog/docs/search-syntax) | Structured query predicates and logical operators |
| [Retrieve Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) | `lookup_context` API parameters and response formats |
| [Deprecations](https://docs.cloud.google.com/knowledge-catalog/docs/deprecations) | Data Catalog `2026-06-01` transition and policy-tag exemption |

## Next Module

Proceed to [Module 02 — Business Glossaries, Relationships & Context Sets](../02_business_glossaries_relationships_and_context_sets/README.md) to bind business KPIs, verified `schema-join` edges, and version-controlled `OKF v0.2` Context Sets onto the catalog core built here.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
