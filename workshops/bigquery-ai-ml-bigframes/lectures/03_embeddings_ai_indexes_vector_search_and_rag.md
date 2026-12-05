# Lecture 03: Embeddings, AI Indexes, Vector Search, Hybrid Retrieval, and Two-Stage RAG

**Module Alignment:** [`03_embeddings_vector_search_and_rag`](../03_embeddings_vector_search_and_rag/) (Lessons `03.1` through `03.5`)
**Industry Vertical:** Capital Markets and Equity Research (`bbc_news`, synthetic 10-K SEC earnings filings, and revenue charts)
**Runtime Contract:** Google Cloud BigQuery (`US`), `gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001`, `AI.RANK` (`semantic-ranker-default@latest`), Cloud DLP v2 before Regional Model Armor
**Companion Navigation:** [Lectures Hub](./README.md) · [ADR 03](../architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) · [Cheatsheet 03](../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) · [Setup Compass](../00_setup_and_bigquery_ai_compass.ipynb)

## Engineering Problem

Equity research analysts synthesize answers across breaking financial news wires (`bbc_news`), multi-page 10-K SEC filings, footnote tables, and revenue charts. Single-stage dense vector retrieval breaks down in capital markets workloads for four structural reasons:

1. **Exact-Token Recall Collapse:** Pure bi-encoder cosine similarity excels on conceptual queries ("margin compression drivers") but routinely ranks the wrong issuer first when an analyst searches exact tickers (`ACME-Q4`), bond CUSIPs, or GAAP rule numbers (`ASC 606`).
2. **Stale Embeddings and Index Collisions:** Manually re-embedding tables after nightly earnings drops creates retrieval lag, yet combining `CREATE AI INDEX` and `CREATE VECTOR INDEX` (or autonomous embeddings) on the same BigQuery table violates DDL mutual exclusivity.
3. **Cross-Encoder Cost Blowup:** Bi-encoder retrieval computes fast $O(d)$ inner products, whereas cross-encoder reranking (`AI.RANK`) reads `(query, passage)` jointly through full transformer self-attention. Passing thousands of unindexed rows into `AI.RANK` spikes latency and spend by orders of magnitude.
4. **Unchecked Indirect Prompt Injection and PII Leakage:** External filings or analyst notes can contain confidential client emails or adversarial text embedded inside PDF footnotes. Synthesizing answers directly from retrieved chunks without Cloud DLP v2 and Regional Model Armor violates enterprise security standards.

BigQuery resolves all four issues inside SQL through multimodal embeddings, autonomous embeddings and `CREATE AI INDEX`, tunable `CREATE VECTOR INDEX` (`IVF` / `TREE_AH` ScaNN) + `CREATE SEARCH INDEX`, two-stage `VECTOR_SEARCH` / `AI.SEARCH` -> `AI.RANK` (`GA`) pipelines, and safety-gated `AI.GENERATE` synthesis.

## Core Mental Model

Production enterprise RAG follows a **recall-then-precision funnel**. Stage 1 uses fast approximate nearest neighbor (ANN) vector indexes paired with lexical search indexes to narrow millions of chunks down to at most `50` high-recall candidates in milliseconds. Stage 2 invokes a cross-encoder (`AI.RANK`, `semantic-ranker-default@latest`) exclusively on those `<= 50` candidates to select the top `5` highest-precision passages, which then pass through Cloud DLP v2 and Regional Model Armor before grounded generation.

