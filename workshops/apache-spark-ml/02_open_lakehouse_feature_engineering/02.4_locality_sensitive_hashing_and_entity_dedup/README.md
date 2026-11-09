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
- **`IDF`:** Scales term frequencies by the logarithmic inverse document frequency learned on `train_df`:
  $$\text{IDF}(t) = \ln \left( \frac{N_{\text{train}} + 1}{\text{DF}(t) + 1} \right)$$
  where $\text{DF}(t)$ is the number of training documents containing term $t$ (filtered by `minDocFreq`).
- **`Word2Vec`:** Trains a distributed Skip-gram neural architecture maximizing the average log-probability of context words within window size $c$ (`windowSize=5`, `vectorSize=16`):
  $$\mathcal{L}_{\text{SG}} = \frac{1}{T} \sum_{t=1}^{T} \sum_{-c \le j \le c, j \neq 0} \ln P(w_{t+j} \mid w_t)$$
  `Word2VecModel.transform()` averages the word vectors in each document to produce a dense semantic vector $\mathbf{v} \in \mathbb{R}^{d}$, and `Word2VecModel.findSynonyms(word, num)` retrieves cosine-nearest vocabulary terms.

### 3.3 1-D Discrete Cosine Transform (`DCT`) for Numeric Signal Trajectories
Given a length-$M$ numeric time-series vector $\mathbf{x} = [x_0, x_1, \dots, x_{M-1}]^\top$ (for example, a customer's trailing $M$ monthly spend buckets), `DCT(inverse=False)` transforms $\mathbf{x}$ into $M$ orthogonal frequency coefficients $y_k$:
$$y_k = \alpha_k \sum_{n=0}^{M-1} x_n \cos \left( \frac{\pi (2n + 1) k}{2M} \right), \qquad \alpha_0 = \sqrt{\frac{1}{M}}, \quad \alpha_{k > 0} = \sqrt{\frac{2}{M}}$$
Keeping the low-frequency `DCT` coefficients summarizes level, trend, and seasonality while filtering high-frequency transactional jitter prior to Euclidean LSH indexing.

## 4. Mathematical Mechanics of Locality-Sensitive Hashing (LSH)

Exact pairwise deduplication across $N$ catalog entities requires $\binom{N}{2} = O(N^2)$ comparisons ($5 \times 10^{11}$ comparisons at $N = 10^6$). LSH maps similar vectors into the same hash buckets with high probability across $L$ independent hash tables (`numHashTables=L`).

### 4.1 `MinHashLSH` (`MinHashLSHModel`) — Jaccard Distance over Sparse Sets
For two binary shingle indicator vectors $\mathbf{A}, \mathbf{B} \in \lbrace 0, 1 \rbrace^{D}$, the **Jaccard distance** is:
$$d_J(\mathbf{A}, \mathbf{B}) = 1 - \frac{\lvert \mathbf{A} \cap \mathbf{B} \rvert}{\lvert \mathbf{A} \cup \mathbf{B} \rvert}$$
A random permutation $\pi$ of the $D$ shingle dimensions satisfies the MinHash collision property:
$$P\left( \min_{a \in \mathbf{A}} \pi(a) = \min_{b \in \mathbf{B}} \pi(b) \right) = 1 - d_J(\mathbf{A}, \mathbf{B})$$

> [!CAUTION]
> **All-Zero Sparse Vector Trap in `MinHashLSH`:** `MinHashLSH` is undefined on empty sets ($\mathbf{A} = \emptyset$). If a row produces an all-zero sparse vector after `StopWordsRemover` / `HashingTF`, `MinHashLSHModel.transform()` or `approxSimilarityJoin()` raises `IllegalArgumentException: Must have at least 1 non zero entry`. Always filter out zero-norm rows (or append a fallback sentinel token) before calling `MinHashLSH`.

### 4.2 `BucketedRandomProjectionLSH` (`BucketedRandomProjectionLSHModel`) — Euclidean ($L_2$) Distance
For dense vectors $\mathbf{x}, \mathbf{y} \in \mathbb{R}^{d}$, `BucketedRandomProjectionLSH` projects each vector onto $L$ random unit normal hyperplanes $\mathbf{v}_m \sim \mathcal{N}(\mathbf{0}, \mathbf{I}_d)$ and discretizes by bucket width $w$ (`bucketLength=w`):
$$h_m(\mathbf{x}) = \left\lfloor \frac{\mathbf{x} \cdot \mathbf{v}_m}{w} \right\rfloor$$
With $L$ independent hash tables (OR-amplification), the probability that a true neighbor pair with collision probability $p$ collides in at least one of the $L$ tables is:
$$P_{\text{candidate}}(\text{collide in } \ge 1 \text{ of } L \text{ tables}) = 1 - (1 - p)^L$$

### 4.3 Core LSH Query Operations
- **`approxSimilarityJoin(datasetA, datasetB, threshold, distCol="distCol")`:** Performs a distributed hash-bucket shuffle join and emits all candidate pairs $(a, b)$ whose exact distance (`d_J` or $L_2$) is strictly below `threshold`.
- **`approxNearestNeighbors(dataset, key, numNearestNeighbors, distCol="distCol")`:** hashes a single query vector `key` into its $L$ buckets, filters `dataset` to matching bucket rows, and returns the top-$k$ closest records by exact distance.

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
| $0.25$ | $0.75$ | $0.750$ | $0.984$ | $0.9990$ | $0.9999$ |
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
