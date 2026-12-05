# ADR 02: Unstructured ObjectRef Multimodal Tables, Document Intelligence, and Python UDFs

**Status:** Accepted
**Module Scope:** [`02_unstructured_and_multimodal_processing`](../02_unstructured_and_multimodal_processing/) (`02.1`–`02.4`) — Insurance, Financial Filings, and Media
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Lecture 02](../lectures/02_unstructured_multimodal_and_document_intelligence.md) | [Cheatsheet 02](../cheatsheets/02_unstructured_objectref_and_docai_reference.md)

## Context and Architectural Problem

Insurance claims, SEC 10-K financial filings, damage photos, and call-center audio live in Cloud Storage buckets while policy terms, reserves, and payout history live in BigQuery tables. Bridging unstructured blobs and relational analytics traditionally broke down in four ways:

1. **Fragmented Metadata and Broken Lineage:** External ETL scripts downloaded PDFs and PNGs from GCS, ran OCR or audio transcription on separate VMs, and loaded loose text snippets back without immutable object generation versions or join keys.
2. **Repeated Document AI Page Charges:** Calling `AI.CHUNK_DOCUMENT` directly on raw GCS files across multiple chunk-size experiments re-invoked Document AI parsing on every experiment, multiplying per-page charges.
3. **VPC Service Controls Failures on Signed URLs:** Delegated access (`OBJ.GET_ACCESS_URL` and `OBJ.GET_READ_URL`) generates signed HTTPS URLs that VPC Service Controls (VPC-SC) perimeters reject when strict egress boundaries block signed-URL traffic.
4. **Unsupported Ephemeral Python UDF Syntax and Column Shadowing:** Writing `CREATE TEMP FUNCTION ... LANGUAGE python` fails BigQuery validation because BigQuery Python UDFs must be persistent dataset-scoped routines, while aliasing an Object Table `AS ref` shadows the `ObjectRef` column named `ref`.

## Decision

Adopt a composable multimodal architecture centered on `ObjectRef` columns inside standard BigQuery tables, a strict parse-once (`raw-docai`) / chunk-many document intelligence pipeline, Cloud AI Service remote models for deterministic APIs, and persistent dataset-scoped `LANGUAGE python` UDFs for custom Python logic:

1. **Object Tables (`CMETA`) vs. Standard `ObjectRef` Tables:** Use BigLake Object Tables with metadata caching (`max_staleness`) when bulk-indexing a bucket prefix (`gs://bucket/claims/*`), and materialize `ObjectRef` columns (or `ARRAY<ObjectRef>` for ordered multi-page or video-frame sequences) inside standard BigQuery tables via `OBJ.MAKE_REF(uri, authorizer)` so structured policy fields and unstructured files share one row, one ACL boundary, and time-travel lineage.
2. **VPC-SC Access Policy:** Distinguish delegated runtime URLs (`OBJ.GET_ACCESS_URL(ref, 'r', INTERVAL 1 HOUR)` returning `ObjectRefRuntime` JSON and `OBJ.GET_READ_URL(ref)` expiring in `45` minutes for Studio image previews) from direct VPC-SC-compatible access (`OBJ.MAKE_REF(uri)` without an authorizer, relying on caller `storage.objects.get`). Enforce platform ceilings of `20` Cloud Resource connections per project/region and `5` external projects per query.
3. **Parse-Once / Chunk-Many Document Intelligence (`GA`):** Invoke `AI.PARSE_DOCUMENT` (`GA`) with `options => JSON '{"schema": "raw-docai"}'` once per PDF into a persisted BigQuery table (`parsed_document JSON`), then run `AI.CHUNK_DOCUMENT` (`GA`, `chunk_size` in `1..2000` tokens) repeatedly over that `parsed_document` column at zero additional Document AI page cost. Reserve `options => JSON '{"schema": "layout-v1"}'` for direct downstream reading-order block inspection. Enforce hard limits: `130`-page maximum per PDF, no page-range selection, unsupported in `europe-west2` and `europe-west6`, and `roles/documentai.editor` on the connection SA for first-run auto-provisioning of `bq-created-layout-parser` (downgradable to `roles/documentai.viewer` in steady state).
4. **Multimodal Gemini and Native Image SQL:** Pass `ObjectRefRuntime` values directly to `AI.GENERATE`, `AI.CLASSIFY`, and `AI.IF` for joint text-image-PDF-audio reasoning, and use `ML.DECODE_IMAGE`, `ML.RESIZE_IMAGE`, `ML.CONVERT_COLOR_SPACE`, and `ML.CONVERT_IMAGE_TYPE` for deterministic tensor preparation before imported vision models.
5. **Cloud AI Services, Persistent Python UDFs, and Cloud Run Remote Functions:** Use `CREATE MODEL ... REMOTE WITH CONNECTION` (`CLOUD_AI_VISION_V1`, `CLOUD_AI_SPEECH_TO_TEXT_V2`, `CLOUD_AI_TRANSLATE_V3`, `CLOUD_AI_NATURAL_LANGUAGE_V1`) for `ML.ANNOTATE_IMAGE`, `ML.TRANSCRIBE`, `ML.TRANSLATE` (requires `roles/cloudtranslate.user`), and `ML.UNDERSTAND_TEXT`. Use persistent dataset-scoped `CREATE OR REPLACE FUNCTION dataset.fn(...) LANGUAGE python` for in-warehouse Python libraries without external infrastructure, and reserve Cloud Run `REMOTE FUNCTION`s for custom external microservices or private internal APIs.

