---
type: Reference
title: Duplicate Transactions (BIP-0030)
description: Historical BIP-0030 duplicate coinbase transaction hashes in Bitcoin requiring composite block_number plus transaction_hash keys.
tags:
  - bitcoin
  - bip-0030
  - data-quality
  - join-key
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-01T12:15:00Z"
verified:
  - by: team:analytics-engineering
    at: "2026-10-02T10:30:00Z"
sources:
  - id: bip30-ref
    resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/crypto_bitcoin/tables/outputs
    title: Bitcoin BIP-0030 Coinbase Duplicate Transaction Note
    author: team:analytics-engineering
    last_modified: "2026-10-01"
---

# Duplicate Transactions (`BIP-0030`)

Prior to the activation of **BIP-0030** (and subsequently BIP-0034 height enforcement in coinbase scripts), two pairs of historical Bitcoin coinbase transactions shared identical `transaction_hash` values across different blocks (blocks `91722`/`91880` and `91812`/`91842`)[^bip30-ref].

## Impact on SQL Joins

- Joining [Bitcoin Transaction Outputs](../../tables/outputs.md) solely on `transaction_hash` can duplicate rows for those four blocks.
- Use `(block_number, transaction_hash)` as the composite join key whenever exact deduplication is required, and remember to convert Satoshi `value` using `/ 100000000.0`.

[^bip30-ref]: Summarized from Bitcoin consensus history (`BIP-0030`) for `crypto_bitcoin` BigQuery analytics (`2026-10-01`).
