# Lesson 03.1 — Text, Multimodal & Open-Model Embeddings in BigQuery

> **Module:** [`03_embeddings_vector_search_and_rag`](../README.md) · **Vertical:** Capital Markets & Equity Research (`bbc_news`, `capital_markets_filings`, `sec_10k_acme_q4.pdf`, `earnings_revenue_chart.png`)
>
> **Estimated Time:** 40 minutes · **Level:** L300 Applied BigQuery AI · **Cost Guard:** `--print-plan` (`0 USD`) · `--sql-dry-run` (`0 USD`) · Live Guarded (`>= 50 MiB` cap)
>
> **Reference Hubs:** [Lecture 03](../../lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) · [ADR 03](../../architectures/03_embeddings_ai_index_and_twostage_rag_adr.md) · [Cheatsheet 03](../../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Equity research analysts compare earnings commentary, regulatory risk disclosures, breaking news wires (`bbc_news`), and quarterly revenue charts across thousands of issuers. Keyword matching fails when one 10-K filing writes *"operating leverage expanded 240 bps"* and another writes *"inference unit costs fell 38% lifting profitability."* Dense vector embeddings project prose, PDF pages, and visual charts into a shared numeric space where semantic similarity becomes fast SQL vector arithmetic.

BigQuery provides three complementary embedding layers inside SQL without exporting warehouse data to external GPU pipelines: managed scalar `AI.EMBED` (`gemini-embedding-2` and `text-embedding-005`), table-valued `AI.GENERATE_EMBEDDING` and `ML.GENERATE_EMBEDDING` (including `multimodalembedding@001` and open Model-as-a-Service endpoints such as `embeddinggemma-300m`), and slot-native imported ONNX or TensorFlow encoders for air-gapped sovereignty requirements.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. **Generate Text and Multimodal Embeddings in SQL:** Choose cleanly between scalar `AI.EMBED`, TVF `AI.GENERATE_EMBEDDING`, and `ML.GENERATE_EMBEDDING` across `gemini-embedding-2`, `text-embedding-005`, and `multimodalembedding@001`.
2. **Design Open & Sovereign Embedding Paths:** Register Vertex AI open MaaS endpoints (`embeddinggemma-300m`) or imported ONNX/TensorFlow models inside BigQuery slots when external API egress is restricted, and iterate large backfills safely with status-based retry batches.
3. **Compare Distance Metrics Rigorously:** Measure semantic closeness with `ML.DISTANCE` (`COSINE`, `EUCLIDEAN`, and `MANHATTAN`), distinguish `'DOT_PRODUCT'` (supported on `VECTOR_SEARCH` and `CREATE VECTOR INDEX`, not `ML.DISTANCE`), verify unit-norm ranking invariance, and prevent silent model-space mismatches.

## 🧠 Intuition First

### Cosine Distance vs. Euclidean L2 vs. Manhattan L1 (`ML.DISTANCE`)

- **What it does:** Measures semantic closeness between a query embedding $q \in \mathbb{R}^{d}$ and a document chunk embedding $v \in \mathbb{R}^{d}$.
- **Why you care:** Raw L2 (Euclidean) distance penalizes vector length differences and L1 (`MANHATTAN`) sums coordinate-wise absolute gaps, whereas cosine distance measures strictly the angle between vectors. When an embedding encoder outputs unit-normalized vectors ($\Vert q \Vert_2 = \Vert v \Vert_2 = 1$), squared Euclidean distance equals $2 \cdot d_{\text{cos}}(q, v)$ and negative dot product yields the exact same nearest-neighbor order without redundant square-root divisions.
- **Knob to turn:** Use `'COSINE'`, `'EUCLIDEAN'`, or `'MANHATTAN'` in exact `ML.DISTANCE` diagnostics (reserving `'DOT_PRODUCT'` for `CREATE VECTOR INDEX` and `VECTOR_SEARCH`), keep `distance_type` consistent across index creation and search, and tune `output_dimensionality` (Matryoshka Representation Learning on `gemini-embedding-2` and `text-embedding-005`) to balance storage footprint against recall.
- **Operational formulas:**

$$d_{\text{cos}}(q, v) = 1 - \frac{q \cdot v}{\Vert q \Vert_2 \Vert v \Vert_2}, \qquad \Vert q - v \Vert_2^2 = 2 d_{\text{cos}}(q, v) \quad (\text{when } \Vert q \Vert_2 = \Vert v \Vert_2 = 1)$$

- **Python intuition:**

```python
import numpy as np

q = np.array([0.8, 0.6], dtype=np.float64)
v = np.array([0.6, 0.8], dtype=np.float64)
cos_dist = 1.0 - float(np.dot(q, v) / (np.linalg.norm(q) * np.linalg.norm(v)))
l2_sq = float(np.sum((q - v) ** 2))
assert np.isclose(l2_sq, 2.0 * cos_dist)  # Both equal 0.08 on unit vectors
```

- **Worked example (Equity Research Query):** Suppose query $q$ (*"gross margin expansion and lower inference costs"*) sits at unit vector `[0.80, 0.60]`, filing chunk A (*"gross margin expanded 240 bps"*) sits at `[0.85, 0.527]`, and filing chunk B (*"multi-region parser residency"*) sits at `[0.10, 0.995]`. Chunk A yields `cosine_distance = 0.004`, `l2_distance = 0.088`, and `manhattan_distance = 0.123`; Chunk B yields `cosine_distance = 0.323`, `l2_distance = 0.804`, and `manhattan_distance = 1.095`. Both `COSINE` and `EUCLIDEAN` guarantee identical ranking on unit-normalized embeddings.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Linear Algebra for Embeddings (`00/05`)](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Embeddings Track (`08-embeddings`)](../../../../learning/08-embeddings/README.md) · [Semantic Search from Scratch (`08/04`)](../../../../learning/08-embeddings/04_semantic_search_from_scratch.ipynb)

