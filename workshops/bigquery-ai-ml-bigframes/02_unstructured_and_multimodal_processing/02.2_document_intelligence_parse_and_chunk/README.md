# Lesson 02.2 — Document Intelligence: `AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT` & `ML.PROCESS_DOCUMENT`

**Module:** [Module 02 — Unstructured & Multimodal Processing](../README.md)
**Industry Vertical:** Insurance Claims & Financial Filings (`insurance_claim_auto_001.pdf`, `sec_10k_acme_q4.pdf`, `gs://cloud-samples-data/documentai/SampleDocuments/BANK_STATEMENT_PROCESSOR/lending_bankstatement.pdf`)
**Runtime Contract:** BigQuery (`US`), GA `AI.PARSE_DOCUMENT` & `AI.CHUNK_DOCUMENT`, auto-managed `bq-created-layout-parser`, `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 02](../../lectures/02_unstructured_multimodal_and_document_intelligence.md) · [ADR 02](../../architectures/02_unstructured_objectref_and_docai_adr.md) · [Cheatsheet 02](../../cheatsheets/02_unstructured_objectref_and_docai_reference.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Insurance claims packets and SEC Form 10-K financial filings contain multi-column tables, nested section headers, footnotes, and embedded figures. Naive PDF text extractors scramble table rows into unreadable token soup, destroying RAG retrieval accuracy and misreading quarterly revenue numbers. Worse, teams tuning RAG chunk sizes (`256`, `512`, `1024`) often re-parse raw Cloud Storage PDFs on every experiment, multiplying Document AI per-page fees unnecessarily.

BigQuery solves layout-aware document processing natively inside SQL with two **GA** functions plus a specialized remote-model escape hatch:

1. **`AI.PARSE_DOCUMENT` (GA):** Automatically provisions and reuses one project-scoped Document AI Layout Parser (`bq-created-layout-parser`) with **zero idle holding fee** (billed strictly per processed page). Supports two schemas via `options => JSON '{"schema": "..."}'`: `layout-v1` (default flat reading-order blocks with HTML `<table>` preservation) and `raw-docai` (full nested layout tree required for downstream chunking).
2. **`AI.CHUNK_DOCUMENT` (GA):** Slices persisted `raw-docai` JSON (`parsed_document`) or GCS PDFs into page-tracked semantic chunks (`chunk_id`, `start_page`, `end_page`, `content`, `status`, `ref`, `parsed_document`) with `chunk_size` in `1..2000` tokens.
3. **`ML.PROCESS_DOCUMENT` (GA):** Targets specialized pre-created Document AI processors (Invoice, Form, Bank Statement, W-2) via `CREATE MODEL ... REMOTE` (`CLOUD_AI_DOCUMENT_V1`) when regulated field extraction requires a fixed processor schema.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Choose cleanly between `AI.PARSE_DOCUMENT` (`layout-v1` vs. `raw-docai`), `AI.CHUNK_DOCUMENT`, `ML.PROCESS_DOCUMENT`, and multimodal `AI.GENERATE`.
2. Implement the **parse-once (`raw-docai`), chunk-many** architecture so repeated RAG chunk-size experiments incur zero duplicate Document AI page charges.
3. Configure Document AI IAM safely across lifecycle phases (`roles/documentai.editor` on first run to auto-create `bq-created-layout-parser`, downgradable to `roles/documentai.viewer` in steady-state production).
4. Enforce hard platform boundaries: `130`-page maximum per PDF, no page-range selection, Google Drive files passed strictly as `ObjectRef`, and regional exclusion of `europe-west2` (London) and `europe-west6` (Zurich).

## 🧠 Intuition First

### Parse-Once (`raw-docai`) vs. Repeated Direct Chunking Economics

- **What it does:** Compares calling `AI.CHUNK_DOCUMENT` directly over raw GCS PDFs across $K$ chunk-size tuning runs versus materializing `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "raw-docai"}')` once into a BigQuery table and running `AI.CHUNK_DOCUMENT` on that JSON column $K$ times.
- **Why you care:** Document AI Layout Parser charges per parsed page (`USD 0.01/page` reference rate in `bq_ai_lab/pricing.json`, zero idle processor fee). Re-parsing `500` 20-page filings across `5` chunking iterations costs `5x` as much as parsing once into `raw-docai` JSON and re-chunking inside BigQuery slots.
- **Knob to turn:** Always persist `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "raw-docai"}') AS parsed_document` into a permanent BigQuery table before running `AI.CHUNK_DOCUMENT(..., chunk_size => 500)`.
- **Formula:**

