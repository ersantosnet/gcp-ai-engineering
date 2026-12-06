# Lesson 05.1 — dbt Core Semantic Ingestion & OpenLineage

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [From EDA to Data Contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb)

This lesson transforms local **dbt Core** build artifacts (`manifest.json`, `catalog.json`, and MetricFlow `metrics` specs) into two Google Cloud Knowledge Catalog ingestion contracts: bulk `metadataJobs` JSONL `ImportItem` payloads (`Entry` plus custom `Aspect` data) and size-guarded **OpenLineage v1** `RunEvent` payloads (`< 5 MB`). It also verifies the synced BigQuery fact tables (`retail_fct_orders_certified` and `fintech_loan_ledger`) with a read-only GoogleSQL contract query (`demo.sql`).

## 🧠 Intuition First

Think of BigQuery as a warehouse floor and dbt Core as the engineering blueprint binder. BigQuery automatically registers physical tables and column types into Knowledge Catalog's `@bigquery` entry group, so the catalog already knows *what boxes exist on the shelf*. What BigQuery cannot see on its own is *why* a table exists, *who* certified it as `GOLD`, *which* SQL filter defines **Net Realized Margin**, or *which* upstream staging models combined to produce it during a dbt run.

dbt already generates those answers on every `dbt docs generate` and `dbt run`:

1. **`manifest.json`** holds *declared intent*: model descriptions, owners, certification tiers (`meta.tier`, `meta.is_certified`), tags, upstream `depends_on.nodes` edges, column definitions, and MetricFlow semantic `metrics` (such as `net_realized_margin` excluding `Cancelled` and `Returned` rows).
2. **`catalog.json`** holds *observed warehouse reality*: physical `BASE TABLE` types, ordinal column indices, and row-count statistics (`stats.num_rows`).
3. **OpenLineage v1 `RunEvent`** holds *execution provenance*: a timestamped `START` or `COMPLETE` event tying specific input datasets (`thelook_orders_copy`, `thelook_products_copy`) to an output dataset (`retail_fct_orders_certified`) via a unique `runId`.

If you import only `manifest.json`, you miss physical drift (such as a model documented in Git whose table has never been profiled in `catalog.json`). Notice that in `data/dbt_sample/`, `retail_fct_orders_certified` appears in both `manifest.json` and `catalog.json` (`500` rows), whereas `fintech_loan_ledger` appears only in `manifest.json`. Merging both files surfaces that partial-catalog gap immediately instead of silently shipping stale row counts to downstream Conversational Analytics agents.

## End-to-End Ingestion Architecture

The local extractor produces two independent, idempotent payloads staged for two distinct Google Cloud APIs: bulk catalog enrichment via Cloud Storage and `CatalogService.CreateMetadataJob`, and execution lineage via `Lineage.ProcessOpenLineageRunEvent`.

```mermaid
flowchart LR
    M["manifest.json (Models, Meta, MetricFlow)"] --> EX["Local dbt Extractor (demo.py)"]
    C["catalog.json (Physical Types, num_rows)"] --> EX
    EX -->|"JSONL ImportItem lines"| GCS["GCS Staging Bucket (dbt_import.jsonl)"]
    GCS -->|"INCREMENTAL / FULL"| MJ["Dataplex metadataJobs (Entry + Custom Aspects)"]
    EX -->|"RunEvent < 5 MB check"| OL["Data Lineage API (processOpenLineageRunEvent)"]
    MJ --> KC["Knowledge Catalog (@bigquery + Custom Aspects)"]
    OL --> KC
    SQL["demo.sql (Read-Only GoogleSQL)"] -->|"Columns + MetricFlow Parity"| BQ["BigQuery (kc_ai_workshop)"]
    BQ -.->|"Auto-Registered System Entries"| KC
```

## Operational Sizing & Payload Contracts

Two quantitative checks govern production dbt ingestion pipelines before a single cloud RPC fires: **catalog coverage** (fraction of documented models backed by physical `catalog.json` stats) and **OpenLineage payload utilization** against the strict `5 MB` (`5,000,000` byte conservative cap below the 5 MiB request ceiling) `ProcessOpenLineageRunEvent` limit.

