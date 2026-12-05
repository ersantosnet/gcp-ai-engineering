# Module 03 — Embeddings, Vector Search, AI Indexes & Two-Stage RAG

> **Industry Vertical:** Capital Markets & Equity Research (`bigquery-public-data.bbc_news`, `bq_ai_workshop.capital_markets_filings`, `bq_ai_workshop.sec_filings_parsed`, synthetic FY2025 10-K SEC filing PDFs, and quarterly earnings revenue charts)
>
> **Companion Reference Hubs:** [Workshop Home](../README.md) · [Lecture 03](../lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) · [Architecture ADR 03](../architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) · [Cheatsheet 03](../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) · [Official References](../references/README.md) · [Setup Compass](../00_setup_and_bigquery_ai_compass.ipynb)

## Why This Module Matters

Capital markets research teams synthesize investment memos across breaking financial news wires (`bbc_news`), multi-page Form 10-K SEC filings, footnote tables, and revenue charts. Single-stage dense vector retrieval fails equity research workflows when an analyst queries exact ticker symbols (`ACME`), GAAP disclosures, or footnote figures alongside conceptual questions such as operating margin compression.

This module builds a complete warehouse-native retrieval and multimodal RAG stack inside BigQuery (`US`) using canonical active models (`gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001`, `semantic-ranker-default@latest`, `gemini-3.8-flash`), strict index governance, empirically verified two-stage `VECTOR_SEARCH` / `AI.SEARCH` -> GA `AI.RANK` pipelines, and mandatory **Cloud DLP v2 strictly before Regional Model Armor** safety screening.

## Module Architecture

```mermaid
flowchart LR
    subgraph L1["03.1 Embeddings"]
        E1["AI.EMBED and AI.GENERATE_EMBEDDING - gemini-embedding-2 and text-embedding-005"]
        E2["ML.GENERATE_EMBEDDING - Open MaaS and ONNX/TF plus ML.DISTANCE"]
    end

    subgraph L2["03.2 Managed Semantic Indexing"]
        A1["Autonomous GENERATED ALWAYS AS AI.EMBED Column"]
        A2["CREATE AI INDEX on Separate Table - 1M On-Demand or 100M BACKGROUND"]
    end

    subgraph L3["03.3 Vector and Lexical Indexes"]
        V1["CREATE VECTOR INDEX IVF and TREE_AH with STORING"]
        S1["CREATE SEARCH INDEX LOG_ANALYZER and PATTERN_ANALYZER"]
    end

    subgraph L4["03.4 Two-Stage Hybrid Retrieval"]
        H1["Stage 1 - Hybrid VECTOR_SEARCH or AI.SEARCH - Top 50 Cap"]
        H2["Stage 2 - GA AI.RANK Positional Signature - Top 5"]
    end

    subgraph L5["03.5 Multimodal 10-K PDF RAG"]
        P1["AI.PARSE_DOCUMENT raw-docai to AI.CHUNK_DOCUMENT"]
        G1["Cloud DLP v2 then Regional Model Armor to AI.GENERATE plus NDCG Eval"]
    end

    E1 --> A1
    E1 --> V1
    E2 --> V1
    A1 --> H1
    A2 --> H1
    V1 --> H1
    S1 --> H1
    H1 --> H2
    P1 --> E1
    H2 --> G1
```

## Lesson Progression

