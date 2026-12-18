---
type: BigQuery Dataset
title: GA4 Obfuscated Sample E-Commerce
description: Public BigQuery GA4 e-commerce dataset containing daily sharded events tables from November 2020 through January 2021.
resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/ga4_obfuscated_sample_ecommerce
tags:
  - bigquery
  - ga4
  - ecommerce
  - public-dataset
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-01T12:00:00Z"
verified:
  - by: process:snapshot-check
    at: "2026-10-01T12:05:00Z"
sources:
  - id: ga4-pub
    resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/ga4_obfuscated_sample_ecommerce
    title: BigQuery Public Dataset Metadata (ga4_obfuscated_sample_ecommerce)
    author: process:snapshot-check
    last_modified: "2026-10-01"
---

# GA4 Obfuscated Sample E-Commerce

The `bigquery-public-data.ga4_obfuscated_sample_ecommerce` dataset contains daily event exports from an obfuscated e-commerce storefront spanning `20201101` through `20210131`[^ga4-pub].

## Key Tables & Metrics

- [Events Sharded Table Family](../tables/events_.md) — Documents wildcard collapsing (`events_*`) and `_TABLE_SUFFIX` pruning.
- [N-Day Active Users](../references/metrics/n_day_active_users.md) — Canonical `CROSS JOIN T.event_params` active-user pattern.

[^ga4-pub]: Metadata snapshot aligned with the BigQuery `ga4_obfuscated_sample_ecommerce` public dataset (`2026-10-01`).
