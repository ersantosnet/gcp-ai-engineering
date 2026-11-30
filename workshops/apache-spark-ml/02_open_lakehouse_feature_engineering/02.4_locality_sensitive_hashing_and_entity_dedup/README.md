# Lesson 02.4 — Distributed Text Feature Engineering, Signal DCT & Locality-Sensitive Hashing (LSH) Entity Deduplication

> **Module 02 · Open Lakehouse & Feature Engineering at Scale**
> **Cloud Runtime:** Managed Service for Apache Spark Runtime `3.0` (`ManagedSparkSession` over Spark Connect gRPC)
> **Lakehouse & Warehouse Assets:** `` `project_lakehouse`.silver.ecommerce_orders ``, `` `project_lakehouse`.gold.customer_order_features ``, and BigQuery `my-project-id.spark_ml_workshop.customer_order_features`

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Build end-to-end distributed text normalization, shingle generation, term-frequency weighting, and neural embedding pipelines in `pyspark.ml.feature` using `Tokenizer`, `RegexTokenizer`, `StopWordsRemover`, `NGram`, `CountVectorizer` (`CountVectorizerModel`), `HashingTF`, `IDF` (`IDFModel`), and `Word2Vec` (`Word2VecModel`).
2. Compress multi-step numeric customer spend and telemetry trajectories into orthogonal frequency-domain coefficients using the 1-D Discrete Cosine Transform (`DCT`).
3. Replace $O(N^2)$ Cartesian cross-join entity resolution with sub-quadratic $O(N \log N)$ **Locality-Sensitive Hashing (LSH)** using `MinHashLSH` (`MinHashLSHModel`, Jaccard distance over sparse binary shingle sets) and `BucketedRandomProjectionLSH` (`BucketedRandomProjectionLSHModel`, Euclidean $L_2$ distance over dense `Word2Vec` + `DCT` vectors) via `approxSimilarityJoin` and `approxNearestNeighbors`.
4. Guard distributed `MinHashLSH` pipelines against empty/all-zero sparse shingle vectors (`IllegalArgumentException: Must have at least 1 non zero entry`) before hashing.

## 2. End-to-End Architecture: Distributed Text, DCT & LSH Entity Deduplication

The diagram below illustrates how unstructured catalog descriptions and numeric order trajectories from **BigLake Iceberg (`project_lakehouse`)** are transformed into both sparse shingle vectors (for `MinHashLSH`) and dense semantic/spectral embeddings (for `BucketedRandomProjectionLSH`).

```mermaid
flowchart LR
    subgraph Lakehouse["BigLake Iceberg Medallion Tables (project_lakehouse)"]
        Orders["silver.ecommerce_orders & gold.customer_order_features"]
    end

    subgraph SparseBranch["Sparse Shingle Branch (Jaccard MinHashLSH)"]
        Tok["Tokenizer / RegexTokenizer<br/>+ StopWordsRemover"]
        Shingle["NGram (n=2 Shingles)<br/>+ CountVectorizer / HashingTF(binary=True)"]
        NonZero["Non-Zero Sparse Density Guard<br/>(Filter numNonzeros >= 1)"]
        MinHash["MinHashLSH (numHashTables=3)<br/>approxSimilarityJoin (Jaccard <= threshold)"]
    end

    subgraph DenseBranch["Dense Embedding & Spectral Branch (L2 BucketedRandomProjectionLSH)"]
        W2V["Word2Vec (Skip-Gram Embeddings)<br/>+ IDF TF-IDF Weighting"]
        DCTStage["1-D DCT (Discrete Cosine Transform)<br/>Trajectory Spectral Compression"]
        BRP["BucketedRandomProjectionLSH (bucketLength, numHashTables)<br/>approxSimilarityJoin & approxNearestNeighbors"]
    end

    Orders --> Tok --> Shingle --> NonZero --> MinHash
    Orders --> W2V --> BRP
    Orders --> DCTStage --> BRP
```

## 3. Distributed Text Feature Engineering & Signal Compression

