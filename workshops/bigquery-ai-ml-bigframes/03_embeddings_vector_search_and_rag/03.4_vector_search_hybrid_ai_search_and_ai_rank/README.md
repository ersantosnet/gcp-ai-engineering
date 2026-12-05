# Lesson 03.4 — `VECTOR_SEARCH`, Hybrid `AI.SEARCH` & Two-Stage `AI.RANK`

> **Module:** [`03_embeddings_vector_search_and_rag`](../README.md) · **Vertical:** Capital Markets & Equity Research (`capital_markets_filings`, `v_bbc_articles` over `bigquery-public-data.bbc_news.fulltext`)
>
> **Estimated Time:** 50 minutes · **Level:** L300/L400 Production Retrieval · **Cost Guard:** `--print-plan` (`0 USD`) · `--sql-dry-run` (`0 USD`) · Live Guarded (`>= 50 MiB` cap)
>
> **Reference Hubs:** [Lecture 03](../../lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) · [ADR 03](../../architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) · [Cheatsheet 03](../../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Dense bi-encoder search (`VECTOR_SEARCH`) encodes the analyst's query and every filing chunk independently into fixed vectors, which makes billion-row retrieval fast but leaves two blind spots in capital markets research: exact ticker/code matching and fine-grained cross-term interaction between query and passage. Conversely, a cross-encoder reranker (`AI.RANK`, GA) reads `(query, passage)` together through full attention—dramatically boosting top-5 precision—but is far too expensive to scan an unindexed warehouse table directly.

Production retrieval inside BigQuery combines both worlds into a **two-stage recall-then-precision funnel**: Stage 1 merges semantic ANN recall (`VECTOR_SEARCH` with `fraction_lists_to_search` or `AI.SEARCH` in `AUTO`/`VECTOR`/`HYBRID` modes) with exact lexical signals (`SEARCH` / Reciprocal Rank Fusion) capped strictly at **`<= 50` candidates**, and Stage 2 invokes **GA `AI.RANK`** (`semantic-ranker-default@latest`) to return the top **`5`** passages.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. **Tune `VECTOR_SEARCH` Recall vs. Speed:** Benchmark indexed ANN probing (`fraction_lists_to_search`) against exact ground truth (`use_brute_force: true`) and measure Recall@k deterministically.
2. **Execute Single-Query Hybrid Retrieval & `AI.SEARCH`:** Fuse dense `VECTOR_SEARCH` and lexical `SEARCH` in a single GoogleSQL query via Reciprocal Rank Fusion (RRF), and query autonomous-embedding / AI-indexed tables with `AI.SEARCH` (`AUTO` / `VECTOR` / `HYBRID`).
3. **Wire GA `AI.RANK` Safely & Prevent Cost Blowups:** Call `AI.RANK` using its empirically verified **positional** 2nd (`'column_to_rank'`) and 3rd (`'query'`) arguments, enforce a hard `LIMIT 50` candidate cap, and catch unindexed full-table rerank attempts via `bq_ai_lab.sql_guard`.

## 🧠 Intuition First

### Bi-Encoder Recall Funnel vs. Cross-Encoder Rerank Cost & RRF Fusion

- **What it does:** Stage 1 fuses dense vector rank $r_{\text{vec}}(d)$ and lexical match rank $r_{\text{lex}}(d)$ via Reciprocal Rank Fusion (RRF) to nominate at most `50` high-recall passages, and Stage 2 scores only those `<= 50` passages jointly against the query via `AI.RANK`.
- **Why you care:** Reranking an entire `50,000`-row filings table directly requires `50,000` cross-encoder evaluations per query (`1,000x` more compute and spend than a `top-50` candidate funnel). Meanwhile, RRF combines dense semantics and exact ticker matches cleanly without fragile manual score normalization because rank positions share the same monotonic scale.
- **Knob to turn:** Set Stage 1 `top_k => 50` (`LIMIT 50`), tune `fraction_lists_to_search` (`0.05`–`0.20`) against a `use_brute_force: true` validation slice until Recall@10 `>= 0.95`, and keep Stage 2 `AI.RANK(..., top_n => 5)` strictly downstream of the `50`-row cap.
- **Operational formulas:**

$$\text{RRF}(d) = \frac{1}{k + r_{\text{vec}}(d)} + \frac{1}{k + r_{\text{lex}}(d)} \quad (k = 60), \qquad \text{Recall}@K = \frac{|R_{\text{ANN}}[:K] \cap R_{\text{exact}}[:K]|}{K}$$

- **Python intuition:**

```python
def rrf_score(vec_rank: int | None, lex_rank: int | None, k: int = 60) -> float:
    v = 1.0 / (k + vec_rank) if vec_rank is not None else 0.0
    l = 1.0 / (k + lex_rank) if lex_rank is not None else 0.0
    return round(v + l, 6)

print(rrf_score(3, 1), rrf_score(1, None))  # 0.032266 (hybrid hit) beats 0.016393 (vector only)
```

- **Worked example (Cost Savings & Precision Lift):** On a `50,000`-chunk SEC corpus handling `1,000` analyst queries per day, unindexed `AI.RANK` invokes `50,000,000` passage scorings per day. Gating `AI.RANK` behind a `top-50` hybrid `VECTOR_SEARCH` funnel drops daily reranker scorings to `50,000`—a **`1,000x` cost reduction**—while surfacing exact `ACME` margin footnotes at rank `1`.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Advanced Retrieval (`13/03`)](../../../../learning/13-retrieval-augmented-generation/03_advanced_retrieval.ipynb) · [RAG Track (`13-retrieval-augmented-generation`)](../../../../learning/13-retrieval-augmented-generation/README.md) · [Evaluation & Metrics Zoo (`14/02`)](../../../../learning/14-evaluation-and-llm-as-judge/02_metrics_zoo.ipynb)

