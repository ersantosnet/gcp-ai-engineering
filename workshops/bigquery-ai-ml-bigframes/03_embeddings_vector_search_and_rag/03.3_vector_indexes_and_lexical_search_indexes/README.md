# Lesson 03.3 — Vector Indexes (`IVF` & `TREE_AH`) & Lexical Search Indexes

> **Module:** [`03_embeddings_vector_search_and_rag`](../README.md) · **Vertical:** Capital Markets & Equity Research (`capital_markets_filings`, `v_bbc_articles` over `bigquery-public-data.bbc_news.fulltext`)
>
> **Estimated Time:** 45 minutes · **Level:** L300 Applied BigQuery AI · **Cost Guard:** `--print-plan` (`0 USD`) · `--sql-dry-run` (`0 USD`) · Live Guarded (`>= 50 MiB` cap)
>
> **Reference Hubs:** [Lecture 03](../../lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) · [ADR 03](../../architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) · [Cheatsheet 03](../../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Linear brute-force scans over dense embeddings scale $O(N \cdot d)$ and become slow and expensive once an equity research warehouse accumulates millions of earnings call chunks and news articles. Yet dense approximate nearest neighbor (ANN) indexes alone fail another capital markets requirement: exact lookup on ticker symbols (`ACME`), filing IDs (`FY2025_10K`), covenant numbers, and GAAP codes where dense vectors blur lexical precision.

BigQuery solves both halves on the **same standard table** with GA indexing primitives: **`CREATE VECTOR INDEX`** (`IVF` inverted files and Google ScaNN **`TREE_AH`** with **`STORING(...)`** pre-filter payload columns) coexists cleanly alongside **`CREATE SEARCH INDEX`** (`LOG_ANALYZER`, `PATTERN_ANALYZER`, `NO_OP_ANALYZER`) plus `SEARCH` and `TEXT_ANALYZE`.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. **Architect `IVF` vs. `TREE_AH` Vector Indexes:** Select `IVF` for moderate corpora (`< 10M` vectors) or Google ScaNN `TREE_AH` for large corpora (`10M–100M+` vectors), and embed filter columns inside `STORING(...)` to prevent post-filter `top_k` starvation.
2. **Co-Locate Lexical Search Indexes & Tune Analyzers:** Attach `CREATE SEARCH INDEX` onto the same vector-indexed table, inspect tokenization deterministically with `TEXT_ANALYZE` (`LOG_ANALYZER` vs. `PATTERN_ANALYZER` vs. `NO_OP_ANALYZER`), and run exact token probes with `SEARCH`.
3. **Monitor Production Index Health:** Audit `index_status`, `coverage_percentage`, `STORING()` columns, and index options via `INFORMATION_SCHEMA.VECTOR_INDEXES`, `VECTOR_INDEX_COLUMNS`, `VECTOR_INDEX_OPTIONS`, and `SEARCH_INDEXES`.

## 🧠 Intuition First

### ANN Cluster Probing & `STORING()` Pre-Filter Math

- **What it does:** `IVF` partitions $N$ vectors into $L$ Voronoi cells (`num_lists`) and `TREE_AH` pairs a learned quantization tree with asymmetric hashing (ScaNN) so a query probes only a fraction $f \in (0, 1]$ of clusters instead of every row.
- **Why you care:** Probing $f = 0.05$ (`5%` of clusters) cuts distance computations by `20x`, keeping latency low across tens of millions of filings. However, if you filter `WHERE ticker = 'ACME'` *after* `VECTOR_SEARCH(..., top_k => 10)` on a table with `500` issuers, post-filtering can discard all `10` candidates and return zero rows. Including `STORING(ticker, filing_type)` stores filter attributes directly inside index leaf entries so BigQuery applies metadata predicates *before* capping `top_k`.
- **Knob to turn:** Choose `index_type = 'IVF'` (`< 10M` rows) or `'TREE_AH'` (`>= 10M` rows), match `distance_type` (`'COSINE'`, `'EUCLIDEAN'`, or `'DOT_PRODUCT'`) to your query, attach frequently filtered columns in `STORING(...)`, and alert whenever `coverage_percentage < 95`.
- **Operational formula:**

$$C_{\text{probe}}(N, f) \approx f \cdot N \cdot d, \qquad \text{Speedup} \approx \frac{1}{f}$$

- **Python intuition:**

```python
def approx_vectors_scanned(total_rows: int, fraction_lists: float) -> int:
    return max(1, int(round(total_rows * fraction_lists)))

print(approx_vectors_scanned(10_000_000, 0.05))  # 500,000 vs. 10,000,000 brute force (20x fewer)
```

- **Worked example (Post-Filter Starvation vs. `STORING()`):** Suppose an index covers `1,000,000` SEC chunks across `200` issuers (`0.5%` per ticker). A query asking for `top_k => 20` without `STORING(ticker)` retrieves `20` cross-market chunks, of which only `0` or `1` match `ticker = 'ACME'`. Declaring `STORING(ticker, filing_type)` lets BigQuery filter `ticker = 'ACME'` directly inside the index scan and return all `20` relevant ACME chunks.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Hashing and Similarity Sketches (`00/08`)](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) · [Embeddings Track (`08-embeddings`)](../../../../learning/08-embeddings/README.md) · [Vector Indexes and ANN (`08/05`)](../../../../learning/08-embeddings/05_vector_indexes_and_ann.ipynb)

