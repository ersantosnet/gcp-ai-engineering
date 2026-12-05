# Lesson 03.5 — End-to-End Multimodal 10-K PDF RAG Pipeline with Safety Gates

> **Module:** [`03_embeddings_vector_search_and_rag`](../README.md) · **Vertical:** Capital Markets & Equity Research (`sec_10k_acme_q4.pdf`, `earnings_revenue_chart.png`, `sec_filings_parsed`, `capital_markets_filings`)
>
> **Estimated Time:** 55 minutes · **Level:** L400 Production Multimodal RAG · **Cost Guard:** `--print-plan` (`0 USD`) · `--sql-dry-run` (`0 USD`) · Live Guarded (`>= 50 MiB` cap)
>
> **Reference Hubs:** [Lecture 03](../../lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) · [ADR 03](../../architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) · [Cheatsheet 03](../../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

An equity research RAG pipeline is only as trustworthy as its weakest link. Parsing a multi-page Form 10-K PDF with the wrong output schema breaks layout-aware chunking; skipping Stage 2 cross-encoder reranking buries the footnote table containing Q4 margin drivers beneath generic executive boilerplate; and feeding unscreened retrieved chunks straight into an LLM exposes analyst emails (`ir@example.com`) and leaves the prompt window vulnerable to indirect prompt injection hidden inside external filings.

This capstone lesson for Module 03 unifies the entire BigQuery multimodal RAG stack end-to-end: **`AI.PARSE_DOCUMENT` (`raw-docai`)** -> **`AI.CHUNK_DOCUMENT`** -> **multimodal embeddings (`gemini-embedding-2` & `text-embedding-005`)** -> **two-stage `VECTOR_SEARCH` (`top-50`) + GA `AI.RANK` (`top-5`)** -> **mandatory Cloud DLP v2 strictly before Regional Model Armor** (`modelarmor.{region}.rep.googleapis.com`) -> **grounded `AI.GENERATE` (`gemini-3.8-flash`) with page-level citations** -> **deterministic `Recall@k` and `NDCG@k` evaluation**.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. **Chain GA Document Parsing & Layout Chunking:** Parse `sec_10k_acme_q4.pdf` with `AI.PARSE_DOCUMENT(..., connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}', options => JSON '{"schema": "raw-docai"}')` into `AI.CHUNK_DOCUMENT` while preserving `chunk_id`, `start_page`, and `end_page` citation provenance.
2. **Execute Safety-Gated Multimodal Retrieval & Synthesis:** Pair `VECTOR_SEARCH` (`top-50`) + positional GA `AI.RANK` (`top-5`) with **Cloud DLP v2 de-identification strictly before Regional Model Armor** screening (`bq_ai_lab.safety.screen_text_dlp_then_model_armor`) prior to grounded `AI.GENERATE` synthesis.
3. **Quantify Retrieval Quality Rigorously:** Measure Stage 1 vs. Stage 2 retrieval lift using `Recall@k` and `NDCG@k` so prompt or chunk-size changes are governed by objective metrics rather than anecdotal spot checks.

## 🧠 Intuition First

### Ranking Quality Lift (`Recall@k` & `NDCG@k`) Across a Two-Stage Funnel

- **What it does:** `Recall@k` measures whether Stage 1 brings the truly relevant 10-K pages into the `top-50` candidate pool, while `NDCG@k` (Normalized Discounted Cumulative Gain) rewards Stage 2 (`AI.RANK`) for placing the highest-relevance evidence (`rel = 3`) at rank `1` rather than rank `4` or `5`.
- **Why you care:** Even a strong LLM (`gemini-3.8-flash`) suffers from *"lost in the middle"* degradation and hallucinated citations when the authoritative revenue table lands at rank `5` behind distracting passages. Improving `NDCG@5` from `0.62` to `0.98+` directly increases factual groundedness while shrinking the prompt context window.
- **Knob to turn:** Raise Stage 1 `top_k` (up to `50`) or `fraction_lists_to_search` when `Recall@50 < 0.95`; tune `chunk_size` (`400`–`800` characters) and keep GA `AI.RANK` (`semantic-ranker-default@latest`, `top_n => 5`) active when `Recall@50` is high but `NDCG@5` lags.
- **Operational formulas:**

$$\text{DCG}@K = \sum_{i=1}^{K} \frac{2^{\text{rel}_i} - 1}{\log_2(i + 1)}, \qquad \text{NDCG}@K = \frac{\text{DCG}@K}{\text{IDCG}@K}$$

- **Python intuition:**

```python
import numpy as np

def ndcg_at_k(rels: list[int], k: int = 5) -> float:
    r = np.asarray(rels[:k], dtype=np.float64)
    disc = np.log2(np.arange(2, len(r) + 2))
    dcg = float(np.sum((2.0**r - 1.0) / disc))
    idcg = float(np.sum((2.0**np.sort(r)[::-1] - 1.0) / disc))
    return round(dcg / idcg, 4) if idcg > 0 else 0.0

print(ndcg_at_k([1, 0, 3, 2, 0]), ndcg_at_k([3, 2, 1, 0, 0]))  # 0.6169 -> 1.0000
```

- **Worked example (10-K Revenue & Governance Question):** An analyst asks *"What were Acme FY2025 total revenue, gross margin expansion, and AI safety disclosures?"* Stage 1 (`VECTOR_SEARCH`) returns the `Item 1` highlights chunk at rank `3` (`rel = 3`), `Item 7` segment table at rank `4` (`rel = 2`), and `Item 1A` safety risks at rank `1` (`rel = 1`), yielding `NDCG@5 = 0.6169`. Stage 2 (`AI.RANK`, `top_n => 5`) promotes the `Item 1` and `Item 7` tables to ranks `1` and `2`, lifting `NDCG@5` to `1.0000` before DLP -> Model Armor screening and cited `AI.GENERATE`.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Parsing and Chunking (`13/02`)](../../../../learning/13-retrieval-augmented-generation/02_parsing_and_chunking.ipynb) · [RAG Evaluation (`13/04`)](../../../../learning/13-retrieval-augmented-generation/04_rag_evaluation.ipynb) · [Evaluation & LLM-as-Judge Track (`14`)](../../../../learning/14-evaluation-and-llm-as-judge/README.md)