```mermaid
flowchart LR
    subgraph Embed["1. Embedding and Index Layer"]
        M1["gemini-embedding-2 and text-embedding-005"]
        I1["Table A - CREATE AI INDEX - 1M on-demand or 100M BACKGROUND"]
        I2["Table B - Autonomous AI.EMBED Column plus AI.SEARCH"]
        I3["Table C - CREATE VECTOR INDEX IVF/TREE_AH plus STORING and SEARCH INDEX"]
    end

    subgraph Stage1["2. Stage 1 High-Recall Retrieval"]
        R1["VECTOR_SEARCH or AI.SEARCH - Hybrid Semantic plus Lexical - Top 50 Cap"]
    end

    subgraph Stage2["3. Stage 2 Cross-Encoder Precision"]
        R2["AI.RANK GA - Positional column_to_rank and query - Top 5"]
    end

    subgraph GuardGen["4. Mandatory Safety Gate and Grounded Answer"]
        DLP["Cloud DLP v2 De-identify"]
        MA["Regional Model Armor Prompt and Response"]
        GEN["AI.GENERATE with chunk_id and Page Citations"]
    end

    M1 --> I1
    M1 --> I2
    M1 --> I3
    I1 --> R1
    I2 --> R1
    I3 --> R1
    R1 -->|"<= 50 rows"| R2
    R2 -->|"top 5 chunks"| DLP
    DLP --> MA
    MA --> GEN
```

## Intuition First

Three quantitative mechanics explain embedding geometry, ANN recall tuning, and why two-stage reranking improves NDCG@5 while bounding cost.

### Cosine Distance vs. L2 Normalization and Dot Product

- **What it does:** Measures semantic closeness between query vector $q \in \mathbb{R}^{d}$ and document chunk vector $v \in \mathbb{R}^{d}$ using cosine distance $1 - \frac{q \cdot v}{\Vert q \Vert_2 \Vert v \Vert_2}$.
- **Why you care:** When an embedding model outputs unit-normalized vectors ($\Vert q \Vert_2 = \Vert v \Vert_2 = 1$), cosine distance, Euclidean squared distance, and negative dot product induce identical nearest-neighbor rankings, but `DOT_PRODUCT` avoids redundant square-root norm divisions during billion-vector scans.
- **Knob to turn:** Match `distance_type` (`'COSINE'` default, `'EUCLIDEAN'`, or `'DOT_PRODUCT'`) identically between `CREATE VECTOR INDEX` and `VECTOR_SEARCH`.
- **Formula:**
  $$d_{\text{cos}}(q, v) = 1 - \frac{q \cdot v}{\Vert q \Vert_2 \Vert v \Vert_2}$$
- **Python intuition:**
  ```python
  import numpy as np
  cos_dist = 1.0 - float(np.dot(q, v) / (np.linalg.norm(q) * np.linalg.norm(v)))
  ```
- **Go deeper:** [Linear algebra for embeddings (`00/05`)](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Semantic search from scratch (`08/04`)](../../../learning/08-embeddings/04_semantic_search_from_scratch.ipynb)

### IVF / TREE_AH Recall vs. Scan Fraction (`fraction_lists_to_search`)

- **What it does:** Partitions $N$ vectors into $L$ Voronoi centroids (`IVF`) or asymmetric-hashing trees (`TREE_AH` ScaNN) and scans only a fraction $f \in (0, 1]$ of clusters closest to the query vector.
- **Why you care:** Brute-force scanning (`use_brute_force => TRUE`) guarantees `1.00` recall but scales $O(N \cdot d)$, whereas probing $f = 0.05$ (`5%` of clusters) cuts compute by `20x` while typically retaining `> 0.94` recall@10. Adding `STORING(ticker, fiscal_year)` lets BigQuery pre-filter metadata inside the index rather than dropping results after `top_k`.
- **Knob to turn:** Start with `fraction_lists_to_search = 0.05` on `IVF` (`< 10M` rows) or `TREE_AH` (`>= 10M` rows), measure Recall@10 against `use_brute_force => TRUE` on a validation slice, and tune $f$ upward if recall drops below `0.95`.
- **Python intuition:**
  ```python
  recall_at_k = len(set(ann_ids[:10]) & set(exact_ids[:10])) / 10.0
  ```