$$C_{\text{direct}} = K \cdot D \cdot P \cdot R_{\text{page}}, \qquad C_{\text{parse-once}} = D \cdot P \cdot R_{\text{page}}, \qquad \text{Savings} = \frac{K - 1}{K}$$

- **Python intuition:**

```python
import numpy as np

# 500 filings x 20 pages across K=5 chunking experiments at USD 0.01/page
docs, pages, k_runs, rate = 500, 20, 5, 0.01
direct_usd = k_runs * docs * pages * rate       # USD 500.00
parse_once_usd = docs * pages * rate            # USD 100.00 (80% savings)
blocked_pdfs = np.array([2, 3, 185]) > 130      # [False, False, True] -> split >130-page PDFs
```

- **Worked example:** An equity research team ingests `500` 20-page SEC filings (`10,000` total pages) and benchmarks `chunk_size` across `[256, 400, 512, 768, 1024]` (`K = 5`). Direct re-chunking bills `50,000` Document AI pages (`USD 500.00`), whereas persisting `raw-docai` JSON once bills `10,000` pages (`USD 100.00`) and lets every subsequent chunking sweep run on pure BigQuery compute.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Document Understanding (`20/03`)](../../../../learning/20-multimodal-ai/03_document_understanding.ipynb) · [Parsing & Chunking for RAG (`13/02`)](../../../../learning/13-retrieval-augmented-generation/02_parsing_and_chunking.ipynb)

## Architecture & Parse-Once / Chunk-Many Pipeline

```mermaid
flowchart LR
    PDF["GCS PDFs <= 130 Pages - US or EU excl. ew2 and ew6"] --> Choice{"Need Flat Reading Blocks or RAG Chunks?"}
    Choice -->|"Direct SQL or Agent Blocks"| Flat["AI.PARSE_DOCUMENT GA default layout-v1"]
    Choice -->|"Parse Once, Chunk Many"| Raw["AI.PARSE_DOCUMENT GA schema raw-docai"]
    Raw --> Persist["Persist parsed_document JSON Table in BigQuery"]
    Persist --> C1["AI.CHUNK_DOCUMENT GA chunk_size=400"]
    Persist --> C2["AI.CHUNK_DOCUMENT GA chunk_size=800"]
    PDF -.->|"Specialized Form/Bank Schema"| Form["ML.PROCESS_DOCUMENT CLOUD_AI_DOCUMENT_V1"]
```

### `layout-v1` vs. `raw-docai` & Hard Platform Constraints

| Attribute | `layout-v1` (Default Schema) | `raw-docai` (Hierarchical Schema) |
| :--- | :--- | :--- |
| **`options` JSON** | Omit `options` or pass `JSON '{"schema": "layout-v1"}'` | `JSON '{"schema": "raw-docai"}'` |
| **Output Structure** | Flat `blocks` array in reading order (`id`, `type`, `content` with HTML `<table>`, `page_number`, normalized `bbox`) | Full nested Document AI `DocumentLayoutBlock` tree (`blockId`, `pageSpan`, `textBlock`, child `blocks`) |
| **Compatible with `AI.CHUNK_DOCUMENT`?** | **No** (blocked by `bq_ai_lab.sql_guard` and BigQuery runtime) | **Yes** — alias the JSON column `AS parsed_document` |
| **Ideal Consumer** | Direct SQL flattening (`JSON_QUERY_ARRAY(parsed_doc.blocks)`) and LLM tool inspection | Persisted intermediate table feeding repeated `AI.CHUNK_DOCUMENT` + Module `03` RAG pipelines |

