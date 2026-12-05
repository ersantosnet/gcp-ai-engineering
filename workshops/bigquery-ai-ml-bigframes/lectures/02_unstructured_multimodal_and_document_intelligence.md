# Lecture 02: Unstructured Data, ObjectRef Multimodal Tables, Document Intelligence, and Python UDFs

**Module Alignment:** [`02_unstructured_and_multimodal_processing`](../02_unstructured_and_multimodal_processing/) (Lessons `02.1` through `02.4`)
**Industry Vertical:** Insurance Claims, Financial Filings, and Media (`cymbal-pets`, `SampleDocuments`, synthetic claim PDFs, damage PNGs, and call-center WAVs)
**Runtime Contract:** Google Cloud BigQuery (`US`), GCS with UBLA + enforced PAP, Document AI Layout Parser (`bq-created-layout-parser`), Vertex AI Gemini (`gemini-3.8-flash`), Cloud AI Services, Persistent BigQuery Python UDFs
**Companion Navigation:** [Lectures Hub](./README.md) · [ADR 02](../architectures/02_unstructured_objectref_and_docai_adr.md) · [Cheatsheet 02](../cheatsheets/02_unstructured_objectref_and_docai_reference.md) · [Setup Compass](../00_setup_and_bigquery_ai_compass.ipynb)

## Engineering Problem

An insurance claims desk processing an auto collision never works with tabular SQL alone. Each claim joins structured policy limits in BigQuery with a scanned police report PDF, four bumper-damage photos in Cloud Storage, and a recorded call-center WAV clip. Legacy data platforms fractured this workflow across four disconnected failure modes:

1. **Out-of-Band Blob Pipelines:** Engineers copied files from Cloud Storage onto worker VMs, ran third-party OCR libraries that scrambled multi-column financial tables, and inserted loose text into BigQuery without tracking GCS object generation versions or row-level access controls.
2. **Duplicate Document AI Billing:** Calling chunking directly over raw GCS PDFs on every RAG chunk-size experiment (`chunk_size = 256`, `512`, `1024`) re-parsed the same PDFs multiple times, multiplying per-page Document AI costs.
3. **VPC Service Controls Signed-URL Rejections and Quota Collisions:** Delegated access URLs (`OBJ.GET_ACCESS_URL` and `OBJ.GET_READ_URL`) fail inside strict VPC-SC perimeters that disallow signed HTTPS URLs, while sprawling multi-bucket queries hit BigQuery's `20` Cloud Resource Connection limit or `5` external-project cap.
4. **Ephemeral Python UDF Failures and `AS ref` Shadowing:** Declaring `CREATE TEMP FUNCTION ... LANGUAGE python` fails BigQuery compilation because Python UDFs must be persistent dataset-scoped routines, and aliasing an Object Table `FROM obj_table AS ref` shadows the built-in `ref` `ObjectRef` column.

BigQuery's multimodal stack unifies unstructured files and relational schemas directly inside standard tables via `ObjectRef`, GA document intelligence (`AI.PARSE_DOCUMENT` + `AI.CHUNK_DOCUMENT`), multimodal Gemini calls, native image SQL transforms, Cloud AI remote models, and persistent `LANGUAGE python` UDFs.

## Core Mental Model

Think of `ObjectRef` as a **typed, version-aware pointer column** that lives right beside `claim_id`, `policy_limit_usd`, and `incident_date` inside a standard BigQuery table. The binary bytes stay in Cloud Storage (zero storage duplication), while BigQuery governs metadata (`uri`, `version`, `authorizer`, `details`) under standard table IAM, row-level security, and time travel.

