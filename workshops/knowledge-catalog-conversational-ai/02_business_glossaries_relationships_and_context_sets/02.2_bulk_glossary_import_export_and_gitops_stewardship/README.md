# Lesson 02.2 — Bulk Glossary Import/Export & GitOps Stewardship

Creating seven glossary terms interactively with `BusinessGlossaryServiceClient` takes seconds, but real enterprises govern hundreds of KPIs, thousands of column `EntryLink` edges, and quarterly reviews led by finance, risk, and operations stewards who do not write Python. Knowledge Catalog addresses both personas through two bulk workflows backed by Cloud Storage and `metadataJobs`: **NDJSON bulk import/export (`FULL` vs `INCREMENTAL`)** for GitOps CI/CD pipelines, and **Google Sheets round-trip import/export** for collaborative business stewardship.

**Foundations Bridge:** [06 · From EDA to data contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) shows how treating definitions and schemas as versioned artifacts makes breaking changes reviewable before release.

## 🧠 Intuition First

Suppose a global retail bank updates 40 credit-risk definitions every quarter. Running 400 sequential REST/gRPC calls from a developer laptop creates three operational headaches:

1. **Partial Failure Drift:** If call #217 fails because of a transient network drop or an expired token, the live glossary sits halfway between Q3 and Q4 definitions with no atomic review trail.
2. **Quota Throttling & Slowness:** Per-term CRUD RPCs hit write-rate quotas rapidly during large glossary migrations from legacy Data Catalog or third-party catalogs.
3. **Steward-Engineer Friction:** Actuaries and controllers review KPI wording comfortably in a spreadsheet or a crisp pull-request diff—not inside imperative SDK scripts.

Bulk `metadataJobs` replace imperative click-ops and loops with **declarative state synchronization**: you stage validated JSON-lines (`NDJSON`) files in a locked-down Cloud Storage bucket (`gs://<bucket>/metadata_jobs/...`), declare the exact `ImportJobScope` (which glossaries, `entry_link_types`, and `referenced_entry_scopes` are in play), choose `INCREMENTAL` or `FULL` sync mode, and let Knowledge Catalog ingest, log, and report row-level status asynchronously.

```mermaid
flowchart LR
    GIT["Git Repo (data/glossary_seed.json)"] --> DIFF["Deterministic GitOps Diff (PR Gate)"]
    SHEETS["Business Stewards (Google Sheets Round-Trip)"] -.Export / Review.-> GIT
    DIFF -->|Approved| NDJSON["Generate NDJSON Payload (Terms & EntryLinks)"]
    NDJSON --> GCS["GCS Staging (gs://BUCKET/metadata_jobs/, 14-day TTL)"]
    GCS --> JOB["CatalogServiceClient.create_metadata_job (type=IMPORT)"]
    JOB -->|SyncMode.INCREMENTAL| UP["Upsert Only (Safe Default)"]
    JOB -->|SyncMode.FULL| REP["Mirror Scope (Deletes Omitted Items!)"]
    UP --> CAT["Knowledge Catalog Glossary & EntryLinks"]
    REP --> CAT
```

## `SyncMode.FULL` vs `SyncMode.INCREMENTAL`

Choosing the wrong `entry_sync_mode` or `aspect_sync_mode` is the single highest-blast-radius mistake in bulk glossary management. Compare the two modes carefully before wiring CI pipelines:

| Attribute | `SyncMode.INCREMENTAL` | `SyncMode.FULL` |
| :--- | :--- | :--- |
| **New entries/links in GCS file** | Created | Created |
| **Existing entries/links in GCS file** | Updated (overwritten with file version) | Updated (overwritten with file version) |
| **Existing entries/links OMITTED from GCS file** | **Preserved untouched** | **DELETED within `ImportJobScope`** |
| **Ideal Workflow** | Pull-request feature additions, multi-team partial updates, incremental Sheets uploads | Authoritative single-source-of-truth GitOps releases holding 100% of a scoped glossary |
| **Blast Radius of Partial File** | Low (adds/updates only included rows) | **High** (a truncated 2-row file wipes the other 498 terms in scope!) |
| **Deletion Handling** | Requires explicit deletion API call or targeted retirement job | Removing a row from the full manifest deletes it automatically |

