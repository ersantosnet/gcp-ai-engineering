# 02.5 — End-to-End Enterprise PDF & Knowledge-Base RAG Pipeline in SQL

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **End-to-End Enterprise PDF & Knowledge-Base RAG Pipeline in SQL** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **End-to-End Enterprise PDF & Knowledge-Base RAG Pipeline in SQL**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **End-to-End Enterprise PDF & Knowledge-Base RAG Pipeline in SQL**.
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
Combining PDF/document ingestion, chunking, AI.EMBED vector indexing, VECTOR_SEARCH top-k context retrieval, STRING_AGG context assembly, and grounded AI.GENERATE response synthesis with source citations in pure BigQuery SQL.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    Q["User Question"] --> E["1. AI.EMBED(question)"]
    E --> VS["2. VECTOR_SEARCH<br/>(Retrieve Top-K Grounding Chunks)"]
    VS --> AGG["3. STRING_AGG('[Source ' || doc_id || ']: ' || body)<br/>Build Grounded Context Block"]
    AGG --> GEN["4. AI.GENERATE(output_schema => 'answer STRING, cited_doc_ids ARRAY&lt;STRING&gt;')"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. The 4-Stage In-Warehouse RAG Architecture
Instead of exporting BigQuery tables to an external vector database and orchestrating Python glue microservices, you can run the entire **Retrieval-Augmented Generation (RAG)** pipeline inside a single BigQuery SQL query or stored procedure:
1. **Document Parsing & Chunking (`Object Tables` + `AI.GENERATE`)**: Extract text chunks from PDF manuals on Cloud Storage into a BigQuery table.
2. **Indexing (`AI.EMBED` + `CREATE VECTOR INDEX`)**: Compute `text-embedding-005` vectors and maintain a `TREE_AH` index with `STORING(doc_id, title, chunk_text)`.
3. **Top-$k$ Semantic Retrieval (`VECTOR_SEARCH`)**: Retrieve the top $k=5$ lowest-distance chunks for each user question.
4. **Grounded Synthesis with Citations (`STRING_AGG` + `AI.GENERATE`)**: Concatenate the retrieved chunks with their `[doc_id]` identifiers and instruct `AI.GENERATE` (with `output_schema => 'answer STRING, citations ARRAY<STRING>, confidence STRING'`) to answer strictly from the retrieved context.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `End-to-End Enterprise PDF & Knowledge-Base RAG Pipeline in SQL`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Build a RAG pipeline over PDFs in BigQuery](https://docs.cloud.google.com/bigquery/docs/rag-pipeline-pdf) | `rag-pipeline-pdf` |
| [AI application overview in BigQuery](https://docs.cloud.google.com/bigquery/docs/ai-application-overview) | `ai-application-overview` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