```mermaid
flowchart TB
    subgraph GCS["Cloud Storage - Uniform Bucket-Level Access and Enforced PAP"]
        F1["PDFs - Insurance Claims and SEC 10-K Filings"]
        F2["PNGs - Damage Inspection and Product Images"]
        F3["WAVs - Call-Center Audio Clips"]
    end

    subgraph RefLayer["BigQuery Reference Plane"]
        OT["BigLake Object Table - CMETA Metadata Cache"]
        ST["Standard Multimodal Table - ObjectRef and ARRAY of ObjectRef"]
        ACC["OBJ.GET_ACCESS_URL ObjectRefRuntime or Direct VPC-SC OBJ.MAKE_REF"]
    end

    subgraph Engines["Unstructured Processing Engines"]
        E1["AI.PARSE_DOCUMENT GA raw-docai -> Persisted JSON -> AI.CHUNK_DOCUMENT GA"]
        E2["Multimodal AI.GENERATE and AI.CLASSIFY with gemini-3.8-flash"]
        E3["ML.DECODE_IMAGE, ML.RESIZE_IMAGE, ML.CONVERT_COLOR_SPACE"]
        E4["Cloud AI Remote Models - ML.TRANSCRIBE, ML.ANNOTATE_IMAGE, ML.TRANSLATE"]
        E5["Persistent LANGUAGE python UDF and Cloud Run REMOTE FUNCTION"]
    end

    GCS --> OT
    GCS --> ST
    OT --> ST
    ST --> ACC
    ST --> E1
    ACC --> E2
    ACC --> E3
    ACC --> E4
    E1 --> E5
```

Four architectural principles anchor Module `02`:

1. **Object Tables for Discovery, `ObjectRef` Tables for Composition:** Object Tables index every file under a GCS URI prefix with optional cached metadata (`max_staleness` via `CMETA`). Materialize `ObjectRef` (or `ARRAY<ObjectRef>` for ordered multi-photo claims or video frames) into standard BigQuery tables when joining unstructured media with transactional records.
2. **Parse Once (`raw-docai`), Chunk Many:** `AI.PARSE_DOCUMENT` (`GA`) supports two output schemas: `layout-v1` (default flat reading-order blocks) and `raw-docai` (full hierarchical layout JSON). Always persist `raw-docai` JSON once into a BigQuery table before experimenting with `AI.CHUNK_DOCUMENT` (`GA`, `chunk_size` `1..2000`) so Document AI page charges happen exactly once.
3. **Hard Document AI Boundaries:** `AI.PARSE_DOCUMENT` caps each PDF at `130` pages, offers no page-range selection, excludes `europe-west2` and `europe-west6`, incurs per-page Document AI Layout Parser billing with zero idle holding fee, and requires `roles/documentai.editor` on the connection SA for first-run auto-provisioning of `bq-created-layout-parser` (downgradable to `roles/documentai.viewer` in steady state).
4. **In-Warehouse Python vs. Cloud Run Remote Functions:** Use persistent dataset-scoped `CREATE OR REPLACE FUNCTION ... LANGUAGE python` for pure-Python parsing, checksums, and PyPI data transformations without deploying containers, and reserve Cloud Run `REMOTE FUNCTION`s for external microservices or custom binaries.

## Intuition First

Two cost and capacity models determine how to design document parsing and multimodal table schemas cleanly.

### Parse-Once vs. Re-Parse Document AI Cost Scaling

- **What it does:** Compares calling `AI.CHUNK_DOCUMENT` directly on raw GCS files across $K$ chunk-size tuning runs versus calling `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "raw-docai"}')` once and running `AI.CHUNK_DOCUMENT` on the stored JSON column $K$ times.
- **Why you care:** Document AI Layout Parser bills per parsed page. Tuning chunk sizes ($256$, $512$, $768$, $1024$) directly over 1,000 10-page filings bills $40{,}000$ pages instead of $10{,}000$ pages, quadrupling parsing cost while producing identical layout trees.
- **Knob to turn:** Always materialize `parsed_document JSON` via `AI.PARSE_DOCUMENT(claim_pdf_ref, ..., options => JSON '{"schema": "raw-docai"}')` into a permanent table before calling `AI.CHUNK_DOCUMENT`.
- **Formula:**
  $$\text{Total Parse Spend} = \begin{cases} K \cdot D \cdot P \cdot R_{\text{page}} & \text{direct re-parsing} \cr D \cdot P \cdot R_{\text{page}} & \text{parse-once into } \texttt{raw-docai} \end{cases}$$
- **Python intuition:**
  ```python
  docs, avg_pages, experiments, rate_per_page = 1_000, 10, 4, 0.01
  direct_usd = experiments * docs * avg_pages * rate_per_page  # USD 400.00
  parse_once_usd = docs * avg_pages * rate_per_page            # USD 100.00 (4x cheaper)
  ```