> [!CAUTION]
> **Never Run `SyncMode.FULL` on a Partial Patch File:** Always enforce a CI guard requiring: (1) an explicit deletion-ratio ceiling (for example, abort automatically if a `FULL` diff removes more than 20% of existing terms without a break-glass approval flag), and (2) `validate_only=True` dry-run checks before launching a live `FULL` `MetadataJob`.

### Constructing a Bulk `IMPORT` `MetadataJob` in Python

`CatalogServiceClient.create_metadata_job` accepts a `MetadataJob` specifying `type_=MetadataJob.Type.IMPORT`, `source_storage_uri`, `ImportJobScope`, `entry_sync_mode`, `aspect_sync_mode`, and `log_level`. Notice the verified fields in `google-cloud-dataplex==2.22.0`:

```python
from google.cloud import dataplex_v1
from kc_ai_lab.catalog_ops import get_catalog_client

spec_cls = dataplex_v1.MetadataJob.ImportJobSpec
job = dataplex_v1.MetadataJob(
    type_=dataplex_v1.MetadataJob.Type.IMPORT,
    import_spec=spec_cls(
        source_storage_uri=f"gs://{cfg.effective_bucket}/metadata_jobs/glossary_v1.jsonl",
        entry_sync_mode=spec_cls.SyncMode.INCREMENTAL,
        aspect_sync_mode=spec_cls.SyncMode.INCREMENTAL,
        log_level=spec_cls.LogLevel.INFO,
        scope=spec_cls.ImportJobScope(
            glossaries=[
                f"projects/{cfg.project_id}/locations/global/glossaries/kc-ai-enterprise-glossary"
            ],
            entry_link_types=[
                "projects/dataplex-types/locations/global/entryLinkTypes/definition",
                "projects/dataplex-types/locations/global/entryLinkTypes/synonym",
                "projects/dataplex-types/locations/global/entryLinkTypes/related",
            ],
            referenced_entry_scopes=[f"projects/{cfg.project_id}"],
        ),
    ),
)

client = get_catalog_client(cfg)
request = dataplex_v1.CreateMetadataJobRequest(
    parent=f"projects/{cfg.project_id}/locations/global",
    metadata_job_id="kc-ai-glossary-sync-001",
    metadata_job=job,
    validate_only=True,  # Flip to False after review
)
```

Exporting catalog metadata uses the mirror specification `MetadataJob.Type.EXPORT` with `ExportJobSpec(scope=ExportJobScope(projects=[...], entry_groups=[...]), output_path=f"gs://{cfg.effective_bucket}/exports/...")`. Notice that [`infra/main.tf`](../../infra/main.tf) already configures a **14-day automatic Cloud Storage lifecycle rule** on the `metadata_jobs/` and `exports/` prefixes so staging snapshots never accumulate unbounded storage cost.

### Anatomy of an NDJSON Glossary Import File

Bulk JSON import expects newline-delimited JSON (`NDJSON` / `.jsonl`) where each line encapsulates a standalone `entry` (or `entryLink`) record with `updateMask` or `aspectKeys` as needed. Keeping one JSON object per line sorted deterministically by ID makes `git diff` readable, enables streaming parsers to process large files in constant memory, and prevents malformed trailing commas.

```json
{"entry": {"entrySource": {"description": "SUM(net_amount) over retail_fct_orders_certified where status NOT IN ('Cancelled', 'Returned').", "displayName": "Active Order Revenue"}, "entryType": "projects/dataplex-types/locations/global/entryTypes/glossary-term", "name": "projects/PROJECT/locations/global/entryGroups/@dataplex/entries/projects/PROJECT/locations/global/glossaries/kc-ai-enterprise-glossary/terms/active-order-revenue", "parentEntry": "projects/PROJECT/locations/global/entryGroups/@dataplex/entries/projects/PROJECT/locations/global/glossaries/kc-ai-enterprise-glossary/categories/retail-kpis"}}
```

