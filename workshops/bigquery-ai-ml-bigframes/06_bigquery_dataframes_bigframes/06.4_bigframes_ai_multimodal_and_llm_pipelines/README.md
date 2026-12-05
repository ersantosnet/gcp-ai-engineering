# Lesson 06.4 — BigFrames AI, Multimodal `ObjectRef` & LLM Pipelines (`bigframes==2.54.0`)

> **Module:** [`06_bigquery_dataframes_bigframes`](../README.md) · **Industry Vertical:** Telecom Cell-Tower Inspections (`telecom_tower_inspection_042.pdf`, `tower_antenna_inspection.png`) & Subscriber Churn Narratives (`telecom_churn_events`)
> **Runtime Contract:** Google Cloud BigQuery (`US`), **`bigframes==2.54.0`**, **`bbq.obj`** (`make_ref`, `fetch_metadata`, `get_access_url`), **`bbq.ai`** (`generate`, `classify`, `embed`, `score`), **`bigframes.ml.llm`** (`GeminiTextGenerator`, `MultimodalEmbeddingGenerator`, `TextEmbeddingGenerator`), paired with SQL `AI.PARSE_DOCUMENT` (`raw-docai`), `AI.CHUNK_DOCUMENT`, and `ML.RESIZE_IMAGE`, `maximum_bytes_billed >= 50 MiB`
> **Companion Hubs:** [Lecture 06](../../lectures/06_bigquery_dataframes_bigframes_python.md) · [ADR 06](../../architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) · [Cheatsheet 05](../../cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md)

## 💡 Why This Matters

Telecom field engineers inspect 5G cell towers with drone photographs (`tower_antenna_inspection.png`) and multi-page PDF maintenance reports (`telecom_tower_inspection_042.pdf`) stored in Cloud Storage, while subscriber churn telemetry lives in structured BigQuery tables (`telecom_churn_events`). Joining unstructured PDFs and images with relational warehouse rows in Python traditionally required downloading gigabytes of blobs to a VM, running local OCR/vision loops, and re-uploading embeddings.

**BigFrames `2.54.0`** eliminates blob downloads completely by compiling Python DataFrame expressions over **`ObjectRef`** columns directly into BigQuery SQL **`OBJ.*`**, **`AI.*`**, and Vertex AI **`REMOTE`** model calls (`bbq.obj`, `bbq.ai`, and `bigframes.ml.llm`), paired cleanly with SQL-native `AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT`, and `ML.RESIZE_IMAGE`.

## 🎯 Learning Objectives

1. Build and enrich multimodal `ObjectRef` columns inside BigFrames using empirically verified **`bigframes.bigquery.obj`** helpers (`bbq.obj.make_ref`, `bbq.obj.fetch_metadata`, `bbq.obj.get_access_url`).
2. Execute server-side LLM classification, structured extraction, and vector embedding directly on BigFrames `Series` via **`bigframes.bigquery.ai`** (`bbq.ai.generate`, `bbq.ai.classify`, `bbq.ai.embed`) and **`bigframes.ml.llm`** (`GeminiTextGenerator`, `MultimodalEmbeddingGenerator`).
3. Pair BigFrames multimodal DataFrames with SQL **`AI.PARSE_DOCUMENT`** (`raw-docai`), **`AI.CHUNK_DOCUMENT`**, and **`ML.RESIZE_IMAGE(ML.DECODE_IMAGE(data), 224, 224, TRUE)`** over GCS Object Tables.
4. Understand the **`bigframes==2.54.0` `Series.blob` (`BlobAccessor`) migration**: why legacy `df["col"].blob` raises `AttributeError` in `2.54.0` and how `bbq.obj` + `bbq.ai` + SQL DocAI replace it cleanly.

## 🧠 Intuition First

### 1. Reference Passing (`ObjectRef`) vs. Raw Blob Movement

- **What it does:** Keeps multi-megabyte PDFs and PNGs in Cloud Storage and stores only a tiny structured pointer (`ObjectRef`: URI, version, authorizer, and GCS metadata) inside BigQuery rows, minting short-lived signed read URLs (`ObjectRefRuntime`) strictly at inference time via `bbq.obj.get_access_url(..., mode="r")`.
- **Why you care:** A table referencing `100,000` `2 MB` tower inspection images totals `200 GB` of raw pixels in GCS, yet its `ObjectRef` pointer column occupies only `~25 MB` inside BigQuery—an `8,000x` storage and scan reduction while preserving centralized IAM governance via the Cloud Resource Connection.
- **Knob to turn:** Always enrich metadata (`bbq.obj.fetch_metadata`) and filter by MIME type or object size *before* calling `bbq.obj.get_access_url` or `bbq.ai.generate` / `MultimodalEmbeddingGenerator`.

