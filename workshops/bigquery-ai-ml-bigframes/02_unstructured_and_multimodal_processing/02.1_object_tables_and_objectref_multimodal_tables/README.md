# Lesson 02.1 — Object Tables & `ObjectRef` Multimodal Tables

**Module:** [Module 02 — Unstructured & Multimodal Processing](../README.md)
**Industry Vertical:** Insurance Claims, Financial Filings & Media (`gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/`, `bq_ai_workshop.insurance_claims_metadata`, `bq_ai_workshop.insurance_claims_objects`)
**Runtime Contract:** BigQuery (`US`), GCS Uniform Bucket-Level Access (UBLA) + Enforced PAP, GA `OBJ.*` Functions, `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 02](../../lectures/02_unstructured_multimodal_and_document_intelligence.md) · [ADR 02](../../architectures/02_unstructured_objectref_and_docai_adr.md) · [Cheatsheet 02](../../cheatsheets/02_unstructured_objectref_and_docai_reference.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

An insurance auto-collision claim is never a pure tabular record: each row links a policy number and repair reserve in BigQuery to a scanned PDF claim packet, bumper-damage PNG photos, and a call-center WAV clip stored in Cloud Storage. Copying binary files into base64 database blobs duplicates storage bills and breaks file-size caps, while storing bare `gs://` URL strings loses version pinning, IAM authorization, and metadata freshness.

BigQuery solves unstructured-to-structured unification through two zero-copy primitives:

1. **BigLake Object Tables (`CREATE EXTERNAL TABLE ... WITH CONNECTION`):** Auto-discover every object under a GCS prefix with optional cached metadata (`CMETA` / `max_staleness`), exposing `uri`, `generation`, `content_type`, `size`, `md5_hash`, `updated`, and a built-in `ref` (`ObjectRef`) column.
2. **Standard Tables with `ObjectRef` & `ARRAY<ObjectRef>` Columns (`OBJ.MAKE_REF`):** Co-locate relational business attributes (`claim_id`, `policy_id`, `estimated_repair_usd`) beside single or ordered arrays of version-aware GCS pointers—governed under BigQuery table IAM, row-level security, and time travel.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Create and query BigLake Object Tables over Cloud Storage prefixes without tripping the `FROM object_table AS ref` column-shadowing bug.
2. Construct, enrich, and inspect `ObjectRef` and `ARRAY<ObjectRef>` columns inside standard BigQuery tables using all five GA `OBJ.*` functions (`OBJ.MAKE_REF`, `OBJ.FETCH_METADATA`, `OBJ.GET_ACCESS_URL`, `OBJ.GET_READ_URL`, `OBJ.LIST`).
3. Distinguish delegated runtime URLs (`OBJ.GET_ACCESS_URL` `30 MIN`–`6 HOUR` vs. `OBJ.GET_READ_URL` `45`-minute Studio previews) from direct VPC Service Controls access (`OBJ.MAKE_REF(uri)` without an authorizer + caller `storage.objects.get`).
4. Enforce `ObjectRef` governance limits (`<= 20` Cloud Resource connections per project/region and `<= 5` external projects per query) with `bq_ai_lab.sql_guard`.

## 🧠 Intuition First

### Zero-Copy Pointer Overhead vs. Blob Duplication & Query Limits

- **What it does:** Keeps multi-megabyte PDFs, PNGs, and WAVs strictly inside Cloud Storage while storing compact `ObjectRef` metadata structs (`~300–500` bytes each) inside standard BigQuery rows, subject to hard connection (`<= 20`) and cross-project (`<= 5`) query limits.
- **Why you care:** Storing `100,000` `2 MiB` insurance damage photos as inline BigQuery `BYTES` balloons table scans to `200 GiB` per query (triggering costly full-table scans), whereas `ObjectRef` pointers scan only `~40 MiB` (`5,000x` smaller!) and fetch binary bytes from GCS only for rows that survive `WHERE` filtering.
- **Knob to turn:** Filter structured columns (`claim_type`, `estimated_repair_usd`) *before* calling `OBJ.GET_ACCESS_URL` or `AI.PARSE_DOCUMENT`, and consolidate GCS access through a single regional Cloud Resource Connection rather than proliferating connections across buckets.
- **Formula:**