- **Go deeper:** [Vector indexes and ANN (`08/05`)](../../../learning/08-embeddings/05_vector_indexes_and_ann.ipynb) · [Hashing and similarity sketches (`00/08`)](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb)

### Worked Example: Evaluating Two-Stage `AI.RANK` Lift with NDCG@5

Suppose Stage 1 (`VECTOR_SEARCH`, `top_k = 50`) returns the top 5 passages with graded relevance scores `[1, 0, 3, 2, 0]` (where `3` = exact 10-K revenue footnote, `2` = supporting margin table, `1` = tangential mention). Reranking the `50` candidates with `AI.RANK` (`top_n = 5`) surfaces `[3, 2, 1, 0, 0]`.

Using $\text{DCG}@5 = \sum_{i=1}^{5} \frac{2^{\text{rel}_i} - 1}{\log_2(i + 1)}$ and $\text{NDCG}@5 = \text{DCG}@5 / \text{IDCG}@5$:

| Retrieval Stage | Top-5 Relevance Grades | $\text{DCG}@5$ | $\text{IDCG}@5$ | $\text{NDCG}@5$ |
| :--- | :---: | :---: | :---: | :---: |
| **Stage 1 Only (`VECTOR_SEARCH`)** | `[1, 0, 3, 2, 0]` | `1.00 + 0 + 3.50 + 1.29 + 0 = 5.79` | `9.39` | **`0.617`** |
| **Stage 2 (`VECTOR_SEARCH` top-50 -> `AI.RANK` top-5)** | `[3, 2, 1, 0, 0]` | `7.00 + 1.89 + 0.50 + 0 + 0 = 9.39` | `9.39` | **`1.000`** |

```python
import numpy as np

def ndcg_at_k(rels: list[int]) -> float:
    gains = (2.0 ** np.array(rels) - 1.0) / np.log2(np.arange(2, len(rels) + 2))
    ideal = (2.0 ** np.sort(rels)[::-1] - 1.0) / np.log2(np.arange(2, len(rels) + 2))
    return float(gains.sum() / ideal.sum()) if ideal.sum() > 0 else 0.0

print(round(ndcg_at_k([1, 0, 3, 2, 0]), 3))  # 0.617 -> 1.000 after AI.RANK
```

- **Go deeper:** [Advanced retrieval (`13/03`)](../../../learning/13-retrieval-augmented-generation/03_advanced_retrieval.ipynb) · [RAG evaluation (`13/04`)](../../../learning/13-retrieval-augmented-generation/04_rag_evaluation.ipynb)

## BigQuery Engine Internals

### Embedding Generation Surface

1. **`AI.EMBED` (`GA`) & `AI.GENERATE_EMBEDDING` (`GA`):** Generate dense vector embeddings for text (`text-embedding-005`), unified multimodal text/PDF/image inputs (`gemini-embedding-2`), or legacy multimodal (`multimodalembedding@001`).
2. **Open & Imported Embeddings:** Run `ML.GENERATE_EMBEDDING` against Vertex AI MaaS endpoints (such as `embeddinggemma-300m`) or locally imported ONNX and TensorFlow embedding models inside BigQuery slots when external API egress is prohibited.
3. **Ad-Hoc Similarity (`AI.SIMILARITY`, `GA`):** Computes pairwise semantic similarity inline without creating an index—ideal for deduplicating small batches or validating semantic equivalence inside SQL assertions.

### Autonomous Embeddings vs. `CREATE AI INDEX` vs. `CREATE VECTOR INDEX`

1. **Autonomous Embeddings (Preview):** Declare a generated stored column:
   ```sql
   content_embedding STRUCT<result ARRAY<FLOAT64>, status STRING>
     GENERATED ALWAYS AS (
       AI.EMBED(content, endpoint => 'text-embedding-005')
     ) STORED OPTIONS (asynchronous = TRUE)
   ```
   BigQuery backfills embeddings asynchronously as new rows arrive and unlocks `AI.SEARCH(TABLE tbl, 'content', 'query', top_k => 10)` (`AUTO`, `VECTOR`, or `HYBRID` modes).