## 🏛️ Embedding Model & Execution Architecture

```mermaid
flowchart LR
    subgraph Inputs["1. Capital Markets Multimodal Inputs"]
        TXT["10-K Prose and bbc_news Articles"]
        IMG["earnings_revenue_chart.png via ObjectRef"]
        PDF["sec_10k_acme_q4.pdf via ObjectRef"]
    end

    subgraph Encoders["2. BigQuery Embedding Surfaces"]
        E1["AI.EMBED Scalar - gemini-embedding-2 or text-embedding-005"]
        E2["AI.GENERATE_EMBEDDING TVF - Task Type and MRL Dimensions"]
        E3["ML.GENERATE_EMBEDDING TVF - multimodalembedding@001, embeddinggemma-300m, ONNX/TF"]
    end

    subgraph Store["3. Vector Tables and Metric Verification"]
        T1["demo_03_1_filings_embeddings - ARRAY of FLOAT64"]
        D1["ML.DISTANCE - COSINE vs EUCLIDEAN vs MANHATTAN"]
    end

    TXT --> E1
    TXT --> E2
    IMG --> E1
    IMG --> E3
    PDF --> E1
    E1 --> T1
    E2 --> T1
    E3 --> T1
    T1 --> D1
```

## 🔍 Architecture Deep Dive

### 1. Choosing the Right Canonical Embedding Model

| Model ID | Modality | Typical Dimensions | SQL Surface | When to Choose |
| :--- | :--- | :---: | :--- | :--- |
| **`gemini-embedding-2`** | Unified Text, Image, PDF, Audio, Video | `768` / `1536` / `3072` (MRL) | `AI.EMBED`, `AI.GENERATE_EMBEDDING` | Cross-modal retrieval matching analyst text queries directly against earnings charts (`earnings_revenue_chart.png`) and 10-K PDFs in one vector space. |
| **`text-embedding-005`** | High-throughput English & code prose | `768` (configurable) | `AI.EMBED`, `AI.GENERATE_EMBEDDING` | Fast asymmetric text RAG with explicit `task_type` (`RETRIEVAL_DOCUMENT` vs. `RETRIEVAL_QUERY`). |
| **`multimodalembedding@001`** | Text + Image + Video | `1408` | `AI.EMBED`, `ML.GENERATE_EMBEDDING` | Dedicated visual-text similarity pipelines requiring `1408`-dimensional embeddings. |
| **`embeddinggemma-300m`** *(Vertex MaaS)* | Open-weight multilingual text | `768` | `CREATE MODEL ... REMOTE` + `ML.GENERATE_EMBEDDING` | Open-model portability and consistent embedding parity across cloud and self-hosted environments. |
| **Imported ONNX / TensorFlow** | Custom domain text/image | Model-defined | `CREATE MODEL` (`MODEL_TYPE='ONNX'` or `'TENSORFLOW'`) + `ML.GENERATE_EMBEDDING` | Zero external API calls; runs directly inside BigQuery compute slots for strict network isolation. |

### 2. Scalar `AI.EMBED` vs. TVF `AI.GENERATE_EMBEDDING` vs. `ML.GENERATE_EMBEDDING`

