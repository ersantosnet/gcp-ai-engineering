# Acme Retail Bundle Change Log

## 2026-11-20

- **Creation** Added draft policy [Revenue Recognition Policy](policies/revenue-recognition.md) pending controller sign-off.
- **Update** Refreshed [Period Gross Margin](computations/gross-margin-period.md) contract metadata to document BigQuery named parameter types and minimum byte caps.

## 2026-10-15

- **Update** Published certified 4-component COGS definition in [Gross Margin](metrics/gross-margin.md) and linked [Margin Reporting Standard](policies/margin-standard.md).
- **Deprecation** Deprecated [Gross Margin (Legacy 1-Component COGS)](metrics/gross-margin-legacy.md) in favor of [Gross Margin](metrics/gross-margin.md) after finance audit confirmed omitted fulfillment, shipping, and payment costs.

## 2026-09-01

- **Creation** Initialized Acme Retail OKF v0.3 bundle with [Orders](tables/orders.md), [Net Revenue](metrics/revenue.md), [Year-to-Date Net Revenue](computations/revenue-ytd.md), [Run on BigQuery](skills/run-on-bq.md), and [SQL Equality Attester](attesters/sql_equality.py).