## 🏛️ End-to-End Multimodal 10-K PDF RAG & Safety Architecture

```mermaid
flowchart LR
    subgraph Ingest["1. Parse and Chunk - GA"]
        PDF["sec_10k_acme_q4.pdf and earnings_revenue_chart.png in GCS"]
        PD["AI.PARSE_DOCUMENT - schema raw-docai with connection_id"]
        CK["AI.CHUNK_DOCUMENT - chunk_id, start_page, end_page, content"]
    end

    subgraph Retrieve["2. Embed, Search and Rerank"]
        EM["AI.EMBED - gemini-embedding-2 and text-embedding-005"]
        VS["Stage 1 - VECTOR_SEARCH top_k=50"]
        RK["Stage 2 - GA AI.RANK Positional Signature top_n=5"]
    end

    subgraph Guard["3. Mandatory Safety Gate Order"]
        DLP["Step A - Cloud DLP v2 De-identification"]
        MA["Step B - Regional Model Armor REP Endpoint"]
    end

    subgraph Synthesize["4. Cited Synthesis and Evaluation"]
        GEN["AI.GENERATE - gemini-3.8-flash with output_schema Citations"]
        EVAL["Recall@k and NDCG@k Retrieval Audit"]
    end

    PDF --> PD --> CK --> EM --> VS -->|"<= 50 rows"| RK
    RK -->|"top 5 passages"| DLP --> MA --> GEN --> EVAL
```

## 🔍 Architecture Deep Dive

### 1. Why `raw-docai` Is Mandatory Before `AI.CHUNK_DOCUMENT`

`AI.PARSE_DOCUMENT` supports two JSON schemas: `layout-v1` (flat block array for human reading) and `raw-docai` (full Document AI layout tree required by `AI.CHUNK_DOCUMENT`). Passing `layout-v1` into `AI.CHUNK_DOCUMENT` breaks layout-aware page tracking and is blocked statically by `bq_ai_lab.sql_guard` (`CHUNK_DOCUMENT_REQUIRES_RAW_DOCAI`). In addition, `AI.PARSE_DOCUMENT` enforces a `130`-page single-call budget and is unavailable in `europe-west2` and `europe-west6`—always validate region and page bounds before running production backfills.

### 2. Mandatory Safety Gate Ordering (`Cloud DLP v2` Strictly Before `Regional Model Armor`)