$$\text{Pointer Compression Ratio} = \frac{N \cdot S_{\text{blob}}}{N \cdot S_{\text{ObjectRef}}} = \frac{S_{\text{blob}}}{S_{\text{ObjectRef}}}$$

```python
blob_bytes, objectref_bytes = 2_000_000, 250  # 2 MB PNG vs. ~250 B ObjectRef struct
compression_ratio = blob_bytes / objectref_bytes  # 8,000x smaller warehouse footprint
```

### 2. Why `bigframes==2.54.0` Refactored Legacy `Series.blob` Into `bbq.obj` + `bbq.ai`

- **What it does:** Older BigFrames tutorials demonstrated a `Series.blob` (`BlobAccessor`) helper (such as `series.blob.pdf_chunk()` or `series.blob.image_resize()`). In empirically verified **`bigframes==2.54.0`**, `_BlobAccessor` is internal and **`Series.blob` is not exposed as a public attribute on `bpd.Series`**—calling `.blob` raises `AttributeError`.
- **Why you care:** Authoring production code against the verified `2.54.0` public surface—`bbq.obj` (`make_ref`, `fetch_metadata`, `get_access_url`), `bbq.ai` (`generate`, `classify`, `embed`, `score`, `if_`), `bigframes.ml.llm` (`GeminiTextGenerator`, `MultimodalEmbeddingGenerator`, `TextEmbeddingGenerator`), and SQL `AI.PARSE_DOCUMENT` / `AI.CHUNK_DOCUMENT` / `ML.RESIZE_IMAGE`—keeps your notebooks runnable today with zero `AttributeError` crashes.
- **Knob to turn:** Use `bbq.obj` + `bbq.ai` + `bigframes.ml.llm` for Python DataFrame orchestration, and call `session.read_gbq(...)` over SQL `AI.PARSE_DOCUMENT` / `AI.CHUNK_DOCUMENT` / `ML.RESIZE_IMAGE` whenever you need Document AI layout parsing or image tensor resizing.

```python
# Verified bigframes==2.54.0 public multimodal surface (zero Series.blob calls)
public_surfaces = {
    "bbq.obj": ("make_ref", "fetch_metadata", "get_access_url"),
    "bbq.ai": ("generate", "classify", "embed", "score", "if_", "similarity"),
    "bigframes.ml.llm": ("GeminiTextGenerator", "MultimodalEmbeddingGenerator"),
}
```

### Worked Example: Joining Tower Inspection PDFs & Photos with Churn Telemetry

| Pipeline Stage | Verified `bigframes==2.54.0` / SQL API | Input Asset | Structured Output |
| :--- | :--- | :--- | :--- |
| **1. Reference Construction** | `bbq.obj.make_ref` -> `fetch_metadata` -> `get_access_url(..., mode="r")` | `telecom_tower_inspection_042.pdf`, `tower_antenna_inspection.png` | `ObjectRefRuntime` column |
| **2. PDF Layout Parsing & Chunking** | SQL `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "raw-docai"}')` + `AI.CHUNK_DOCUMENT` | `telecom_tower_inspection_042.pdf` | `chunk_id`, `start_page`, `content` |
| **3. Image Tensor Preprocessing** | SQL `ML.RESIZE_IMAGE(ML.DECODE_IMAGE(data), 224, 224, TRUE)` on Object Table (Enterprise reservation) | `tower_antenna_inspection.png` | Unnamed `STRUCT<ARRAY<INT64>, ARRAY<FLOAT64>>` (`[H, W, C]`, flattened pixels) |
| **4. Multimodal AI & Embeddings** | `bbq.ai.classify`, `bbq.ai.embed` (`gemini-embedding-2`), `MultimodalEmbeddingGenerator` (`multimodalembedding@001`) | Text + `ObjectRefRuntime` | Fault label + dense vector |

- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Document Understanding (`20/03`)](../../../../learning/20-multimodal-ai/03_document_understanding.ipynb) · [Multimodal Embeddings & Search (`20/05`)](../../../../learning/20-multimodal-ai/05_multimodal_embeddings_and_search.ipynb)

## 🏗️ Architecture & Execution Flow

