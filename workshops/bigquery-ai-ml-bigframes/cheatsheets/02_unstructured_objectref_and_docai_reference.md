# Cheatsheet 02: Unstructured Data, `ObjectRef`, Document AI & Python UDF Reference

> **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 02](../architectures/02_unstructured_objectref_and_docai_adr.md) | [References](../references/README.md)

## 1. Object Tables vs. `ObjectRef` Columns Decision Matrix

Unstructured assets in Cloud Storage (PDFs, PNG/JPEG images, WAV audio, video frames) stay in GCS while BigQuery orchestrates governance, metadata joins, and AI inference.

| Capability | BigLake Object Table (`CREATE EXTERNAL TABLE ... WITH CONNECTION`) | Standard Table with `ObjectRef` Columns (`OBJ.MAKE_REF`) |
| :--- | :--- | :--- |
| **Data Model** | Read-only catalog table with one row per GCS object (`uri`, `generation`, `content_type`, `size`, `ref`) | Standard relational table combining structured business columns (e.g., `claim_id`, `policy_tier`) with one or more `ObjectRef` / `ARRAY<ObjectRef>` columns |
| **Multimodal Composability** | Requires `JOIN` to attach business metadata | Co-locates structured attributes and ordered media arrays (e.g., video frames or multi-attachment claim packets) in one row |
| **Folder Discovery** | Automatic listing via `uris = ['gs://bucket/prefix/*']` | Use `OBJ.LIST('gs://bucket/prefix/*.pdf')` or populate via `OBJ.MAKE_REF(uri, authorizer)` |
| **Governance & Authorizer** | Connection attached at table level + optional `metadata_cache_mode` | Per-row `authorizer` binding + row/column-level security on the standard table |
| **Connection Limits** | Subject to Cloud resource connection IAM | Maximum **`20` Cloud resource connections** per project/region in a single query; maximum **`5` external projects** (`bq_ai_lab.sql_guard`) |

## 2. `ObjectRef` SQL Functions (`OBJ.*`)

| Function | Signature | Output & Key Behavior |
| :--- | :--- | :--- |
| **`OBJ.MAKE_REF`** | `OBJ.MAKE_REF(uri [, authorizer] [, version => v] [, details => json])` | Constructs an `ObjectRef` `STRUCT` binding a `gs://` URI to a regional Cloud resource connection authorizer (e.g., `'us.bq_ai_conn'`). |
| **`OBJ.FETCH_METADATA`** | `OBJ.FETCH_METADATA(objectref)` or `OBJ.FETCH_METADATA(ARRAY<objectref>)` | Contacts GCS to populate `details.gcs_metadata` (`content_type`, `md5_hash`, `size`, `updated`). Non-fatal: per-row failures appear in `details.errors`. |
| **`OBJ.GET_ACCESS_URL`** | `OBJ.GET_ACCESS_URL(objectref, mode [, duration])` | Returns JSON in the `ObjectRefRuntime` schema (`obj_ref` + `access_urls.read_url` / `write_url` / `expiry_time`). `mode` is `'r'` or `'rw'`; `duration` is between `INTERVAL 30 MINUTE` and `INTERVAL 6 HOUR` (default `6 HOUR`). |
| **`OBJ.GET_READ_URL`** | `OBJ.GET_READ_URL(objectref)` | Returns `STRUCT<url STRING, status STRING>` with a `45`-minute signed read URL (renders image thumbnails directly in BigQuery Studio). Requires delegated access. |
| **`OBJ.LIST`** | `OBJ.LIST('gs://bucket/prefix/*.pdf')` | Table-valued function returning `uri` and `ref` (`ObjectRef`) for every matching GCS object. Never alias another expression `AS ref` when selecting from an Object Table or `OBJ.LIST`. |

## 3. Document Intelligence: `AI.PARSE_DOCUMENT` & `AI.CHUNK_DOCUMENT` (Verified GA)

BigQuery automatically provisions and reuses one project-scoped Document AI Layout Parser (`bq-created-layout-parser`) with **zero idle holding fee** (billed strictly per processed page).

