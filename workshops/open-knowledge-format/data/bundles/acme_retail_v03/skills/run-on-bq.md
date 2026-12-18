---
type: Executor Skill
title: Run on BigQuery
description: Safe parameterized execution runbook for BigQuery Attested Computation contracts with named parameters, byte caps, and ephemeral receipts.
tags:
  - bigquery
  - executor
  - security
  - attested
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-09-01T10:00:00Z"
verified:
  - by: human:platform-lead
    at: "2026-09-03T11:00:00Z"
sources:
  - id: bq-runner
    resource: https://okf.md/spec
    title: OKF v0.3 BigQuery Executor Contract
    author: human:platform-lead
    last_modified: "2026-09-01"
---

# Run on BigQuery

This executor skill defines how agents run `runtime: bigquery` contracts such as [Period Gross Margin](../computations/gross-margin-period.md) and [Year-to-Date Net Revenue](../computations/revenue-ytd.md) without editing SQL or interpolating untrusted strings[^bq-runner].

## Execution Contract

1. **Named Parameters Only:** Bind declared inputs strictly via BigQuery `ScalarQueryParameter` (`@start_date`, `@end_date`, `@fiscal_year`). Never interpolate user strings into SQL text.
2. **Job Configuration:** Set `use_legacy_sql = False`, attach job label `okf_concept`, and enforce `maximum_bytes_billed >= 52428800` (`50 MiB` floor; `100 MiB` default).
3. **Ephemeral Receipts:** Return `{ job_id, executed_sql, parameters, result }` strictly in ephemeral runtime storage (never commit receipts inside the OKF bundle).
4. **Consumer Attestation:** Pass the receipt to [SQL Equality Attester](../attesters/sql_equality.py) before presenting any numeric value.

[^bq-runner]: Aligned with OKF v0.3 Attested Computation runtime separation rules (`2026-09-01`).