```mermaid
flowchart TB
    subgraph GCS["1. Cloud Storage Multimodal Assets"]
        PDF["telecom_tower_inspection_042.pdf"]
        PNG["tower_antenna_inspection.png"]
    end

    subgraph SQLBridge["2. BigQuery Object Table and DocAI SQL"]
        OT["External Object Table - ML.DECODE_IMAGE + ML.RESIZE_IMAGE"]
        DOC["AI.PARSE_DOCUMENT raw-docai -> AI.CHUNK_DOCUMENT"]
    end

    subgraph BigFrames["3. bigframes 2.54.0 Python Pipeline"]
        OBJ["bbq.obj.make_ref -> fetch_metadata -> get_access_url"]
        AI["bbq.ai.generate, bbq.ai.classify, bbq.ai.embed"]
        LLM["GeminiTextGenerator and MultimodalEmbeddingGenerator"]
    end

    subgraph Output["4. Unified Telecom Intelligence"]
        JOIN["Join Fault Class with telecom_churn_events by primary_tower_id"]
    end

    PDF --> DOC
    PNG --> OT
    PDF --> OBJ
    PNG --> OBJ
    OBJ --> AI
    OBJ --> LLM
    DOC --> JOIN
    AI --> JOIN
    LLM --> JOIN
```

### Canonical Active Model Routing & Annotated `bigframes==2.54.0` Pattern

1. **`bbq.ai.generate` / `bbq.ai.classify`:** Route high-volume classification to `endpoint="gemini-3.5-flash-lite"` and multimodal synthesis to `endpoint="gemini-3.8-flash"` (omit `connection_id` for default credentials or pass `f"{cfg.project_id}.{cfg.bq_location}.{cfg.bq_connection}"` explicitly—never `'DEFAULT'`).
2. **`bbq.ai.embed` & `MultimodalEmbeddingGenerator`:** Use `endpoint="gemini-embedding-2"` (or `text-embedding-005`) with `bbq.ai.embed`, and `MultimodalEmbeddingGenerator(model_name="multimodalembedding@001", connection_name=..., session=session)` for cross-modal image/text vectors.
3. **Document AI Regional Guardrail:** Keep `AI.PARSE_DOCUMENT` in supported locations (`US`, `EU`, `us-central1`)—never `europe-west2` or `europe-west6`—and pass `options => JSON '{"schema": "raw-docai"}'` whenever chaining into `AI.CHUNK_DOCUMENT`.

```python
import bigframes.bigquery as bbq
from bigframes.ml.llm import GeminiTextGenerator, MultimodalEmbeddingGenerator

# Verified bigframes==2.54.0 multimodal pipeline (zero legacy Series.blob calls)
towers["built_ref"] = bbq.obj.make_ref(towers["asset_uri"], authorizer=conn_fqn)
towers["meta_ref"] = bbq.obj.fetch_metadata(towers["built_ref"])
towers["runtime_ref"] = bbq.obj.get_access_url(towers["meta_ref"], mode="r")
towers["fault_class"] = bbq.ai.classify(
    towers["inspection_note"],
    categories=["antenna_tilt", "weather_seal_wear", "power_fault", "normal"],
    endpoint="gemini-3.5-flash-lite",
)
towers["note_emb"] = bbq.ai.embed(towers["inspection_note"], endpoint="gemini-embedding-2")

text_gen = GeminiTextGenerator(model_name="gemini-3.8-flash", session=session, connection_name=conn_fqn)
mm_emb = MultimodalEmbeddingGenerator(model_name="multimodalembedding@001", session=session, connection_name=conn_fqn)
```

## ✅ Self-Check Review & Worked Answers