2. **`CREATE AI INDEX` (Preview):** Standard tables only; indexes `AUTO COLUMNS` or `1..50` explicit `STRING` columns without defining a separate embedding column. Scales up to `1M` rows on-demand and up to **`100M` rows** with a `BACKGROUND` slot reservation. Track asynchronous background maintenance jobs via `INFORMATION_SCHEMA.JOBS` filtering `STARTS_WITH(job_id, 'gc_')`, inspect index state via `INFORMATION_SCHEMA.AI_INDEXES` and `AI_INDEX_COLUMNS`, and remove via `DROP AI INDEX`. **Mutual Exclusivity:** A table with `CREATE AI INDEX` cannot simultaneously carry a `CREATE VECTOR INDEX` or an autonomous embedding column.
3. **`CREATE VECTOR INDEX` (`GA`) + `CREATE SEARCH INDEX` (`GA`):** `IVF` and `TREE_AH` (ScaNN) vector indexes support `STORING(...)` metadata columns for pre-filtering and coexist cleanly with `CREATE SEARCH INDEX` (`LOG_ANALYZER`, `PATTERN_ANALYZER`, `NO_OP_ANALYZER`, plus `TEXT_ANALYZE` and `SEARCH`). Single-query hybrid `VECTOR_SEARCH` combines `query_value` vector search with `lexical_search_columns` and `lexical_search_query_value` in one call.

### Empirically Verified `AI.RANK` (`GA`) Signature

`AI.RANK` is GA and takes **`'column_to_rank'` and `'query'` as positional 2nd and 3rd arguments** (NOT named arguments `query =>` or `text_col =>`):

```sql
SELECT rank, score, doc_id, chunk_id, start_page, end_page, content
FROM AI.RANK(
  TABLE stage1_top50_candidates,
  'content',
  'Q4 operating margin drivers and free cash flow outlook',
  model => 'semantic-ranker-default@latest',
  top_n => 5
);
```

## Production Reference Architecture

```mermaid
sequenceDiagram
    autonumber
    participant Analyst as "Equity Research Analyst"
    participant BQ as "BigQuery US - VECTOR_SEARCH plus AI.RANK"
    participant Safe as "Cloud DLP v2 then Regional Model Armor"
    participant Gen as "AI.GENERATE - gemini-3.8-flash"

    Analyst->>Safe: "Screen user research query - DLP then Model Armor"
    Safe-->>Analyst: "Sanitized query (MATCH_NOT_FOUND)"
    Analyst->>BQ: "Stage 1 - VECTOR_SEARCH hybrid top_k=50 with STORING(ticker)"
    BQ-->>BQ: "Pass <= 50 candidate chunks to AI.RANK GA (top_n=5)"
    BQ-->>Safe: "Top 5 ranked 10-K passages with start_page and end_page"
    Safe->>Safe: "DLP de-identify passages then Regional Model Armor indirect-injection check"
    Safe-->>Gen: "Clean grounded context window"
    Gen-->>Analyst: "Cited equity memo plus NDCG and groundedness telemetry"
```

## Annotated Code Walkthrough

