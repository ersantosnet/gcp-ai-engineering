# ADR 03: Embeddings, AI Indexes vs. Vector Indexes, Hybrid Search, and Two-Stage RAG

**Status:** Accepted
**Module Scope:** [`03_embeddings_vector_search_and_rag`](../03_embeddings_vector_search_and_rag/) (`03.1`–`03.5`) — Capital Markets and Equity Research
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Lecture 03](../lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) | [Cheatsheet 03](../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md)

## Context and Architectural Problem

Capital markets research teams search across millions of earnings transcripts, 10-K SEC filings, market news wires (`bbc_news`), and embedded revenue charts. Naive single-stage vector search fails production accuracy and cost targets for four reasons:

1. **Index Collision Errors:** Creating a `CREATE AI INDEX` on a table that already carries a `CREATE VECTOR INDEX` or an autonomous embedding column (`GENERATED ALWAYS AS (AI.EMBED(...)) STORED`) fails DDL validation because BigQuery enforces strict mutual exclusivity between managed AI indexes and manual vector indexes.
2. **Recall Loss on Exact Financial Tickers and Clauses:** Pure dense cosine similarity misses exact identifiers such as ticker symbols (`ACME-Q4`), covenant IDs, or GAAP footnote codes unless paired with lexical search (`CREATE SEARCH INDEX`, `SEARCH`, `TEXT_ANALYZE`, or single-query hybrid `VECTOR_SEARCH`).
3. **Unbounded Cross-Encoder Reranking Spend:** Passing thousands of raw unindexed rows directly into `AI.RANK` explodes cross-encoder token billing and latency because every candidate is scored jointly against the query.
4. **Unprotected RAG Generation:** Injecting retrieved PDF chunks straight into `AI.GENERATE` without PII de-identification and prompt-injection screening exposes sensitive analyst notes and enables indirect prompt injection from external filings.

## Decision

Implement a disciplined two-stage retrieval and grounded generation architecture in BigQuery with explicit index-selection rules, strict candidate caps before `AI.RANK`, and mandatory Cloud DLP v2 before Regional Model Armor screening:

1. **Embedding Model Tiering:** Use `gemini-embedding-2` for unified multimodal text/image/PDF embeddings, `text-embedding-005` for fast English financial prose, `multimodalembedding@001` for legacy visual-text parity, and self-deployed MaaS (`embeddinggemma-300m`) or imported ONNX/TensorFlow models when sovereign or custom domain embeddings are required.
2. **Managed `CREATE AI INDEX` vs. Explicit `CREATE VECTOR INDEX`:**
   - Choose **`CREATE AI INDEX`** (Preview, standard tables only, `AUTO COLUMNS` or `1..50` `STRING` columns) for turnkey managed semantic indexing without maintaining separate embedding columns (`1M`-row ceiling on-demand; scales up to `100M` rows with a `BACKGROUND` slot reservation; monitor background jobs via `STARTS_WITH(job_id, 'gc_')`; remove via `DROP AI INDEX`).
   - Choose **Autonomous Embeddings** (`GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)`) + `AI.SEARCH` when rows stream continuously and you want transparent embedding columns managed automatically by BigQuery.
   - Choose **`CREATE VECTOR INDEX`** (`GA`, `IVF` for moderate corpora `< 10M` rows or `TREE_AH` ScaNN for tens to hundreds of millions of vectors, plus `STORING(ticker, filing_year)` for pre-filtering) + **`CREATE SEARCH INDEX`** (`LOG_ANALYZER` or `PATTERN_ANALYZER`) when you require explicit recall tuning (`fraction_lists_to_search`), hybrid single-query `VECTOR_SEARCH`, and GA SLA guarantees.
   - **Strict Mutual Exclusivity:** Maintain separate tables for `CREATE AI INDEX` and `CREATE VECTOR INDEX` / autonomous embeddings (`bq_ai_lab.sql_guard` enforces this invariant statically).
3. **Two-Stage Retrieval and `AI.RANK` (`GA`) Contract:** Retrieve at most **`top-50`** candidates via `VECTOR_SEARCH` or `AI.SEARCH`, then rerank with `AI.RANK` (`GA`) using its empirically verified positional signature `AI.RANK(TABLE candidates | (subquery), 'column_to_rank', 'query', model => 'semantic-ranker-default@latest', top_n => 5)`.
4. **Grounded Multimodal RAG Safety Gate:** Pass the top-5 reranked chunks and user query through **Cloud DLP v2** de-identification strictly before **Regional Model Armor** (`sanitizeUserPrompt` and `sanitizeModelResponse`) prior to grounded `AI.GENERATE` synthesis with page-level citations (`start_page`, `end_page`, `chunk_id`).

