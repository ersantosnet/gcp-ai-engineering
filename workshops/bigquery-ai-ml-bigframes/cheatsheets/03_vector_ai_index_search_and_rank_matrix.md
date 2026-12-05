# Cheatsheet 03: Embeddings, Vector & AI Indexes, Hybrid Search & `AI.RANK` Matrix

> **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 03](../architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) | [References](../references/README.md)

## 1. Embedding Models & Generation Functions

| Embedding Model ID | Modality | Typical Dimensions | Best SQL Entrypoint | Primary Use Case |
| :--- | :--- | :---: | :--- | :--- |
| **`gemini-embedding-2`** | Unified Multimodal (Text, Image, PDF, Audio, Video) | Flexible MRL (`768` / `1536` / `3072`) | `AI.EMBED` / `AI.GENERATE_EMBEDDING` | Cross-modal semantic retrieval across filings, charts, photos, and text in one shared vector space. |
| **`text-embedding-005`** | Text (English & multilingual code/prose) | `768` (configurable `output_dimensionality`) | `AI.EMBED` / `AI.GENERATE_EMBEDDING` | High-throughput enterprise text RAG, task-typed retrieval (`RETRIEVAL_DOCUMENT`, `RETRIEVAL_QUERY`). |
| **`multimodalembedding@001`** | Text + Image + Video | `1408` | `AI.GENERATE_EMBEDDING` / `bigframes.ml.llm.MultimodalEmbeddingGenerator` | Dedicated image-to-text and visual product catalog similarity. |
| **Imported ONNX / TF Embedding Models** | Custom domain text/image | Model-defined | `ML.GENERATE_EMBEDDING` | Air-gapped or custom fine-tuned open encoders (`BGE`, `E5`) running inside BigQuery slots. |

### Scalar `AI.EMBED` vs. TVF `AI.GENERATE_EMBEDDING` vs. Autonomous Columns

| Mechanism | SQL Shape | Automatic Incremental Sync? | Best When |
| :--- | :--- | :---: | :--- |
| **Scalar `AI.EMBED`** | `AI.EMBED(content, endpoint => 'gemini-embedding-2')` | Manual unless used inside `GENERATED ALWAYS AS` | Inline query embedding, `AI.SIMILARITY` pairs, or autonomous column DDL. |
| **Autonomous Embedding Column** | `embedding STRUCT<result ARRAY<FLOAT64>, status STRING> GENERATED ALWAYS AS (AI.EMBED(body, endpoint => 'text-embedding-005')) STORED OPTIONS (asynchronous = TRUE)` | **Yes** (background async refresh on `INSERT`/`MERGE`) | Production knowledge bases where new documents stream in continuously; required by `AI.SEARCH` if no `CREATE AI INDEX` exists. |
| **TVF `AI.GENERATE_EMBEDDING`** | `FROM AI.GENERATE_EMBEDDING(MODEL ..., TABLE ...)` | Manual batch job | Explicit Vertex AI remote models with `task_type`, `output_dimensionality`, or custom open/imported models. |

## 2. Index Architecture Decision Matrix (`AI INDEX` vs. `VECTOR INDEX` vs. `SEARCH INDEX`)

> [!WARNING]
> **Strict Mutual Exclusion Guardrail:** Do **NOT** create a `CREATE AI INDEX` on a table that already has a `CREATE VECTOR INDEX` or an autonomous `GENERATED ALWAYS AS (AI.EMBED(...))` column. `bq_ai_lab.sql_guard` blocks this conflicting DDL automatically.

| Index Type | DDL Statement | Index Algorithm / Engine | Query Function | Best Fit & Operational Trade-Off |
| :--- | :--- | :--- | :--- | :--- |
| **Vector Index (`IVF`)** | `CREATE VECTOR INDEX idx ON t(emb) OPTIONS(index_type='IVF', distance_type='COSINE')` | Inverted File clustering (k-means partitions) | `VECTOR_SEARCH(...)` | Moderate corpora (`5k`–`10M` rows), tunable recall via `fraction_lists_to_search`. |
| **Vector Index (`TREE_AH`)** | `CREATE VECTOR INDEX idx ON t(emb) STORING(doc_id, sector) OPTIONS(index_type='TREE_AH', distance_type='COSINE')` | Google ScaNN (Tree + Asymmetric Hashing) | `VECTOR_SEARCH(...)` | Large corpora (`>10M` rows), sub-50ms ANN latency, supports `STORING(...)` payload columns to eliminate base-table post-filter joins. |
| **AI Index** *(Preview)* | `CREATE AI INDEX idx ON t(body) OPTIONS(...)` | Managed semantic embedding + ANN index | `AI.SEARCH(...)` | Zero-embedding-column semantic search over raw text/multimodal tables; monitor via `INFORMATION_SCHEMA.AI_INDEXES`. |
| **Search Index (Lexical)** | `CREATE SEARCH INDEX idx ON t(body) OPTIONS(analyzer='LOG_ANALYZER')` | Inverted token index (`LOG_ANALYZER`, `NO_OP_ANALYZER`, `PATTERN_ANALYZER`) | `SEARCH(body, 'exact-sku-404')` | Point lookups for exact tickers, SKU codes, error IDs, and JSON fields where dense embeddings blur exact tokens. |

## 3. Two-Stage Multimodal RAG Pipeline (`VECTOR_SEARCH` -> `AI.RANK` -> `AI.GENERATE`)