## Unstructured and Multimodal Dataflow Topology

```mermaid
flowchart TB
    subgraph Storage["1. Cloud Storage Buckets - UBLA and Enforced PAP"]
        B1["PDFs - Insurance Claims and 10-K Filings"]
        B2["Images - Damage Photos and Charts"]
        B3["Audio - Call-Center WAV Clips"]
    end

    subgraph Indexing["2. BigQuery Unstructured Reference Layer"]
        OT["BigLake Object Table - CMETA Cache"]
        OR["Standard Table with ObjectRef and ARRAY of ObjectRef"]
        RU["OBJ.GET_ACCESS_URL ObjectRefRuntime or VPC-SC Direct Access"]
    end

    subgraph Processing["3. Document Intelligence and Multimodal Execution"]
        PD["AI.PARSE_DOCUMENT GA - raw-docai max 130 pages"]
        PT["Persisted Parsed Table - parsed_document JSON"]
        CD["AI.CHUNK_DOCUMENT GA - chunk_size 1..2000 tokens"]
        GM["Multimodal AI.GENERATE and AI.CLASSIFY over ObjectRefRuntime"]
        IMG["ML.DECODE_IMAGE, ML.RESIZE_IMAGE, ML.CONVERT_COLOR_SPACE"]
        CAI["Cloud AI Remote Models - ML.TRANSCRIBE, ML.ANNOTATE_IMAGE, ML.TRANSLATE"]
        PY["Persistent LANGUAGE python UDF and Cloud Run REMOTE FUNCTION"]
    end

    Storage --> OT
    Storage --> OR
    OT --> OR
    OR --> RU
    OR --> PD
    PD --> PT
    PT --> CD
    RU --> GM
    RU --> IMG
    RU --> CAI
    PT --> PY
```

## Parse-Once, Chunk-Many Sequence

```mermaid
sequenceDiagram
    autonumber
    participant SQL as "BigQuery Pipeline"
    participant Conn as "Cloud Resource Connection SA"
    participant DocAI as "bq-created-layout-parser"
    participant Table as "bq_ai_workshop.parsed_filings"

    SQL->>Conn: "AI.PARSE_DOCUMENT(ref, options => schema raw-docai)"
    Conn->>DocAI: "First run auto-provisions parser via roles/documentai.editor"
    DocAI-->>Table: "Write hierarchical raw-docai JSON once per PDF"
    Note over Conn,DocAI: "Downgrade SA to roles/documentai.viewer in steady state"
    SQL->>Table: "AI.CHUNK_DOCUMENT(SELECT parsed_document, ref FROM parsed_filings, chunk_size => 512)"
    Table-->>SQL: "Return chunk_id, start_page, end_page, content, status, ref"
    SQL->>Table: "Re-chunk at chunk_size => 1024 without re-calling Document AI"
```

## Document Processing and Extensibility Trade-Offs

The table guides selection across BigQuery's unstructured processing primitives.