1. **Prompt & Retrieved Context Screening (`direction="prompt"`):** Every analyst question and retrieved 10-K passage passes through `bq_ai_lab.safety.screen_text_dlp_then_model_armor(...)`. Cloud DLP v2 de-identifies PII (such as synthetic investor relations emails `ir@example.com` or phone numbers) **first**, and only the DLP-redacted payload is sent to Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`, zero project-floor mutations) to catch direct or indirect prompt injection.
2. **Response Screening (`direction="response"`):** The structured `AI.GENERATE` output (`answer`, `citations`, `grounded`) is screened again through DLP v2 -> Regional Model Armor before returning to the analyst UI or Studio.

### 3. FinOps, Page Limits & Citation Audit Targets

| Pipeline Stage | Budget / Platform Constraint | Verification Gate |
| :--- | :--- | :--- |
| **`AI.PARSE_DOCUMENT` (`raw-docai`)** | `<= 130` pages per call; unsupported in `europe-west2` & `europe-west6` | Checked statically by `bq_ai_lab.sql_guard` before job submission |
| **`AI.CHUNK_DOCUMENT`** | `chunk_size => 500` characters (`400`–`800` recommended for 10-K tables) | Preserves `chunk_id`, `start_page`, `end_page` for clickable citations |
| **Two-Stage Retrieval (`VECTOR_SEARCH` -> `AI.RANK`)** | `top_k => 50` -> `top_n => 5` | Target `Recall@5 >= 0.90` and positive `NDCG@5` lift after `AI.RANK` |
| **Safety Gate (`DLP v2` -> `Model Armor`)** | Regional REP endpoint (`modelarmor.{region}.rep.googleapis.com`) | Assert `audit_trace[0]["stage"] == "dlp_deidentify"` and `audit_trace[1]["stage"] == "model_armor"` |
| **Grounded Synthesis (`AI.GENERATE`)** | `gemini-3.8-flash` (`global`) with `output_schema` | Non-empty `citations` array and `grounded = TRUE` with zero unmasked PII |

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Error Signature | Production Remediation |
| :--- | :--- | :--- |
| **Feeding `layout-v1` into `AI.CHUNK_DOCUMENT`** | Fails `bq_ai_lab.sql_guard` (`CHUNK_DOCUMENT_REQUIRES_RAW_DOCAI`) and loses hierarchical table/page boundaries. | Always pass `connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'` and `options => JSON '{"schema": "raw-docai"}'` on `AI.PARSE_DOCUMENT` when feeding `AI.CHUNK_DOCUMENT`. |
| **Running `AI.PARSE_DOCUMENT` in `europe-west2` / `europe-west6`** | Blocked by `bq_ai_lab.sql_guard` (`PARSE_DOCUMENT_UNSUPPORTED_LOCATION`) and unsupported by Document AI Layout Parser routing. | Pin Document AI parsing datasets to `US` or supported EU multi-region locations (`EU`). |
| **Reversing Model Armor Before Cloud DLP v2** | Raw client PII is sent to prompt-injection screening logs before redaction, violating banking privacy controls. | Always call `screen_text_dlp_then_model_armor()` and assert `audit_trace[0]["stage"] == "dlp_deidentify"` and `audit_trace[1]["stage"] == "model_armor"`. |
| **Synthesizing Uncited Free-Form Prose** | Analysts cannot audit revenue figures back to 10-K page numbers, causing compliance rejection. | Enforce typed `output_schema => 'answer STRING, citations ARRAY<STRING>, grounded BOOL'` in `AI.GENERATE` carrying `[chunk_id, p.start_page-end_page]` references. |

## ✅ Expected Outputs & Exercise Acceptance Criteria

