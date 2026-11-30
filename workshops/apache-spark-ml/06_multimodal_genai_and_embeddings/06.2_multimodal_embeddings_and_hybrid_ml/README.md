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

## 🧠 Intuition First

### 1. Unit-Sphere L2 Normalization & Cosine Equivalence
- **What it does:** Scales every `768-D` `gemini-embedding-2` multimodal vector to unit length (`norm = 1.0`) so search compares angular direction rather than vector magnitude.
- **Why you care:** On unit vectors, cosine similarity, dot product, and squared Euclidean distance rank neighbors in the exact same order ($\cos(\hat{\mathbf{q}}, \hat{\mathbf{e}}) = \hat{\mathbf{q}}^{\top}\hat{\mathbf{e}} = 1 - \frac{1}{2}\lVert \hat{\mathbf{q}} - \hat{\mathbf{e}} \rVert_2^2$). Querying unnormalized vectors (`l2_norm = 14.8` in Stage 5) with `DOT_PRODUCT` lets long notes with large norms drown out closer semantic matches.
- **Knob to turn:** Pin `output_dimensionality=768` in `ML.GENERATE_EMBEDDING`, L2-normalize before writing to BigLake/BigQuery, and index with `CREATE VECTOR INDEX ... OPTIONS(index_type = 'IVF', distance_type = 'COSINE')` (`TreeAH` for multi-million-row tables).
- **Python intuition:**
  ```python
  e_hat = e / np.maximum(np.linalg.norm(e), 1e-12)
  cos_sim = float(q_hat @ e_hat)   # equals 1.0 - 0.5 * ||q_hat - e_hat||_2^2 on unit sphere
  cos_dist = 1.0 - cos_sim         # matches BigQuery VECTOR_SEARCH COSINE distance
  ```
- **Go deeper:** [Vectors, matrices, and shapes (`00/01`)](../../../../learning/00-math-for-ai/01_vectors_matrices_and_shapes.ipynb) · [Linear algebra for embeddings (`00/05`)](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Hashing and similarity sketches (`00/08`)](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) · [Vector indexes and ANN (`08/05`)](../../../../learning/08-embeddings/05_vector_indexes_and_ann.ipynb) · [Multimodal embeddings (`20/05`)](../../../../learning/20-multimodal-ai/05_multimodal_embeddings_and_search.ipynb) · [Folder 08 README](../../../../learning/08-embeddings/README.md)

### 2. Schema Metadata Sizing with `VectorSizeHint(size=768)`
- **What it does:** Stamps static length `size = 768` into `emb_vec`'s DataFrame schema metadata (`ml_attr`) between `array_to_vector` and `VectorAssembler`.
- **Why you care:** `VectorAssembler` resolves feature offsets from schema metadata at `.transform()` planning time before reading rows; `array_to_vector` emits `VectorUDT` without a `size` attribute, so omitting `VectorSizeHint` raises a schema metadata error when fusing `3` tabular columns + `768` embedding dims into `771-D` `hybrid_features`.
- **Knob to turn:** `VectorSizeHint(inputCol="emb_vec", size=768, handleInvalid="optimistic")` stamps metadata without an extra Spark Connect validation pass; switch `handleInvalid` to `"error"` or `"skip"` when upstream array lengths can vary.
- **Python intuition:**
  ```python
  df_vec = df.withColumn("emb_vec", array_to_vector(F.col("embedding_768d")))
  hybrid_dim = 3 + 768  # VectorSizeHint(size=768) lets VectorAssembler plan all 771 offsets
  ```

### 3. Reciprocal Rank Fusion (`RRF`) Across BM25 and `VECTOR_SEARCH`
- **What it does:** Merges lexical keyword (BM25) rankings and dense `VECTOR_SEARCH` rankings by ordinal position rather than raw score.
- **Why you care:** Dense embeddings catch paraphrases (*"hydraulic brake line thermal fault"* vs. *"overheated caliper fluid leak"*), whereas BM25 catches exact identifiers (`ERR_NCCL_RING_0x4F`). Because BM25 scores run from `0` to `35+` while cosine similarity stays in `[-1, 1]`, raw score sums let one list drown out the other.
- **Knob to turn:** Smoothing constant `k` (`k = 60` in `demo.py`, `exercise.py`, and `solution.py`). Smaller `k` (`k = 10`) heavily rewards a `#1` finish in either retriever; larger `k` (`k = 60`) rewards candidates that both retrievers rank well.
- **Formula:**
  $$\text{RRF}(d) = \sum_{m \in \lbrace \text{lex}, \text{vec} \rbrace} \frac{1}{k + \text{rank}_m(d)}$$
- **Python intuition:**
  ```python
  rrf_score = sum(1.0 / (k + rank) for rank in ranks_across_retrievers)
  ```
- **Worked example:** At `k = 60`, **`INC-6203`** (`#9` lexical, `#2` vector -> `0.030622`) beats **`INC-6202`** (`#1` lexical, `#12` vector -> `0.030282`) for **`#2`**. Lowering `k` to `10` swaps them (`INC-6202` scores `0.136364` `#2` ahead of `INC-6203` at `0.135965` `#3`, behind `INC-6201` at `0.174242` `#1`):

| Document ID | Lexical Rank (`r_lex`) | Vector Rank (`r_vec`) | Lexical Term (`1 / (60 + r_lex)`) | Vector Term (`1 / (60 + r_vec)`) | Total RRF (`k = 60`) | Final Hybrid Rank |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`INC-6201` (Exact Code + Semantic Match)** | `2` | `1` | `0.016129` | `0.016393` | **`0.032522`** | **`#1`** |
| **`INC-6203` (Semantic-Only Paraphrase)** | `9` | `2` | `0.014493` | `0.016129` | **`0.030622`** | **`#2`** |
| **`INC-6202` (Lexical-Only Keyword Match)** | `1` | `12` | `0.016393` | `0.013889` | **`0.030282`** | **`#3`** |

- **Go deeper:** [Math Concept Index — Ranking and Retrieval](../../../../learning/00-math-for-ai/concept_index.md#ranking-and-retrieval) · [Semantic search from scratch (`08/04`)](../../../../learning/08-embeddings/04_semantic_search_from_scratch.ipynb) · [TF-IDF and BM25 from scratch (`10/02`)](../../../../learning/10-nlp-foundations/02_tfidf_and_bm25_from_scratch.ipynb) · [Advanced retrieval and RRF (`13/03`)](../../../../learning/13-retrieval-augmented-generation/03_advanced_retrieval.ipynb) · [Folder 13 README](../../../../learning/13-retrieval-augmented-generation/README.md)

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