## 🏛️ Co-Located Vector + Lexical Indexing Architecture

```mermaid
flowchart TB
    subgraph Base["Standard Embedded Filings Table"]
        TBL["demo_03_3_filings_ivf - doc_id, ticker, filing_type, body_text, content_embedding"]
    end

    subgraph VectorPath["GA Vector Index Layer"]
        IVF["CREATE VECTOR INDEX - IVF with STORING ticker and section_name"]
        TAH["CREATE VECTOR INDEX - TREE_AH ScaNN on Separate Table for 10M+ Scale"]
        VINFO["INFORMATION_SCHEMA.VECTOR_INDEXES, COLUMNS, OPTIONS"]
    end

    subgraph LexicalPath["GA Lexical Search Index Layer - Coexists on Same Table"]
        SIDX["CREATE SEARCH INDEX - LOG_ANALYZER or PATTERN_ANALYZER"]
        TA["TEXT_ANALYZE Tokenizer Debugger"]
        SRCH["SEARCH Exact Ticker, Code, and Clause Lookup"]
    end

    TBL --> IVF --> VINFO
    TBL --> SIDX --> SRCH
    TBL --> TA
    TAH --> VINFO
```

## 🔍 Architecture Deep Dive

### 1. `IVF` vs. `TREE_AH` (ScaNN) Vector Index Selection

| Dimension | `IVF` (Inverted File) | `TREE_AH` (Google ScaNN) |
| :--- | :--- | :--- |
| **Launch Stage** | GA | GA |
| **Algorithm** | k-means Voronoi cluster lists | Tree-partitioned Asymmetric Hashing (product quantization) |
| **Recommended Scale** | `5,000` to `10M` vectors | `10M` to `100M+` vectors |
| **Primary Tuning Options** | `num_lists`, `fraction_lists_to_search` | `leaf_node_embedding_count`, `normalization_type`, `fraction_lists_to_search` |
| **Pre-Filtering Support** | `STORING(col1, col2, ...)` | `STORING(col1, col2, ...)` |
| **Minimum Row Requirement** | Empirically verified **`>= 5,000` rows required** at DDL time (`400 Total rows N is smaller than min allowed 5000` below threshold); use exact `VECTOR_SEARCH(..., options => '{"use_brute_force": true}')` on smaller corpora | **`>= 5,000` rows required** for ScaNN index creation; serves exact fallback seamlessly while background index build completes |

### 2. Lexical Text Analyzers (`TEXT_ANALYZE` & `CREATE SEARCH INDEX`)

| Analyzer | Tokenization Behavior | Capital Markets Use Case |
| :--- | :--- | :--- |
| **`LOG_ANALYZER`** *(Default)* | Lowercases and splits on whitespace and standard punctuation delimiters (`analyzer_options` customizable). | News headlines, 10-K paragraphs, JSON event payloads, URLs, and emails. |
| **`PATTERN_ANALYZER`** | Extracts tokens matching a single RE2 regex expression (`{"patterns": ["[A-Z]{2,6}\|[0-9]+%"]}`). | Exact uppercase ticker codes (`ACME`), percentage disclosures (`24.6%`), and filing codes (`10-K`, `EBITDA`). |
| **`NO_OP_ANALYZER`** | Keeps the entire column string verbatim as a single case-sensitive token. | Exact CUSIP, ISIN, UUID, or document ID (`DOC-ACME-01`) point lookups. |

### 3. FinOps, Storage Overhead & Operational Monitoring