1. **Why must runnable Python cells avoid `df["object_ref"].blob` in `bigframes==2.54.0`?** Because `_BlobAccessor` is internal rather than exposed as a public `bpd.Series.blob` property in `2.54.0`; invoking `.blob` raises `AttributeError`. Use `bbq.obj`, `bbq.ai`, `bigframes.ml.llm`, and SQL `AI.PARSE_DOCUMENT` / `AI.CHUNK_DOCUMENT` / `ML.RESIZE_IMAGE`.
2. **Which `AI.PARSE_DOCUMENT` option is required before chaining into `AI.CHUNK_DOCUMENT`?** Always set `options => JSON '{"schema": "raw-docai"}'` so `AI.CHUNK_DOCUMENT` receives the structured Document AI JSON layout rather than `layout-v1`.
3. **What are the positional arguments and return type of `ML.RESIZE_IMAGE`?** Pass `(ML.DECODE_IMAGE(data), height, width, preserve_aspect_ratio)` — for example `ML.RESIZE_IMAGE(ML.DECODE_IMAGE(data), 224, 224, TRUE)`. It returns an unnamed `STRUCT<ARRAY<INT64>, ARRAY<FLOAT64>>` (dimensions `[H, W, C]` plus flattened pixels) and requires a BigQuery Enterprise or Enterprise Plus reservation; cast positionally (`AS STRUCT<dims ARRAY<INT64>, pixels ARRAY<FLOAT64>>`) to inspect dimensions in SQL.

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Failure Mechanism | Production Remediation |
| :--- | :--- | :--- |
| **Calling `df["object_ref"].blob.*` in `bigframes==2.54.0`** | Raises `AttributeError: 'Series' object has no attribute 'blob'`. | Use `bbq.obj` (`make_ref`, `fetch_metadata`, `get_access_url`), `bbq.ai`, `bigframes.ml.llm`, and SQL `AI.PARSE_DOCUMENT` / `AI.CHUNK_DOCUMENT` / `ML.RESIZE_IMAGE`. |
| **Passing `connection_id="DEFAULT"` to `bbq.ai.*` or SQL** | Fails `bq_ai_lab.sql_guard` and BigQuery connection resolution. | Omit `connection_id` for end-user default credentials or pass explicit `f"{cfg.project_id}.{cfg.bq_location}.{cfg.bq_connection}"`. |
| **Feeding `layout-v1` Output Into `AI.CHUNK_DOCUMENT`** | Triggers schema incompatibility in `AI.CHUNK_DOCUMENT` and fails `sql_guard`. | Always pass `options => JSON '{"schema": "raw-docai"}'` to `AI.PARSE_DOCUMENT` before `AI.CHUNK_DOCUMENT`. |
| **Aliasing `OBJ.MAKE_REF(...) AS ref` in Persistent Object Tables** | Shadows the built-in `ref` column on Object Tables and breaks downstream joins. | Name stored `ObjectRef` columns explicitly as `object_ref` in base tables. |
| **Calling `AI.PARSE_DOCUMENT` in `europe-west2` or `europe-west6`** | Unsupported Document AI parser residency causes live job failure. | Run Document AI parsing in `US` or `EU` multi-regions and validate location upfront via `bq_ai_lab.sql_guard`. |

## 📂 Lesson Files & Execution Runbook

| File | Purpose | Command |
| :--- | :--- | :--- |
| `demo.sql` | Object Table creation (`ML.RESIZE_IMAGE`), `OBJ.MAKE_REF` tower table, `AI.PARSE_DOCUMENT` (`raw-docai`) -> `AI.CHUNK_DOCUMENT`, and `AI.CLASSIFY` / `AI.EMBED` | Dry-run via `tools/bq_dry_run.py` |
| `demo.py` | Live-first `bigframes==2.54.0` multimodal CLI using `bbq.obj`, `bbq.ai`, `GeminiTextGenerator`, `MultimodalEmbeddingGenerator`, and SQL DocAI | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../demo.py --print-plan` |
| `demo.ipynb` | 5-badge interactive notebook exercising `bbq.obj`, `bbq.ai`, `bigframes.ml.llm`, SQL `AI.PARSE_DOCUMENT`/`AI.CHUNK_DOCUMENT`/`ML.RESIZE_IMAGE`, and Break-It `Series.blob` / `layout-v1` guards | Open in Jupyter / Colab / BigQuery Studio |
| `exercise.sql` & `exercise.py` | Guided challenge: parse & chunk `telecom_tower_inspection_042.pdf`, classify fault risk via `bbq.ai.classify`, and join with `telecom_churn_events` | Implement TODOs, test `--print-plan` |
| `solution.sql` & `solution.py` | Complete reference solution with `solution_06_4_*` artifacts, verified `2.54.0` `bbq.obj`/`bbq.ai` calls, and ledger registration | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../solution.py --print-plan` |

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| BigFrames ML & Multimodal AI | [Machine Learning and AI with BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai) |
| BigFrames Python API Reference | [BigQuery DataFrames API Reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes) |
| Working with `ObjectRef` | [Analyze Unstructured Data with `ObjectRef`](https://docs.cloud.google.com/bigquery/docs/work-with-objectref) |
| `AI.PARSE_DOCUMENT` Syntax | [The `AI.PARSE_DOCUMENT` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-parse-document) |
| `AI.CHUNK_DOCUMENT` Syntax | [The `AI.CHUNK_DOCUMENT` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-chunk-document) |
| `ML.RESIZE_IMAGE` Syntax | [The `ML.RESIZE_IMAGE` Function](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-resize-image) |