### Polling & Auditing Completed `metadataJobs`

Because `create_metadata_job` executes asynchronously, production CI scripts capture the returned long-running operation and verify `job.status.state` plus `job.import_result` counters (`created_entries`, `updated_entries`, `deleted_entries`, `recreated_entries`, `unchanged_entries`) before marking a release green:

```python
job = client.get_metadata_job(name=job_name)
print(
    f"state={job.status.state.name} | message={job.status.message} "
    f"| result={job.import_result}"
)
```

Exporting catalog snapshots on a nightly schedule into `gs://<bucket>/exports/` also provides fast point-in-time rollback if an unintended `FULL` sync ever slips past review.

## Google Sheets Round-Trip for Business Stewards

For quarterly business-domain attestations, Knowledge Catalog also provides first-class Google Sheets export and import workflows for both glossaries and entry links:

| Round-Trip Stage | Glossary Workflow | EntryLink Workflow | Steward Action |
| :--- | :--- | :--- | :--- |
| **1. Export Baseline** | Export existing glossary hierarchy (categories, terms, descriptions, labels) to Google Sheets | Export existing `definition`, `synonym`, and `related` links to Google Sheets | Capture current live catalog state before editing. |
| **2. Collaborative Review** | Edit term wording, add synonyms, mark deprecated terms with spreadsheet comments | Review mapped `dataset.table.column` paths and add missing KPI column bindings | Business owners & analysts review without needing CLI access. |
| **3. Validate & Import** | Import reviewed sheet back into Knowledge Catalog (`INCREMENTAL` recommended for partial tabs) | Import reviewed entry-link sheet after confirming target terms already exist | Run import job and inspect Cloud Logging entries for any rejected rows. |
| **4. Re-Sync to Git** | Snapshot approved definitions back into `data/glossary_seed.json` via pull request | Record updated `linked_columns` and `term_links` in Git | Keep Git as the auditable source of truth (no silent shadow edits). |

> [!TIP]
> **Order Matters During Sheets or JSON Imports:** Always import **glossaries, categories, and terms first**, and verify the job succeeds before importing **entry links** that reference those newly created terms. Otherwise, entry-link rows pointing to missing term entries fail validation.

## Deterministic GitOps Stewardship Diffs

In CI, raw JSON line diffs get noisy whenever keys reorder or synonyms shift positions. `diff_glossary_seeds(before, after)` in [`demo.py`](./demo.py) normalizes categories, terms, synonyms, linked columns, and term links into deterministic sets and outputs:

1. **Added / Removed / Modified Categories and Terms** (exact field-level delta).
2. **Added / Removed Column Bindings** (highlighting when a KPI shifts from one table/column to another).
3. **Recommended `SyncMode`:** Suggests `INCREMENTAL` when zero deletions occur, and warns loudly when deletions require either explicit per-resource delete RPCs or a reviewed `FULL` sync job.
4. **Safety Check:** Flags any modification referencing `TRAP_TABLES` (`tmp_retail_revenue_dump_v2`) or `RESTRICTED_TABLES` (`thelook_users_copy`, `kc_banking_customers_pii`) or duplicate case-insensitive synonyms.

## Lesson Files & Hands-On Workflow

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Generates deterministic NDJSON lines from `data/glossary_seed.json`, compiles `MetadataJob` (`IMPORT` + `EXPORT`) protos, runs a deterministic stewardship diff, and lists live metadata jobs when run with GCP credentials. |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-runtime notebook walking through NDJSON export generation, `FULL` vs `INCREMENTAL` diff analysis, `MetadataJob` proto validation, and live read-only job/bucket inspection. |
| [`exercise.py`](./exercise.py) | Learner stubs for implementing the bulk deletion circuit breaker, normalizing Google Sheets tabular rows into `glossary_seed` shape, and selecting the safest `SyncMode`. |
| [`solution.py`](./solution.py) | Reference implementation supporting `--print-plan`, `--dry-run`, and live read-only `list_metadata_jobs`. |