1. **Demo (`demo.sql` / `demo.py` / `demo.ipynb`):** Parses `sec_10k_acme_q4.pdf` with `AI.PARSE_DOCUMENT(raw-docai)`, chunks with `AI.CHUNK_DOCUMENT`, embeds chunks with `text-embedding-005` and `earnings_revenue_chart.png` with `gemini-embedding-2`, executes Stage 1 `VECTOR_SEARCH` (`top_k => 50`) + Stage 2 positional GA `AI.RANK` (`top_n => 5`), screens prompt + context + answer via **Cloud DLP v2 strictly before Regional Model Armor**, synthesizes cited JSON via `AI.GENERATE` (`gemini-3.8-flash`), and computes `Recall@k` and `NDCG@k`.
2. **Exercise (`exercise.sql` / `exercise.py`):** Implement `run_safe_10k_rag(cfg, question)` enforcing `raw-docai` parsing, `top-50` -> `top-5` reranking, DLP-before-Model-Armor prompt and response screening, structured citations, and `Recall@5` / `NDCG@5` reporting.
3. **Verification Checklist:**
   - `--print-plan` exits `0` with `0` `sql_guard` errors on valid pipeline SQL and confirms Break-It blocks `layout-v1` -> `AI.CHUNK_DOCUMENT` and `europe-west2`.
   - Synthetic PII (`ir@example.com`) is de-identified by Cloud DLP v2 before Regional Model Armor inspects the payload.
   - Grounded `AI.GENERATE` response returns structured `answer`, `citations` referencing `[chunk_id, p.start_page-end_page]`, and `grounded = TRUE`.
   - `NDCG@5` improves measurably from Stage 1 (`VECTOR_SEARCH`) to Stage 2 (`AI.RANK`).

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge live-first notebook executing `AI.PARSE_DOCUMENT(raw-docai)` -> `AI.CHUNK_DOCUMENT` -> `AI.EMBED` -> `VECTOR_SEARCH` -> `AI.RANK` -> Cloud DLP v2 -> Regional Model Armor -> `AI.GENERATE` with citations + `Recall@k`/`NDCG@k` `dpi=100` chart. |
| [`demo.sql`](./demo.sql) | Guarded SQL (`demo_03_5_*` namespace) covering raw-docai parsing, chunking, vector indexing, two-stage `VECTOR_SEARCH` + positional `AI.RANK`, and structured cited `AI.GENERATE`. |
| [`demo.py`](./demo.py) | Live-first end-to-end Python orchestrator (`--print-plan`, `--sql-dry-run`, default live execution with `bq_ai_lab.safety` DLP-before-Model-Armor gate and `Recall@k`/`NDCG@k` evaluation). |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: wire `raw-docai` parsing, `top-50` -> `top-5` reranking, DLP-before-Model-Armor screening, and `NDCG@5` scoring into a reusable RAG function. |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Complete reference solution (`solution_03_5_*` namespace) with deterministic safety-order, citation, and `NDCG@k` lift assertions. |

```bash
# 1. Inspect rendered end-to-end RAG plan, guardrails & NDCG math offline (0 USD)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.5_end_to_end_multimodal_pdf_rag_pipeline/demo.py --print-plan

# 2. Run free live BigQuery SQL dry-run byte estimate
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.5_end_to_end_multimodal_pdf_rag_pipeline/demo.py --sql-dry-run

# 3. Execute full multimodal 10-K RAG with DLP -> Model Armor live
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.5_end_to_end_multimodal_pdf_rag_pipeline/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Page | Relevance to This Lesson |
| :--- | :--- |
| [End-to-End PDF RAG Pipeline Guide](https://docs.cloud.google.com/bigquery/docs/rag-pipeline-pdf) | Authoritative blueprint for SQL-native PDF parsing, chunking, retrieval, and generation. |
| [`AI.PARSE_DOCUMENT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-parse-document) | GA scalar layout parser (`raw-docai` vs. `layout-v1`, `130`-page cap, regional exclusions). |
| [`AI.CHUNK_DOCUMENT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-chunk-document) | GA layout-aware chunker preserving `chunk_id`, `start_page`, and `end_page`. |
| [`AI.EMBED` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-embed) | Multimodal (`gemini-embedding-2`) and text (`text-embedding-005`) chunk vectorization. |
| [Perform Vector Search](https://docs.cloud.google.com/bigquery/docs/vector-search) | Stage 1 candidate funnel (`top_k => 50`) over indexed 10-K chunks. |
| [`AI.RANK` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-rank) | Stage 2 GA cross-encoder reranking (`semantic-ranker-default@latest`, `top_n => 5`). |
| [`AI.GENERATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate) | Grounded synthesis with `gemini-3.8-flash` and strongly typed citation `output_schema`. |
| [Scan and De-identify Data with Cloud DLP](https://docs.cloud.google.com/bigquery/docs/scan-with-dlp) | Mandatory PII de-identification prior to Regional Model Armor and LLM synthesis. |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