- **Go deeper:** [Document understanding (`20/03`)](../../../learning/20-multimodal-ai/03_document_understanding.ipynb) · [Parsing and chunking (`13/02`)](../../../learning/13-retrieval-augmented-generation/02_parsing_and_chunking.ipynb)

### Multimodal Token Equivalent Sizing (`Images as Tokens`)

- **What it does:** Estimates input token consumption when passing `ObjectRefRuntime` images or multi-page PDFs into `AI.GENERATE` alongside text prompts.
- **Why you care:** Unresized 4K damage photos or 100-page PDFs consume far more context window and token budget than downsampled inspection frames or targeted `AI.CHUNK_DOCUMENT` slices.
- **Knob to turn:** Resize vision tensors with `ML.RESIZE_IMAGE` for imported vision models, or parse and chunk long PDFs (`AI.PARSE_DOCUMENT` -> `AI.CHUNK_DOCUMENT`) before sending top-relevant passages to Gemini.
- **Python intuition:**
  ```python
  # Estimate token budget for 250 claims x (3 images @ ~258 tokens + 400 prompt tokens)
  claims, imgs_per_claim, img_tokens, text_tokens = 250, 3, 258, 400
  total_in_tokens = claims * (imgs_per_claim * img_tokens + text_tokens)  # 293,500 tokens
  ```
- **Go deeper:** [Images as tokens (`20/01`)](../../../learning/20-multimodal-ai/01_images_as_tokens.ipynb) · [Audio and speech (`20/04`)](../../../learning/20-multimodal-ai/04_audio_and_speech.ipynb)

### Worked Example: Checking Platform Guardrails on a 3-Document Insurance Batch

Suppose an insurance batch contains 3 PDFs (`insurance_claim_auto_001.pdf` with 2 pages, `sec_10k_acme_q4.pdf` with 3 pages, and a legacy policy manual with 185 pages) deployed in region `US` across 2 Cloud Resource Connections in 1 project.

| Check | Measured Value | Platform Limit | Verdict |
| :--- | :---: | :---: | :--- |
| Region compatibility (`US`) | `US` | Excludes `europe-west2`, `europe-west6` | Pass |
| Cloud Resource Connections | `2` | `<= 20` per project and region | Pass |
| External GCS projects | `1` | `<= 5` external projects per query | Pass |
| Claim PDF (`2` pages) and 10-K (`3` pages) | `<= 130` pages | `130`-page hard max (no page-range selection) | Pass |
| Legacy policy manual (`185` pages) | `185 > 130` | Exceeds `130`-page cap | Must split PDF upstream in GCS before `AI.PARSE_DOCUMENT` |

```python
page_counts = {"claim_001.pdf": 2, "sec_10k.pdf": 3, "policy_manual.pdf": 185}
blocked = [name for name, pages in page_counts.items() if pages > 130]  # ['policy_manual.pdf']
```

## BigQuery Engine Internals

### ObjectRef Functions (`OBJ.*`) and VPC Service Controls

BigQuery provides four core `ObjectRef` functions:

1. **`OBJ.MAKE_REF(uri [, authorizer] [, version => ...] [, details => ...])`:** Constructs an `ObjectRef` struct pointing to a `gs://` URI. Omitting `authorizer` creates a **direct-access** reference checked against caller `storage.objects.get` IAM—required inside strict VPC Service Controls perimeters that disallow signed HTTPS URLs. Passing `authorizer => 'my-project-id.us.bq_ai_conn'` enables delegated access via the connection's service account (`roles/storage.objectViewer`).
2. **`OBJ.FETCH_METADATA(objectref)`:** Queries Cloud Storage for `content_type`, `size`, `md5_hash`, and `updated` timestamp, populating `details.gcs_metadata`. Failed lookups record diagnostics inside `details.errors` rather than crashing the batch.
3. **`OBJ.GET_ACCESS_URL(objectref, mode [, duration])`:** Emits `ObjectRefRuntime` JSON with signed `read_url` (`mode => 'r'`) or read+write URLs (`mode => 'rw'`), valid for `INTERVAL 30 MINUTE` through `INTERVAL 6 HOUR` (default 6 hours).
4. **`OBJ.GET_READ_URL(objectref)`:** Emits `STRUCT<url STRING, status STRING>` expiring in `45` minutes; BigQuery Studio renders image thumbnails inline when inspecting this column.