## 🏛️ Two-Stage Hybrid Retrieval & `AI.RANK` Funnel

```mermaid
flowchart LR
    Q["Analyst Query - ACME Q4 gross margin expansion and Multimodal AI growth"]

    subgraph Stage1["Stage 1 - High-Recall Candidate Funnel - Top 50 Cap"]
        VS["VECTOR_SEARCH - top_k=50, fraction_lists_to_search or use_brute_force"]
        LX["Lexical SEARCH - Exact Ticker ACME and GAAP Terms"]
        RRF["Single-Query RRF Fusion - LIMIT 50"]
        AIS["AI.SEARCH - AUTO, VECTOR, or HYBRID over Autonomous Embedding Table"]
    end

    subgraph Stage2["Stage 2 - Cross-Encoder Precision Reranking"]
        RK["AI.RANK GA - Positional column_to_rank and query, semantic-ranker-default@latest, top_n=5"]
    end

    OUT["Top 5 High-Precision Passages with rank and score"]

    Q --> VS --> RRF
    Q --> LX --> RRF
    Q --> AIS --> RK
    RRF -->|"<= 50 candidates"| RK --> OUT
```

## 🔍 Architecture Deep Dive

### 1. Empirically Verified GA `AI.RANK` Positional Signature

Live BigQuery validation confirms that `AI.RANK` is **GA** and takes **`'column_to_rank'` and `'query'` as positional 2nd and 3rd arguments**—NOT named `query =>` or `text_col =>`:

```sql
SELECT rank, score, doc_id, ticker, section_name, body_text
FROM AI.RANK(
  (SELECT doc_id, ticker, section_name, body_text FROM hybrid_candidates LIMIT 50),
  'body_text',
  'What drove ACME Q4 gross margin expansion and Multimodal AI growth?',
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC;
```

### 2. Comparing Retrieval Operators (`VECTOR_SEARCH` vs. `AI.SEARCH` vs. `AI.RANK`)