1. **`AI.EMBED(content, endpoint => 'text-embedding-005')`:** Zero-DDL scalar function returning `STRUCT<result ARRAY<FLOAT64>, status STRING>`. Omit `connection_id` to delegate end-user credentials automatically instead of passing an explicit `'DEFAULT'` connection parameter.
2. **`AI.GENERATE_EMBEDDING(MODEL ..., query, STRUCT(...))`:** Table-valued function over a registered Vertex AI remote model supporting `task_type` (`'RETRIEVAL_DOCUMENT'`, `'RETRIEVAL_QUERY'`, `'SEMANTIC_SIMILARITY'`) and `output_dimensionality`. Returns output columns `embedding` (`ARRAY<FLOAT64>`), `statistics`, and `status` (distinct from scalar `AI.EMBED(...).result`).
3. **`ML.GENERATE_EMBEDDING(MODEL ..., query, STRUCT(TRUE AS flatten_json_output, ...))`:** Legacy-compatible TVF that also drives open MaaS models (`embeddinggemma-300m`) and locally imported ONNX/TensorFlow models inside BigQuery slots.
4. **Resilient Batch Backfills (`iterate-generate-embedding-calls`):** For multi-million-row tables, embed in bounded `LIMIT 10000` slices inside a `LOOP ... MERGE` checking `status = ''` so transient Vertex AI `429` quota spikes never discard completed vectors.

### 3. FinOps, Vector Storage Sizing & Quotas

| Parameter | Production Budget Guidance | Why It Matters |
| :--- | :--- | :--- |
| **Matryoshka Dimensions (`output_dimensionality`)** | `768` (`6.14 KB`/row) vs. `3072` (`24.58 KB`/row) as `FLOAT64` | Dropping `gemini-embedding-2` from `3072` to `768` dimensions cuts active storage and brute-force scan bytes by `4x` with minimal recall loss on financial prose. |
| **Batch Slice Size (`LIMIT 10000`)** | `5,000`–`10,000` rows per `LOOP` iteration | Bounds per-iteration retry blast radius under Vertex AI RPM/TPM quotas and commits completed vectors incrementally. |
| **Query Billing Floor (`maximum_bytes_billed`)** | `>= 52,428,800` bytes (`50 MiB`) | Enforces hard cost protection on exploratory joins against `bigquery-public-data.bbc_news` (`10 MiB` minimum billed per referenced table). |
| **Sovereign ONNX / TF Inference** | BigQuery slots only (zero Vertex AI egress) | Keeps regulated issuer memos inside BigQuery compute boundaries when VPC-SC forbids outbound managed endpoint calls. |

## 💥 Break-It & Production Guardrails

| Failure Mode | What Breaks in Production | How `bq_ai_lab` and SQL Guard Against It |
| :--- | :--- | :--- |
| **Mixing Embedding Spaces** | Computing `ML.DISTANCE` between a `text-embedding-005` (`768`-d) query vector and a `multimodalembedding@001` (`1408`-d) document vector fails with a dimension error or produces garbage rankings if dimensions happen to match across different models. | Store `embedding_model_id` alongside every vector column and assert identical model IDs + `ARRAY_LENGTH` before search. |
| **Passing an Explicit `'DEFAULT'` Connection** | Rejected by repository SQL guardrails (`DEFAULT_CONNECTION_BANNED`) and breaks explicit IAM audit trails. | Omit `connection_id` for end-user delegation or specify `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`. |
| **Ignoring `status != ''` Rows** | Rate-limited rows return `NULL` or empty embedding arrays, causing downstream `CREATE VECTOR INDEX` or `ML.DISTANCE` failures. | Always filter `WHERE status = '' AND ARRAY_LENGTH(embedding) > 0` (or `ARRAY_LENGTH(emb.result) > 0` for scalar `AI.EMBED`) and retry non-empty statuses iteratively. |
| **Unbounded Full-Table Scans** | Running unguarded embedding queries over raw public datasets burns unexpected scan bytes and Vertex AI quota. | Enforce `maximum_bytes_billed >= 50 MiB` via `bq_ai_lab.sql_runner.execute_query_guarded` and preview bytes with `--sql-dry-run`. |

## ✅ Expected Outputs & Exercise Acceptance Criteria

