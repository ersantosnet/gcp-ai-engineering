---
marp: true
theme: default
paginate: true
---

# Deck 01 — Generative AI SQL, Unstructured Intelligence & Two-Stage RAG

**BigQuery AI, ML, Unstructured Data & BigFrames Mastery (`Modules 00–03`)**

- **Verticals Covered:** Retail & Global E-Commerce · Insurance & Financial Filings · Capital Markets & Equity Research
- **Canonical Models:** `gemini-3.8-flash` · `gemini-3.5-flash-lite` · `gemini-4-argon` · `gemini-embedding-2` · `text-embedding-005`
- **Author:** Eri Santos (`Apache-2.0`)
- **Companions:** [Instructor Guide](../INSTRUCTOR_GUIDE.md) · [Cheatsheet 01](../cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) · [Cheatsheet 02](../cheatsheets/02_unstructured_objectref_and_docai_reference.md) · [Cheatsheet 03](../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md)

---

## Slide 2 — The 3-Layer Cloud-Native Workshop Blueprint (`Module 00`)

```mermaid
flowchart LR
    L0["Layer 0: Compass Notebook & Studio 127.0.0.1:8091"] --> L1["Layer 1: Lectures, ADRs, Cheatsheets, Slides & Refs"]
    L1 --> L2["Layer 2: bq_ai_lab Runtime, Org-Policy Terraform & Fixtures"]
    L2 --> L3["Layer 3: 9 Multi-Industry Modules & 36 Live-First Lessons"]
```

- **Live-First Guarded Execution:** Every lesson supports `--print-plan` (offline SQL render), `--sql-dry-run` (free live BigQuery byte estimate), and default live execution with `maximum_bytes_billed >= 50 MiB`.
- **Zero Data Movement:** Structured tables, GCS `ObjectRef` PDFs/images/audio, embeddings, and models stay governed inside BigQuery (`US`).
- **Bootstrap & Teardown:** `infra/bootstrap_bigquery_ai.py` + `infra/teardown_bigquery_ai.py` guarantee `remaining_active: 0`.

---

## Slide 3 — Connections, Remote Models & Canonical Routing (`01.1`)

| Routing Dimension | Production Contract | Guardrail / Anti-Pattern |
| :--- | :--- | :--- |
| **Default End-User Auth (`AI.*`)** | Omit `connection_id` completely | **Never** pass `connection_id => 'DEFAULT'` (`sql_guard` error) |
| **Cloud Resource Connection** | `connection_id => '${PROJECT_ID}.US.bq_ai_conn'` | Least-privilege IAM on auto-provisioned SA; zero static JSON keys |
| **Balanced / Triage / Reasoning** | `gemini-3.8-flash` / `gemini-3.5-flash-lite` / `gemini-4-argon` (`global`) | Zero retired Gemini model IDs or display names |
| **Live Voice / Audio** | `gemini-3.8-live` (`us-central1` regional routing) | Never send Live WebSockets to `global` |

- `bq_ai_lab.config.resolve_model_location(model)` automatically returns `"us-central1"` for `gemini-3.8-live` and `"global"` for Gemini 3.x / 4 and embeddings.

---

## Slide 4 — Structured Extraction with `AI.GENERATE` & Typed Scalars (`01.2`)

```sql
SELECT
  review_id,
  AI.GENERATE(
    ('Extract defect category and refund risk: ', review_text),
    endpoint => 'gemini-3.8-flash',
    output_schema => 'category STRING, severity INT64, needs_refund BOOL',
    max_error_ratio => 0.05
  ) AS extracted
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
LIMIT 20;
```

- **`AI.GENERATE` (`output_schema`):** Emits typed SQL `STRUCT` fields directly — eliminating brittle regex parsing of free-form prose.
- **Typed Scalars:** Use `AI.GENERATE_BOOL`, `AI.GENERATE_INT`, and `AI.GENERATE_DOUBLE` when downstream filters or KPIs expect strict primitives.
- **`AI.GENERATE_TABLE` / `AI.GENERATE_TEXT`:** Use when invoking an explicit `CREATE MODEL ... REMOTE WITH CONNECTION` endpoint (tuned, partner, or open models).

---

## Slide 5 — Managed SQL Operators & GoogleSQL Pipe Syntax (`01.3`)

