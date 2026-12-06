# ADR-01 — Universal Catalog Core, Async `@bigquery` Retry & `lookup_context`

**Status:** Accepted · **Module:** `01_catalog_foundations_and_ai_context_model`

## Context

Agents inspecting schemas via `INFORMATION_SCHEMA` miss business metadata, burn unnecessary query slots, and bypass catalog-level sensitivity classifications. Meanwhile, reading raw `lookup_entry` JSON payloads across dozens of tables bloats LLM prompt windows with internal system fields.

## Decision

1. **Project-Owned Clone (`kc_ai_workshop`):** Seed a 4-vertical synthetic estate (`7-day` TTL, `<= 500` rows/table) rather than querying read-only `bigquery-public-data` so custom `AspectType`s (`official-data-product-spec`, `kc-ai-readiness`, `kc-data-sensitivity`, `pii-columns`, `freshness-sla`) attach natively.
2. **Async Ingestion Retry:** Wrap post-DDL `lookup_entry` calls with exponential backoff (`kc_ai_lab.catalog_ops.wait_for_bigquery_entry`) because BigQuery tables appear under `@bigquery` asynchronously.
3. **Verified `lookup_context` Contract:** Enforce `1 <= len(resources) <= 10` (`MAX_LOOKUP_CONTEXT_RESOURCES = 10`) and pass only empirically verified `LookupContextRequest` fields (`name`, `resources`, optional `context`, `options={"format": "yaml"|"xml"|"json", "context_budget": "..."}`). Treat `BASIC`/`STANDARD` as conceptual documentation views rather than proto `options` keys.
4. **Data Catalog Deprecation Alignment:** Build strictly on Universal Catalog `AspectType`s (post-`2026-06-01` deprecation) while explicitly documenting that BigQuery policy tags remain exempt.

## Consequences

- **Positive:** Cuts prompt token usage sharply compared to raw `lookup_entry` payloads, inherits automatic IAM trimming on `search_entries(semantic_search=True)`, and eliminates `INFORMATION_SCHEMA` probing.
- **Trade-off:** Soft character-based `context_budget` requires deterministic chunking/reranking when a user question spans more than 10 candidate tables.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