| Operator | Launch Stage | Required Table Structure | Tuning & Safety Knobs | Role in Pipeline |
| :--- | :---: | :--- | :--- | :--- |
| **`VECTOR_SEARCH`** | GA | Table with `ARRAY<FLOAT64>` embedding column (+ optional `VECTOR INDEX`) | `top_k`, `distance_type`, `options => '{"fraction_lists_to_search": 0.1}'` or `'{"use_brute_force": true}'` | Stage 1 dense ANN recall + exact ground-truth baseline |
| **`AI.SEARCH`** | Preview | Table with **autonomous embedding column** (`GENERATED ALWAYS AS (AI.EMBED(...))`) or **`CREATE AI INDEX`** | `top_k`, `AUTO` / `VECTOR` / `HYBRID` modes | Turnkey Stage 1 semantic or hybrid candidate retrieval |
| **`AI.RANK`** | GA | Bounded candidate table or subquery (`LIMIT <= 50`) | Positional `'column_to_rank'`, positional `'query'`, `model => 'semantic-ranker-default@latest'`, `top_n => 5` | Stage 2 cross-encoder precision reranking |

### 3. FinOps & Latency Tuning Matrix (Two-Stage Funnel)

| Funnel Stage | Recommended Cap | Cost / Latency Driver | Operational Target |
| :--- | :---: | :--- | :--- |
| **Stage 1 Dense Recall (`VECTOR_SEARCH`)** | `top_k => 50` | `fraction_lists_to_search` (`0.05`–`0.20`) | Recall@10 `>= 0.95` vs. `use_brute_force: true` benchmark slice |
| **Stage 1 Lexical Branch (`SEARCH`)** | `LIMIT 50` | Inverted search index coverage | `100%` exact capture on ticker (`ACME`), CUSIP, and filing IDs |
| **Stage 1 Hybrid Fusion (`RRF`)** | `LIMIT 50` | Pure SQL `FULL OUTER JOIN` over `<= 100` rows | Negligible slot cost (`< 5 ms`); merges semantic + lexical ranks without weight tuning |
| **Stage 2 Cross-Encoder (`AI.RANK`)** | `top_n => 5` | Billed per `(query, record)` pair sent to `semantic-ranker-default@latest` | Hard `LIMIT 50` input cap prevents `1,000x` full-table rerank cost spikes |

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Error Signature | Production Remediation |
| :--- | :--- | :--- |
| **Unbounded Full-Table `AI.RANK` (Break-It Lab)** | Passing a raw table without `LIMIT <= 50` or `top_k <= 50` triggers `bq_ai_lab.sql_guard` warning `AI_RANK_UNBOUNDED_CANDIDATES` and multiplies cross-encoder spend by `1,000x`. | Always gate `AI.RANK` behind Stage 1 `VECTOR_SEARCH` or `AI.SEARCH` with an explicit `LIMIT 50` cap. |
| **Passing Named `query =>` or `text_col =>` to `AI.RANK`** | Live BigQuery dry-run rejects with `400 Named argument query not found in signature for call to function AI.RANK`. | Pass `'column_to_rank'` and `'query'` positionally as arguments 2 and 3. |
| **Calling `AI.SEARCH` on a Plain Table** | Live BigQuery dry-run rejects with `400 No generation expression found for the column_to_search`. | Target a table declared with `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)` or `CREATE AI INDEX`. |
| **Combining `use_brute_force` & `fraction_lists_to_search`** | `VECTOR_SEARCH` rejects mutually conflicting JSON options in the same `options` string. | Run two separate benchmark queries: indexed (`fraction_lists_to_search`) vs. exact (`use_brute_force: true`) to compute Recall@k. |

## ✅ Expected Outputs & Exercise Acceptance Criteria