### Document Intelligence (`AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT`, `ML.PROCESS_DOCUMENT`)

- **`AI.PARSE_DOCUMENT` (`GA`):** Takes a GCS URI or `ObjectRef` directly as argument 1 (never `OBJ.GET_ACCESS_URL` `JSON`) and auto-provisions a managed Document AI layout parser (`bq-created-layout-parser`) on first execution when the Cloud Resource Connection service account holds `roles/documentai.editor`. After initial provisioning, production security teams downgrade the binding to `roles/documentai.viewer`. Selecting `options => JSON '{"schema": "layout-v1"}'` yields flat reading-order blocks; `options => JSON '{"schema": "raw-docai"}'` yields hierarchical Document AI JSON required by `AI.CHUNK_DOCUMENT`.
- **`AI.CHUNK_DOCUMENT` (`GA`):** Accepts a GCS glob, Object Table, `ObjectRef` column named `ref`, or persisted `parsed_document JSON` column, returning `chunk_id`, `start_page`, `end_page`, `content`, `status`, `ref`, and `parsed_document`. `chunk_size` accepts `1..2000` tokens.
- **`ML.PROCESS_DOCUMENT` (`GA`):** Targets specialized pre-created Document AI processors (Invoice, Form, Bank Statement, OCR) via `CREATE MODEL ... REMOTE` when deterministic form-field extraction is required.

### Cloud AI Service Remote Models vs. Persistent `LANGUAGE python` UDFs

- **Cloud AI Remote Models (`GA`):** Declare `CREATE MODEL ... REMOTE WITH CONNECTION ... OPTIONS (remote_service_type = 'CLOUD_AI_SPEECH_TO_TEXT_V2' | 'CLOUD_AI_VISION_V1' | 'CLOUD_AI_TRANSLATE_V3' | 'CLOUD_AI_NATURAL_LANGUAGE_V1')` to invoke `ML.TRANSCRIBE`, `ML.ANNOTATE_IMAGE`, `ML.TRANSLATE` (requires `roles/cloudtranslate.user`), and `ML.UNDERSTAND_TEXT`.
- **BigQuery Python UDFs (`GA`):** Executed inside managed BigQuery Python runtimes (`runtime_version = 'python-3.11'`) with optional `packages = [...]` PyPI libraries. Empirically locked rule: **`CREATE TEMP FUNCTION ... LANGUAGE python` is unsupported in BigQuery**; always deploy persistent dataset-scoped functions (`CREATE OR REPLACE FUNCTION \`project.dataset.fn\`(...)`).

## Production Reference Architecture

```mermaid
sequenceDiagram
    autonumber
    participant Claims as "Insurance Claims Table with ObjectRef"
    participant DocAI as "AI.PARSE_DOCUMENT raw-docai"
    participant Chunk as "AI.CHUNK_DOCUMENT chunk_size=600"
    participant Gemini as "Multimodal AI.GENERATE - gemini-3.8-flash"
    participant PyUDF as "Persistent LANGUAGE python UDF"

    Claims->>DocAI: "Parse claim PDF once via bq_ai_conn"
    DocAI-->>Claims: "Persist raw-docai JSON in parsed_claims"
    Claims->>Chunk: "Slice parsed_document into page-tracked chunks"
    Chunk-->>Claims: "Emit chunk_id, start_page, end_page, content"
    Claims->>Gemini: "Jointly inspect damage PNG ObjectRefRuntime plus claim summary"
    Gemini-->>Claims: "Return typed damage_severity, estimated_repair_usd"
    Claims->>PyUDF: "Normalize policy identifier and checksum in persistent Python UDF"
    PyUDF-->>Claims: "Governed claims intelligence table"
```

## Annotated Code Walkthrough