- **Single-STRUCT Mandatory Rule:** Wrap multi-part prompt + column inside one tuple:
  - `WHERE AI.IF(('Is this an urgent safety defect? ', review_text))`
  - `ORDER BY AI.SCORE(('Score refund risk 1 to 10: ', review_text)) DESC`
- **Zero-DDL Operators (GA):** `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG` (`<= 1,000` groups / `10,000`-token output guard), and `AI.TRANSLATE` (scalar, user credentials).
- **Linear Pipe Syntax (`|>`):** Eliminate deep subquery pyramids:

```sql
FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
|> EXTEND AI.TRANSLATE(review_text, target_language => 'en') AS en_text
|> EXTEND AI.CLASSIFY(en_text, ['sizing', 'shipping', 'quality', 'billing']) AS topic
|> AGGREGATE COUNT(*) AS n, AI.AGG(en_text, '1-sentence complaint summary') AS theme
   GROUP BY topic
|> WHERE n >= 3;
```

---

## Slide 6 — Token FinOps & `MINIMIZE_COST` Distillation (`01.4`)

- **Pre-Flight Token Audit (`AI.COUNT_TOKENS`):** Measure exact prompt volume before running full-table `AI.GENERATE` jobs:
  ```sql
  SELECT SUM(AI.COUNT_TOKENS(('Summarize: ', review_text)).total_tokens) AS total_tokens
  FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`;
  ```
- **Model Distillation (`optimization_mode => 'MINIMIZE_COST'`):**
  - Strictly scoped to `AI.IF` and `AI.CLASSIFY` when precomputed `embeddings =>` are provided.
  - Trains a lightweight distilled classifier over the table's embeddings to label bulk rows at a fraction of full-LLM cost.
- **Cost Floor Reality:** BigQuery charges `$6.25/TiB` with a `10 MiB` minimum per referenced table; workshop guardrails enforce `MIN_BYTES_BILLED = 50 MiB` (`DEFAULT_MAX_BYTES_BILLED = 100 MiB`).

---

## Slide 7 — Unstructured Multimodal Data: Object Tables & `ObjectRef` (`02.1`)

| Capability | Object Tables | `ObjectRef` Columns (`OBJ.*`) |
| :--- | :--- | :--- |
| **Row Layout** | 1 GCS file per row (`uri`, `content_type`, `ref`) | Structured business columns + `ObjectRef` / `ARRAY<ObjectRef>` in one row |
| **Runtime Access** | Connection attached at external table DDL | `OBJ.MAKE_REF` -> `OBJ.FETCH_METADATA` -> `OBJ.GET_ACCESS_URL` / `OBJ.GET_READ_URL` |
| **Hard Limits** | GCS IAM via connection SA | Max `20` Cloud resource connections per project/region; max `5` external projects |

- **Shadowing Guard:** Never alias another expression `AS ref` when selecting from an Object Table or `OBJ.LIST(...)`.
- **`OBJ.GET_READ_URL`:** Generates `45`-minute signed read URLs that render inline image thumbnails inside BigQuery Studio.

---

## Slide 8 — Document Intelligence: `AI.PARSE_DOCUMENT` & `AI.CHUNK_DOCUMENT` (`02.2`)

```mermaid
flowchart LR
    PDF["GCS PDF <= 130 Pages"] --> Parse["AI.PARSE_DOCUMENT · GA"]
    Parse -->|"layout-v1"| Blocks["Flat Reading-Order Blocks · SQL & Agents"]
    Parse -->|"raw-docai AS parsed_document"| Chunk["AI.CHUNK_DOCUMENT · GA"]
    Chunk --> Rows["chunk_id · start_page · end_page · content"]
