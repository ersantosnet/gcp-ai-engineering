---
type: Reference
title: N-Day Active Users
description: Canonical GA4 active-user definition using CROSS JOIN T.event_params and _TABLE_SUFFIX filtering.
tags:
  - ga4
  - metric
  - active-users
  - unnest
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-01T12:10:00Z"
verified:
  - by: team:analytics-engineering
    at: "2026-10-02T10:00:00Z"
sources:
  - id: ga4-dau
    resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/ga4_obfuscated_sample_ecommerce/tables/events_*
    title: GA4 Active Users Query Reference
    author: team:analytics-engineering
    last_modified: "2026-10-01"
---

# N-Day Active Users

In GA4 exports from [Events (`events_*`)](../../tables/events_.md), an active user is a distinct `user_pseudo_id` with positive `engagement_time_msec` or a `first_visit` event during the N-day `_TABLE_SUFFIX` window[^ga4-dau].

## Reference SQL Pattern

```sql
SELECT
  COUNT(DISTINCT T.user_pseudo_id) AS n_day_active_users
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS T
CROSS JOIN T.event_params AS ep
WHERE T._TABLE_SUFFIX BETWEEN '20210101' AND '20210107'
  AND (
    (ep.key = 'engagement_time_msec' AND ep.value.int_value > 0)
    OR T.event_name = 'first_visit'
  )
```

Notice that `CROSS JOIN T.event_params AS ep` expands rows per event parameter; always aggregate with `COUNT(DISTINCT T.user_pseudo_id)` rather than `COUNT(*)`.

[^ga4-dau]: Derived from GA4 BigQuery export event-parameter schema conventions (`2026-10-01`).
