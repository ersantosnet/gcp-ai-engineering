# Lesson 01.2 — Custom Aspect Types & AI-Readiness Metadata

System aspects tell you a table's column types, row count, and storage location, but they cannot express whether finance approved a table for executive KPIs, whether a column contains synthetic PII, or how stale a partition may grow before an agent must halt. Custom `AspectType` resources let platform teams turn those informal rules into strongly typed, versioned, IAM-protected metadata contracts attached directly to Knowledge Catalog entries.

**Foundations Bridge:** [06 · From EDA to data contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) shows how exploratory checks translate into explicit schema, ownership, and quality contracts.

## 🧠 Intuition First

Think of a database entry in Knowledge Catalog as a shipping container. BigQuery automatically prints the container's physical dimensions on the outside (its schema, byte size, and creation timestamp). What it cannot print automatically is the customs manifest: *Is this cargo inspected? Is it hazardous? Who owns it if it expires on the dock?*

Free-text table descriptions fail as customs manifests for three reasons:

1. **Inconsistent Vocabulary:** One engineer writes `"gold / prod"`, another writes `"certified for BI"`, and a third writes `"DO NOT USE — old"` inside a 300-word paragraph.
2. **Unfilterable in Search:** You cannot ask `search_entries` for `max_staleness_hours <= 24` or `is_certified=true` when values live inside prose.
3. **No Write-Time Validation:** Nothing stops a typo like `RESTRCTED_PII` from bypassing a downstream safety gate.

A custom `AspectType` replaces fragile prose with a typed `MetadataTemplate` (records, enums, booleans, integers, arrays, and required-field constraints). Because the API validates every `Aspect` payload on write, downstream conversational agents can fail closed on exact enum values such as `classification == "RESTRICTED_PII"` or `tier == "BRONZE_ADHOC"` at `0 B` billed.

## Five Workshop Custom Aspect Schemas

This workshop models enterprise AI governance with five orthogonal `AspectType` contracts. Splitting concerns across five focused types allows separate teams (data owners, security officers, SREs) to hold independent IAM write permissions (`roles/dataplex.aspectTypeUser`) without editing one monolithic template.

```mermaid
flowchart LR
    E["Entry (@bigquery Table or Column)"] --> A1["official-data-product-spec (Owner & Tier)"]
    E --> A2["kc-ai-readiness (Agent Approval)"]
    E --> A3["kc-data-sensitivity (Classification & Block Flag)"]
    E --> A4["pii-columns (PII Columns & DLP Template)"]
    E --> A5["freshness-sla (Max Staleness & Cadence)"]
    A3 -->|RESTRICTED_PII| G["Layer 1 Gate: Block at 0 B"]
    A1 -->|GOLD + is_certified=true| P["Layer 2: lookup_context YAML"]
    A2 -->|ai_approved=true| P
```