### 3.1 Tokenization, Shingles & Vocabulary Dictionaries
1. **`Tokenizer` vs. `RegexTokenizer`:** `Tokenizer` lowercases text and splits on whitespace, whereas `RegexTokenizer` splits on regular expression delimiters (`pattern="\\W+"`, `gaps=True`) or extracts matching tokens directly (`gaps=False`, `minTokenLength=2`).
2. **`StopWordsRemover`:** Filters language-specific high-frequency stop words (`caseSensitive=False`) so downstream n-grams capture domain tokens rather than syntactic filler.
3. **`NGram`:** Slides a contiguous window of width $n$ (`n=2` or `n=3`) over token arrays to produce typo-resilient token shingles (`["wireless", "noise", "canceling"]` $\to$ `["wireless noise", "noise canceling"]`).
4. **`CountVectorizer` (`CountVectorizerModel`) vs. `HashingTF`:**
   - `CountVectorizer` performs a distributed aggregation pass over `train_df` to build an explicit sorted vocabulary array (`CountVectorizerModel.vocabulary`) capped by `vocabSize` and `minDF`.
   - `HashingTF` projects tokens statelessly into a fixed-length vector of size `numFeatures` using MurmurHash3. Setting `binary=True` clamps all non-zero term counts to `1.0`, which is the exact set-indicator representation required by `MinHashLSH`.

### 3.2 Inverse Document Frequency (`IDF` / `IDFModel`) & Skip-Gram Embeddings (`Word2Vec` / `Word2VecModel`)
- **`IDF`:** Scales term frequencies on `train_df` by `ln((N_train + 1) / (DF(t) + 1))` (filtered by `minDocFreq`), boosting rare identifiers and merchant codes while dampening ubiquitous boilerplate words.
- **`Word2Vec`:** Trains a distributed Skip-gram context model (`windowSize=5`, `vectorSize=16`) so co-occurring catalog tokens map to nearby dense vectors; `Word2VecModel.transform()` averages token vectors per record and `findSynonyms(word, num)` retrieves cosine-nearest terms.

### 3.3 1-D Discrete Cosine Transform (`DCT`) for Numeric Signal Trajectories
- **`DCT(inverse=False)`:** Projects an ordered length-$M$ customer spend or telemetry time series onto orthogonal cosine basis curves; keeping the leading low-frequency coefficients captures level, trend, and seasonality while filtering high-frequency transactional noise prior to Euclidean LSH indexing.

## 🧠 Intuition First

### Jaccard MinHash & OR-Amplification (`MinHashLSH`)

- **What it does:** Summarizes each sparse binary shingle set by its minimum permuted hash in each table so records with Jaccard overlap `J` collide in a single table with exact probability `J`.
- **Why you care:** Comparing every pair across `1,000,000` catalog records requires `5.0e11` distance evaluations, whereas LSH bucketing narrows joins to colliding candidates before Spark's exact `threshold` filter removes false positives.
- **Knob to turn:** `numHashTables` (`L`, default `1`). Spark ML computes **one scalar hash per table (OR-only amplification, with no multi-row AND-banding)**: raising `L` (`3–8`) lifts true-match recall as `1 - (1 - J)^L`, while linearly increasing shuffle bytes `O(L * N)` and false-candidate pairs that exact Jaccard distance pruning (`distCol <= threshold`) must discard. Upstream `HashingTF(binary=True)` vectors must always have `nnz >= 1`.
- **Formula:**
  $$P_{\text{candidate}}(\text{collide in } \ge 1 \text{ of } L \text{ tables}) = 1 - (1 - J)^L, \qquad J(A, B) = \frac{\lvert A \cap B \rvert}{\lvert A \cup B \rvert}$$
- **Python intuition:**
  ```python
  jaccard = len(shingles_a & shingles_b) / len(shingles_a | shingles_b)
  candidate_prob = 1.0 - (1.0 - jaccard) ** num_hash_tables  # Spark OR-only amplification
  ```
- **Worked example:** See the recall table in Section 7: at `numHashTables=5`, a true duplicate pair with `J = 0.60` (`d_J = 0.40`) collides `98.98%` of the time, while a noisy pair with `J = 0.30` (`d_J = 0.70`) also collides `83.19%` of the time and is pruned by exact `d_J <= 0.40` verification.
- **Go deeper:** [Hashing and similarity sketches (`00/08`)](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) · [EDA for text and LLM datasets (`01/05`)](../../../../learning/01-exploratory-data-analysis/05_eda_for_text_and_llm_datasets.ipynb) · [Dedup, decontamination, and splits (`19/04`)](../../../../learning/19-dataset-engineering-and-synthetic-data/04_dedup_decontamination_and_splits.ipynb)