| Capability | Launch Stage | Billing and IAM Model | Best-Fit Workload | Hard Constraints |
| :--- | :---: | :--- | :--- | :--- |
| **`AI.PARSE_DOCUMENT`** | GA | Per-page Document AI Layout Parser billing (zero idle fee); `roles/documentai.editor` first run / `viewer` steady state | High-accuracy PDF layout, tables, and headings feeding `AI.CHUNK_DOCUMENT` | `130`-page cap; no page-range selection; excludes `europe-west2` and `europe-west6` |
| **`AI.CHUNK_DOCUMENT`** | GA | BigQuery compute only when reading persisted `raw-docai` JSON | Layout-aware RAG chunking preserving `start_page` and `end_page` | `chunk_size` `1..2000`; consumes `raw-docai` (not `layout-v1`) |
| **`ML.PROCESS_DOCUMENT`** | GA | Existing pre-configured Document AI processor (Invoice, Form, Bank Statement, OCR) | Strict regulated forms requiring specialized Document AI extractors | Requires manual processor ID creation and `CREATE MODEL ... REMOTE` |
| **Multimodal `AI.GENERATE`** | GA | Vertex AI Gemini token pricing (`gemini-3.8-flash` / `gemini-4-argon`) | Open-ended reasoning across PDFs, images, audio, and structured columns | Use `ObjectRefRuntime` via `OBJ.GET_ACCESS_URL` (or direct access inside VPC-SC) |
| **Cloud AI Remote Models (`ML.TRANSLATE`, `ML.TRANSCRIBE`)** | GA | Per-API pricing via Cloud Resource connection (`roles/cloudtranslate.user`, etc.) | Deterministic speech-to-text, Vision OCR, or NMT translation pipelines | Requires `CREATE MODEL ... REMOTE` per service type |
| **Persistent `LANGUAGE python` UDF** | GA | Managed BigQuery Python runtime (no Cloud Run deployment) | Custom parsing, checksums, domain normalization with PyPI packages | `CREATE TEMP FUNCTION` forbidden; must be persistent dataset-scoped routine |
| **Cloud Run `REMOTE FUNCTION`** | GA | BigQuery + Cloud Run request/CPU billing | Proprietary binaries, stateful internal APIs, custom container runtimes | Adds network hop, container cold start, and VPC egress management |

## Reference SQL Pattern (Parse-Once + Persistent Python UDF)

```sql
-- 1. Parse once into raw-docai JSON (never alias the Object Table AS ref!)
CREATE OR REPLACE TABLE `my-project-id.bq_ai_workshop.parsed_claims` AS
SELECT
  claim_id,
  claim_ref AS ref,
  AI.PARSE_DOCUMENT(
    claim_ref,
    connection_id => 'my-project-id.us.bq_ai_conn',
    options => JSON '{"schema": "raw-docai"}'
  ) AS parsed_document
FROM `my-project-id.bq_ai_workshop.insurance_claims_multimodal`;

-- 2. Chunk deterministically from persisted parsed_document without re-billing Document AI
SELECT chunk_id, start_page, end_page, content, status
FROM AI.CHUNK_DOCUMENT(
  (SELECT ref, parsed_document FROM `my-project-id.bq_ai_workshop.parsed_claims`),
  chunk_size => 600
);

-- 3. Persistent dataset-scoped BigQuery Python UDF (CREATE TEMP FUNCTION is unsupported)
CREATE OR REPLACE FUNCTION `my-project-id.bq_ai_workshop.normalize_policy_code`(raw_code STRING)
RETURNS STRING
LANGUAGE python
OPTIONS (runtime_version = 'python-3.11', entry_point = 'normalize_policy_code')
AS r"""
import re

def normalize_policy_code(raw_code: str) -> str:
    if raw_code is None:
        return "UNKNOWN"
    cleaned = re.sub(r"[^A-Z0-9-]", "", raw_code.upper())
    return cleaned or "UNKNOWN"
""";
```

## Security, IAM, and VPC Service Controls

