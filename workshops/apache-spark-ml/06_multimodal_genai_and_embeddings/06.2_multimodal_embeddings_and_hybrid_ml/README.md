# Lesson 06.2 — Multimodal Embeddings (`gemini-embedding-2`), Hybrid `SparkXGBClassifier` & BigQuery `VECTOR_SEARCH`

> **Lesson Scope:** **Module `06_multimodal_genai_and_embeddings` · Lesson `06.2`** · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.2.0`) + BigQuery `VECTOR_SEARCH` (`IVF` / `TreeAH`) · **Embedding & GenAI Fleet:** **`gemini-embedding-2`** ($768\text{-D}$ L2-normalized multimodal vectors) + **`gemini-3.8-flash`** · **Hybrid ML:** `array_to_vector` $\rightarrow$ `VectorSizeHint(size=768)` $\rightarrow$ `VectorAssembler` $\rightarrow$ `SparkXGBClassifier`

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:
1. **Generate L2-Normalized Multimodal Embeddings (`gemini-embedding-2`):** Map paired incident text notes and GCS inspection image URIs (`gs://my-project-id-lakehouse/multimodal/...`) into a unified $768\text{-D}$ unit-hypersphere embedding space ($\Vert \hat{\mathbf{e}} \Vert_2 = 1.0$) using **`gemini-embedding-2`**.
2. **Bridge Spark SQL Arrays to MLlib `VectorUDT` (`array_to_vector` + `VectorSizeHint`):** Convert `ArrayType(FloatType())` embedding arrays into `DenseVector` columns via `pyspark.ml.functions.array_to_vector`, annotate fixed dimensionality with `VectorSizeHint(inputCol="emb_vec", size=768, handleInvalid="optimistic")`, and fuse them with classical tabular features (`trip_distance`, `fare_amount`, `surge_multiplier`) via `VectorAssembler`.
3. **Train a Hybrid Tabular + Multimodal `SparkXGBClassifier`:** Fit a distributed gradient-boosted decision tree classifier over the $3 + 768 = 771\text{-D}$ fused feature vector to improve high-severity incident prediction accuracy beyond tabular-only or embedding-only baselines.
4. **Execute BigQuery `VECTOR_SEARCH` & Reciprocal Rank Fusion (`RRF`):** Build a BigQuery vector index (`CREATE VECTOR INDEX ... OPTIONS(index_type = 'IVF', distance_type = 'COSINE')`) in [`bigquery_vector_search_hybrid_rag.sql`](./bigquery_vector_search_hybrid_rag.sql), query approximate nearest neighbors with `VECTOR_SEARCH` and `ML.GENERATE_EMBEDDING`, and combine lexical BM25 rankings with dense cosine similarity via Reciprocal Rank Fusion ($k = 60$).

---

## 🏗️ Architectural Topology: Hybrid Multimodal Feature Fusion & BigQuery `VECTOR_SEARCH`

```mermaid
flowchart LR
    subgraph MultimodalEmbed["1. Managed Spark Multimodal Embedding Generation"]
        Input["Sanitized Text + GCS Image URI<br/>(project_lakehouse.silver.multimodal_incidents)"]
        GemEmb["Vertex AI gemini-embedding-2<br/>(output_dimensionality=768)"]
        L2Norm["Unit-Sphere L2 Normalization<br/>(e_hat = e / max(||e||_2, 1e-12))"]
        Input --> GemEmb --> L2Norm
    end

    subgraph HybridML["2. Spark ML Feature Fusion & SparkXGBClassifier"]
        Arr2Vec["array_to_vector(embedding_768d)<br/>(Array&lt;Float&gt; -> VectorUDT)"]
        SizeHint["VectorSizeHint(size=768)<br/>(handleInvalid='optimistic')"]
        TabFeat["Classical Tabular Features<br/>(trip_distance, fare_amount, surge_multiplier)"]
        Assembler["VectorAssembler<br/>(771-D Hybrid Feature Vector)"]
        XGB["SparkXGBClassifier<br/>(tree_method='hist')"]
        L2Norm --> Arr2Vec --> SizeHint --> Assembler --> XGB
        TabFeat --> Assembler
    end

    subgraph BQVectorSearch["3. BigQuery VECTOR_SEARCH & Reciprocal Rank Fusion"]
        BQIdx["CREATE VECTOR INDEX (IVF, COSINE)<br/>(spark_ml_workshop.multimodal_incident_embeddings)"]
        VecQuery["ML.GENERATE_EMBEDDING + VECTOR_SEARCH<br/>(top_k => 5, distance_type => 'COSINE')"]
        RRF["Reciprocal Rank Fusion (RRF, k=60)<br/>(1/(60 + r_lex) + 1/(60 + r_vec))"]
        GenRAG["AI.GENERATE Root-Cause Synthesis<br/>(endpoint => 'gemini-3.8-flash')"]
        L2Norm --> BQIdx --> VecQuery --> RRF --> GenRAG
    end
```

---