```sql
-- 1. Build a standard multimodal table combining structured claim fields and ObjectRef
CREATE OR REPLACE TABLE `my-project-id.bq_ai_workshop.claims_multimodal` AS
SELECT
  'CLM-2026-001' AS claim_id,
  'AUTO-COLLISION' AS claim_type,
  12500.0 AS policy_limit_usd,
  OBJ.FETCH_METADATA(
    OBJ.MAKE_REF(
      'gs://my-project-id-bq-ai-workshop/multimodal_samples/pdfs/insurance_claim_auto_001.pdf',
      'my-project-id.us.bq_ai_conn'
    )
  ) AS claim_pdf_ref,
  OBJ.FETCH_METADATA(
    OBJ.MAKE_REF(
      'gs://my-project-id-bq-ai-workshop/multimodal_samples/images/insurance_bumper_damage.png',
      'my-project-id.us.bq_ai_conn'
    )
  ) AS damage_photo_ref;

-- 2. Parse PDF once into raw-docai JSON, then chunk with AI.CHUNK_DOCUMENT
CREATE OR REPLACE TABLE `my-project-id.bq_ai_workshop.parsed_claim_docs` AS
SELECT
  claim_id,
  claim_pdf_ref AS ref,
  AI.PARSE_DOCUMENT(
    claim_pdf_ref,
    connection_id => 'my-project-id.us.bq_ai_conn',
    options => JSON '{"schema": "raw-docai"}'
  ) AS parsed_document
FROM `my-project-id.bq_ai_workshop.claims_multimodal`;

SELECT chunk_id, start_page, end_page, content, status
FROM AI.CHUNK_DOCUMENT(
  (SELECT ref, parsed_document FROM `my-project-id.bq_ai_workshop.parsed_claim_docs`),
  chunk_size => 600
);

-- 3. Joint multimodal assessment over structured claim + damage photo ObjectRefRuntime
SELECT
  claim_id,
  AI.GENERATE(
    (
      'Assess visible exterior damage and whether repair likely exceeds USD 5,000:',
      OBJ.GET_ACCESS_URL(damage_photo_ref, 'r')
    ),
    endpoint => 'gemini-3.8-flash',
    output_schema => 'severity STRING, affected_panel STRING, likely_exceeds_5k BOOL'
  ) AS visual_triage
FROM `my-project-id.bq_ai_workshop.claims_multimodal`;

-- 4. Persistent BigQuery Python UDF (dataset-scoped; never CREATE TEMP FUNCTION)
CREATE OR REPLACE FUNCTION `my-project-id.bq_ai_workshop.extract_claim_year`(claim_id STRING)
RETURNS INT64
LANGUAGE python
OPTIONS (runtime_version = 'python-3.11', entry_point = 'extract_claim_year')
AS r"""
import re

def extract_claim_year(claim_id: str) -> int | None:
    if not claim_id:
        return None
    match = re.search(r"(20\d{2})", claim_id)
    return int(match.group(1)) if match else None
""";
```

### Why Every Line Matters

- **Zero `AS ref` Table Aliasing:** Aliasing the ObjectRef column `claim_pdf_ref AS ref` inside `SELECT` (rather than aliasing `FROM table AS ref`) keeps `ref` cleanly bound to the `ObjectRef` struct expected by `AI.CHUNK_DOCUMENT`.
- **Single-Run `raw-docai` Persistence:** Persisting `parsed_document` lets downstream RAG teams vary `chunk_size` from `256` to `2000` without incurring repeat Document AI fees.
- **Persistent `LANGUAGE python` Routine:** Dataset-scoped `CREATE OR REPLACE FUNCTION` passes live BigQuery dry-run cleanly and works with `tools/bq_dry_run.py`'s triple-quoted string scanner.

## Break-It Forensics

| Lesson | Failure Mode | Symptom / Error Signature | Root Cause | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`02.1`** | Aliasing Object Table `FROM cymbal_images AS ref` | `Field name uri does not exist` or ambiguous `ref` resolution | Table alias `ref` shadows the built-in `ref` `ObjectRef` column | Use a distinct table alias (`AS imgs`) and reference `imgs.ref` |
| **`02.1`** | Calling `OBJ.GET_ACCESS_URL` inside strict VPC-SC perimeter | `403` VPC-SC egress denial on signed URLs | Signed HTTPS URLs traverse restricted perimeter boundaries | Use direct access `OBJ.MAKE_REF(uri)` (no authorizer) with caller `storage.objects.get` |
| **`02.2`** | Passing `layout-v1` JSON into `AI.CHUNK_DOCUMENT` | Chunking error or missing layout hierarchy | `AI.CHUNK_DOCUMENT` consumes `raw-docai` JSON or raw `ObjectRef` | Pass `ObjectRef` directly with `options => JSON '{"schema": "raw-docai"}'` on `AI.PARSE_DOCUMENT` |
| **`02.2`** | Calling `AI.PARSE_DOCUMENT` in `europe-west2` or on a `150`-page PDF | Regional unsupported error or `130`-page ceiling error | `AI.PARSE_DOCUMENT` excludes `europe-west2`/`europe-west6` and caps at `130` pages | Run parsing in supported regions (`US`/`EU`) and split PDFs `> 130` pages upstream |
| **`02.4`** | Declaring `CREATE TEMP FUNCTION ... LANGUAGE python` | `CREATE TEMP FUNCTION with language "python" is not supported` | BigQuery requires dataset-scoped persistent Python UDFs | Use `CREATE OR REPLACE FUNCTION \`project.dataset.fn\`(...) LANGUAGE python` |

