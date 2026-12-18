---
type: Policy
title: Margin Reporting Standard
description: Finance Ops policy requiring all four COGS components and deterministic attestation for external or executive margin reports.
tags:
  - finance
  - policy
  - margin
  - governance
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-15T12:00:00Z"
verified:
  - by: team:finance-ops
    at: "2026-10-18T16:00:00Z"
sources:
  - id: fin-handbook
    resource: https://okf.md/spec
    title: Acme Retail Finance Controls Handbook Section 4.2
    author: team:finance-ops
    last_modified: "2026-10-15"
---

# Margin Reporting Standard

All executive dashboards and agent-generated margin summaries must comply with the four-component COGS definition in [Gross Margin](../metrics/gross-margin.md) and obtain an attested BigQuery receipt from [Period Gross Margin](../computations/gross-margin-period.md)[^fin-handbook].

## Mandatory Controls

1. **Complete COGS Coverage:** Product cost (`JOIN`), fulfillment cost (`LEFT JOIN`), shipping cost (`LEFT JOIN`), and payment fee (`LEFT JOIN`) must all be deducted before reporting gross margin.
2. **Trust Tier Semantics:** Because this policy carries a `team:finance-ops` verification entry, OKF v0.3 derives its trust tier as `machine-confirmed` rather than `human-reviewed` until an individual `human:` reviewer signs off.
3. **Fail-Closed Suppression:** If deterministic attestation fails, agents must suppress unverified figures and report the failure reason.

[^fin-handbook]: Internal Finance Operations policy summary aligned with OKF v0.3 trust semantics (`2026-10-15`).