1. **VPC-SC Boundary Choice:** Inside a strict VPC-SC perimeter that blocks signed HTTPS URLs, construct direct `ObjectRef` values (`OBJ.MAKE_REF(uri)` without an authorizer) and grant callers `storage.objects.get` rather than calling `OBJ.GET_ACCESS_URL` or `OBJ.GET_READ_URL`.
2. **First-Run vs. Steady-State Document AI IAM:** Terraform grants `roles/documentai.editor` on `bq_ai_conn`'s service account so the initial `AI.PARSE_DOCUMENT` call can auto-provision `bq-created-layout-parser`. Once created, production platforms downgrade that binding to `roles/documentai.viewer`.
3. **Zero `AS ref` Shadowing:** Never write `FROM obj_table AS ref` when selecting `ref` (`ObjectRef` column), because BigQuery resolves `ref` to the table struct alias instead of the `ObjectRef` column.

## Anti-Patterns and Remediation

1. **Anti-Pattern — Passing `layout-v1` Output to `AI.CHUNK_DOCUMENT`:** `AI.CHUNK_DOCUMENT` expects hierarchical `raw-docai` JSON or an `ObjectRef`. Always pass `claim_ref` (an `ObjectRef` or GCS URI, not `OBJ.GET_ACCESS_URL` JSON) with `options => JSON '{"schema": "raw-docai"}'` when persisting parsed documents for chunking (`bq_ai_lab.sql_guard` enforces this check).
2. **Anti-Pattern — Running `AI.PARSE_DOCUMENT` in `europe-west2` or `europe-west6`:** Unsupported regions fail at execution time. Deploy parsing datasets in `US`, `EU`, or supported regional endpoints (`bq_ai_lab.sql_guard` blocks `europe-west2`/`europe-west6`).
3. **Anti-Pattern — Authoring `CREATE TEMP FUNCTION ... LANGUAGE python`:** Fails BigQuery dry-run (`CREATE TEMP FUNCTION with language "python" is not supported`). Always deploy persistent dataset-scoped functions with `CREATE OR REPLACE FUNCTION dataset.fn(...)`.

## Module 02 Lesson Alignment

| Lesson Directory | Architectural Responsibility |
| :--- | :--- |
| `02.1_object_tables_and_objectref_multimodal_tables` | BigLake Object Tables (`CMETA`), standard `ObjectRef` / `ARRAY<ObjectRef>` tables, `OBJ.*` functions, `20`-conn / `5`-proj limits, VPC-SC access |
| `02.2_document_intelligence_parse_and_chunk` | `AI.PARSE_DOCUMENT` (`layout-v1` vs. `raw-docai`, `130`-page cap, region exclusions), `AI.CHUNK_DOCUMENT`, `ML.PROCESS_DOCUMENT` |
| `02.3_multimodal_gemini_and_image_sql_transforms` | Multimodal `AI.GENERATE`/`CLASSIFY`/`IF` over PDFs, PNGs, and WAVs; `ML.DECODE_IMAGE`/`RESIZE_IMAGE`/`CONVERT_COLOR_SPACE`/`CONVERT_IMAGE_TYPE` |
| `02.4_cloud_ai_services_python_udfs_and_remote_fns` | Cloud AI remote models (`ML.TRANSLATE`, `ML.TRANSCRIBE`, `ML.ANNOTATE_IMAGE`, `ML.UNDERSTAND_TEXT`), persistent `LANGUAGE python` UDFs, Cloud Run `REMOTE FUNCTION`s |

## Official Documentation References

- [Analyze Multimodal Data in BigQuery](https://docs.cloud.google.com/bigquery/docs/analyze-multimodal-data)
- [Object Tables Introduction](https://docs.cloud.google.com/bigquery/docs/object-table-introduction)
- [Work with ObjectRef Values](https://docs.cloud.google.com/bigquery/docs/work-with-objectref)
- [ObjectRef Functions Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/objectref_functions)
- [Choose a Document Processing Function](https://docs.cloud.google.com/bigquery/docs/choose-document-processing-function)
- [AI.PARSE_DOCUMENT Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-parse-document)
- [AI.CHUNK_DOCUMENT Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-chunk-document)
- [ML.PROCESS_DOCUMENT Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-process-document)
- [Python User-Defined Functions in BigQuery](https://docs.cloud.google.com/bigquery/docs/user-defined-functions-python)
- [Remote Functions Overview](https://docs.cloud.google.com/bigquery/docs/remote-functions)