```sql
-- 1. Create a standard chunk table with explicit embeddings for VECTOR INDEX + SEARCH INDEX
CREATE OR REPLACE TABLE `my-project-id.bq_ai_workshop.filing_chunks_vec` AS
SELECT
  doc_id,
  ticker,
  fiscal_year,
  chunk_id,
  start_page,
  end_page,
  content,
  AI.EMBED(content, endpoint => 'text-embedding-005').result AS content_embedding
FROM `my-project-id.bq_ai_workshop.parsed_filing_chunks`
WHERE status = '';

-- 2. Create GA TREE_AH Vector Index with STORING() + companion Lexical Search Index
CREATE OR REPLACE VECTOR INDEX filing_vec_idx
ON `my-project-id.bq_ai_workshop.filing_chunks_vec`(content_embedding)
STORING(ticker, fiscal_year)
OPTIONS (index_type = 'TREE_AH', distance_type = 'COSINE');

CREATE OR REPLACE SEARCH INDEX filing_lex_idx
ON `my-project-id.bq_ai_workshop.filing_chunks_vec`(content)
OPTIONS (analyzer = 'LOG_ANALYZER');

-- 3. Separate table for Preview CREATE AI INDEX (never share a table with VECTOR INDEX)
CREATE OR REPLACE TABLE `my-project-id.bq_ai_workshop.bbc_news_ai_idx_demo` AS
SELECT article_id, category, title, article_excerpt
FROM `my-project-id.bq_ai_workshop.v_bbc_articles`
LIMIT 2000;

CREATE OR REPLACE AI INDEX bbc_semantic_ai_idx
ON `my-project-id.bq_ai_workshop.bbc_news_ai_idx_demo`(title, article_excerpt);

-- 4. Two-stage hybrid retrieval capped at 50 rows before GA AI.RANK (positional args)
WITH candidates AS (
  SELECT
    base.doc_id,
    base.ticker,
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
        'ACME Q4 gross margin expansion and capital expenditure guidance',
        endpoint => 'text-embedding-005'
      ).result AS embedding
    ),
    top_k => 50,
    distance_type => 'COSINE',
    options => '{"fraction_lists_to_search": 0.10}'
  )
  WHERE base.ticker = 'ACME'
  LIMIT 50
)
SELECT
  rank,
  ROUND(score, 4) AS rerank_score,
  doc_id,
  chunk_id,
  start_page,
  end_page,
  content
FROM AI.RANK(
  TABLE candidates,
  'content',
  'ACME Q4 gross margin expansion and capital expenditure guidance',
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC;
```

### Why Every Line Matters

- **`STORING(ticker, fiscal_year)`:** Stores filter columns directly inside the vector index leaf nodes so `WHERE base.ticker = 'ACME'` pre-filters candidates without starving `top_k`.
- **Dedicated Table for `CREATE AI INDEX`:** Prevents DDL mutual-exclusivity failures against `filing_chunks_vec` (which carries `CREATE VECTOR INDEX`).
- **Hard `LIMIT 50` Before `AI.RANK`:** Bounds cross-encoder token billing strictly to the Stage 1 candidate funnel.
- **Positional `'content'` and `'query'` in `AI.RANK`:** Matches BigQuery's live empirically verified signature.

## Break-It Forensics

| Lesson | Failure Mode | Symptom / Error Signature | Root Cause | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`03.2`** | Creating `CREATE AI INDEX` on a table that already has `CREATE VECTOR INDEX` or autonomous embeddings | DDL conflict rejection | `CREATE AI INDEX` is mutually exclusive with `VECTOR INDEX` and autonomous embeddings | Maintain separate tables per indexing strategy; drop conflicting index first (`DROP AI INDEX`) |
| **`03.4`** | Calling `AI.SEARCH` on a table without autonomous embeddings or `AI INDEX` | `No generation expression found for the column_to_search` | `AI.SEARCH` requires a generated embedding expression or `AI INDEX` | Define `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)` or `CREATE AI INDEX` |
| **`03.4`** | Passing named `query =>` to `AI.RANK` | `Named argument query not found in signature for call to function AI.RANK` | `AI.RANK` expects positional 2nd (`'column_to_rank'`) and 3rd (`'query'`) arguments | Use `AI.RANK(TABLE candidates, 'content', 'query text', top_n => 5)` |
| **`03.4`** | Feeding a 50,000-row table straight into `AI.RANK` | Latency spike and cross-encoder billing blowup | Cross-encoder evaluates full attention across every row | Gate `AI.RANK` behind Stage 1 `VECTOR_SEARCH` / `AI.SEARCH` capped at `<= 50` rows |
| **`03.5`** | Sending raw retrieved PDF chunks straight to `AI.GENERATE` | Indirect prompt injection or PII disclosure in output | Untrusted filing footnotes are not screened before LLM synthesis | Run Cloud DLP v2 strictly before Regional Model Armor on both user query and retrieved passages |