$$\text{Scan Reduction Factor} = \frac{N \cdot S_{\text{blob}}}{N \cdot S_{\text{objectref}}} = \frac{S_{\text{blob}}}{S_{\text{objectref}}}, \qquad C_{\text{conn}} \le 20, \quad P_{\text{ext}} \le 5$$

- **Python intuition:**

```python
import numpy as np

# 100,000 claims x 2 MiB media vs 400 B ObjectRef pointer (5% survive WHERE filter)
n_claims, blob_bytes, ref_bytes, filter_rate = 100_000, 2 * 1024**2, 400, 0.05
inline_scan_gib = (n_claims * blob_bytes) / (1024**3)       # ~195.3 GiB scanned
objectref_scan_gib = (n_claims * ref_bytes) / (1024**3)     # ~0.037 GiB scanned (~5,243x smaller)
fetched_blobs = int(n_claims * filter_rate)                 # Only 5,000 blobs read from GCS
```

- **Worked example:** An adjuster filters `100,000` claims down to the `5%` (`5,000` rows) where `estimated_repair_usd > 3000`. With `ObjectRef`, BigQuery scans `< 40 MiB` of structured columns and fetches only `5,000` GCS objects downstream instead of reading `195 GiB` of binary data.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Multimodal AI Overview](../../../../learning/20-multimodal-ai/README.md) · [Images as Tokens (`20/01`)](../../../../learning/20-multimodal-ai/01_images_as_tokens.ipynb)

## Architecture & `ObjectRef` Access Modes

```mermaid
flowchart TB
    subgraph GCS["Cloud Storage - UBLA and Enforced PAP"]
        G1["Tier 2 Public - cymbal-pets images"]
        G2["Tier 3 Workshop - insurance claims PDF, PNG, WAV"]
    end

    subgraph RefLayer["BigQuery Zero-Copy Reference Plane"]
        OT["BigLake Object Table - alias AS product_obj, never AS ref"]
        ST["Standard Multimodal Table - ObjectRef and ARRAY of ObjectRef"]
        LIST["OBJ.LIST wildcard folder discovery"]
    end

    subgraph Access["Runtime Access Governance"]
        D1["Delegated URL - OBJ.GET_ACCESS_URL r or rw, 30m to 6h"]
        D2["Studio Thumbnail - OBJ.GET_READ_URL 45-min expiry"]
        D3["VPC-SC Direct - OBJ.MAKE_REF(uri) plus caller storage.objects.get"]
    end

    G1 --> OT
    G1 --> LIST
    G2 --> ST
    OT --> D1
    ST --> D1
    ST --> D2
    G2 --> D3
```

### Complete `OBJ.*` SQL Function Reference (All Verified GA)

| Function | Signature | Return Type & Behavior |
| :--- | :--- | :--- |
| **`OBJ.MAKE_REF`** | `OBJ.MAKE_REF(uri [, authorizer] [, version => ...] [, details => ...])` | Builds an `ObjectRef` `STRUCT`. Omit `authorizer` for **VPC-SC direct access** (caller `storage.objects.get`); pass `'${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'` for **delegated access**. |
| **`OBJ.FETCH_METADATA`** | `OBJ.FETCH_METADATA(objectref)` | Contacts GCS to populate `details.gcs_metadata` (`content_type`, `size`, `md5_hash`, `updated`). Non-fatal: missing objects report diagnostics in `details.errors`. |
| **`OBJ.GET_ACCESS_URL`** | `OBJ.GET_ACCESS_URL(objectref, mode [, duration])` | Returns `JSON` (`ObjectRefRuntime`) containing signed `read_url` (`'r'`) or `read_url` + `write_url` (`'rw'`). `duration` ranges from `INTERVAL 30 MINUTE` to `INTERVAL 6 HOUR` (default `6 HOUR`). |
| **`OBJ.GET_READ_URL`** | `OBJ.GET_READ_URL(objectref)` | Returns `STRUCT<url STRING, status STRING>` expiring in **`45` minutes**. BigQuery Studio renders image thumbnails inline directly from this column. |
| **`OBJ.LIST`** | `OBJ.LIST('gs://bucket/prefix/*.png')` | Table-valued function discovering matching GCS objects (`uri`, `ref`) on the fly without creating an Object Table first. |