## 🔬 Deep Dive: Mathematical & Systems Foundations

### 1. Unit-Hypersphere L2 Normalization & Cosine Equivalence

Let $\mathbf{e} = f_{\text{gemini-embedding-2}}(x_{\text{text}}, x_{\text{image}}) \in \mathbb{R}^{d}$ ($d = 768$) denote the raw multimodal vector. Projecting $\mathbf{e}$ onto the unit sphere $\mathbb{S}^{d-1}$ guarantees:
$$\hat{\mathbf{e}} = \frac{\mathbf{e}}{\max(\Vert \mathbf{e} \Vert_2, 10^{-12})}, \qquad \Vert \hat{\mathbf{e}} \Vert_2 = \sqrt{\sum_{j=1}^{768} \hat{e}_j^2} = 1.0$$

When both query vector $\hat{\mathbf{q}}$ and stored document vector $\hat{\mathbf{e}}$ are L2-normalized, cosine similarity $\cos(\hat{\mathbf{q}}, \hat{\mathbf{e}})$, inner product $\hat{\mathbf{q}}^{\top}\hat{\mathbf{e}}$, and squared Euclidean distance $\Vert \hat{\mathbf{q}} - \hat{\mathbf{e}} \Vert_2^2$ become monotonically equivalent:
$$\cos(\hat{\mathbf{q}}, \hat{\mathbf{e}}) = \hat{\mathbf{q}}^{\top}\hat{\mathbf{e}} = 1 - \frac{1}{2}\Vert \hat{\mathbf{q}} - \hat{\mathbf{e}} \Vert_2^2, \qquad d_{\text{cosine}}(\hat{\mathbf{q}}, \hat{\mathbf{e}}) = 1 - \hat{\mathbf{q}}^{\top}\hat{\mathbf{e}}$$

If an unnormalized vector ($\Vert \mathbf{e} \Vert_2 \gg 1$) is stored and queried with `DOT_PRODUCT`, long documents with large vector norms dominate top-$k$ retrieval regardless of angular relevance.

### 2. Why `VectorSizeHint(size=768)` Is Required Between `array_to_vector` and `VectorAssembler`

In PySpark `pyspark.ml`, `VectorAssembler` inspects the DataFrame schema's column `Metadata` (`ml_attr`) at `.transform()` planning time to determine the exact offset of every input feature before materializing rows.
- When `array_to_vector(F.col("embedding_768d"))` converts a Spark SQL `ArrayType(DoubleType())` column into a `VectorUDT` column `emb_vec`, the resulting column metadata does **not** carry a static vector length attribute (`size`).
- Insertion of **`VectorSizeHint(inputCol="emb_vec", size=768, handleInvalid="optimistic")`** stamps `size = 768` into `emb_vec`'s schema metadata and validates row lengths, allowing `VectorAssembler` to fuse `["trip_distance", "fare_amount", "surge_multiplier", "emb_vec"]` into a single $771\text{-D}$ `hybrid_features` vector without triggering a schema metadata exception.

### 3. Reciprocal Rank Fusion (`RRF`, $k = 60$) Across Lexical BM25 and Dense `VECTOR_SEARCH`

Dense multimodal embeddings capture semantic similarity (e.g., *"hydraulic brake line thermal fault"* $\leftrightarrow$ *"overheated caliper fluid leak"*), whereas lexical BM25 search excels at exact identifier matches (e.g., error code `ERR_NCCL_RING_0x4F` or serial number `SN-99412`). Combining raw BM25 scores ($\in [0, 35+]$) with cosine similarity ($\in [-1, 1]$) via linear weighting fails whenever score distributions shift across queries.

**Reciprocal Rank Fusion (`RRF`)** fuses the ordinal rank positions $r_{\text{lex}}(d) \in \lbrace 1, 2, \dots \rbrace$ and $r_{\text{vec}}(d) \in \lbrace 1, 2, \dots \rbrace$ using a smoothing constant $k = 60$:
$$\text{RRF}(d) = \frac{1}{60 + r_{\text{lex}}(d)} + \frac{1}{60 + r_{\text{vec}}(d)}$$

| Document ID | Lexical Rank $r_{\text{lex}}(d)$ | Dense Vector Rank $r_{\text{vec}}(d)$ | Lexical Contribution $\frac{1}{60 + r_{\text{lex}}}$ | Vector Contribution $\frac{1}{60 + r_{\text{vec}}}$ | Total $\text{RRF}(d)$ Score | Final Hybrid Rank |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`INC-6201` (Exact Code + Semantic Match)** | `2` | `1` | `0.016129` | `0.016393` | **`0.032522`** | **`#1`** |
| **`INC-6202` (Lexical-Only Keyword Match)** | `1` | `12` | `0.016393` | `0.013889` | **`0.030282`** | **`#2`** |
| **`INC-6203` (Semantic-Only Paraphrase)** | `9` | `2` | `0.014493` | `0.016129` | **`0.030622`** | **`#3`** |

---