## Decision Matrix

| Retrieval Architecture | Launch Stage | Exact Keyword Precision | Semantic Recall | Scale Limit | Operational Overhead |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **`CREATE AI INDEX` + `AI.SEARCH`** | Preview | High (`HYBRID`) | High | `1M` on-demand / `100M` `BACKGROUND` | Lowest (no manual embedding column) |
| **Autonomous Embeddings + `AI.SEARCH`** | Preview | High (`HYBRID`) | High | Asynchronous backfill | Low (auto-refreshes embedding column) |
| **`VECTOR INDEX` (`TREE_AH`) + `SEARCH INDEX` + `AI.RANK`** | GA | Highest | Highest | `100M+` vectors | Moderate (full control over `STORING()`, `fraction_lists_to_search`, and reranking) |
| **Brute-Force `VECTOR_SEARCH` (`use_brute_force => TRUE`)** | GA | None (semantic only) | `1.00` exact | `< 100k` rows recommended | Minimal (zero index maintenance; use for ground-truth recall evals) |

## Lesson Implementation Map

| Lesson Directory | Core Primitives | Datasets and Assets | Verification Invariants |
| :--- | :--- | :--- | :--- |
| `03.1_text_multimodal_and_open_embeddings` | `AI.EMBED`, `AI.GENERATE_EMBEDDING`, `ML.GENERATE_EMBEDDING`, `gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001`, `embeddinggemma-300m`, ONNX/TF, `ML.DISTANCE` | `v_bbc_articles`, `earnings_revenue_chart.png`, `sec_10k_acme_q4.pdf` | Embedding dimensionality and cosine vs. dot-product equivalence verified |
| `03.2_autonomous_embeddings_and_ai_indexes` | Autonomous `GENERATED ALWAYS AS (AI.EMBED(...))`, `CREATE AI INDEX` (`1M`/`100M` `BACKGROUND`, `gc_` jobs, `DROP AI INDEX`), `INFORMATION_SCHEMA.AI_INDEXES*`, `AI.SIMILARITY` | `v_bbc_articles`, earnings filings | Mutual exclusivity break-it enforced by `sql_guard`; `gc_` telemetry inspected |
| `03.3_vector_indexes_and_lexical_search_indexes` | `CREATE VECTOR INDEX` (`IVF`, `TREE_AH`, `STORING()`), `INFORMATION_SCHEMA.VECTOR_INDEXES*`, `CREATE SEARCH INDEX`, `SEARCH`, `TEXT_ANALYZE` (`LOG_ANALYZER`/`PATTERN_ANALYZER`) | `v_bbc_articles` | Vector + lexical index coexistence verified; `coverage_percentage` monitored |
| `03.4_vector_search_hybrid_ai_search_and_ai_rank` | `VECTOR_SEARCH` (`fraction_lists_to_search`, `use_brute_force`, hybrid), `AI.SEARCH`, `AI.RANK` (`GA`, `semantic-ranker-default@latest`, `top-50` cap) | `v_bbc_articles`, research snippets | Positional `AI.RANK` verified; `<= 50` candidate cap enforced |
| `03.5_end_to_end_multimodal_pdf_rag_pipeline` | `AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT` -> `VECTOR_SEARCH` -> `AI.RANK` -> Cloud DLP v2 -> Regional Model Armor -> `AI.GENERATE` + NDCG eval | `sec_10k_acme_q4.pdf`, `earnings_revenue_chart.png` | Mandatory DLP-before-Model-Armor verified; page-level citations and NDCG@5 logged |