### VPC Service Controls: Direct vs. Delegated Access

- **Delegated Access (`OBJ.MAKE_REF(uri, authorizer)` + `OBJ.GET_ACCESS_URL` / `OBJ.GET_READ_URL`):** Generates time-limited signed HTTPS URLs authorized by the Cloud Resource Connection service account (`roles/storage.objectViewer`). Required by `OBJ.GET_READ_URL` thumbnails and multimodal calls when callers do not hold direct bucket IAM.
- **Direct Access (`OBJ.MAKE_REF(uri)` without an authorizer):** Bypasses signed HTTPS URLs and evaluates the caller's own `storage.objects.get` IAM permission directly inside the VPC Service Controls perimeter. Use direct access when organization policies forbid signed URL egress.

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **`AS ref` Column Shadowing** | `SELECT OBJ.GET_ACCESS_URL(ref, 'r') FROM demo_cymbal_pet_images AS ref` | Table alias `ref` shadows the built-in `ref` `ObjectRef` column, causing a `STRUCT` type error. Always alias the table distinctly (`AS product_obj` or `AS claim_table`) and reference `product_obj.ref`. |
| **Signed URL Blocked in VPC-SC** | Calling `OBJ.GET_ACCESS_URL` inside a strict VPC-SC perimeter | Switch to direct-access `OBJ.MAKE_REF(uri)` (no authorizer) and grant callers `roles/storage.objectViewer` (`storage.objects.get`). |
| **Connection / Project Limit Overflow** | Querying `> 20` Cloud Resource connections or `> 5` external projects in one query | Caught proactively by `bq_ai_lab.sql_guard` (`OBJECTREF_CONNECTION_CAP_EXCEEDED`, `OBJECTREF_PROJECT_CAP_EXCEEDED`). Consolidate buckets under shared regional connections. |
| **Invalid `OBJ.GET_ACCESS_URL` Duration** | Passing `INTERVAL 5 MINUTE` or `INTERVAL 24 HOUR` | Enforce valid bounds: `INTERVAL 30 MINUTE` through `INTERVAL 6 HOUR`. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook building BigLake Object Tables, testing `OBJ.*` functions, assembling `ARRAY<ObjectRef>` claim packets, and verifying Break-It guardrails |
| [`demo.sql`](./demo.sql) | End-to-end SQL demo (`demo_cymbal_pet_images` Object Table, `OBJ.LIST`, `OBJ.MAKE_REF`, `OBJ.FETCH_METADATA`, `OBJ.GET_ACCESS_URL`, `OBJ.GET_READ_URL`, `ARRAY<ObjectRef>` packet table) |
| [`demo.py`](./demo.py) | Live-first Python CLI supporting `--print-plan`, `--sql-dry-run`, and guarded live execution with `bq_ai_lab.ledger` tracking |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge building a multi-attachment `ARRAY<ObjectRef>` claims packet table with direct vs. delegated access metadata |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the `ObjectRef` multimodal table builder is implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed tables, zero `AS ref` shadowing) |
| [`solution.py`](./solution.py) | Complete Python reference solution with live assertions |

```bash
# 1. Offline rendered SQL and guardrail check
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.1_object_tables_and_objectref_multimodal_tables/demo.py \
  --print-plan

# 2. Free live BigQuery dry-run byte estimation
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.1_object_tables_and_objectref_multimodal_tables/demo.py \
  --sql-dry-run

# 3. Guarded live execution
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.1_object_tables_and_objectref_multimodal_tables/demo.py
```

### Step-by-Step Walkthrough of `demo.sql` & `demo.py`

