# ADR-02 — Semantic Layer, `schema-join` Single Aspect & OKF `v0.2`

**Status:** Accepted · **Module:** `02_business_glossaries_relationships_and_context_sets`

## Context

Even when an agent picks the right table (`fintech_loan_ledger` or `retail_fct_orders_certified`), raw schemas fail to disambiguate KPI definitions (*Regulatory Default* vs *30+ DPD*, basis-point division `/ 10000.0`, `Cancelled`/`Returned` exclusions) or multi-table join keys.

## Decision

1. **Canonical Business Glossary + `EntryLink`s:** Manage `Glossary -> Category -> Term` definitions in version-controlled `data/glossary_seed.json`, linked via `definition`, `synonym`, and `related` `EntryLink`s and synced via GCS `metadataJobs` (`IMPORT`).
2. **Exact `schema-join` Aspect Contract:** Validate every `entryLinkTypes/schema-join` link via `validate_schema_join_aspects()`, requiring **exactly one** aspect — the mandatory system aspect `dataplex-types.global.schema-join` (`data.joins` non-empty, `userManaged: true`) — and rejecting both empty `{}` maps and extra custom aspects. Document `<= 72h` automatic discovery lag and precedence `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`.
3. **Progressive-Disclosure OKF `v0.2` Context Sets:** Store Markdown+YAML bundles under `data/okf_context_set/` ordered `agents.md -> assets/* -> documents/concepts/* -> query-templates/* -> learnings/*`, requiring `provenance`, ISO-8601 `stale_after`, and `attestation` or `verified`. Treat `catalog.yaml` as read-only tool-managed state owned by `@google-cloud/kcmd`.

## Consequences

- **Positive:** Eliminates silent metric drift and prevents agents from inventing Cartesian joins while letting stewards review semantic changes in Git pull requests.
- **Trade-off:** Context Sets and Knowledge Studio (`@BqJobs`, `@BqCA`) remain Preview without CMEK/VPC-SC/DRZ guarantees, so sovereign production workloads must restrict them to non-sensitive metadata until GA.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