$$C_{\text{catalog}} = \frac{|M_{\text{manifest}} \cap M_{\text{catalog}}|}{|M_{\text{manifest}}|}, \qquad U_{\text{ol}} = \frac{\text{bytes}_{\text{UTF-8}}(\text{RunEvent})}{5{,}000{,}000}$$

In Python, both checks execute in a few lines with zero network overhead:

```python
catalog_coverage = len(set(manifest_models) & set(catalog_nodes)) / max(1, len(manifest_models))
ol_bytes = len(json.dumps(run_event, separators=(",", ":")).encode("utf-8"))
assert ol_bytes < 5_000_000, f"OpenLineage event exceeds 5 MB cap: {ol_bytes:,} bytes"
```

When you manage hundreds of wide models in a monorepo, a single combined `RunEvent` carrying column-level `schema` facets for every table can easily exceed `5,000,000` bytes and fail with `HTTP 400 / INVALID_ARGUMENT`. Emitting **one `RunEvent` per dbt model** (rather than one monolithic event for the entire DAG) keeps each payload to a few kilobytes and bounds retry blast radius.

## What Gets Emitted Into Knowledge Catalog

Each model in `data/dbt_sample/manifest.json` yields a JSONL line conforming to `dataplex_v1.ImportItem` (`entry`, `update_mask`, `aspect_keys`). Merging into `@bigquery` uses **enrichment-only** updates (`entry_sync_mode = NONE` or `INCREMENTAL` on custom entry groups) so your dbt job attaches curated business aspects without overwriting Google-managed physical schema metadata.

| Source Artifact Field | Target Knowledge Catalog Field / Aspect | Why Agents Need It |
| :--- | :--- | :--- |
| `nodes.*.description` | `entry.entrySource.description` | Explains table purpose in `search_entries` and `lookup_context` |
| `nodes.*.meta.{owner,tier,is_certified,refresh_cadence}` | `official-data-product-spec` custom aspect | Separates `GOLD` certified tables from `BRONZE_ADHOC` traps |
| `nodes.*.columns.*.{description,data_type}` + `catalog.json` index | `dbt-model-schema-doc` custom aspect (and optional column aspect paths) | Decodes cryptic columns like `dpd_bkt_cd`, `int_accr_bp`, and `woff_flg` |
| `metrics.net_realized_margin` (`filter`, `type`, `label`) | `dbt-metricflow-spec` custom aspect | Gives NL2SQL agents the exact exclusion predicate (`status NOT IN ('Cancelled', 'Returned')`) |
| `nodes.*.depends_on.nodes` (`sources` -> `model`) | OpenLineage v1 `RunEvent` `inputs` and `outputs` | Connects raw tables (`thelook_orders_copy`, `thelook_products_copy`) to certified facts |
| `catalog.json` `stats.num_rows.value` | `dbt-catalog-stats` aspect summary | Flags undocumented or empty materializations during CI checks |

### Sync Mode Selection (`metadataJobs`)

Choosing the wrong `MetadataJob.ImportJobSpec.SyncMode` is the most common operational bug during batch imports:

1. **`INCREMENTAL`:** Upserts only entries and aspects present in the staged JSONL file while leaving untouched entries in the target entry group intact. Use this mode for domain-scoped CI/CD deploys.
2. **`FULL`:** Treats the JSONL file as the complete source of truth for the declared `ImportJobScope` and **deletes** scoped entries or aspects omitted from the file. Reserve `FULL` for scheduled, whole-project reconciliation jobs gated by a non-empty file check.
3. **`NONE`:** Skips creating or deleting entries (`entry_sync_mode=NONE`) while still updating `aspect_sync_mode=INCREMENTAL`. Use this pair when enriching existing system-managed `@bigquery` entries so your pipeline never attempts to delete BigQuery-owned entries.

### Fully Qualified Name (FQN) Alignment for OpenLineage

Data Lineage stitches OpenLineage events onto Knowledge Catalog entries by matching dataset `namespace` and `name` to BigQuery FQNs (`bigquery:<project>.<dataset>.<table>`). In OpenLineage v1, emit `namespace: "bigquery"` and `name: "<project_id>.<dataset>.<table>"`. A mismatched project ID, uppercase region prefix, or trailing backtick creates orphan lineage nodes that never appear on the BigQuery table's lineage graph in Cloud Console.

### Example Emitted `ImportItem` & OpenLineage Shapes

