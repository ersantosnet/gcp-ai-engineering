# Cheatsheet 01 — Search Predicates, FQNs & `lookup_context`

## `CatalogServiceClient.search_entries` Predicate Syntax

| Filter | Example | Purpose |
| :--- | :--- | :--- |
| `system=` | `system=bigquery` | Restrict to BigQuery, Looker, or custom systems |
| `type=` | `type=table` | Filter by `EntryType` (`table`, `view`, `dataset`, `fileset`) |
| `parent:` | `parent:kc_ai_workshop` | Scope search to a single dataset or container |
| `column:` | `column:dpd_bkt_cd` | Locate assets exposing a specific column name |
| `aspect:` | `aspect:official-data-product-spec.is_certified=true` | Filter by custom `AspectType` fields |
| `semantic_search=True` | `SearchEntriesRequest(..., semantic_search=True)` | Combine natural-language ranking with structured predicates |

- All results are **IAM-trimmed** automatically to the caller's permissions.
- Never replace `search_entries` with `INFORMATION_SCHEMA` scans in agent tools.

## Canonical `@bigquery` Entry Name Pattern

```text
projects/{PROJECT_ID}/locations/{BQ_LOCATION_LOWER}/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/{PROJECT_ID}/datasets/{DATASET}/tables/{TABLE}
```

- Multi-region `US` becomes lowercase `us` in Dataplex resource names.
- Newly created tables appear asynchronously: wrap `lookup_entry` with `kc_ai_lab.catalog_ops.wait_for_bigquery_entry()`.

## Verified `LookupContextRequest` Fields (`google-cloud-dataplex==2.22.0`)

| Field | Type / Bound | Notes |
| :--- | :--- | :--- |
| `name` | `projects/{p}/locations/{loc}` | Required parent location |
| `resources` | `list[str]`, **`1 <= len <= 10`** | Hard cap of `10` entry names per call |
| `context` | `str` (optional) | Prompt hint guiding aspect prioritization |
| `options` | `map<str, str>` | Verified keys: `format` (`yaml`, `xml`, `json`) and soft character `context_budget` |

> `BASIC` and `STANDARD` are conceptual guide views, not verified proto `options` keys. `all_schema_fields` is undocumented in `google-cloud-dataplex==2.22.0`.

## Data Catalog Deprecation (`2026-06-01`)

| Legacy Data Catalog Concept | Knowledge Catalog Replacement | Status |
| :--- | :--- | :---: |
| Tag Template | `AspectType` | Migrated |
| Tag | `Aspect` attached to `Entry` | Migrated |
| Custom Entry | `Entry` inside `EntryGroup` (`EntryType`) | Migrated |
| **BigQuery Policy Tags** | **BigQuery Policy Tags + `DataPolicy`** | **Exempt** |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