```mermaid
flowchart LR
    GCS["GCS PDFs or ObjectRef Table"] --> Parse["AI.PARSE_DOCUMENT · GA"]
    Parse -->|"schema layout-v1"| Flat["Flat Reading-Order Blocks · SQL & Agents"]
    Parse -->|"schema raw-docai AS parsed_document"| Chunk["AI.CHUNK_DOCUMENT · GA"]
    Chunk --> Embed["AI.EMBED -> VECTOR_SEARCH -> AI.RANK"]
```

### Mandatory `AI.PARSE_DOCUMENT` Constraints & Options

| Rule / Parameter | Exact Verified Value / Behavior |
| :--- | :--- |
| **Syntax** | `AI.PARSE_DOCUMENT(document_uri_or_ref [, connection_id => '...'] [, options => JSON '{"schema": "layout-v1" \| "raw-docai"}'])` |
| **`layout-v1` (Default)** | Compact flat array of blocks (`id`, `type`, `content` with HTML `<table>`, `page_number`, normalized `bbox`). Ideal for direct SQL inspection and agent tool outputs; **cannot** be piped to `AI.CHUNK_DOCUMENT`. |
| **`raw-docai`** | Full nested Document AI `DocumentLayoutBlock` tree. **Mandatory** when chaining into `AI.CHUNK_DOCUMENT` (alias the column `AS parsed_document`). |
| **Page Limit** | Maximum **`130` pages** per document. Page-range slicing is **not** supported. |
| **Supported Locations** | `US` and `EU` multi-regions, and all US/EU single regions **except `europe-west2` (London) and `europe-west6` (Zurich)**. |
| **IAM Auto-Provisioning** | First invocation requires `roles/documentai.editor` (to auto-create `bq-created-layout-parser`) + `roles/storage.objectViewer`; steady-state production can downgrade to `roles/documentai.viewer`. |
| **Drive Files** | Google Drive files must be passed as an `ObjectRef` value — raw Drive URI strings are rejected. |

### Verified `AI.PARSE_DOCUMENT` -> `AI.CHUNK_DOCUMENT` Chaining Pattern

```sql
SELECT
  uri,
  chunk_id,
  start_page,
  end_page,
  content,
  status
FROM AI.CHUNK_DOCUMENT(
  (
    SELECT
      uri,
      ref,
      AI.PARSE_DOCUMENT(
        ref,
        connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
        options => JSON '{"schema": "raw-docai"}'
      ) AS parsed_document
    FROM OBJ.LIST('gs://${GCS_BUCKET}/multimodal_samples/pdfs/*.pdf')
  )
);
```

### Choosing Between Document Processing Functions

| Workload Requirement | Recommended Function | Why |
| :--- | :--- | :--- |
| **Layout-aware PDF parsing & RAG chunking (zero DDL)** | `AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT` | Auto-managed `bq-created-layout-parser`, preserves tables/headings, returns `chunk_id`, `start_page`, `end_page`, `content`. |
| **Specialized form parsers (Invoices, W-2, Bank Statements)** | `ML.PROCESS_DOCUMENT` with `REMOTE_SERVICE_TYPE = 'CLOUD_AI_DOCUMENT_V1'` | Targets a custom or specialized pre-trained Document AI processor ID for strict form entity extraction. |
| **Open-ended document Q&A, summarization, reasoning** | `AI.GENERATE` / `AI.GENERATE_TEXT` over `ObjectRef` | Lower per-page cost for semantic synthesis, supports multimodal reasoning across images + PDFs + audio. |

## 4. Cloud AI Services & Native SQL Image Transforms