## Two-Stage Hybrid RAG and Index Topology

```mermaid
flowchart TB
    subgraph Ingest["1. Multimodal Filing Ingestion"]
        PDF["10-K PDFs and Charts in GCS"] --> PD["AI.PARSE_DOCUMENT raw-docai"]
        PD --> CH["AI.CHUNK_DOCUMENT chunk_id, start_page, end_page"]
    end

    subgraph IndexPaths["2. Mutually Exclusive Indexing Paths"]
        P1["Path A - CREATE AI INDEX on Table A - 1M on-demand or 100M BACKGROUND"]
        P2["Path B - Autonomous AI.EMBED Column plus AI.SEARCH on Table B"]
        P3["Path C - CREATE VECTOR INDEX IVF or TREE_AH plus STORING on Table C"]
        P4["Lexical Companion - CREATE SEARCH INDEX with LOG_ANALYZER"]
    end

    subgraph Retrieval["3. Stage 1 Candidate Recall - Top 50 Cap"]
        S1["VECTOR_SEARCH or AI.SEARCH - AUTO, VECTOR, or HYBRID"]
    end

    subgraph RerankAndGuard["4. Stage 2 Rerank and Mandatory Safety Gate"]
        RK["AI.RANK GA - positional column and query, top_n = 5"]
        DLP["Cloud DLP v2 De-identification"]
        MA["Regional Model Armor Prompt and Response Screen"]
        GEN["AI.GENERATE Grounded Answer with Page Citations"]
    end

    CH --> P1
    CH --> P2
    CH --> P3
    CH --> P4
    P1 --> S1
    P2 --> S1
    P3 --> S1
    P4 --> S1
    S1 -->|"<= 50 candidates"| RK
    RK -->|"top 5 chunks"| DLP
    DLP --> MA
    MA --> GEN
```

## Index Strategy Comparison Matrix

The table contrasts BigQuery's four retrieval indexing patterns so architects pick one consistent mechanism per table.

| Dimension | `CREATE AI INDEX` | Autonomous Embeddings + `AI.SEARCH` | `CREATE VECTOR INDEX` (`IVF` / `TREE_AH`) | `CREATE SEARCH INDEX` (`SEARCH`) |
| :--- | :--- | :--- | :--- | :--- |
| **Launch Stage** | Preview | Preview | GA | GA |
| **Table Support** | Standard tables only | Standard tables with `GENERATED ALWAYS AS` | Standard tables (vector `ARRAY<FLOAT64>`) | Standard tables (`STRING`, `JSON`, `STRUCT`) |
| **Scale Ceiling** | `1M` rows on-demand; `100M` rows with `BACKGROUND` reservation | Asynchronous background backfill | Tens to hundreds of millions (`TREE_AH` ScaNN) | Petabyte-scale inverted token index |
| **Coexistence Rule** | Mutually exclusive with `VECTOR INDEX` and autonomous embeddings | Feeds `AI.SEARCH` (`AUTO`/`VECTOR`/`HYBRID`) | Can coexist with `CREATE SEARCH INDEX` on the same table | Can coexist with `CREATE VECTOR INDEX` for hybrid search |
| **Background Job Telemetry** | `INFORMATION_SCHEMA.AI_INDEXES`, `STARTS_WITH(job_id, 'gc_')` | `INFORMATION_SCHEMA.JOBS` async generation | `INFORMATION_SCHEMA.VECTOR_INDEXES*` (`coverage_percentage`) | `INFORMATION_SCHEMA.SEARCH_INDEXES` |
| **Best Use Case** | Zero-boilerplate managed semantic search on `1..50` `STRING` columns | Streaming inserts needing auto-refreshed embeddings | Tunable ANN (`fraction_lists_to_search`, `STORING()`) and hybrid search | Exact financial tickers, SKU IDs, log error codes, JSON keys |

## Reference Two-Stage Retrieval SQL Pattern

```sql
WITH stage1_candidates AS (
  SELECT
    base.doc_id,
    base.chunk_id,
    base.start_page,
    base.end_page,
    base.content,
    distance
  FROM VECTOR_SEARCH(
    TABLE `my-project-id.bq_ai_workshop.filing_chunks_vec`,
    'content_embedding',
    (
      SELECT AI.EMBED(
        'What drove Q4 gross margin expansion and operating cash flow?',
        endpoint => 'text-embedding-005'
      ).result AS query_embedding
    ),
    top_k => 50,
    distance_type => 'COSINE',
    options => '{"fraction_lists_to_search": 0.10}'
  )
  LIMIT 50
)
SELECT
  rank,
  score,
  doc_id,
  chunk_id,
  start_page,
  end_page,
  content
FROM AI.RANK(
  TABLE stage1_candidates,
  'content',
  'What drove Q4 gross margin expansion and operating cash flow?',
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC;
```