> [!CAUTION]
> **All-Zero Sparse Vector Trap in `MinHashLSH`:** `MinHashLSH` is undefined on empty sets ($\mathbf{A} = \emptyset$). If a row produces an all-zero sparse vector after `StopWordsRemover` / `HashingTF`, `MinHashLSHModel.transform()` or `approxSimilarityJoin()` raises `IllegalArgumentException: Must have at least 1 non zero entry`. Always filter out zero-norm rows (or append a fallback sentinel token) before calling `MinHashLSH`.

### Random Hyperplane Buckets & Signal Compression (`BucketedRandomProjectionLSH`, `Word2Vec`, `IDF` & `DCT`)

- **What it does:** Projects dense `Word2Vec` embeddings and `DCT` trajectory coefficients onto random unit lines and quantizes each projection into buckets of width `bucketLength`.
- **Why you care:** Token-shingle Jaccard matching misses semantic paraphrases and parallel customer spend curves that share zero surface strings.
- **Knob to turn:** `bucketLength` (`w`, sets bucket width `floor((x @ v) / w)` — start near `1.5x` your target `L2` distance on normalized vectors; wider buckets raise recall at higher reducer cost) and `numHashTables` (`3–8` independent unit projections).
- **Python intuition:**
  ```python
  bucket_id = np.floor((dense_vec @ unit_normal_vec) / bucket_length)
  idf_weight = np.log((n_train_docs + 1.0) / (doc_freq + 1.0))
  ```
- **Go deeper:** [Hashing and similarity sketches (`00/08`)](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) · [Linear algebra for embeddings (`00/05`)](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Vector indexes and ANN (`08/05`)](../../../../learning/08-embeddings/05_vector_indexes_and_ann.ipynb) · [Word2Vec from scratch (`08/02`)](../../../../learning/08-embeddings/02_word2vec_from_scratch.ipynb) · [TF-IDF and BM25 from scratch (`10/02`)](../../../../learning/10-nlp-foundations/02_tfidf_and_bm25_from_scratch.ipynb)

### Core LSH Query Operations
- **`approxSimilarityJoin(datasetA, datasetB, threshold, distCol="distCol")`:** Performs a distributed hash-bucket shuffle join and emits all candidate pairs $(a, b)$ whose exact distance (`d_J` or $L_2$) is strictly below `threshold`.
- **`approxNearestNeighbors(dataset, key, numNearestNeighbors, distCol="distCol")`:** Hashes a single query vector `key` into its $L$ buckets, filters `dataset` to matching bucket rows, and returns the top-$k$ closest records by exact distance.

## 5. Official Apache Spark ML Documentation References

Every text feature extractor, spectral transformer, and LSH estimator/model in Lesson `02.4` links directly to the official Apache Spark 4.x Python API documentation:

| # | Component / Class | Role in Distributed Text, Signal & LSH Deduplication Pipelines | Official Apache Spark 4.x Documentation |
| :- | :--- | :--- | :--- |
| 1 | `BucketedRandomProjectionLSH` | Euclidean ($L_2$) random hyperplane projection LSH estimator for dense embeddings | [pyspark.ml.feature.BucketedRandomProjectionLSH](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.BucketedRandomProjectionLSH.html) |
| 2 | `BucketedRandomProjectionLSHModel` | Fitted $L_2$ LSH model supporting `approxSimilarityJoin` and `approxNearestNeighbors` | [pyspark.ml.feature.BucketedRandomProjectionLSHModel](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.BucketedRandomProjectionLSHModel.html) |
| 3 | `CountVectorizer` | Distributed vocabulary frequency dictionary estimator (`minDF`, `vocabSize`) | [pyspark.ml.feature.CountVectorizer](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.CountVectorizer.html) |
| 4 | `CountVectorizerModel` | Fitted sparse term-frequency vector transformer (`vocabulary`) | [pyspark.ml.feature.CountVectorizerModel](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.CountVectorizerModel.html) |
| 5 | `DCT` | 1-D Discrete Cosine Transform for numeric time-series / signal compression | [pyspark.ml.feature.DCT](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.DCT.html) |
| 6 | `HashingTF` | Fixed-dimension MurmurHash3 term-frequency projection (`binary=True` for MinHash) | [pyspark.ml.feature.HashingTF](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.HashingTF.html) |
| 7 | `IDF` | Inverse Document Frequency log-scaling estimator (`minDocFreq`) | [pyspark.ml.feature.IDF](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.IDF.html) |
| 8 | `IDFModel` | Fitted IDF weighting transformer (`idf` vector) | [pyspark.ml.feature.IDFModel](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.IDFModel.html) |
| 9 | `MinHashLSH` | Jaccard distance MinHash LSH estimator over non-zero sparse binary shingle sets | [pyspark.ml.feature.MinHashLSH](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MinHashLSH.html) |
| 10 | `MinHashLSHModel` | Fitted Jaccard LSH model supporting sub-quadratic entity deduplication joins | [pyspark.ml.feature.MinHashLSHModel](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.MinHashLSHModel.html) |
| 11 | `NGram` | Contiguous $n$-token shingle sequence generator for typo-resilient matching | [pyspark.ml.feature.NGram](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.NGram.html) |
| 12 | `RegexTokenizer` | Regular-expression token splitter and pattern extractor (`gaps=False`) | [pyspark.ml.feature.RegexTokenizer](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.RegexTokenizer.html) |
| 13 | `StopWordsRemover` | Multi-lingual high-frequency stop-word filter | [pyspark.ml.feature.StopWordsRemover](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.StopWordsRemover.html) |
| 14 | `Tokenizer` | Lowercase whitespace token splitter | [pyspark.ml.feature.Tokenizer](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Tokenizer.html) |
| 15 | `Word2Vec` | Distributed Skip-gram word embedding estimator | [pyspark.ml.feature.Word2Vec](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Word2Vec.html) |
| 16 | `Word2VecModel` | Fitted dense document embedding transformer & `findSynonyms` lookup model | [pyspark.ml.feature.Word2VecModel](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.Word2VecModel.html) |

