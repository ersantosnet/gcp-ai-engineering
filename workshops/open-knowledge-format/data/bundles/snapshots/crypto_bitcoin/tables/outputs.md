---
type: BigQuery Table
title: Bitcoin Transaction Outputs
description: Transaction output records denominated in Satoshis requiring division by 100000000.0 for BTC reporting.
resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/crypto_bitcoin/tables/outputs
tags:
  - bigquery
  - bitcoin
  - satoshis
  - public-dataset
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-01T12:00:00Z"
verified:
  - by: human:analytics-lead
    at: "2026-10-02T09:15:00Z"
sources:
  - id: btc-outputs
    resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/crypto_bitcoin/tables/outputs
    title: BigQuery crypto_bitcoin.outputs schema specification
    author: human:analytics-lead
    last_modified: "2026-10-01"
---

# Bitcoin Transaction Outputs (`crypto_bitcoin.outputs`)

Every output value in `bigquery-public-data.crypto_bitcoin.outputs` is stored as integer Satoshis rather than whole bitcoins (`1 BTC = 100,000,000 Satoshis`)[^btc-outputs].

## Mandatory Unit Conversion

- Always divide `value` by `100000000.0` (`value / 100000000.0`) before displaying BTC totals or joining with fiat exchange rates.
- Omitting `/ 100000000.0` overstates monetary volume by a factor of `10^8`.

## Key Columns

| Column | BigQuery Type | Semantics |
| :--- | :--- | :--- |
| `transaction_hash` | `STRING` | SHA-256d transaction identifier (non-unique for two historical `BIP-0030` coinbase pairs). |
| `index` | `INT64` | Zero-based output index within the transaction. |
| `value` | `NUMERIC` | Output amount in **Satoshis** (convert via `value / 100000000.0` for BTC). |
| `block_timestamp` | `TIMESTAMP` | Partitioning timestamp of the containing block. |
| `addresses` | `ARRAY<STRING>` | Parsed output destination addresses when decodable. |

## Related Edge Cases

- [Duplicate Transactions (`BIP-0030`)](../references/metrics/duplicate_transactions.md)

[^btc-outputs]: Documented from `bigquery-public-data.crypto_bitcoin.outputs` schema conventions (`2026-10-01`).