1. **BigLake Object Table Creation (`Statement 1`):** Registers `demo_cymbal_pet_images` over `gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png` using `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}` with `object_metadata = 'SIMPLE'`.
2. **Safe Aliasing Without `AS ref` Shadowing (`Statement 2`):** Queries `FROM demo_cymbal_pet_images AS product_obj` so `product_obj.ref` explicitly addresses the built-in `ObjectRef` column, generating both `OBJ.GET_ACCESS_URL(product_obj.ref, 'r', INTERVAL 1 HOUR)` (`ObjectRefRuntime` JSON) and `OBJ.GET_READ_URL(product_obj.ref)` (`45`-minute thumbnail preview URL).
3. **Ad-Hoc Discovery via `OBJ.LIST` (`Statement 3`):** Demonstrates zero-DDL wildcard GCS inspection via `OBJ.LIST('gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png')` without maintaining a persistent Object Table.
4. **Standard Multimodal Table with `ObjectRef` & `ARRAY<ObjectRef>` (`Statements 4–5`):** Builds `demo_insurance_claim_packets` combining relational claim reserves (`claim_id`, `policy_id`, `estimated_repair_usd`), single delegated `OBJ.MAKE_REF(asset_uri, '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}')`, direct VPC-SC `OBJ.MAKE_REF(asset_uri)` (no authorizer), `OBJ.FETCH_METADATA(...)` GCS freshness checks, and grouped `ARRAY_AGG(object_ref)` claim evidence arrays.
5. **Resource Lifecycle Tracking (`demo.py`):** Appends created tables (`demo_cymbal_pet_images`, `demo_insurance_claim_packets`) to `bq_ai_lab.ledger` so automated workshop teardown removes every transient table cleanly.

### Production Design & Governance Notes

- **Prefer Standard Tables + `ObjectRef` for Domain Records:** Use BigLake Object Tables for landing zones and bucket-wide discovery, then join or materialize validated pointers into standard BigQuery tables (`ObjectRef` / `ARRAY<ObjectRef>`) so row-level security, column masking, clustering, and time travel protect structured and unstructured fields together.
- **Pin Object Generations for Auditability:** For regulated insurance claims or financial filings, populate the `version` field on `OBJ.MAKE_REF` (or enable GCS Object Versioning) so an overwritten PDF cannot silently alter historical audit queries.
- **Stay Well Under Query Fan-Out Caps:** Centralize GCS buckets behind a small pool of regional Cloud Resource Connections (`<= 20` connections and `<= 5` external projects per query) and validate queries in CI with `bq_ai_lab.sql_guard`.

### Exercise Verification Checklist

Before comparing with `solution.sql` and `solution.py`, verify every requirement:

- [ ] Aliases every Object Table distinctly (`AS claim_table` or `AS product_obj`) and never writes `AS ref`.
- [ ] Builds an `ARRAY<ObjectRef>` evidence packet grouped by `policy_id` alongside both delegated (`authorizer`) and VPC-SC direct (`OBJ.MAKE_REF(uri)`) pointers.
- [ ] Calls `OBJ.FETCH_METADATA` and checks `details.gcs_metadata` (and `details.errors`) before downstream AI consumption.
- [ ] Uses `solution_` table prefixes and passes `tools/bq_dry_run.py`, `--print-plan`, and `--sql-dry-run`.

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Analyzing Multimodal Data | [Analyze Multimodal Data in BigQuery](https://docs.cloud.google.com/bigquery/docs/analyze-multimodal-data) |
| Object Tables Overview | [Introduction to Object Tables](https://docs.cloud.google.com/bigquery/docs/object-table-introduction) |
| Creating Object Tables | [Create and Query Object Tables](https://docs.cloud.google.com/bigquery/docs/object-tables) |
| `ObjectRef` Columns | [Store Unstructured Data in `ObjectRef` Columns](https://docs.cloud.google.com/bigquery/docs/objectref-columns) |
| Working with `ObjectRef` | [Work with `ObjectRef` Values](https://docs.cloud.google.com/bigquery/docs/work-with-objectref) |
| `OBJ.*` Functions Reference | [`ObjectRef` Functions Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/objectref_functions) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
