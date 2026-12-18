---
type: BigQuery Table
title: GA4 Events Sharded Family (events_*)
description: Wildcard-collapsed GA4 daily event tables requiring _TABLE_SUFFIX pruning and UNNEST(event_params) extraction.
resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/ga4_obfuscated_sample_ecommerce/tables/events_*
tags:
  - bigquery
  - ga4
  - sharded-table
  - unnest
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-01T12:00:00Z"
verified:
  - by: human:analytics-lead
    at: "2026-10-02T09:00:00Z"
sources:
  - id: ga4-events
    resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/ga4_obfuscated_sample_ecommerce/tables/events_20210131
    title: GA4 events_* schema and sharding reference
    author: human:analytics-lead
    last_modified: "2026-10-01"
---

# GA4 Events Sharded Family (`events_*`)

Part of [GA4 Obfuscated Sample E-Commerce](../datasets/ga4_obfuscated_sample_ecommerce.md)[^ga4-events]. Instead of emitting 92 nearly identical concept files (`events_20201101` through `events_20210131`), an OKF BigQuery enricher collapses date-sharded tables matching `_SHARD_SUFFIX_RE` (`^(?P<prefix>.+?)(?P<suffix>\d{6,8})$`) into a single wildcard concept (`tables/events_.md`).

## Critical Query Rules

1. **Always Filter `_TABLE_SUFFIX`:** Restrict scans with `WHERE _TABLE_SUFFIX BETWEEN '20210101' AND '20210131'` so BigQuery prunes daily shards before billing.
2. **Typed `UNNEST(event_params)`:** Parameters live inside a repeated `STRUCT` (`key`, `value.string_value`, `value.int_value`, `value.float_value`, `value.double_value`). Extract scalar properties with a correlated subquery or `UNNEST(event_params)` without causing accidental row multiplication.
3. **Timestamps in Microseconds:** `event_timestamp` is an `INT64` UTC epoch in microseconds (`TIMESTAMP_MICROS(event_timestamp)`).

## Key Columns

| Column | BigQuery Type | Notes |
| :--- | :--- | :--- |
| `event_date` | `STRING` | Daily shard string (`YYYYMMDD`). |
| `event_timestamp` | `INT64` | UTC microseconds since epoch. |
| `event_name` | `STRING` | Event type (for example `page_view`, `purchase`, `user_engagement`). |
| `user_pseudo_id` | `STRING` | Pseudonymous client identifier for distinct-user counts. |
| `event_params` | `ARRAY<STRUCT>` | Repeated key-value parameters accessed via `UNNEST(event_params)`. |

## Related Metrics

- [N-Day Active Users](../references/metrics/n_day_active_users.md)

[^ga4-events]: Verified against BigQuery `events_20210131` schema structure (`2026-10-01`).