## Decision Matrix

| Task | Choose | Avoid | Reason |
| :--- | :--- | :--- | :--- |
| Bulk-index a bucket prefix of images/PDFs | BigLake Object Table (`CMETA`) | Manual CSV path lists | Automatically tracks GCS generation, MD5, content type, and stale metadata |
| Join policy rows with multiple claim photos | Standard table with `ARRAY<ObjectRef>` | Separate unjoined Object Tables | Preserves row-level ordering, ACLs, and time travel in one table |
| Layout-aware PDF parsing for RAG | `AI.PARSE_DOCUMENT(raw-docai)` + `AI.CHUNK_DOCUMENT` | Calling `AI.CHUNK_DOCUMENT` on raw GCS repeatedly | Parses once, retains `start_page`/`end_page`, zero idle processor fee |
| Specialized tax/bank-statement extraction | `ML.PROCESS_DOCUMENT` (Document AI Form/Bank processor) | Generic OCR | Deterministic schema tailored to regulated document templates |
| Vision tensor preprocessing for ONNX/TF models | `ML.DECODE_IMAGE` + `ML.RESIZE_IMAGE` + `ML.CONVERT_COLOR_SPACE` | Pulling raw PNG bytes to Python | Runs distributed image tensor transforms inside BigQuery slots |
| Custom Python string/domain logic | Persistent `LANGUAGE python` UDF | Cloud Run `REMOTE FUNCTION` | Eliminates container deployment and HTTP hop latency |

## Lesson Implementation Map

| Lesson Directory | Core Primitives | Datasets and Assets | Verification Invariants |
| :--- | :--- | :--- | :--- |
| `02.1_object_tables_and_objectref_multimodal_tables` | Object Tables (`CMETA`), `ObjectRef`, `ARRAY<ObjectRef>`, `OBJ.MAKE_REF`/`FETCH_METADATA`/`GET_ACCESS_URL`/`GET_READ_URL` | `cymbal-pets/images/`, synthetic claim files | Zero `AS ref` shadowing; `20`-conn / `5`-proj & VPC-SC rules verified |
| `02.2_document_intelligence_parse_and_chunk` | `AI.PARSE_DOCUMENT` (`layout-v1` vs. `raw-docai`), `AI.CHUNK_DOCUMENT`, `ML.PROCESS_DOCUMENT` | `insurance_claim_auto_001.pdf`, `sec_10k_acme_q4.pdf`, `lending_bankstatement.pdf` | Parse-once `raw-docai` -> `AI.CHUNK_DOCUMENT`; `130`-page & region guards enforced |
| `02.3_multimodal_gemini_and_image_sql_transforms` | Multimodal `AI.GENERATE`/`CLASSIFY`/`IF`, `ML.DECODE_IMAGE`, `ML.RESIZE_IMAGE`, `ML.CONVERT_COLOR_SPACE`, `ML.CONVERT_IMAGE_TYPE` | `insurance_bumper_damage.png`, `claims_call_center_001.wav`, claim PDFs | Multimodal `ObjectRefRuntime` prompts and image tensor pipeline validated |
| `02.4_cloud_ai_services_python_udfs_and_remote_fns` | `ML.ANNOTATE_IMAGE`, `ML.TRANSCRIBE`, `ML.TRANSLATE` (`roles/cloudtranslate.user`), `ML.UNDERSTAND_TEXT`, persistent `LANGUAGE python` UDF, Cloud Run `REMOTE FUNCTION` | `claims_call_center_001.wav`, synthetic claims | Zero `CREATE TEMP FUNCTION ... LANGUAGE python`; triple-quoted UDF dry-runs cleanly |

