# 02.1 — Text, Image & Multimodal Embedding Generation (AI.EMBED & AI.GENERATE_EMBEDDING)

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Text, Image & Multimodal Embedding Generation (AI.EMBED & AI.GENERATE_EMBEDDING)** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Text, Image & Multimodal Embedding Generation (AI.EMBED & AI.GENERATE_EMBEDDING)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Text, Image & Multimodal Embedding Generation (AI.EMBED & AI.GENERATE_EMBEDDING)**.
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
Generating high-dimensional dense vector representations (`ARRAY<FLOAT64>`) from text, images, and multimodal content using scalar `AI.EMBED`, table-valued `AI.GENERATE_EMBEDDING`, and local ONNX/TensorFlow models.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    TXT["Text / Multimodal Input<br/>(title, article_excerpt, GCS Image)"] --> E1["Scalar AI.EMBED(content, endpoint => 'text-embedding-005')"]
    TXT --> E2["TVF AI.GENERATE_EMBEDDING(MODEL, TABLE / QUERY)"]
    E1 --> VEC["ARRAY&lt;FLOAT64&gt; (768-dim Dense Vector)"]
    E2 --> VEC
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Scalar `AI.EMBED` vs. Table-Valued `AI.GENERATE_EMBEDDING`
BigQuery supports three embedding generation paradigms:
1. **Scalar `AI.EMBED`**:
   - Generates a single `STRUCT<result ARRAY<FLOAT64>, status STRING>` directly inside a `SELECT` list without requiring a pre-created `MODEL` when `endpoint => 'text-embedding-005'` is passed (using the built-in default connection when `connection_id` is omitted).
2. **Table-Valued `AI.GENERATE_EMBEDDING` (Placed in `FROM` Clause)**:
   - Processes an entire table or subquery containing a column named **`content`** against a remote embedding model (`text-embedding-005`, `multimodalembedding@001`, or open models like `embeddinggemma-300m`).
3. **In-Engine ONNX / TensorFlow Embeddings**:
   - When strict air-gapped execution inside BigQuery slots is required, import a BERT/Transformer model in ONNX or TensorFlow SavedModel format and invoke `ML.GENERATE_EMBEDDING`.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Text, Image & Multimodal Embedding Generation (AI.EMBED & AI.GENERATE_EMBEDDING)`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [AI.EMBED syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-embed) | `reference/standard-sql/bigqueryml-syntax-ai-embed` |
| [AI.GENERATE_EMBEDDING syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-embedding) | `reference/standard-sql/bigqueryml-syntax-ai-generate-embedding` |
| [ML.GENERATE_EMBEDDING syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-embedding) | `reference/standard-sql/bigqueryml-syntax-generate-embedding` |
| [CREATE MODEL for remote embedding models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-embedding-maas) | `reference/standard-sql/bigqueryml-syntax-create-remote-model-embedding-maas` |
| [Generate text embeddings guide](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding) | `generate-text-embedding` |
| [Generate text embeddings with open models](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding-tutorial-open-models) | `generate-text-embedding-tutorial-open-models` |
| [Generate multimodal embeddings](https://docs.cloud.google.com/bigquery/docs/generate-multimodal-embeddings) | `generate-multimodal-embeddings` |
| [Generate visual content embeddings](https://docs.cloud.google.com/bigquery/docs/generate-visual-content-embedding) | `generate-visual-content-embedding` |
| [Generate embeddings with ONNX models](https://docs.cloud.google.com/bigquery/docs/generate-embeddings-onnx-format) | `generate-embeddings-onnx-format` |
| [Generate embeddings with TensorFlow models](https://docs.cloud.google.com/bigquery/docs/generate-embedding-with-tensorflow-models) | `generate-embedding-with-tensorflow-models` |
| [Iterate generate embedding calls for large tables](https://docs.cloud.google.com/bigquery/docs/iterate-generate-embedding-calls) | `iterate-generate-embedding-calls` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