Bi-encoder ANN retrieval (`VECTOR_SEARCH` / `AI.SEARCH`) scales to billions of rows in milliseconds, while a cross-encoder reranker (`AI.RANK`, **verified GA**) jointly attends over `(query, candidate)` pairs to sharpen top-`5` precision before passing context to Gemini.

```mermaid
flowchart LR
    Q["User Query"] --> S1["Stage 1: Hybrid VECTOR_SEARCH or AI.SEARCH · Top 50"]
    S1 --> S2["Stage 2: Cross-Encoder AI.RANK · Top 5"]
    S2 --> S3["Stage 3: Grounded AI.GENERATE with Citations"]
```

### Empirically Verified `AI.RANK` Signature (GA — Positional 2nd & 3rd Arguments!)

> [!IMPORTANT]
> **Empirically Verified Signature:** `AI.RANK` takes the candidate column name and query text as **positional** 2nd and 3rd arguments — **NOT** `query =>` or `text_col =>`. Always bound the candidate subquery to **`LIMIT <= 50`** (or `top_k => 50`) before calling `AI.RANK`.

```sql
WITH candidates AS (
  SELECT
    base.chunk_id,
    base.doc_uri,
    base.content,
    distance
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.filing_chunks`,
    'embedding',
    (
      SELECT AI.EMBED(
        'What were the Q4 gross margin headwinds and liquidity covenants?',
        endpoint => 'text-embedding-005'
      ).result AS query_embedding
    ),
    top_k => 50,
    distance_type => 'COSINE',
    options => '{"fraction_lists_to_search": 0.1}'
  )
)
SELECT
  rank,
  score,
  chunk_id,
  doc_uri,
  content
FROM AI.RANK(
  TABLE candidates,
  'content',
  'What were the Q4 gross margin headwinds and liquidity covenants?',
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC;
```

## 4. Hybrid Lexical + Semantic Search Patterns

### 4.1 Native Hybrid `VECTOR_SEARCH` (`lexical_search_columns`)

Combine dense vector similarity with keyword matching in a single pass over an indexed table:

```sql
SELECT base.doc_id, base.title, distance
FROM VECTOR_SEARCH(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.equity_research_docs`,
  'embedding',
  query_value => (SELECT AI.EMBED('semiconductor margin expansion', endpoint => 'text-embedding-005').result),
  lexical_search_columns => ['title', 'body'],
  lexical_search_query_value => 'gross margin guidance',
  top_k => 20
);
```

### 4.2 Exact Lexical Tokenization (`TEXT_ANALYZE` & `SEARCH`)

| Analyzer | Behavior | Best Use Case |
| :--- | :--- | :--- |
| **`LOG_ANALYZER`** *(Default)* | Lowercases and splits on delimiters (`delimiters` configurable in `analyzer_options`) | Log lines, emails, URLs, product descriptions, JSON values. |
| **`NO_OP_ANALYZER`** | Preserves the entire string as one verbatim token | Exact IDs, case-sensitive ticker symbols, exact UUIDs. |
| **`PATTERN_ANALYZER`** | Extracts tokens matching a regex (`patterns` option; default `\b\w{2,}\b`) | Custom SKU formats, financial filing codes (`10-K`, `Item 7A`), IP prefixes. |

### 4.3 `AI.SEARCH` & Zero-Index `AI.SIMILARITY`

- **`AI.SEARCH` prerequisite (verified on live dry-run):** Target table **must** have either an autonomous embedding column (`GENERATED ALWAYS AS (AI.EMBED(...))`) or a `CREATE AI INDEX` on `column_to_search`. Calling `AI.SEARCH` on a plain `STRING` column raises `400 No generation expression found for the column_to_search`.
- **`AI.SIMILARITY`:** Computes scalar cosine similarity between two text or `ObjectRef` inputs directly without building a persistent index — ideal for small `< 10,000`-row deduplication or sanity-checking semantic drift.

## 5. Vector & AI Index Governance Views

| `INFORMATION_SCHEMA` View | Key Operational Health Signals |
| :--- | :--- |
| `INFORMATION_SCHEMA.VECTOR_INDEXES` | `index_status` (`ACTIVE`), `coverage_percentage` (alert if `< 95%`), `last_refresh_time`, `index_storage_bytes`. |
| `INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS` / `_OPTIONS` | Indexed column names, `STORING(...)` payload columns, `index_type` (`IVF` / `TREE_AH`), `distance_type`. |
| `INFORMATION_SCHEMA.AI_INDEXES` / `_COLUMNS` | Managed AI Index build progress, base table reference, and indexed source columns. |

## 6. Official Documentation References

- [`AI.EMBED` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-embed)
- [Autonomous Embedding Generation](https://docs.cloud.google.com/bigquery/docs/autonomous-embedding-generation)
- [Vector Index Introduction](https://docs.cloud.google.com/bigquery/docs/vector-index-intro)
- [AI Index Overview](https://docs.cloud.google.com/bigquery/docs/ai-index-overview)
- [Search Functions Reference (`SEARCH`, `VECTOR_SEARCH`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/search_functions)
- [`AI.SEARCH` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-search)
- [`AI.RANK` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-rank)
- [`AI.SIMILARITY` Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-similarity)
- [Text Analysis Functions (`TEXT_ANALYZE`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/text-analysis-functions)
- [PDF RAG Pipeline Guide](https://docs.cloud.google.com/bigquery/docs/rag-pipeline-pdf)