Each line in the staged `dbt_import.jsonl` file carries one `entry`, explicit `aspectKeys`, and a scoped `updateMask` so Knowledge Catalog updates only the aspects declared by dbt:

```json
{
  "entry": {
    "name": "projects/<project>/locations/us/entryGroups/@bigquery/entries/bigquery.googleapis.com/projects/<project>/datasets/kc_ai_workshop/tables/retail_fct_orders_certified",
    "fullyQualifiedName": "bigquery:<project>.kc_ai_workshop.retail_fct_orders_certified",
    "aspects": {
      "<project>.us-central1.official-data-product-spec": {
        "data": {"owner": "retail-analytics", "tier": "GOLD", "is_certified": true}
      }
    }
  },
  "aspectKeys": ["<project>.us-central1.official-data-product-spec"],
  "updateMask": ["aspects", "entrySource.description"]
}
```

### Least-Privilege IAM Roles for Live CI/CD Ingestion

Grant only the minimum roles needed to the CI/CD service account running scheduled dbt metadata imports:

| Principal / Step | Minimum IAM Role | Scope |
| :--- | :--- | :--- |
| Upload `dbt_import.jsonl` to staging bucket | `roles/storage.objectCreator` | Dedicated staging prefix in GCS bucket |
| Dataplex service agent reads JSONL | `roles/storage.objectViewer` | Dedicated staging bucket |
| Launch `metadataJobs` import | `roles/dataplex.metadataJobOwner` + `roles/dataplex.catalogEditor` | Target project & custom aspect types |
| Submit OpenLineage v1 `RunEvent` | `roles/datalineage.producer` | Target project & lineage region |
| Execute read-only `demo.sql` verification | `roles/bigquery.jobUser` + `roles/bigquery.dataViewer` | Target dataset (`kc_ai_workshop`) |

## Key Files in This Lesson

| File | Purpose |
| :--- | :--- |
| [`demo.py`](demo.py) | Local dbt extractor (`manifest.json` + `catalog.json` + MetricFlow) emitting `metadataJobs` JSONL, `< 5 MB` OpenLineage v1 `RunEvent` dicts, and optional live read-only BigQuery verification |
| [`demo.sql`](demo.sql) | Single-statement read-only GoogleSQL verification checking synced columns, row counts, null counts, and `net_realized_margin` parity across both dbt models |
| [`demo.ipynb`](demo.ipynb) | Interactive 5-runtime notebook with extraction walkthrough, coverage plot, payload inspection, and live-ready BigQuery check |
| [`exercise.py`](exercise.py) | Hands-on learner template (`NotImplementedError` stubs) covering merge logic, JSONL serialization, OpenLineage events, and the `5 MB` payload guard |
| [`solution.py`](solution.py) | Complete reference implementation with offline dry-run verification and negative payload-size tests |

## Running the Lesson

Run offline extraction and SQL guardrail verification with zero cloud spend:

```bash
cd workshops/knowledge-catalog-conversational-ai
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.1_dbt_core_semantic_ingestion_and_openlineage/demo.py --print-plan
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.1_dbt_core_semantic_ingestion_and_openlineage/demo.py --dry-run
```

Verify the SQL file syntax offline and execute the reference solution checks:

```bash
../../tools/.venv/bin/python ../../tools/bq_dry_run.py 05_managed_connectivity_and_cross_cloud_federation/05.1_dbt_core_semantic_ingestion_and_openlineage/demo.sql
.venv/bin/python -B 05_managed_connectivity_and_cross_cloud_federation/05.1_dbt_core_semantic_ingestion_and_openlineage/solution.py --dry-run
```

When `GOOGLE_CLOUD_PROJECT` and Application Default Credentials (ADC) are configured with the seeded `kc_ai_workshop` dataset, run `demo.py` without `--dry-run` to execute a read-only BigQuery dry-run and bounded verification query (`maximum_bytes_billed >= 50 MiB`) against your live tables.

## Hands-On Exercise

Open [`exercise.py`](exercise.py) and implement the five functions raising `NotImplementedError`:

1. `merge_dbt_manifest_and_catalog`: Join model metadata from `manifest.json` with physical stats from `catalog.json` and track which models lack catalog snapshots.
2. `build_metadata_import_items`: Emit Knowledge Catalog `ImportItem` dicts mapping dbt `meta`, column docs, and MetricFlow metrics into custom aspect payloads (`aspect_keys` populated explicitly).
3. `build_openlineage_run_event`: Build a deterministic OpenLineage v1 `COMPLETE` `RunEvent` dict with `bigquery` namespace inputs/outputs and `schema` facets.
4. `enforce_openlineage_payload_cap`: Measure compact UTF-8 byte length and raise `ValueError` when an event meets or exceeds `5_000_000` bytes.
5. `build_dbt_sync_report`: Summarize model count, catalog coverage, MetricFlow metric count, JSONL byte size, and max OpenLineage event byte size.

Compare your implementation against [`solution.py`](solution.py) once your tests pass.

## 💥 Break-It & Production Guardrails

Use these failure scenarios to harden your dbt CI/CD metadata pipeline before enabling scheduled syncs:

1. **Accidental `FULL` sync with an empty manifest:** A failed `dbt parse` step writes a `0`-byte JSONL file to Cloud Storage. If `metadataJobs` runs with `aspect_sync_mode=FULL`, Knowledge Catalog wipes every scoped custom aspect across the entry group. *Guardrail:* Assert `len(items) > 0` before uploading to GCS, use `entry_sync_mode=NONE` + `aspect_sync_mode=INCREMENTAL` for `@bigquery` enrichment, and gate `FULL` reconciliation behind a minimum row-ratio threshold.
2. **Oversized OpenLineage `RunEvent` (`>= 5 MB`):** Attaching raw compiled SQL (`sql` facet) or hundreds of dataset schema facets into a single DAG-level event breaches the `ProcessOpenLineageRunEvent` 5 MB request cap and drops lineage silently if CI ignores non-2xx responses. *Guardrail:* Emit one event per model, strip verbose debug metadata, and call `enforce_openlineage_payload_cap()` prior to submission.
3. **Orphan lineage nodes from FQN drift:** Using `manifest.json` aliases without resolving the target BigQuery project ID or leaving backticks inside `dataset.name` breaks stitching to `@bigquery` entries. *Guardrail:* Normalize every OpenLineage dataset name to lowercase `project.dataset.table` with no backticks and validate against `kc_ai_lab.catalog_ops.build_bigquery_entry_name()`.
4. **Partial `catalog.json` coverage masked by defaults:** Replacing missing `stats.num_rows` with `0` fools agents and data stewards into believing `fintech_loan_ledger` is empty! *Guardrail:* Store `None` (absent) when a model is missing from `catalog.json` and surface `catalog_coverage < 1.0` as a warning in the sync report.
5. **Unbounded BigQuery verification costs:** Running verification queries against multi-terabyte production facts without `maximum_bytes_billed` can add surprise scan charges (at \$6.25 per TiB on-demand). *Guardrail:* Validate SQL read-only rules via `kc_ai_lab.sql_guard.validate_sql_guardrails()` and enforce `maximum_bytes_billed` on every BigQuery job.

## Official Documentation Links

| Topic | Official Google Cloud Documentation |
| :--- | :--- |
| Managed dbt Metadata Transfer | [Import metadata from dbt](https://docs.cloud.google.com/knowledge-catalog/docs/dbt-transfer) |
| Bulk Metadata Import (`metadataJobs`) | [Import metadata using a managed pipeline](https://docs.cloud.google.com/knowledge-catalog/docs/import-metadata) |
| Custom Source Ingestion | [Ingest metadata from custom sources](https://docs.cloud.google.com/knowledge-catalog/docs/ingest-custom-sources) |
| `metadataJobs` REST Reference | [REST Resource: `projects.locations.metadataJobs`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.metadataJobs) |
| OpenLineage Overview | [Import OpenLineage events](https://docs.cloud.google.com/knowledge-catalog/docs/open-lineage) |
| OpenLineage FQN Mapping | [OpenLineage data model mapping](https://docs.cloud.google.com/knowledge-catalog/docs/openlineage-mapping) |
| `processOpenLineageRunEvent` REST API | [Method: `projects.locations.processOpenLineageRunEvent`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/rest/v1/projects.locations/processOpenLineageRunEvent) |

## License

Copyright 2026 Eri Santos ([LinkedIn](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)). Licensed under the Apache License, Version 2.0.