| Operational Signal | Source View / Metric | Target SLO & Action Threshold |
| :--- | :--- | :--- |
| **Vector Index Readiness** | `INFORMATION_SCHEMA.VECTOR_INDEXES.index_status` | Expect `ACTIVE`; tables must hold **`>= 5,000` rows** before `CREATE VECTOR INDEX` succeeds (this lesson seeds `5,050` rows in pure SQL at zero LLM token cost). |
| **Indexed Row Coverage** | `INFORMATION_SCHEMA.VECTOR_INDEXES.coverage_percentage` | Alert if `< 95%` for more than `30` minutes after a bulk filing backfill; unindexed tail rows incur linear scans. |
| **`STORING()` Column Budget** | `INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS` | Store only selective scalar filter columns (`ticker`, `filing_type`, `section_name`); never add multi-kilobyte `body_text` into `STORING()`. |
| **Co-Located Search Index Cost** | `INFORMATION_SCHEMA.SEARCH_INDEXES.index_storage_bytes` | Monitor inverted-index storage growth; target `SEARCH INDEX` specifically to `(ticker, section_name, body_text)` instead of `ALL COLUMNS` on wide tables. |

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Error Signature | Production Remediation |
| :--- | :--- | :--- |
| **Creating `VECTOR INDEX` on `< 5,000` Rows** | BigQuery rejects DDL immediately with `400 Total rows N is smaller than min allowed 5000 for CREATE VECTOR INDEX query with the IVF index type` (applies to `IVF` and `TREE_AH`). | Populate `>= 5,000` rows before `CREATE VECTOR INDEX` (e.g., `5,050` rows via `UNNEST(GENERATE_ARRAY(1, 5050))` in demos/tests), or run exact `VECTOR_SEARCH(..., options => '{"use_brute_force": true}')` directly on smaller corpora. |
| **Index / Query `distance_type` Mismatch** | `VECTOR_SEARCH` ignores an `IVF`/`TREE_AH` index built with `'EUCLIDEAN'` when the query requests `'COSINE'`, silently falling back to an expensive brute-force scan. | Lock `distance_type` as a shared config constant (`'COSINE'`) across `CREATE VECTOR INDEX` and `VECTOR_SEARCH`. |
| **Writing `CREATE OR REPLACE SEARCH INDEX`** | BigQuery raises a SQL syntax error because `CREATE SEARCH INDEX` supports `IF NOT EXISTS` rather than `OR REPLACE`. | Use `CREATE SEARCH INDEX IF NOT EXISTS` and `DROP SEARCH INDEX IF EXISTS` when switching analyzers. |
| **Passing Multiple Regex Elements to `PATTERN_ANALYZER`** | BigQuery rejects `{"patterns": ["a", "b"]}` because `PATTERN_ANALYZER` accepts a single RE2 pattern string inside the `"patterns"` array. | Combine alternations into one RE2 expression such as `{"patterns": ["[A-Z]{2,6}\|[0-9]+%"]}` and verify with `TEXT_ANALYZE`. |
| **Post-Filter Starvation Without `STORING()`** | Filtered vector queries return fewer than `top_k` rows (or empty results) on selective metadata predicates. | Include high-selectivity filter columns (`ticker`, `filing_type`, `fiscal_year`) in `STORING(...)` during index creation. |
| **Ignoring Low `coverage_percentage`** | Bulk loads drop `coverage_percentage` below `95%`, causing hybrid partial-index + brute-force tail latency spikes. | Monitor `INFORMATION_SCHEMA.VECTOR_INDEXES` (`index_status = 'ACTIVE'` and `coverage_percentage >= 95`). |

## ✅ Expected Outputs & Exercise Acceptance Criteria

1. **Demo (`demo.sql` / `demo.py` / `demo.ipynb`):** Materializes `demo_03_3_filings_ivf` with `5,050` rows via pure SQL (`UNNEST(GENERATE_ARRAY(1, 5050))` and deterministic unit-normalized 8-dim vectors at zero LLM token cost) to satisfy BigQuery's `5,000`-row minimum, attaches both an `IVF` vector index (`STORING(ticker, section_name)`) and a co-located `CREATE SEARCH INDEX`, provisions `demo_03_3_filings_tree_ah` with Google ScaNN `TREE_AH`, compares `LOG_ANALYZER` vs. `PATTERN_ANALYZER` tokens via `TEXT_ANALYZE`, runs exact `SEARCH` ticker probes, and audits `INFORMATION_SCHEMA.VECTOR_INDEXES*` and `SEARCH_INDEXES`.
2. **Exercise (`exercise.sql` / `exercise.py`):** Implement `build_colocated_tree_ah_and_search_indexes(cfg)` creating a `TREE_AH` index with `STORING(ticker, section_name)` and a co-located `PATTERN_ANALYZER` search index, then verify token extraction on ACME financial metrics.
3. **Verification Checklist:**
   - `--print-plan` exits `0` with `0` `bq_ai_lab.sql_guard` errors across all DDL and inspection queries.
   - `TEXT_ANALYZE` with `PATTERN_ANALYZER` extracts uppercase tickers (`ACME`) and percentage figures (`24.6%`, `38%`) cleanly.
   - `INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS` lists both the embedding column and `STORING()` payload columns.
   - `demo_03_3_*` and `solution_03_3_*` use strictly disjoint table and index names.

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge live-first notebook building co-located `IVF` + `SEARCH INDEX`, `TREE_AH` with `STORING()`, inspecting `TEXT_ANALYZE` tokenizers, and auditing `INFORMATION_SCHEMA.VECTOR_INDEXES*`. |
| [`demo.sql`](./demo.sql) | Guarded SQL (`demo_03_3_*` namespace) creating `IVF`, `TREE_AH`, `SEARCH INDEX`, `TEXT_ANALYZE`, `SEARCH`, and `INFORMATION_SCHEMA` health queries. |
| [`demo.py`](./demo.py) | Live-first CLI (`--print-plan`, `--sql-dry-run`, default live execution with `>= 50 MiB` cap and ledger tracking). |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: build a co-located `TREE_AH` `STORING(ticker, section_name)` vector index and `PATTERN_ANALYZER` search index and inspect tokens with `TEXT_ANALYZE`. |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Complete reference solution (`solution_03_3_*` namespace) with deterministic tokenization and `INFORMATION_SCHEMA` metadata assertions. |