| `aspect_type_id` | Owning Persona | Key Fields & Types | Agent Decision Controlled |
| :--- | :--- | :--- | :--- |
| `official-data-product-spec` | Domain Data Owner | `tier` (`enum`: `GOLD`, `SILVER`, `BRONZE_ADHOC`), `is_certified` (`bool`), `domain` (`string`), `steward_team` (`string`), `canonical_kpi` (`string`) | Prefers `GOLD` certified tables over `tmp_retail_revenue_dump_v2` (`BRONZE_ADHOC`). |
| `kc-ai-readiness` | AI Platform Lead | `ai_approved` (`bool`), `context_tier` (`enum`: `PRODUCTION`, `EXPERIMENTAL`, `BLOCKED`), `dq_gate_passed` (`bool`), `semantic_notes` (`string`), `last_attested_date` (`string`) | Admits or pauses tables in conversational agent context bundles. |
| `kc-data-sensitivity` | Security & Privacy | `classification` (`enum`: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED_PII`), `block_agent_queries` (`bool`), `masking_required` (`bool`), `regulatory_scope` (`string`) | Hard-blocks `thelook_users_copy` and `kc_banking_customers_pii` before SQL execution. |
| `pii-columns` | Privacy Engineering | `contains_pii` (`bool`), `pii_column_names` (`array<string>`), `info_types` (`array<string>`), `dlp_template_id` (`string`) | Maps sensitive columns to Cloud DLP v2 de-identification templates. |
| `freshness-sla` | Analytics SRE | `max_staleness_hours` (`int`), `refresh_cadence` (`enum`: `STREAMING`, `HOURLY`, `DAILY`, `WEEKLY`), `partition_column` (`string`), `sla_owner` (`string`) | Detects stale tables such as `ins_claims_txn` before executive reporting. |

### JSON Schema Representation (`MetadataTemplate`)

In `dataplex_v1`, each `AspectType` contains a root `MetadataTemplate` with `type_="record"` and monotonically indexed `record_fields`. Every field carries a positive `index` (used for backward-compatible schema evolution, similar to Protocol Buffers), a `type_`, optional `constraints` (`required=True`), and human-readable `annotations`.

```json
{
  "aspect_type_id": "official-data-product-spec",
  "display_name": "Official Data Product Specification",
  "metadata_template": {
    "name": "OfficialDataProductSpec",
    "type": "record",
    "record_fields": [
      {
        "index": 1,
        "name": "tier",
        "type": "enum",
        "enum_values": [
          {"index": 1, "name": "GOLD"},
          {"index": 2, "name": "SILVER"},
          {"index": 3, "name": "BRONZE_ADHOC"}
        ],
        "constraints": {"required": true}
      },
      {
        "index": 2,
        "name": "is_certified",
        "type": "bool",
        "constraints": {"required": true}
      },
      {
        "index": 3,
        "name": "domain",
        "type": "string",
        "constraints": {"required": true}
      },
      {
        "index": 4,
        "name": "steward_team",
        "type": "string",
        "constraints": {"required": true}
      },
      {
        "index": 5,
        "name": "canonical_kpi",
        "type": "string",
        "constraints": {"required": false}
      }
    ]
  }
}
```

### Why Read-Only `bigquery-public-data` Cannot Attach Custom Aspects

A common surprise during proof-of-concept labs is calling `CatalogServiceClient.update_entry` on `bigquery-public-data.thelook_ecommerce.orders` and hitting `403 PermissionDenied`—even when you own the billing project and created the `AspectType` inside your own project.

The reason is entry ownership:

- BigQuery automatically ingests every table into the **`@bigquery` system `EntryGroup` inside the project that owns the dataset** (`projects/bigquery-public-data/locations/us/entryGroups/@bigquery/...`).
- Attaching a custom aspect mutates `Entry.aspects` on that owning entry, requiring `dataplex.entries.update` (or `bigquery.tables.update` / owner-granted catalog permissions) on `bigquery-public-data`, which external users never receive.
- Reading `bigquery-public-data` requires only `bigquery.tables.getData`, never write access to its metadata entry.

> [!NOTE]
> **Workshop Design Pattern:** To attach custom aspects, glossary column links, and Auto Data Quality rules without privileged public-project permissions, [`data/seed_kc_mesh.sql`](../../data/seed_kc_mesh.sql) materializes compact copies (`thelook_orders_copy`, `thelook_products_copy`, `thelook_users_copy`) and derived facts (`retail_fct_orders_certified`) inside your own `kc_ai_workshop` dataset with a 7-day automatic expiration TTL.

## Attaching & Scoping Aspects with `CatalogServiceClient`

Attaching an aspect uses `CatalogServiceClient.update_entry` with three critical arguments that protect existing metadata:

```python
from google.cloud import dataplex_v1
from google.protobuf import field_mask_pb2, struct_pb2

aspect_type_resource = (
    f"projects/{cfg.project_id}/locations/{loc}/aspectTypes/official-data-product-spec"
)
aspect_key = f"{cfg.project_id}.{loc}.official-data-product-spec"

data_struct = struct_pb2.Struct()
data_struct.update(
    {
        "tier": "GOLD",
        "is_certified": True,
        "domain": "retail",
        "steward_team": "retail-analytics-engineering",
        "canonical_kpi": "Net Realized Margin",
    }
)

entry = dataplex_v1.Entry(
    name=entry_name,
    aspects={
        aspect_key: dataplex_v1.Aspect(
            aspect_type=aspect_type_resource,
            data=data_struct,
        )
    },
)
updated = client.update_entry(
    request=dataplex_v1.UpdateEntryRequest(
        entry=entry,
        update_mask=field_mask_pb2.FieldMask(paths=["aspects"]),
        aspect_keys=[aspect_key],
        delete_missing_aspects=False,
    )
)
```

To attach an aspect to a **single column** rather than the whole table (for instance, flagging `email` on `thelook_users_copy`), append `@Schema.<column_name>` to the aspect key and set `path="Schema.<column_name>"` on the `Aspect` message. Notice how `aspect_keys=[aspect_key]` scopes the server-side patch strictly to that single key so concurrent pipelines updating `freshness-sla` and `kc-data-sensitivity` do not overwrite each other.

### Mapping `kc_ai_workshop` Tables to Aspect Values

| Table in `kc_ai_workshop` | `tier` | `is_certified` | `classification` | `ai_approved` | `max_staleness_hours` |
| :--- | :--- | :---: | :--- | :---: | :---: |
| `retail_fct_orders_certified` | `GOLD` | `true` | `INTERNAL` | `true` | `24` |
| `tmp_retail_revenue_dump_v2` | `BRONZE_ADHOC` | `false` | `INTERNAL` | `false` | `168` |
| `thelook_users_copy` | `SILVER` | `false` | `RESTRICTED_PII` | `false` | `24` |
| `fintech_loan_ledger` | `GOLD` | `true` | `CONFIDENTIAL` | `true` | `24` |
| `ins_policy_master` | `GOLD` | `true` | `INTERNAL` | `true` | `24` |
| `ins_claims_txn` | `SILVER` | `false` | `INTERNAL` | `false` | `48` |
| `hc_encounters` | `GOLD` | `true` | `INTERNAL` | `true` | `24` |
| `kc_banking_customers_pii` | `SILVER` | `false` | `RESTRICTED_PII` | `false` | `24` |

## Lesson Files & Hands-On Workflow

| File | Role |
| :--- | :--- |
| [`demo.sql`](./demo.sql) | Certified table verification SQL validating grain uniqueness, row counts, null counts, and `ins_claims_txn` staleness/nulls. |
| [`demo.py`](./demo.py) | Builds all five `dataplex_v1.AspectType` protos, validates payloads offline with `--dry-run`, and executes a full create -> attach -> read -> detach -> teardown cycle when run live. |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-runtime notebook inspecting the five schemas, running `demo.sql` checks, and exercising live aspect lifecycle with automatic `finally:` cleanup. |
| [`exercise.py`](./exercise.py) | Learner stubs for evaluating an AI-readiness gate over aspect payloads, building column-scoped aspect keys, and validating `pii-columns` payloads. |
| [`solution.py`](./solution.py) | Reference implementation supporting `--print-plan`, `--dry-run`, and live verification. |

```bash
uv run python -B 01_catalog_foundations_and_ai_context_model/01.2_custom_aspect_types_and_ai_readiness_metadata/demo.py --print-plan
uv run python -B 01_catalog_foundations_and_ai_context_model/01.2_custom_aspect_types_and_ai_readiness_metadata/demo.py --dry-run
uv run python -B 01_catalog_foundations_and_ai_context_model/01.2_custom_aspect_types_and_ai_readiness_metadata/demo.py
```

## 💥 Break-It & Production Guardrails

- **Wiping Unrelated Aspects with `delete_missing_aspects=True`:** Calling `update_entry` with `delete_missing_aspects=True` and an empty `aspect_keys` deletes **every** custom aspect you omitted from `entry.aspects`. Keep `delete_missing_aspects=False` for upserts, and when explicitly detaching one aspect pass `aspect_keys=[exact_key]` alongside `entry.aspects={}`.
- **Deleting a Referenced `AspectType` Fails (`400 FailedPrecondition`):** Knowledge Catalog blocks `delete_aspect_type` while any entry still carries an instance of that aspect. Always detach the aspect from target entries first before calling `teardown_owner()`.
- **Reusing Deleted Field `index` Numbers:** Changing a field's type while keeping the same `MetadataTemplate.index` breaks backward compatibility for existing entries and is rejected by the API. Deprecate old fields via `Annotations(deprecated="...")` and assign a brand-new `index` to replacements.
- **Regional Alignment Between `AspectType` and `@bigquery` Entries:** Create workshop `AspectType` definitions in `global` (reusable across multi-regions) or in the exact lowercase location matching the target dataset (`us`). Cross-region references from a mismatched location fail validation.
- **Attempting Aspect Writes on Read-Only External Datasets:** Detect external project IDs before calling `update_entry` using `check_fqn_allowed(fqn, allowed_projects=[cfg.project_id])` so CI pipelines return an actionable ownership error instead of a generic `403`.

## Official Knowledge Catalog Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Aspect Concepts & Schemas | [About Aspects](https://docs.cloud.google.com/knowledge-catalog/docs/about-aspects) |
| Built-in System Aspects | [System Aspect Types](https://docs.cloud.google.com/knowledge-catalog/docs/system-aspect-types) |
| Enriching Entries | [Enrich Entries with Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/enrich-entries-metadata) |
| Metadata Quickstart | [Add Metadata Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/add-metadata-quickstart) |
| Aspect IAM Permissions | [Knowledge Catalog IAM Roles](https://docs.cloud.google.com/knowledge-catalog/docs/iam-roles) |

## Next Lesson

Continue to [Lesson 01.3 — Semantic Search Entries & IAM-Trimmed Discovery](../01.3_semantic_search_entries_and_iam_trimmed_discovery/README.md) to query these custom aspects alongside natural-language `semantic_search=True` without touching `INFORMATION_SCHEMA`.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
