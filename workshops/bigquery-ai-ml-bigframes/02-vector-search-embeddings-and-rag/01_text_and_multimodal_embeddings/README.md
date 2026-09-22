# 02.1 — Text, Image & Multimodal Embedding Generation (AI.EMBED & AI.GENERATE_EMBEDDING)

> **Module**: [`02-vector-search-embeddings-and-rag`](../README.md)
> **Grounded NotebookLM Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

## 1. Executive Summary
Generating high-dimensional dense vector representations (ARRAY<FLOAT64>) from text, images, and multimodal content using scalar AI.EMBED, table-valued AI.GENERATE_EMBEDDING, and local ONNX/TensorFlow models.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    TXT["Text / Multimodal Input<br/>(title, article_excerpt, GCS Image)"] --> E1["Scalar AI.EMBED(content, endpoint => 'text-embedding-005')"]
    TXT --> E2["TVF AI.GENERATE_EMBEDDING(MODEL, TABLE / QUERY)"]
    E1 --> VEC["ARRAY<FLOAT64> (768-dim Dense Vector)"]
    E2 --> VEC
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Scalar `AI.EMBED` vs. Table-Valued `AI.GENERATE_EMBEDDING`
BigQuery supports three embedding generation paradigms:
1. **Scalar `AI.EMBED`**:
   - Generates a single `STRUCT<result ARRAY<FLOAT64>, status STRING>` directly inside a `SELECT` list without requiring a pre-created `MODEL` when `connection_id => 'DEFAULT'` and `endpoint => 'text-embedding-005'` are passed.
2. **Table-Valued `AI.GENERATE_EMBEDDING` (Placed in `FROM` Clause)**:
   - Processes an entire table or subquery containing a column named **`content`** against a remote embedding model (`text-embedding-005`, `multimodalembedding@001`, or open models like `embeddinggemma-300m`).
3. **In-Engine ONNX / TensorFlow Embeddings**:
   - When strict air-gapped execution inside BigQuery slots is required, import a BERT/Transformer model in ONNX or TensorFlow SavedModel format and invoke `ML.GENERATE_EMBEDDING`.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Text, Image & Multimodal Embedding Generation (AI.EMBED & AI.GENERATE_EMBEDDING)`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation & NotebookLM References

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