| Lesson | Focus & BigQuery Primitives | Datasets & Assets | Entry Points |
| :---: | :--- | :--- | :--- |
| **[`03.1`](./03.1_text_multimodal_and_open_embeddings/README.md)** | `AI.EMBED`, `AI.GENERATE_EMBEDDING`, `ML.GENERATE_EMBEDDING`, `gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001`, `embeddinggemma-300m`, ONNX/TF, `ML.DISTANCE` | `capital_markets_filings`, `v_bbc_articles`, `earnings_revenue_chart.png` | [README](./03.1_text_multimodal_and_open_embeddings/README.md) · [Notebook](./03.1_text_multimodal_and_open_embeddings/demo.ipynb) · [SQL](./03.1_text_multimodal_and_open_embeddings/demo.sql) |
| **[`03.2`](./03.2_autonomous_embeddings_and_ai_indexes/README.md)** | Autonomous `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)`, `CREATE AI INDEX` (`AUTO COLUMNS` vs. `1..50` `STRING` cols, `1M`/`100M` `BACKGROUND`, `gc_` jobs, `DROP AI INDEX`), mutual exclusivity break-it, `INFORMATION_SCHEMA.AI_INDEXES*`, `AI.SIMILARITY` | `capital_markets_filings`, `v_bbc_articles` | [README](./03.2_autonomous_embeddings_and_ai_indexes/README.md) · [Notebook](./03.2_autonomous_embeddings_and_ai_indexes/demo.ipynb) · [SQL](./03.2_autonomous_embeddings_and_ai_indexes/demo.sql) |
| **[`03.3`](./03.3_vector_indexes_and_lexical_search_indexes/README.md)** | `CREATE VECTOR INDEX` (`IVF`, `TREE_AH` ScaNN, `STORING()`), `INFORMATION_SCHEMA.VECTOR_INDEXES*`, `CREATE SEARCH INDEX`, `SEARCH`, `TEXT_ANALYZE` (`LOG_ANALYZER` / `PATTERN_ANALYZER`) | `capital_markets_filings`, `v_bbc_articles` | [README](./03.3_vector_indexes_and_lexical_search_indexes/README.md) · [Notebook](./03.3_vector_indexes_and_lexical_search_indexes/demo.ipynb) · [SQL](./03.3_vector_indexes_and_lexical_search_indexes/demo.sql) |
| **[`03.4`](./03.4_vector_search_hybrid_ai_search_and_ai_rank/README.md)** | `VECTOR_SEARCH` (`top_k`, `fraction_lists_to_search`, `use_brute_force`, single-query hybrid search), `AI.SEARCH` (`AUTO`/`VECTOR`/`HYBRID`), GA `AI.RANK` positional signature (`top-50` -> `top-5`) | `capital_markets_filings`, `v_bbc_articles` | [README](./03.4_vector_search_hybrid_ai_search_and_ai_rank/README.md) · [Notebook](./03.4_vector_search_hybrid_ai_search_and_ai_rank/demo.ipynb) · [SQL](./03.4_vector_search_hybrid_ai_search_and_ai_rank/demo.sql) |
| **[`03.5`](./03.5_end_to_end_multimodal_pdf_rag_pipeline/README.md)** | End-to-end 10-K PDF RAG (`AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT` -> embeddings -> `VECTOR_SEARCH` + `AI.RANK` -> Cloud DLP v2 BEFORE Regional Model Armor -> grounded `AI.GENERATE` with citations + Recall@k / NDCG@k) | `sec_10k_acme_q4.pdf`, `earnings_revenue_chart.png`, `sec_filings_parsed` | [README](./03.5_end_to_end_multimodal_pdf_rag_pipeline/README.md) · [Notebook](./03.5_end_to_end_multimodal_pdf_rag_pipeline/demo.ipynb) · [SQL](./03.5_end_to_end_multimodal_pdf_rag_pipeline/demo.sql) |

## Empirically Verified Platform Locks

1. **No Explicit `'DEFAULT'` Connection Argument:** Omit `connection_id` for end-user credential delegation, or pass an explicit Cloud Resource Connection (`${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`).
2. **Strict Index Mutual Exclusivity:** Never create a `CREATE AI INDEX` on a table that already carries a `CREATE VECTOR INDEX` or an autonomous `GENERATED ALWAYS AS (AI.EMBED(...))` column. Use dedicated tables per indexing pattern.
3. **`AI.SEARCH` Prerequisite:** `AI.SEARCH` strictly targets a table with an autonomous embedding generation expression or a `CREATE AI INDEX` on `column_to_search`.
4. **GA `AI.RANK` Positional Signature:** Pass `'column_to_rank'` and `'query'` as positional 2nd and 3rd arguments — never `query =>` or `text_col =>` — and bound Stage 1 candidates to `<= 50` rows before calling `AI.RANK(..., top_n => 5)`.
5. **Mandatory Safety Gate Order:** Run **Cloud DLP v2** de-identification strictly before **Regional Model Armor** (`modelarmor.{region}.rep.googleapis.com`) on both user research queries and retrieved filing chunks before calling `AI.GENERATE`.

## Execution Quickstart

```bash
# Preview rendered SQL and guardrail checks offline (0 GCP spend)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.1_text_multimodal_and_open_embeddings/demo.py --print-plan

# Estimate bytes scanned via free live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.4_vector_search_hybrid_ai_search_and_ai_rank/demo.py --sql-dry-run

# Run end-to-end multimodal 10-K PDF RAG with DLP -> Model Armor safety screening live
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.5_end_to_end_multimodal_pdf_rag_pipeline/demo.py
```

## Math Intuition & Learning Bridges

- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md)
- [Linear Algebra for Embeddings (`00/05`)](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb)
- [Hashing and Similarity Sketches (`00/08`)](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb)
- [Embeddings Track (`learning/08-embeddings/`)](../../../learning/08-embeddings/README.md)
- [Retrieval-Augmented Generation Track (`learning/13-retrieval-augmented-generation/`)](../../../learning/13-retrieval-augmented-generation/README.md)
- [Evaluation and LLM-as-a-Judge Track (`learning/14-evaluation-and-llm-as-judge/`)](../../../learning/14-evaluation-and-llm-as-judge/README.md)

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../LICENSE) for details.
