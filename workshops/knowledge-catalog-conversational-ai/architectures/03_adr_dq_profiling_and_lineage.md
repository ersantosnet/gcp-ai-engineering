# ADR-03 — Data Quality Trust Gate, REST v1 Fallbacks & Streaming Lineage

**Status:** Accepted · **Module:** `03_data_quality_profiling_insights_and_lineage`

## Context

Syntactically accurate SQL against stale or NULL-corrupted partitions produces confident, executive-facing hallucinations. Furthermore, `google-cloud-dataplex==2.22.0` exposes `DataProfileSpec.Mode.LIGHTWEIGHT` and `DataScan.execution_identity`, while `UnstructuredDataProfileSpec` is not yet surfaced in the generated Python client.

## Decision

1. **Auto DQ Rules-as-Code Circuit Breaker:** Store 7-dimension Auto DQ specifications (`COMPLETENESS`, `UNIQUENESS`, `VALIDITY`, `ACCURACY`, `CONSISTENCY`, `INTEGRITY`, `FRESHNESS`; up to `1,000` rules/scan; `${data()}` SQL assertions) in `data/dq_rules/*.yaml`, validate every file against `dataplex_v1.DataQualitySpec.from_json` in CI, publish `data-quality-scorecard` to the catalog, and halt AI synthesis at `0 B` billed whenever `dq_passed` is `False` (demonstrated on `ins_claims_txn`).
2. **Explicit REST v1 Fallback for Unstructured Profiling:** Expose `build_unstructured_profile_rest_request()` targeting `https://dataplex.googleapis.com/v1/.../dataScans` (`mode: "UNSTRUCTURED"`) over BigLake ObjectTable `obj_governance_sops` rather than stubbing nonexistent SDK classes.
3. **Enrichment Maturity & Guardrails:** Document the 4 Enrichment Task tiers (*Basic -> Grounded -> Automated -> Self-learning*) with the `85%` confidence / `<= 5pp` accuracy auto-publish threshold.
4. **Streaming Multi-Hop Lineage:** Prefer `LineageClient.search_lineage_streaming` (up to `100` hops) over single-hop `search_links` for PII blast-radius tracing (`kc_banking_customers_pii.email_address -> stg_pii_leak_demo.contact_email`, distinguishing `EXACT_COPY` from `OTHER`), plus OpenLineage v1 (`< 5 MB`).

## Consequences

- **Positive:** Stops agents from reporting corrupted KPIs and isolates PII propagation automatically.
- **Trade-off:** Data Lineage retains history for `30` days and does not currently support CMEK; long-term regulatory audit archives must export lineage snapshots externally.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