```bash
# 1. Inspect rendered SQL and guardrail checks offline (0 USD)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.3_vector_indexes_and_lexical_search_indexes/demo.py --print-plan

# 2. Run free live BigQuery SQL dry-run byte estimate
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.3_vector_indexes_and_lexical_search_indexes/demo.py --sql-dry-run

# 3. Execute live against BigQuery with 50 MiB+ billing cap
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.3_vector_indexes_and_lexical_search_indexes/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Page | Relevance to This Lesson |
| :--- | :--- |
| [Vector Index Introduction](https://docs.cloud.google.com/bigquery/docs/vector-index-intro) | Core concepts comparing `IVF` and Google ScaNN `TREE_AH` vector indexes. |
| [Create and Manage Vector Indexes](https://docs.cloud.google.com/bigquery/docs/vector-index) | DDL syntax for `CREATE VECTOR INDEX`, `STORING(...)`, and `distance_type`. |
| [Vector Index Text Search Tutorial](https://docs.cloud.google.com/bigquery/docs/vector-index-text-search-tutorial) | Step-by-step indexed text similarity search tutorial. |
| [`VECTOR_INDEX` System Functions](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/vectorindex_functions) | Operational helper functions for vector index inspection. |
| [`INFORMATION_SCHEMA.VECTOR_INDEXES`](https://docs.cloud.google.com/bigquery/docs/information-schema-vector-indexes) | Monitoring `index_status`, `coverage_percentage`, and `index_storage_bytes`. |
| [`INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS`](https://docs.cloud.google.com/bigquery/docs/information-schema-vector-index-columns) | Auditing indexed vector and `STORING(...)` payload columns. |
| [`INFORMATION_SCHEMA.VECTOR_INDEX_OPTIONS`](https://docs.cloud.google.com/bigquery/docs/information-schema-vector-index-options) | Verifying `index_type` (`IVF` / `TREE_AH`), `distance_type`, and options. |
| [Search Introduction](https://docs.cloud.google.com/bigquery/docs/search-intro) | Conceptual foundation for BigQuery inverted lexical search. |
| [Search Indexed Data](https://docs.cloud.google.com/bigquery/docs/search) | Exact keyword, ticker, and JSON lookup query patterns. |
| [Create and Manage Search Indexes](https://docs.cloud.google.com/bigquery/docs/search-index) | DDL syntax for `CREATE SEARCH INDEX` and analyzer selection. |
| [Search Resources & Sizing](https://docs.cloud.google.com/bigquery/docs/search-resources) | Storage overhead, quota limits, and sizing guidance for search indexes. |
| [Text Analysis & Search Guide](https://docs.cloud.google.com/bigquery/docs/text-analysis-search) | Practical guide to tuning tokenizers for financial symbols and log strings. |
| [Text Analysis Concepts Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/text-analysis) | Specification of `LOG_ANALYZER`, `PATTERN_ANALYZER`, and `NO_OP_ANALYZER`. |
| [Text Analysis Functions (`TEXT_ANALYZE`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/text-analysis-functions) | SQL syntax for debugging exact token output with `TEXT_ANALYZE`. |
| [Search Functions (`SEARCH`, `VECTOR_SEARCH`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/search_functions) | Authoritative Standard SQL reference for `SEARCH` and `VECTOR_SEARCH`. |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
