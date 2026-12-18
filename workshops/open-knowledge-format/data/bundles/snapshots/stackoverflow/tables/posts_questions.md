---
type: BigQuery Table
title: Stack Overflow Posts Questions
description: Question posts from the 2022-11-25 static Stack Overflow archive storing pipe-separated tags rather than angle-bracket strings.
resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/posts_questions
tags:
  - bigquery
  - stackoverflow
  - posts
  - schema-quirk
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-10-01T12:00:00Z"
verified:
  - by: human:analytics-lead
    at: "2026-10-02T09:35:00Z"
sources:
  - id: so-questions
    resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/posts_questions
    title: BigQuery stackoverflow.posts_questions schema profile
    author: human:analytics-lead
    last_modified: "2026-10-01"
---

# Stack Overflow Posts Questions (`stackoverflow.posts_questions`)

Part of the [Stack Overflow Public Archive](../datasets/stackoverflow.md) (`2022-11-25` static cutoff)[^so-questions].

## Critical Tag Delimiter Quirk

Unlike the raw Stack Exchange Data Dump XML (which encodes tags with angle brackets such as `<python><sql>`), BigQuery `stackoverflow.posts_questions.tags` stores **pipe-separated** strings using `|` (for example `python|sql|bigquery`).

- **Correct Filter:** `WHERE 'python' IN UNNEST(SPLIT(tags, '|'))`
- **Broken Assumption:** Checking `tags LIKE '%<python>%'` returns zero rows in BigQuery because the angle-bracket format `<python><sql>` is transformed to `|` delimiters during BigQuery ingestion.

## Key Columns

| Column | BigQuery Type | Semantics |
| :--- | :--- | :--- |
| `id` | `INT64` | Unique question post identifier. |
| `title` | `STRING` | Question title text. |
| `creation_date` | `TIMESTAMP` | Post creation UTC timestamp (archive ends `2022-11-25`). |
| `accepted_answer_id` | `INT64` | Nullable link to `posts_answers.id`. |
| `tags` | `STRING` | Pipe-delimited tag list (split on the vertical-bar delimiter), not angle-bracket `<python><sql>` tokens. |

[^so-questions]: Profiled against `bigquery-public-data.stackoverflow.posts_questions` (`2026-10-01`).