## Self-Check Review Questions

1. **IAM Downgrade Lifecycle:** Why does Terraform initially bind `roles/documentai.editor` on the BigQuery Cloud Resource Connection service account for `AI.PARSE_DOCUMENT`, and what least-privilege role should replace it in steady-state production?
2. **Parse-Once Economics:** An analyst runs `5` RAG chunking experiments (`chunk_size` = 256, 400, 512, 768, 1024) over `400` 15-page filings. How many Document AI pages are billed under direct re-chunking versus persisting `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "raw-docai"}')` once?
3. **VPC-SC Failure Analysis:** Why does `OBJ.GET_READ_URL(ref)` fail inside a locked-down VPC Service Controls perimeter, and what alternative `OBJ.MAKE_REF` pattern succeeds?
4. **Python UDF Constraint:** A teammate copies a JavaScript `CREATE TEMP FUNCTION` header and changes the language to `LANGUAGE python`. What happens on BigQuery dry-run, and how do you fix it?

## Worked Review Solutions

1. **IAM Downgrade Lifecycle:** On the first `AI.PARSE_DOCUMENT` invocation in a project, BigQuery auto-provisions the managed `bq-created-layout-parser` Document AI processor, which requires `roles/documentai.editor`. Once that processor exists, production teams downgrade the connection service account to `roles/documentai.viewer` so routine queries hold read/invoke permissions without processor-creation privileges.
2. **Parse-Once Economics:** Direct re-chunking parses $5 \times 400 \times 15 = 30{,}000$ pages. Persisting `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "raw-docai"}')` into a table first bills exactly $400 \times 15 = 6{,}000$ pages (an 80% reduction in Document AI charges) because all five `AI.CHUNK_DOCUMENT` passes read the cached `parsed_document JSON`.
3. **VPC-SC Failure Analysis:** `OBJ.GET_READ_URL` and `OBJ.GET_ACCESS_URL` mint signed HTTPS URLs for delegated access, which strict VPC-SC perimeters reject. Constructing a direct-access reference via `OBJ.MAKE_REF(uri)` (omitting the authorizer connection) authorizes reads directly through caller `storage.objects.get` IAM inside the perimeter.
4. **Python UDF Constraint:** BigQuery rejects `CREATE TEMP FUNCTION ... LANGUAGE python` with `CREATE TEMP FUNCTION with language "python" is not supported`. Replace it with a persistent dataset-scoped `CREATE OR REPLACE FUNCTION \`${PROJECT_ID}.${BQ_DATASET}.fn_name\`(...) RETURNS ... LANGUAGE python OPTIONS (runtime_version='python-3.11', entry_point='...') AS r"""..."""`.

## Official Documentation References

- [Analyze Multimodal Data in BigQuery](https://docs.cloud.google.com/bigquery/docs/analyze-multimodal-data)
- [Multimodal Data SQL Tutorial](https://docs.cloud.google.com/bigquery/docs/multimodal-data-sql-tutorial)
- [Object Tables Introduction](https://docs.cloud.google.com/bigquery/docs/object-table-introduction)
- [ObjectRef Columns](https://docs.cloud.google.com/bigquery/docs/objectref-columns)
- [Work with ObjectRef](https://docs.cloud.google.com/bigquery/docs/work-with-objectref)
- [ObjectRef Functions Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/objectref_functions)
- [Choose a Document Processing Function](https://docs.cloud.google.com/bigquery/docs/choose-document-processing-function)
- [AI.PARSE_DOCUMENT Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-parse-document)
- [AI.CHUNK_DOCUMENT Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-chunk-document)
- [ML.PROCESS_DOCUMENT Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-process-document)
- [ML.DECODE_IMAGE Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-decode-image)
- [ML.RESIZE_IMAGE Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-resize-image)
- [Python UDFs in BigQuery](https://docs.cloud.google.com/bigquery/docs/user-defined-functions-python)
- [Remote Functions Overview](https://docs.cloud.google.com/bigquery/docs/remote-functions)