1. **Demo (`demo.sql` / `demo.py` / `demo.ipynb`):** Materializes a hybrid corpus combining `capital_markets_filings` and `v_bbc_articles`, compares indexed vs. brute-force `VECTOR_SEARCH` Recall@k, fuses dense + lexical hits via single-query RRF (`LIMIT 50`), demonstrates `AI.SEARCH` over an autonomous-embedding table (with graceful GA `VECTOR_SEARCH` fallback if Preview is unallowlisted), reranks the top `5` passages with positional GA `AI.RANK`, and quantifies unindexed rerank cost blowup via `bq_ai_lab.pricing`.
2. **Exercise (`exercise.sql` / `exercise.py`):** Implement `run_hybrid_two_stage_rerank(cfg, query_text)` fusing `VECTOR_SEARCH` + `SEARCH` (`LIMIT 50`) into positional GA `AI.RANK(..., top_n => 3)` using parameterized `@query_text` bindings.
3. **Verification Checklist:**
   - `--print-plan` exits `0` with `0` `sql_guard` errors and confirms `AI_RANK_UNBOUNDED_CANDIDATES` fires on the Break-It unindexed rerank query.
   - `AI.RANK` returns strictly `<= 5` rows sorted by ascending `rank` (`1..5`) with monotonically non-increasing `score`.
   - `ACME` gross-margin expansion evidence lands at rank `1` ahead of unrelated `bbc_news` wire stories.
   - Zero raw string interpolation of user queries into SQL (`@query_text` query parameters only).

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge live-first notebook running exact vs. indexed `VECTOR_SEARCH`, single-query RRF hybrid search, autonomous-table `AI.SEARCH` (with GA fallback), positional GA `AI.RANK`, and Break-It unbounded-rerank cost forensics. |
| [`demo.sql`](./demo.sql) | Guarded SQL (`demo_03_4_*` namespace) implementing `VECTOR_SEARCH` (`fraction_lists_to_search` & `use_brute_force`), single-query RRF hybrid search, autonomous-table `AI.SEARCH`, and two-stage `top-50` -> `AI.RANK` `top-5`. |
| [`demo.py`](./demo.py) | Live-first CLI (`--print-plan`, `--sql-dry-run`, default live execution + Break-It `sql_guard` & `pricing` cost-blowup diagnostic). |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: fuse `VECTOR_SEARCH` + `SEARCH` over `capital_markets_filings` capped at `LIMIT 50` and rerank top-3 results with positional `AI.RANK`. |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Complete reference solution (`solution_03_4_*` namespace) with deterministic Recall@k, rank-order, and guardrail assertions. |

```bash
# 1. Inspect rendered SQL and Break-It unindexed AI.RANK warning offline (0 USD)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.4_vector_search_hybrid_ai_search_and_ai_rank/demo.py --print-plan

# 2. Run free live BigQuery SQL dry-run byte estimate
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.4_vector_search_hybrid_ai_search_and_ai_rank/demo.py --sql-dry-run

# 3. Execute live against BigQuery with 50 MiB+ billing cap
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.4_vector_search_hybrid_ai_search_and_ai_rank/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Page | Relevance to This Lesson |
| :--- | :--- |
| [Vector Search Introduction](https://docs.cloud.google.com/bigquery/docs/vector-search-intro) | Trade-offs across `top_k`, `fraction_lists_to_search`, and `use_brute_force`. |
| [Perform Vector Search](https://docs.cloud.google.com/bigquery/docs/vector-search) | Detailed `VECTOR_SEARCH` batch, single-query, and hybrid retrieval guide. |
| [Semantic Analysis in BigQuery](https://docs.cloud.google.com/bigquery/docs/semantic-analysis) | End-to-end semantic search and analysis architecture guide. |
| [`AI.SEARCH` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-search) | Authoritative syntax for `AI.SEARCH` over autonomous-embedding or AI-indexed tables. |
| [`AI.RANK` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-rank) | Empirically verified GA positional signature for cross-encoder reranking (`semantic-ranker-default@latest`). |
| [Search Functions (`SEARCH`, `VECTOR_SEARCH`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/search_functions) | Reference for combining lexical `SEARCH` with dense `VECTOR_SEARCH`. |
| [`AI.SIMILARITY` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-similarity) | Lightweight pairwise semantic comparison benchmark alongside indexed retrieval. |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