### Operational Limits & IAM Lifecycle

- **Auto-Provisioned Processor:** First invocation of `AI.PARSE_DOCUMENT` creates one project-scoped Layout Parser named `bq-created-layout-parser`. The connection service account (or caller) needs `roles/documentai.editor` on first run and can be downgraded to `roles/documentai.viewer` in steady-state production.
- **Hard Page Ceiling:** Maximum **`130` pages** per document. Page-range slicing is **not** supported; split longer manuals upstream in Cloud Storage before parsing.
- **Regional Availability:** Supported in `US` and `EU` multi-regions and all US/EU single regions **except `europe-west2` (London) and `europe-west6` (Zurich)**.
- **Drive Input Rule:** Google Drive files must be passed as an `ObjectRef` value (raw Drive URI strings are rejected).

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Piping `layout-v1` into `AI.CHUNK_DOCUMENT`** | `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "layout-v1"}')` -> `AI.CHUNK_DOCUMENT` | Blocked by `bq_ai_lab.sql_guard` (`CHUNK_DOCUMENT_REQUIRES_RAW_DOCAI`). Always set `options => JSON '{"schema": "raw-docai"}'` and alias `AS parsed_document`. |
| **Unsupported Residency Regions** | Executing `AI.PARSE_DOCUMENT` in `europe-west2` or `europe-west6` | Blocked proactively by `bq_ai_lab.sql_guard` (`PARSE_DOCUMENT_UNSUPPORTED_LOCATION`). Run document parsing datasets in `US`, `EU`, or supported regions. |
| **Oversized PDFs (`> 130` Pages)** | Submitting a 185-page policy handbook or requesting page ranges | `bq_ai_lab.sql_guard` warns on `> 130` pages (`PARSE_DOCUMENT_PAGE_LIMIT`). Split PDFs to `<= 130` pages upstream in GCS. |
| **Missing `roles/documentai.editor` on First Run** | Connection SA only has `roles/documentai.viewer` before `bq-created-layout-parser` exists | Grant `roles/documentai.editor` via `infra/main.tf` for bootstrap, then downgrade to `roles/documentai.viewer` once `bq-created-layout-parser` exists. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook demonstrating `layout-v1` block flattening, `raw-docai` persistence, `AI.CHUNK_DOCUMENT` multi-size sweeps, FinOps chart (`dpi=100`), and Break-It checks |
| [`demo.sql`](./demo.sql) | End-to-end SQL demo (`demo_parsed_claims_raw` parse-once table + `AI.CHUNK_DOCUMENT` sweeps + default `layout-v1` block inspection) |
| [`demo.py`](./demo.py) | Live-first Python CLI supporting `--print-plan`, `--sql-dry-run`, and guarded live execution with `bq_ai_lab.pricing` Document AI page estimates |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge parsing `sec_10k_acme_q4.pdf` once into `raw-docai` and chunking at `chunk_size => 600` |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the parse-once/chunk-many pipeline is implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_parsed_filings_raw` + `AI.CHUNK_DOCUMENT`) |
| [`solution.py`](./solution.py) | Complete Python reference solution with chunk schema assertions |

```bash
# 1. Offline rendered SQL, guardrail checks, and Document AI page-cost model
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.2_document_intelligence_parse_and_chunk/demo.py \
  --print-plan

# 2. Free live BigQuery dry-run byte estimation
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.2_document_intelligence_parse_and_chunk/demo.py \
  --sql-dry-run