## 🧪 Walk-Through: End-to-End Lesson Artifacts

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| **[`demo.ipynb`](./demo.ipynb)** | 8-stage interactive notebook (5 launch badges) with executed and sanitized outputs covering `gemini-embedding-2` L2 normalization, `array_to_vector` + `VectorSizeHint(768)` + `VectorAssembler` + `SparkXGBClassifier`, BigQuery `VECTOR_SEARCH` + RRF, and Stage 5 Break-It diagnostics |
| **[`bigquery_vector_search_hybrid_rag.sql`](./bigquery_vector_search_hybrid_rag.sql)** | Validated GoogleSQL script defining `CREATE VECTOR INDEX` (`IVF`, `COSINE`), `ML.GENERATE_EMBEDDING` (`gemini-embedding-2`), `VECTOR_SEARCH`, and `AI.GENERATE` (`gemini-3.8-flash`) |
| **[`demo.py`](./demo.py)** | Standalone CLI script supporting `--dry-run` / `SPARK_ML_DRY_RUN=1` and live `ManagedSparkSession` (`runtime_version="3.0"`) execution |
| **[`exercise.py`](./exercise.py)** | Hands-on coding stub challenging you to implement `build_hybrid_multimodal_xgb_stages`, `compute_reciprocal_rank_fusion`, and `build_bigquery_vector_search_sql` |
| **[`solution.py`](./solution.py)** | Complete verified reference solution for Lesson `06.2` |

### Key Hybrid Pipeline Pattern (`demo.py` & `solution.py`)

```python
from pyspark.ml.feature import VectorAssembler, VectorSizeHint
from pyspark.ml.functions import array_to_vector, vector_to_array


def build_hybrid_multimodal_feature_stages(embedding_dim: int = 768) -> list[object]:
    """Annotate 768-D gemini-embedding-2 VectorUDT with VectorSizeHint and fuse with tabular columns."""
    size_hint = VectorSizeHint(
        inputCol="emb_vec",
        size=embedding_dim,
        handleInvalid="optimistic",
    )
    assembler = VectorAssembler(
        inputCols=["trip_distance", "fare_amount", "surge_multiplier", "emb_vec"],
        outputCol="hybrid_features",
        handleInvalid="keep",
    )
    return [size_hint, assembler]
```

---

## 💥 Stage 5 Break-It at Scale: Diagnostic Scenarios

1. **Fault 1 — Dimensionality Drift & Unnormalized Magnitude Distortion (`validate_multimodal_embedding_contract`):**
   - Attempting to fuse a $1536\text{-D}$ embedding into a `VectorSizeHint(size=768)` pipeline or storing an unnormalized vector ($\Vert \mathbf{e} \Vert_2 = 14.8 \ne 1.0$) for `DOT_PRODUCT` retrieval is caught immediately by `validate_multimodal_embedding_contract(...)` raising a `ValueError`.
2. **Fault 2 — Passing Unsupported Legacy `objective=` or `nthread=` Kwargs to `SparkXGBClassifier`:**
   - PySpark `xgboost.spark.SparkXGBClassifier` automatically manages objective selection and task thread binding via `spark.task.cpus`; passing unsupported `objective=` or `nthread=` raises a `TypeError` and is blocked by our stage builder.

---

## 🚀 Quickstart & Verification Commands

```bash
# 1. Validate BigQuery VECTOR_SEARCH, ML.GENERATE_EMBEDDING & AI.GENERATE SQL
python3 tools/bq_dry_run.py --workshop apache-spark-ml

# 2. Run Lesson 06.2 CLI demo and verified solution in offline dry-run mode
uv run --directory workshops/apache-spark-ml python \
  06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml/demo.py --dry-run
uv run --directory workshops/apache-spark-ml python \
  06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml/solution.py --dry-run

# 3. Validate notebook, Markdown, links, and active model compliance
python3 tools/check_notebooks.py --require-executed \
  workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml
python3 tools/check_markdown.py \
  workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml
python3 tools/check_retired_models.py \
  workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml
```

---

## 📚 Official Google Cloud & Apache Spark 4.x Documentation Links

- [Vertex AI Multimodal Embeddings (`gemini-embedding-2`) Documentation](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/embeddings/get-multimodal-embeddings)
- [BigQuery `VECTOR_SEARCH` & `CREATE VECTOR INDEX` (`IVF` / `TreeAH`) Guide](https://docs.cloud.google.com/bigquery/docs/vector-search-intro)
- [BigQuery `ML.GENERATE_EMBEDDING` & `AI.GENERATE` SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-embedding)
- [Module 06 Overview (`06_multimodal_genai_and_embeddings/README.md`)](../README.md)
- [Lecture 06 — Multimodal `VARIANT` Lakehouse, Hybrid RAG, Cloud DLP, Regional Model Armor & Cross-Engine Gemini](../../lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md)
- [Architecture 06 — Spark 4.0 `VARIANT` RAG, Cloud DLP $\rightarrow$ Regional Model Armor & Cross-Engine GenAI Topology](../../architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md)