## 6. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Verification / Execution Command |
| :--- | :--- | :--- |
| [`02.4_locality_sensitive_hashing_and_entity_dedup.ipynb`](02.4_locality_sensitive_hashing_and_entity_dedup.ipynb) | 5-badge, 8-stage interactive cloud notebook with Stage 5 `MinHashLSH` zero-vector Break-It and sanitized outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio |
| [`demo.py`](demo.py) | Standalone Cloud PySpark CLI pipeline (`MinHashLSH` + `BucketedRandomProjectionLSH` + `approxSimilarityJoin` + `approxNearestNeighbors`) | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Learner `TODO` scaffold for Jaccard & Euclidean LSH deduplication | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution for `exercise.py` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/solution.py --dry-run` |

## 7. LSH Hyperparameter Tuning & Collision Probability Matrix

Selecting `numHashTables` ($L$) in `MinHashLSH` and both `numHashTables` ($L$) and `bucketLength` ($w$) in `BucketedRandomProjectionLSH` trades off **candidate recall** against **shuffle amplification**:

| LSH Estimator | Hyperparameter | Effect of Increasing Value | Recommended Production Range |
| :--- | :--- | :--- | :--- |
| `MinHashLSH` | `numHashTables` ($L$) | Increases recall $1 - (1 - J)^L$ for pairs with Jaccard similarity $J$; increases shuffle volume linearly by $O(L \cdot N)$ | $L \in [3, 10]$ for entity deduplication ($d_J \le 0.45$) |
| `HashingTF` (upstream of `MinHashLSH`) | `numFeatures` ($D$) | Reduces random MurmurHash3 token collisions before MinHash permutation | $2^{12}$ ($4096$) to $2^{18}$ ($262144$) with `binary=True` |
| `BucketedRandomProjectionLSH` | `bucketLength` ($w$) | Widens each projection bucket $\lfloor (\mathbf{x} \cdot \mathbf{v}) / w \rfloor$, increasing candidate pairs per bucket and reducing false negatives | Set $w \approx 1.5 \times \text{target } L_2 \text{ threshold}$ on $L_2$-normalized vectors |
| `BucketedRandomProjectionLSH` | `numHashTables` ($L$) | Increases OR-amplification collision probability across random unit normal projections | $L \in [3, 8]$ on dense `Word2Vec` / `DCT` vectors |

### Worked Recall Table for `MinHashLSH` Across `numHashTables` ($L$)
For two merchant records with Jaccard similarity $J = 1 - d_J$:

| Jaccard Distance $d_J$ | Jaccard Similarity $J = 1 - d_J$ | Collision Prob ($L = 1$) | Collision Prob ($L = 3$) | Collision Prob ($L = 5$) | Collision Prob ($L = 8$) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| $0.10$ | $0.90$ | $0.900$ | $0.999$ | $0.99999$ | $1.0000$ |
| $0.25$ | $0.75$ | $0.7500$ | $0.9844$ | $0.9990$ | $1.0000$ (`0.999985`) |
| $0.40$ | $0.60$ | $0.600$ | $0.936$ | $0.9898$ | $0.9993$ |
| $0.70$ | $0.30$ | $0.300$ | $0.657$ | $0.8319$ | $0.9424$ |
| $0.90$ | $0.10$ | $0.100$ | $0.271$ | $0.4095$ | $0.5695$ |

## 8. Stage 5 Break-It Playbook & Production Guardrails

### 8.1 Guarding Against All-Zero Sparse Vectors in `MinHashLSH`
Why does `MinHashLSH` fail on empty sparse vectors?
- Mathematically, the minimum hash permutation $\min_{x \in A} h_m(x)$ has no domain when the shingle set $A$ is empty ($\text{nnz}(\mathbf{v}) = 0$).
- In Spark 4.x, `MinHashLSHModel.transform` throws `IllegalArgumentException: requirement failed: Must have at least 1 non zero entry` whenever a row contains zero active indices.
- **Canonical Pre-Filter Pattern:**
  1. Ensure upstream text normalization replaces null/blank strings with a sentinel token (`F.coalesce(F.col("raw_text"), F.lit("__empty_entity__"))`) OR
  2. Filter assembled vectors via `VectorSizeHint` / non-zero norm verification before invoking `MinHashLSH.fit(df)`.

### 8.2 Self-Join Symmetry Filtering in `approxSimilarityJoin`
When deduplicating a single dataset $D$ against itself (`model.approxSimilarityJoin(D, D, threshold)`):
1. Every record matches itself at distance $0.0$ ($\text{datasetA.id} = \text{datasetB.id}$).
2. Every distinct pair $(u, v)$ is emitted twice: once as $(u, v)$ and once as $(v, u)$.
3. **Canonical Deduplication Filter:** Always apply `.filter(F.col("datasetA.entity_id") < F.col("datasetB.entity_id"))` immediately after `approxSimilarityJoin` so each unordered duplicate pair is materialized exactly once and self-pairs are dropped before writing to BigLake Iceberg.

### 8.3 Combining Sparse Jaccard LSH and Dense Euclidean LSH
- Use **`MinHashLSH`** over character/word $n$-grams (`RegexTokenizer` $\to$ `StopWordsRemover` $\to$ `NGram(n=2)` $\to$ `HashingTF(binary=True)`) to capture lexical typos, abbreviations, and token reorderings.
- Use **`BucketedRandomProjectionLSH`** over `Word2Vec` embeddings paired with `DCT(inverse=False)` spectral coefficients of numeric activity profiles to capture semantic and behavioral near-duplicates even when surface text diverges.

### 8.4 Persisting Resolved Entity Pairs to BigLake Iceberg
After filtering candidate pairs from `approxSimilarityJoin`, materialize the deduplicated entity resolution crosswalk table into `` `project_lakehouse`.gold.entity_dedup_pairs ``:
1. Project deterministic canonical columns: `left_entity_id`, `right_entity_id`, `jaccard_distance`, `l2_distance`, and `resolution_ts`.
2. Write via `.write.format("iceberg").mode("overwrite").save("`project_lakehouse`.gold.entity_dedup_pairs")` so downstream feature pipelines can collapse duplicate merchant or customer IDs before training.

## 9. Pre-Submission Self-Check for Lesson `02.4`
- [ ] All 16 official `pyspark.ml.feature` transformers/estimators (`Tokenizer`, `RegexTokenizer`, `StopWordsRemover`, `NGram`, `CountVectorizer`, `CountVectorizerModel`, `HashingTF`, `IDF`, `IDFModel`, `Word2Vec`, `Word2VecModel`, `DCT`, `MinHashLSH`, `MinHashLSHModel`, `BucketedRandomProjectionLSH`, `BucketedRandomProjectionLSHModel`) are understood and linked above.
- [ ] `HashingTF` or `CountVectorizer` vectors passed to `MinHashLSH` are guaranteed to have at least 1 non-zero entry (`nnz >= 1`).
- [ ] Self-join pairs (`id_a == id_b`) and symmetric duplicates (`id_a > id_b`) are filtered out via `datasetA.entity_id < datasetB.entity_id`.
- [ ] Remote `ManagedSparkSession` is deterministically torn down via `teardown_owner("02_4_lsh_entity_dedup")` in a `finally:` block.