```bash
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.2_bulk_glossary_import_export_and_gitops_stewardship/demo.py --print-plan
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.2_bulk_glossary_import_export_and_gitops_stewardship/demo.py --dry-run
uv run python -B 02_business_glossaries_relationships_and_context_sets/02.2_bulk_glossary_import_export_and_gitops_stewardship/demo.py
```

## 💥 Break-It & Production Guardrails

- **Dataplex Service Agent Missing GCS Permissions (`403` Inside Job Status):** Even when *your* user account can upload to `gs://<bucket>/metadata_jobs/`, the async `metadataJobs` backend reads the bucket as the Google-managed Dataplex service agent (`service-<PROJECT_NUMBER>@gcp-sa-dataplex.iam.gserviceaccount.com`). Grant `roles/storage.objectViewer` for imports and `roles/storage.objectAdmin` (scoped to `exports/`) for exports.
- **Missing `referenced_entry_scopes` on Cross-Project EntryLinks:** Importing column `definition` links without listing the target BigQuery project in `ImportJobScope.referenced_entry_scopes` fails every link row. Explicitly enumerate every referenced project in scope.
- **Bucket Public Access or Legacy ACL Drift:** Never stage internal glossary definitions in a public bucket. [`infra/main.tf`](../../infra/main.tf) enforces `uniform_bucket_level_access = true` and `public_access_prevention = "enforced"`.
- **Reusing `metadata_job_id`:** `metadata_job_id` must be unique within the location (lowercase AIP-122 format). Include a content SHA-256 short hash or UTC timestamp slug in CI job IDs so retries are idempotent and traceable back to a Git commit.
- **Ignoring `LogLevel.DEBUG` During Troubleshooting:** Default `INFO` logs summarize counts; when a row fails during a bulk Sheets or JSON import, re-run a targeted `INCREMENTAL` test file with `LogLevel.DEBUG` (and consult the troubleshooting guide linked below) to retrieve exact line-level validation reasons.

## Official Knowledge Catalog Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Import/Export Overview | [Import and Export Glossaries & Entry Links Overview](https://docs.cloud.google.com/knowledge-catalog/docs/import-export-glossaries-entrylinks-overview) |
| Bulk JSON (`metadataJobs`) | [Import Glossaries and Entry Links Using JSON](https://docs.cloud.google.com/knowledge-catalog/docs/import-glossaries-entrylinks-json) |
| Sheets Glossary Import | [Import Glossaries Using Google Sheets](https://docs.cloud.google.com/knowledge-catalog/docs/import-glossaries-sheets) |
| Sheets Glossary Export | [Export Glossaries Using Google Sheets](https://docs.cloud.google.com/knowledge-catalog/docs/export-glossaries-sheets) |
| Sheets EntryLink Import | [Import Entry Links Using Google Sheets](https://docs.cloud.google.com/knowledge-catalog/docs/import-entrylinks-sheets) |
| Sheets EntryLink Export | [Export Entry Links Using Google Sheets](https://docs.cloud.google.com/knowledge-catalog/docs/export-entrylinks-sheets) |
| Troubleshooting Imports | [Troubleshoot Import and Export of Glossaries](https://docs.cloud.google.com/knowledge-catalog/docs/troubleshoot-import-export-glossaries) |
| General Metadata Export | [Export Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/export-metadata) |

## Next Lesson

Continue to [Lesson 02.3 — Data Relationships (`schema-join`) & Precedence](../02.3_data_relationships_schema_join_and_precedence/README.md) to govern cross-table joins with `dataplex-types.global.schema-join` and enforce deterministic override precedence.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