1. **Demo (`demo.sql` / `demo.py` / `demo.ipynb`):** Materializes `demo_03_1_filings_embeddings` with non-empty `text_embedding_005` (`768`-d) and `gemini_embedding_2` vectors (`status = ''`), compares `capital_markets_filings` across `COSINE`, `EUCLIDEAN`, and `MANHATTAN` in `ML.DISTANCE` (noting `'DOT_PRODUCT'` applies to `VECTOR_SEARCH` / `CREATE VECTOR INDEX`), embeds `earnings_revenue_chart.png` via `ObjectRef`, and proves `bq_ai_lab.sql_guard` blocks the banned `'DEFAULT'` connection parameter.
2. **Exercise (`exercise.sql` / `exercise.py`):** Implement `build_asymmetric_embedding_pipeline(cfg)` targeting `v_bbc_articles` (`category = 'business'`) with asymmetric `RETRIEVAL_DOCUMENT` vs. `RETRIEVAL_QUERY` task types under the `solution_03_1_*` or learner namespace without touching `demo_03_1_*` tables.
3. **Verification Checklist:**
   - `--print-plan` exits `0` with zero `bq_ai_lab.sql_guard` errors.
   - All returned embeddings satisfy `ARRAY_LENGTH(embedding) = 768` and `ABS(l2_norm - 1.0) < 1e-3`.
   - Top-ranked filing matches `COSINE` and `EUCLIDEAN` ordering deterministically.
   - Ledger records created tables under `owner_tag` for clean teardown via `infra/teardown_bigquery_ai.py`.

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge live-first notebook comparing `gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001`, and `ML.DISTANCE` metrics with `dpi=100` visualizations. |
| [`demo.sql`](./demo.sql) | Guarded SQL workflow (`demo_` namespace) covering `AI.EMBED`, `AI.GENERATE_EMBEDDING`, `ML.GENERATE_EMBEDDING`, multimodal `ObjectRef` embedding, and `ML.DISTANCE`. |
| [`demo.py`](./demo.py) | Live-first CLI runner (`--print-plan`, `--sql-dry-run`, default live execution with `>= 50 MiB` cap and ledger tracking). |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: build asymmetric `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY` embeddings over `v_bbc_articles` and compare cosine vs. L2 rankings. |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Complete reference solution (`solution_` namespace) with deterministic vector-norm and ranking-invariance assertions. |

```bash
# 1. Inspect rendered SQL and guardrail checks offline (0 USD)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.1_text_multimodal_and_open_embeddings/demo.py --print-plan

# 2. Run free live BigQuery SQL dry-run byte estimate
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.1_text_multimodal_and_open_embeddings/demo.py --sql-dry-run

# 3. Execute live against BigQuery with 50 MiB+ billing cap
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.1_text_multimodal_and_open_embeddings/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Page | Relevance to This Lesson |
| :--- | :--- |
| [Generate Text Embeddings Guide](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding) | End-to-end guide for `text-embedding-005` and `gemini-embedding-2` text vectorization. |
| [Generate Multimodal Embeddings Guide](https://docs.cloud.google.com/bigquery/docs/generate-multimodal-embeddings) | Unified cross-modal vector generation over text, PDFs, and earnings charts. |
| [Generate Visual Content Embeddings Guide](https://docs.cloud.google.com/bigquery/docs/generate-visual-content-embedding) | Visual catalog and chart embedding patterns with `multimodalembedding@001`. |
| [Generate Text Embeddings with Open Models Tutorial](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding-tutorial-open-models) | Deploying and querying open embedding models (`embeddinggemma-300m`) from BigQuery. |
| [Iterate `GENERATE_EMBEDDING` Calls](https://docs.cloud.google.com/bigquery/docs/iterate-generate-embedding-calls) | Batched backfill and `status`-driven retry loop for large corpora. |
| [`AI.EMBED` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-embed) | Scalar `AI.EMBED` syntax for text and `ObjectRef` multimodal inputs. |
| [`AI.GENERATE_EMBEDDING` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-embedding) | Table-valued remote-model embedding syntax with `task_type` and `output_dimensionality`. |
| [`ML.GENERATE_EMBEDDING` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-embedding) | TVF syntax supporting remote Vertex AI, MaaS, ONNX, and TensorFlow embedding models. |
| [`CREATE MODEL` for Embedding MaaS Endpoints](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-embedding-maas) | Registering Vertex AI embedding Model-as-a-Service endpoints in SQL DDL. |
| [`ML.DISTANCE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-distance) | Exact `COSINE`, `EUCLIDEAN`, and `MANHATTAN` vector distance computation (`DOT_PRODUCT` applies to `VECTOR_SEARCH` / `CREATE VECTOR INDEX`). |
| [Generate Embeddings with ONNX Models](https://docs.cloud.google.com/bigquery/docs/generate-embeddings-onnx-format) | Running imported ONNX embedding encoders inside BigQuery slots. |
| [Generate Embeddings with TensorFlow Models](https://docs.cloud.google.com/bigquery/docs/generate-embedding-with-tensorflow-models) | Running imported SavedModel TensorFlow encoders directly in BigQuery. |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
