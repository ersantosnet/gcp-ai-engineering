# Cheatsheet 02 — Business Glossaries, `schema-join` & OKF `v0.2`

## Business Glossary & `EntryLink` Types

| Link Type | Direction / Cardinality | Typical Use |
| :--- | :--- | :--- |
| `definition` | Glossary Term -> Table/Column `Entry` | Pin `Net Realized Margin` to `gross_margin_usd` |
| `synonym` | Term <-> Term | Map `NPL` to `Regulatory Default` |
| `related` | Term <-> Term | Relate `30+ DPD Delinquency` to `Regulatory Default` |
| `schema-join` | Table <-> Table (symmetric, Preview) | Lock verified join keys across fact & dimension tables |

- Query attached links with `CatalogServiceClient.lookup_entry_links` (`SOURCE` / `TARGET`).
- Bulk-sync glossaries with GCS JSONL + `metadataJobs` (`type: IMPORT`, mode `FULL` or `INCREMENTAL`).

## `entryLinkTypes/schema-join` Mandatory Single-Aspect Contract

```json
{
  "dataplex-types.global.schema-join": {
    "aspectType": "projects/dataplex-types/locations/global/aspectTypes/schema-join",
    "data": {
      "joins": [
        {"left": "product_id", "right": "product_id"}
      ],
      "userManaged": true
    }
  }
}
```

- **At most 1 aspect allowed — and that 1 aspect is REQUIRED.**
- Passing `{}` fails validation; adding any second custom aspect also fails (`kc_ai_lab.catalog_ops.validate_schema_join_aspects`).
- Automatic discovery lag: up to **`72 hours`**.
- Precedence order: **`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`**.

## Open Knowledge Format (`OKF v0.2`) & `@google-cloud/kcmd`

| Directory / File | Role | Edit Policy |
| :--- | :--- | :---: |
| `catalog.yaml` | Context Set manifest (`type: context-set`) | **Tool-managed — do NOT hand-edit** |
| `agents.md` | Top-level routing instructions (hop 1) | Steward-authored |
| `assets/*.md` | Per-table grain, filters, trap warnings (hop 2) | Steward-authored |
| `documents/concepts/*.md` | Canonical KPI formulas (hop 3) | Steward-authored |
| `query-templates/*.md` | Verified parameterized SQL templates (hop 4) | Steward-authored |
| `learnings/*.md` | Feedback distilled from `@BqJobs` / `@BqCA` (hop 5) | Steward-approved |

**Required YAML frontmatter trust signals:** `provenance`, ISO-8601 `stale_after`, and `attestation` or `verified`.

```bash
npx @google-cloud/kcmd init
npx @google-cloud/kcmd pull
npx @google-cloud/kcmd status
npx @google-cloud/kcmd push --dry-run
```

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