## Self-Check Review Questions

1. **AI Index Capacity and Monitoring:** Your capital markets corpus grows from `800,000` filings to `25,000,000` filings on a table indexed with `CREATE AI INDEX`. What BigQuery reservation mode is required beyond `1M` rows, up to what ceiling does it scale, and how do you identify background maintenance jobs in `INFORMATION_SCHEMA.JOBS`?
2. **Mutual Exclusivity:** Why does running `CREATE AI INDEX` on a table that already carries an `IVF` `VECTOR INDEX` fail, and how should a team evaluate both approaches side by side?
3. **Hybrid Search Mechanics:** Why does combining `CREATE VECTOR INDEX` with `CREATE SEARCH INDEX` (or hybrid `VECTOR_SEARCH`) outperform dense vector search alone on financial filings?
4. **Reranking Budget:** Compute the cross-encoder scoring calls saved per `10,000` analyst queries when gating `AI.RANK` with a Stage 1 `top_k = 50` cap over a `50,000`-chunk corpus instead of reranking unindexed chunks directly.

## Worked Review Solutions

1. **AI Index Capacity and Monitoring:** On-demand `CREATE AI INDEX` supports up to `1M` rows. Scaling beyond `1M` rows up to `100M` rows requires assigning a BigQuery `BACKGROUND` slot reservation. Background index builds and refreshes appear in `INFORMATION_SCHEMA.JOBS` with job IDs matching `STARTS_WITH(job_id, 'gc_')`.
2. **Mutual Exclusivity:** BigQuery forbids combining `CREATE AI INDEX` with `CREATE VECTOR INDEX` or autonomous embedding columns on the same base table because each manages incompatible internal index metadata. Evaluate both cleanly by maintaining separate benchmark tables (`table_ai_idx` vs. `table_vec_idx`).
3. **Hybrid Search Mechanics:** Dense embeddings capture paraphrased financial concepts ("liquidity crunch" vs. "cash shortfall") but blur exact out-of-vocabulary identifiers such as ticker symbols, CUSIPs, and GAAP section numbers. Pairing lexical inverted indexes (`LOG_ANALYZER` or `PATTERN_ANALYZER`) with dense ANN vectors captures both exact symbols and semantic meaning.
4. **Reranking Budget:** Reranking `50,000` chunks per query across `10,000` queries requires `500,000,000` cross-encoder evaluations. Gating `AI.RANK` behind a Stage 1 `top_k = 50` candidate funnel requires `500,000` evaluations—a **`1,000x` reduction** (`99.9%` fewer cross-encoder calls) while keeping top-5 NDCG near `1.0`.

## Official Documentation References

- [Generate Text Embeddings](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding)
- [Generate Multimodal Embeddings](https://docs.cloud.google.com/bigquery/docs/generate-multimodal-embeddings)
- [Generate Visual Content Embeddings](https://docs.cloud.google.com/bigquery/docs/generate-visual-content-embedding)
- [Autonomous Embedding Generation](https://docs.cloud.google.com/bigquery/docs/autonomous-embedding-generation)
- [AI Index Overview](https://docs.cloud.google.com/bigquery/docs/ai-index-overview)
- [Manage AI Indexes](https://docs.cloud.google.com/bigquery/docs/ai-index)
- [Vector Index Introduction](https://docs.cloud.google.com/bigquery/docs/vector-index-intro)
- [Vector Search Guide](https://docs.cloud.google.com/bigquery/docs/vector-search)
- [Search Indexes in BigQuery](https://docs.cloud.google.com/bigquery/docs/search-index)
- [Text Analysis and Analyzers](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/text-analysis)
- [AI.SEARCH Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-search)
- [AI.RANK Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-rank)
- [AI.SIMILARITY Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-similarity)
- [End-to-End PDF RAG Pipeline](https://docs.cloud.google.com/bigquery/docs/rag-pipeline-pdf)