| Capability | SQL Function / Model Type | Notes & Required Connection Role |
| :--- | :--- | :--- |
| **Image Preprocessing** | `ML.DECODE_IMAGE`, `ML.RESIZE_IMAGE`, `ML.CONVERT_IMAGE_TYPE`, `ML.CONVERT_COLOR_SPACE` | Pure BigQuery SQL tensor preparation over Object Tables before Vision or imported TensorFlow/ONNX inference. |
| **Cloud Vision Labeling / OCR** | `ML.ANNOTATE_IMAGE` (`REMOTE_SERVICE_TYPE = 'CLOUD_AI_VISION_V1'`) | Structured labels, logos, safe-search, and OCR annotations; requires `roles/aiplatform.user` / Vision API enablement. |
| **Speech-to-Text Audio** | `ML.TRANSCRIBE` (`REMOTE_SERVICE_TYPE = 'CLOUD_AI_SPEECH_TO_TEXT_V2'`) | Batch transcription over GCS WAV/FLAC `ObjectRef` rows (`claims_call_center_001.wav`). |
| **Natural Language Entity/Sentiment** | `ML.UNDERSTAND_TEXT` (`REMOTE_SERVICE_TYPE = 'CLOUD_AI_NATURAL_LANGUAGE_V1'`) | Deterministic entity salience and syntactic/sentiment scores. |
| **Translation (Zero-DDL vs. Remote Model)** | `AI.TRANSLATE` (GA, scalar, user creds) vs. `ML.TRANSLATE` (`CLOUD_AI_TRANSLATE_V3`) | Prefer `AI.TRANSLATE` for inline SQL; use `ML.TRANSLATE` with `roles/cloudtranslate.user` when glossaries or batch remote-model pipelines are required. |

## 5. Persistent BigQuery Python UDFs (`LANGUAGE python`) vs. Cloud Run Remote Functions

> [!IMPORTANT]
> **Empirically Verified DDL Rule:** `CREATE TEMP FUNCTION ... LANGUAGE python` is **NOT supported** in BigQuery. Python UDFs **must** be persistent dataset-scoped routines (`CREATE OR REPLACE FUNCTION \`project.dataset.fn_name\``).

```sql
CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.demo_normalize_claim_code`(raw_text STRING)
RETURNS STRING
LANGUAGE python
OPTIONS (
  runtime_version = 'python-3.11',
  entry_point = 'normalize_code'
)
AS r"""
import re

def normalize_code(raw_text: str) -> str:
    if not raw_text:
        return "UNKNOWN"
    cleaned = re.sub(r"[^A-Za-z0-9-]+", "_", raw_text.strip().upper())
    return cleaned[:64]
""";
```

| Selection Criterion | Persistent `LANGUAGE python` UDF | Cloud Run Remote Function (`CREATE FUNCTION ... REMOTE WITH CONNECTION`) |
| :--- | :--- | :--- |
| **Execution Environment** | Managed BigQuery Python sandbox (no external service to deploy) | Your own Cloud Run container / service over HTTPS |
| **Network Egress & External APIs** | Sandboxed (no arbitrary outbound HTTP calls) | Full access to external APIs, private VPC services, or custom C++/GPU libraries |
| **Package Dependencies** | Pre-installed Python libraries (`python-libraries`) or GCS wheel packages | Arbitrary Dockerfile dependencies |
| **Best Fit** | Pure text/regex/math/parsing transforms (`02.4`), deterministic validation | External compliance calls, proprietary binaries, or custom microservice enrichment |

## 6. Official Documentation References

- [Analyze Multimodal Data in BigQuery](https://docs.cloud.google.com/bigquery/docs/analyze-multimodal-data)
- [Work with `ObjectRef` Values](https://docs.cloud.google.com/bigquery/docs/work-with-objectref)
- [`ObjectRef` Functions Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/objectref_functions)
- [Choose a Document Processing Function](https://docs.cloud.google.com/bigquery/docs/choose-document-processing-function)
- [`AI.PARSE_DOCUMENT` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-parse-document)
- [`AI.CHUNK_DOCUMENT` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-chunk-document)
- [Python User-Defined Functions in BigQuery](https://docs.cloud.google.com/bigquery/docs/user-defined-functions-python)
- [BigQuery Remote Functions](https://docs.cloud.google.com/bigquery/docs/remote-functions)