```

- **Auto-Managed Processor (`bq-created-layout-parser`):** Zero idle holding fee — billed strictly per processed page. First run needs `roles/documentai.editor`; steady-state needs only `roles/documentai.viewer`.
- **Two Schemas:** `layout-v1` (default, compact blocks) vs. `raw-docai` (**required** for `AI.CHUNK_DOCUMENT`).
- **Regional Exclusion:** Supported in `US`/`EU` multi-regions and US/EU single regions **except `europe-west2` and `europe-west6`**. Max `130` pages (no page-range slicing).

---

## Slide 9 — Multimodal Gemini, Cloud AI Services & Persistent Python UDFs (`02.3`, `02.4`)

- **Multimodal Gemini + Image SQL (`02.3`):** Combine `ObjectRef` images (`insurance_bumper_damage.png`, `retail_product_jacket.png`) with `AI.GENERATE`, or preprocess tensors directly in SQL via `ML.DECODE_IMAGE`, `ML.RESIZE_IMAGE`, `ML.CONVERT_IMAGE_TYPE`, and `ML.CONVERT_COLOR_SPACE`.
- **Cloud AI Remote Models (`02.4`):** `ML.PROCESS_DOCUMENT`, `ML.ANNOTATE_IMAGE`, `ML.TRANSCRIBE` (`claims_call_center_001.wav`), `ML.UNDERSTAND_TEXT`, and `ML.TRANSLATE`.
- **Empirically Verified Python UDF Rule:** `CREATE TEMP FUNCTION ... LANGUAGE python` is **NOT supported** in BigQuery. Always declare persistent dataset-scoped Python UDFs:
  ```sql
  CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.demo_normalize_code`(s STRING)
  RETURNS STRING LANGUAGE python
  OPTIONS (runtime_version = 'python-3.11', entry_point = 'norm')
  AS r"""def norm(s): return (s or '').strip().upper()""";
  ```

---

## Slide 10 — Embeddings & Autonomous Columns (`03.1`, `03.2`)

- **Canonical Embedding Models:**
  - `gemini-embedding-2`: Unified multimodal vectors (text, PDFs, charts, images, audio).
  - `text-embedding-005`: Fast enterprise text retrieval (`768`-dim).
  - `multimodalembedding@001`: Dedicated visual + text embeddings (`1408`-dim).
- **Autonomous Embeddings (`03.2`):** Keep vectors synchronized automatically on `INSERT` / `MERGE`:
  ```sql
  embedding STRUCT<result ARRAY<FLOAT64>, status STRING>
    GENERATED ALWAYS AS (AI.EMBED(content, endpoint => 'text-embedding-005'))
    STORED OPTIONS (asynchronous = TRUE)
  ```
- **Go deeper:** [Linear algebra for embeddings (`00/05`)](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb)

---

## Slide 11 — `VECTOR INDEX`, `AI INDEX` & Lexical `SEARCH INDEX` (`03.2`, `03.3`)

| Index Type | Algorithm | Best Fit | Critical Guardrail |
| :--- | :--- | :--- | :--- |
| **`CREATE VECTOR INDEX`** | `IVF` or `TREE_AH` (ScaNN) + `STORING(...)` | Sub-50ms ANN over millions/billions of rows | Monitor `coverage_percentage` in `INFORMATION_SCHEMA.VECTOR_INDEXES` |
| **`CREATE AI INDEX`** *(Preview)* | Managed embedding + ANN index | Zero-embedding-column semantic search via `AI.SEARCH` | **Mutually exclusive** with `VECTOR INDEX` or autonomous `AI.EMBED` column on the same table |
| **`CREATE SEARCH INDEX`** | Inverted token index (`LOG_ANALYZER`, `NO_OP_ANALYZER`, `PATTERN_ANALYZER`) | Exact tickers, SKUs, JSON keys, and error codes (`SEARCH`) | Combine with `VECTOR_SEARCH(..., lexical_search_columns => [...])` for hybrid recall |

---

## Slide 12 — Two-Stage Multimodal PDF RAG with GA `AI.RANK` (`03.4`, `03.5`)

- **Why Two Stages?** Bi-encoder `VECTOR_SEARCH` retrieves `top_k = 50` candidates across millions of chunks in milliseconds; cross-encoder **`AI.RANK`** (GA) attends jointly over `(query, chunk)` to surface the exact top `5` passages.
- **Empirically Verified `AI.RANK` Signature (Positional 2nd & 3rd Args!):**
  ```sql
  SELECT rank, score, chunk_id, content
  FROM AI.RANK(
    TABLE top50_candidates,
    'content',
    'What covenants govern Q4 liquidity?',
    model => 'semantic-ranker-default@latest',
    top_n => 5
  )
  ORDER BY rank ASC;
  ```
- **Guardrail:** Always constrain Stage 1 to `top_k <= 50` / `LIMIT <= 50` before invoking `AI.RANK`, then pass only the top `5` chunks into `AI.GENERATE` for cited equity research synthesis (`03.5`).