## Recall vs. Latency Tuning Formulas

For an `IVF` index partitioned into $L$ inverted lists, probing a fraction $f \in (0, 1]$ (`fraction_lists_to_search`) scans approximately $f \cdot N$ vectors instead of all $N$ vectors. Setting $f = 0.05$ reduces vector distance work by $20\times$, while pushing `STORING(ticker, fiscal_year)` predicates into the index prevents post-filtering from starving `top_k`. For mathematical derivations of cosine similarity, dot product, and ANN quantization, see [`learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb`](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) and [`learning/08-embeddings/05_vector_indexes_and_ann.ipynb`](../../../learning/08-embeddings/05_vector_indexes_and_ann.ipynb).

## Anti-Patterns and Remediation

1. **Anti-Pattern — Using Named Arguments `query =>` or `text_col =>` in `AI.RANK`:** Fails live BigQuery dry-run (`Named argument query not found in signature for call to function AI.RANK`). Always pass `'column_to_rank'` and `'query'` as positional 2nd and 3rd arguments.
2. **Anti-Pattern — Calling `AI.SEARCH` on a Plain Table Without Autonomous Embeddings or `AI INDEX`:** Fails BigQuery validation (`No generation expression found for the column_to_search`). Define either a `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)` column or a `CREATE AI INDEX` first.
3. **Anti-Pattern — Combining `CREATE AI INDEX` and `CREATE VECTOR INDEX` on One Table:** Rejected by BigQuery DDL. Keep managed AI-indexed tables separate from manually vector-indexed tables.
4. **Anti-Pattern — Running `AI.RANK` Directly Over an Entire Table:** Causes severe latency and reranker spend. Always gate `AI.RANK` behind a `VECTOR_SEARCH` or `AI.SEARCH` stage capped at `<= 50` rows.

## Module 03 Lesson Alignment

| Lesson Directory | Architectural Responsibility |
| :--- | :--- |
| `03.1_text_multimodal_and_open_embeddings` | `AI.EMBED`, `AI.GENERATE_EMBEDDING`, `ML.GENERATE_EMBEDDING`, `gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001`, MaaS/`embeddinggemma-300m`, ONNX/TF, `ML.DISTANCE` |
| `03.2_autonomous_embeddings_and_ai_indexes` | Autonomous `GENERATED ALWAYS AS (AI.EMBED(...))` columns, `CREATE AI INDEX` (`1M`/`100M` `BACKGROUND`, `gc_` jobs, `DROP AI INDEX`), mutual exclusivity break-it, `AI.SIMILARITY` |
| `03.3_vector_indexes_and_lexical_search_indexes` | `CREATE VECTOR INDEX` (`IVF`, `TREE_AH`, `STORING()`), `INFORMATION_SCHEMA.VECTOR_INDEXES*`, `CREATE SEARCH INDEX`, `SEARCH`, `TEXT_ANALYZE` |
| `03.4_vector_search_hybrid_ai_search_and_ai_rank` | `VECTOR_SEARCH` single-query hybrid search, `AI.SEARCH` (`AUTO`/`VECTOR`/`HYBRID`), `AI.RANK` (`GA`, `top-50` -> `top-5`) |
| `03.5_end_to_end_multimodal_pdf_rag_pipeline` | Full 10-K PDF RAG (`AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT` -> `VECTOR_SEARCH` -> `AI.RANK` -> DLP -> Model Armor -> grounded `AI.GENERATE` + NDCG/recall eval) |

## Official Documentation References

- [Generate Text Embeddings](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding)
- [Generate Multimodal Embeddings](https://docs.cloud.google.com/bigquery/docs/generate-multimodal-embeddings)
- [Autonomous Embedding Generation](https://docs.cloud.google.com/bigquery/docs/autonomous-embedding-generation)
- [AI Index Overview](https://docs.cloud.google.com/bigquery/docs/ai-index-overview)
- [Manage AI Indexes](https://docs.cloud.google.com/bigquery/docs/ai-index)
- [Vector Index Overview](https://docs.cloud.google.com/bigquery/docs/vector-index-intro)
- [Vector Search Guide](https://docs.cloud.google.com/bigquery/docs/vector-search)
- [Search Indexes and Lexical Search](https://docs.cloud.google.com/bigquery/docs/search-index)
- [AI.SEARCH Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-search)
- [AI.RANK Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-rank)
- [Build a PDF RAG Pipeline in BigQuery](https://docs.cloud.google.com/bigquery/docs/rag-pipeline-pdf)