# 3. Guarded live execution
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.2_document_intelligence_parse_and_chunk/demo.py
```

### Step-by-Step Walkthrough of `demo.sql` & `demo.py`

1. **Flat Reading-Order Inspection (`Statement 1`):** Calls `AI.PARSE_DOCUMENT` (omitting `options` to select the default `layout-v1` schema) on `insurance_claim_auto_001.pdf` and unnests `JSON_QUERY_ARRAY(parsed_doc.blocks)` so HTML `<table>` schedules, section headings, and page coordinates appear as clean relational rows.
2. **Parse-Once Persistence (`Statement 2`):** Creates `demo_parsed_claims_raw` using `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "raw-docai"}') AS parsed_document` across both workshop PDFs (`insurance_claim_auto_001.pdf`, `sec_10k_acme_q4.pdf`), paying the Document AI Layout Parser per-page fee exactly once.
3. **Chunk-Many Sweeps (`Statements 3–4`):** Runs `AI.CHUNK_DOCUMENT` twice over the persisted `demo_parsed_claims_raw` table—first at `chunk_size => 400` tokens and again at `chunk_size => 800` tokens—comparing chunk count, `start_page`/`end_page` provenance, and character length without incurring a single duplicate Document AI page charge.
4. **Specialized Form Escape Hatch (`demo.sql` Reference Template):** Documents the `CREATE MODEL ... REMOTE` (`remote_service_type = 'CLOUD_AI_DOCUMENT_V1'`) + `ML.PROCESS_DOCUMENT` pattern for regulated Bank Statement or Invoice processors when fixed key-value extraction schemas are required.
5. **FinOps Page Modeling (`demo.py` & `demo.ipynb`):** Uses `bq_ai_lab.pricing.estimate_workload_cost()` (`docai_pages`) to model single-pass vs. multi-pass document parsing costs and renders the break-even curve at `dpi=100`.

### Production Design & Residency Checklist

- **Enforce Upstream PDF Page Guards:** Inspect PDF page counts during GCS ingestion (via Cloud Run or Python preflight) and split any document exceeding `130` pages into numbered parts (`part_01.pdf`, `part_02.pdf`) before registering `ObjectRef` rows.
- **IAM Downgrade After Bootstrap:** Provision `roles/documentai.editor` on the Cloud Resource Connection service account via Terraform for the initial run that auto-creates `bq-created-layout-parser`, then tighten production IAM to `roles/documentai.viewer` once the processor exists.
- **Verify Dataset Residency:** Keep BigQuery datasets invoking `AI.PARSE_DOCUMENT` in `US`, `EU`, or supported single regions—never `europe-west2` (London) or `europe-west6` (Zurich)—and validate locations proactively with `bq_ai_lab.sql_guard`.
- **Bridge Directly to Module `03` RAG:** Store `chunk_id`, `start_page`, `end_page`, `content`, and source `claim_id` in a clustered table so Module `03` can compute embeddings (`AI.EMBED`) and `VECTOR_SEARCH` citations back to exact PDF page numbers.

### Exercise Verification Checklist

Before comparing with `solution.sql` and `solution.py`, confirm every check:

- [ ] Persists `AI.PARSE_DOCUMENT(..., options => JSON '{"schema": "raw-docai"}')` aliased `AS parsed_document` into a `solution_` table before calling `AI.CHUNK_DOCUMENT`.
- [ ] Sets `chunk_size => 600` (within `1..2000`) and projects `chunk_id`, `start_page`, `end_page`, `content`, and `status`.
- [ ] Keeps dataset location outside `europe-west2` and `europe-west6` and audits `COUNTIF(status != '')`.
- [ ] Passes `tools/bq_dry_run.py`, `--print-plan`, and `--sql-dry-run` cleanly.

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Choosing a Document Processor | [Choose a Document Processing Function](https://docs.cloud.google.com/bigquery/docs/choose-document-processing-function) |
| `AI.PARSE_DOCUMENT` Syntax | [`AI.PARSE_DOCUMENT` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-parse-document) |
| `AI.CHUNK_DOCUMENT` Syntax | [`AI.CHUNK_DOCUMENT` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-chunk-document) |
| `ML.PROCESS_DOCUMENT` Syntax | [`ML.PROCESS_DOCUMENT` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-process-document) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
