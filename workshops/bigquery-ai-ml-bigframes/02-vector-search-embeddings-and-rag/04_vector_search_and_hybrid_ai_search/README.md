# 02.4 — VECTOR_SEARCH & Hybrid Semantic Search (AI.SEARCH)

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **— VECTOR_SEARCH & Hybrid Semantic Search (AI.SEARCH)** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **— VECTOR_SEARCH & Hybrid Semantic Search (AI.SEARCH)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **— VECTOR_SEARCH & Hybrid Semantic Search (AI.SEARCH)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

> **Module**: [`02-vector-search-embeddings-and-rag`](../README.md)
> **Grounded Theme Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`

## 1. Executive Summary
Executing single-query and batch nearest-neighbor retrieval using VECTOR_SEARCH (tuning fraction_lists_to_search vs use_brute_force) and combining dense vector semantics with lexical keyword matching using AI.SEARCH(mode => 'HYBRID').

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    Q["User Search Query"] --> VS["VECTOR_SEARCH(TABLE base_table, 'embedding',<br/>query_embedding, top_k => 5, distance_type => 'COSINE')"]
    Q --> AIS["AI.SEARCH(TABLE autonomous_table, 'body',<br/>query_string, mode => 'HYBRID')"]
    VS --> TOPK["Top-K Ranked Passages + Distance Score"]
    AIS --> TOPK
```

---

## 3. Technical Deep Dive & Best Practices

### 1. `VECTOR_SEARCH` vs. `AI.SEARCH`
BigQuery provides two table-valued search functions (both placed in the `FROM` clause):

1. **`VECTOR_SEARCH` (Full Control over Pre-Computed Embeddings)**:
   - Accepts a base table containing an `ARRAY<FLOAT64>` embedding column and a query table/subquery containing one or more query embeddings:
     ```sql
     SELECT base.article_id, base.title, distance
     FROM VECTOR_SEARCH(
       TABLE `bq_ai_workshop.bbc_article_embeddings`,
       'embedding',
       (SELECT AI.EMBED('semiconductor supply chain shortage', connection_id => 'DEFAULT', endpoint => 'text-embedding-005').result AS query_vec),
       top_k => 5,
       distance_type => 'COSINE',
       options => '{"fraction_lists_to_search": 0.05, "use_brute_force": false}'
     );
     ```
   - **Recall vs. Latency Tuning**: Increase `fraction_lists_to_search` (`0.005` to `0.20`) to trade slight extra compute for higher ANN recall, or set `use_brute_force => true` for `100%` exact recall on filtered subsets.
2. **`AI.SEARCH` (Simplified Semantic & Hybrid Search on Autonomous Embedding Tables)**:
   - Takes a plain-text query string directly—automatically embedding the query and combining dense vector similarity with keyword search when `mode => 'HYBRID'` is specified!

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `VECTOR_SEARCH & Hybrid Semantic Search (AI.SEARCH)`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Introduction to vector search in BigQuery](https://docs.cloud.google.com/bigquery/docs/vector-search-intro) | `vector-search-intro` |
| [Search embeddings with VECTOR_SEARCH](https://docs.cloud.google.com/bigquery/docs/vector-search) | `vector-search` |
| [Vector index text search tutorial](https://docs.cloud.google.com/bigquery/docs/vector-index-text-search-tutorial) | `vector-index-text-search-tutorial` |
| [AI.SEARCH syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-search) | `reference/standard-sql/bigqueryml-syntax-ai-search` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
