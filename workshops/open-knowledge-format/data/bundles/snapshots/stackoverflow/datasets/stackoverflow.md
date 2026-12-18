---
type: BigQuery Dataset
title: Stack Overflow Public Archive
description: Static BigQuery public dataset archive frozen at 2022-11-25 containing historical Q&A posts, comments, tags, and votes.
resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow
tags:
  - bigquery
  - stackoverflow
  - static-archive
  - public-dataset
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-01T12:00:00Z"
verified:
  - by: human:analytics-lead
    at: "2026-10-02T09:30:00Z"
sources:
  - id: so-archive
    resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow
    title: BigQuery stackoverflow static archive notice
    author: human:analytics-lead
    last_modified: "2026-10-01"
---

# Stack Overflow Public Archive (`bigquery-public-data.stackoverflow`)

The public BigQuery `stackoverflow` dataset is a **static archive** whose latest post timestamps stop around `2022-11-25`[^so-archive]. Agents must never treat queries against this dataset as live developer-community activity after `2022-11-25`.

## Key Tables

- [Posts Questions](../tables/posts_questions.md) — Question posts and BigQuery pipe-separated `tags` formatting.

[^so-archive]: Verified maximum `creation_date` boundary (`2022-11-25`) on `bigquery-public-data.stackoverflow` (`2026-10-01`).
