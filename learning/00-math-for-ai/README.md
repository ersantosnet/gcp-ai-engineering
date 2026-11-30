# 00 · Math for AI

> **Core question:** *What is the minimal mathematical foundation required to understand, build, debug, and scale modern deep learning and generative AI systems from first principles?*

**Status:** ✅ Complete — 9 foundation notebooks · last verified 2026-11-12 · [roadmap §5](../roadmap.md)

---

## The Idea in 60 Seconds

Deep learning and generative AI models are not black boxes; they are computational graphs executing linear algebra, multivariable calculus, probability, statistics, and numerical algorithms at massive scale:

1. **Vectors, Matrices, and Shapes (01):** Embeddings are vectors; semantic similarity is dot products on the unit sphere; neural network layers are matrix multiplications; and multi-head attention is a 4D tensor contraction (`bhqd,bhkd->bhqk`).
2. **Calculus for Learning (02):** Backpropagation is the multivariable Chain Rule evaluated via reverse-mode automatic differentiation (vector-Jacobian products), verified with numerical finite-difference gradient checking.
3. **Probability and Information (03):** LLM generation is next-token sampling from categorical distributions; cross-entropy loss is Maximum Likelihood Estimation; and the distinction between Forward KL (mode-covering / SFT) and Reverse KL (mode-seeking / RLHF & DPO) governs post-training alignment.
4. **Statistics for Evaluation (04):** Evaluations are the primary bottleneck for shipping AI systems (Folder 14). Standard Error scales with $1/\sqrt{n}$; paired bootstrap evaluation on the exact same test prompts slashes variance by $2\times$ to $5\times$; and Benjamini–Hochberg False Discovery Rate (FDR) control stops p-hacking across prompt variants.
5. **Linear Algebra for Embeddings (05):** Orthogonal projections and Gram–Schmidt orthonormalization build semantic bases; power iteration extracts principal axes of covariance matrices; and the Eckart–Young–Mirsky theorem proves that truncated SVD is the mathematically optimal rank-$r$ approximation in Frobenius norm—providing the exact theoretical foundation for Low-Rank Adaptation (LoRA $\Delta W = B A$).
6. **Numerics and Precision (06):** Finite floating-point arithmetic deviates from real-number mathematics. BF16 shares FP32's 8-bit dynamic range ($\approx 3.4 \times 10^{38}$) while FP16 violently overflows at 65,504; Log-Sum-Exp eliminates softmax NaN explosions; and FP32 master weights prevent gradient swamping during low-precision accumulation.
7. **Vectorized vs. Row-Based Processing (07):** Shifting from row-oriented `Array-of-Structs` (`AoS`) and Volcano tuple-at-a-time `next()` iterators to columnar `Struct-of-Arrays` (`SoA`) buffers, 1-bit Arrow validity bitmaps, SIMD cache lines, and zero-decompression Dictionary/RLE predicate pushdown unlocks $45\times$ to $2{,}000\times$ speedups across NumPy, Polars, batched RAG embeddings, LLM prefill, and BigQuery Capacitor.
8. **Hashing and Similarity Sketches (08):** Comparing all $\binom{10^6}{2} \approx 5.0 \times 10^{11}$ pairs is infeasible; unsigned and signed MurmurHash3 feature hashing, Spark's two-thirds sparse-vs-dense crossover (`12 * nnz + 28 < 8 * d + 12`), MinHash Jaccard signatures ($O(1/\sqrt{k})$ error), random-projection LSH buckets, and OR-only amplification ($1 - (1 - J)^L$) turn quadratic candidate search into sub-linear bucket lookups.
9. **Distributed Aggregation and Parallelism (09):** Distributed computations scale without shuffling rows whenever partitions compress into associative, mergeable summaries—Chan's parallel `(count, mean, M2)` variance (avoiding one-pass `float32` `-8.0` catastrophic cancellation), $d \times d$ Gramian outer products ($\sum_p \mathbf{X}_p^\top \mathbf{X}_p$) for `Correlation` and `PCA`, Greenwald–Khanna quantile sketches (`rank error <= eps * N`), Ring-AllReduce gradient sync ($2\frac{N-1}{N} B_{\text{model}}$), and Spark AQE skew splitting plus deterministic $N$-bucket key salting ($85.3\times \to 5.33\times$ with $16$ salts).

---

## Concept Map

```mermaid
flowchart TD
    A["01 Vectors, Matrices, and Shapes<br/>(Tensors, Broadcasting, einsum)"] --> B["02 Calculus for Learning<br/>(Autodiff, VJPs, Gradcheck)"]
    A --> E["05 Linear Algebra for Embeddings<br/>(SVD, LoRA, Projections, Ridge)"]
    B --> C["03 Probability and Information<br/>(Bayes, Entropy, Forward/Reverse KL)"]
    C --> D["04 Statistics for Evaluation<br/>(Bootstrap CI, Paired Testing, FDR)"]
    B --> F["06 Numerics and Precision<br/>(BF16/FP16/FP8, LogSumExp, Master Weights)"]
    A --> G["07 Vectorized vs. Row-Based Processing<br/>(AoS vs SoA, Arrow Bitmaps, RLE, SIMD)"]
    F --> G
    A --> H["08 Hashing and Similarity Sketches<br/>MurmurHash3, MinHash, Random-Proj LSH"]
    E --> H
    D --> I["09 Distributed Aggregation and Parallelism<br/>Chan M2, Gramian PCA, GK Quantiles, AllReduce"]
    E --> I
    F --> I
    D --> M["🎯 Mini-Project<br/>Unified Mathematical Foundations & Evaluation Engine"]
    E --> M
    F --> M
    G --> M
    H --> M
    I --> M
```

---

## Why an AI Engineer Cares

1. **Debugging Silent Shape and Broadcasting Bugs:**
   - In attention mechanisms, `(batch, heads, seq, dim)` broadcasting mismatches fail to raise errors when dimensions are 1, instead computing corrupt attention weights across heads. Notebook 01 builds shape sanity checks and strict Einstein summation conventions.
2. **Gradient Checking Custom Layers:**
   - When authoring custom CUDA kernels, Triton kernels, or custom autograd functions, analytical gradient derivations frequently harbor subtle sign or transpose errors. Notebook 02 implements the industrial relative-error finite-difference gradient check.
3. **Preventing Alignment Collapse in Post-Training:**
   - In RLHF and DPO (Folder 09, 15), optimizing Reverse KL $D_{\text{KL}}(Q \Vert P_{\text{ref}})$ forces the policy to seek modes and avoid low-reward regions, whereas Supervised Fine-Tuning (SFT) minimizes Forward KL $D_{\text{KL}}(P_{\text{data}} \Vert Q)$, covering all data modes. Notebook 03 derives both behaviors mathematically.
4. **Stopping False Wins in Benchmark Evaluations:**
   - Comparing prompt variants or model checkpoints using sample means alone is noisy. Evaluating models on the *exact same benchmark prompts* using paired bootstrap (Notebook 04) eliminates prompt difficulty variance and cuts required sample sizes by $2\times$ to $5\times$. Bonferroni and Benjamini–Hochberg corrections prevent p-hacking across candidate prompt suites.
5. **Understanding Parameter-Efficient Adaptation (LoRA):**
   - The Eckart–Young–Mirsky theorem (Notebook 05) proves that low-rank truncated SVD minimizes reconstruction error, justifying why freezing base weights $W$ and fine-tuning low-rank adapters $\Delta W = B A$ preserves over 95% of model adaptation capacity with $< 1$% of parameters.
6. **Eliminating NaN Training Crashes and Underflow:**
   - Unshifted softmax overflows to `inf/inf = NaN` when attention logits exceed 88 in FP32 or 11 in FP16. Subtracting the max logit (Log-Sum-Exp trick) and tracking FP32 master weights (Notebook 06) guarantees training stability.
7. **Eliminating 1,000x Python Row-Loop Bottlenecks & Full-Table Cloud Scans:**
   - Wrapping business logic in `df.iterrows()`, `df.apply(axis=1)`, or `np.vectorize()`—or allowing a single `"N/A"` string sentinel to poison a numeric column to `dtype=object`—slows feature engineering and RAG scoring by $45\times$ to $2{,}000\times$. Notebook 07 proves how columnar `SoA` buffers, 1-bit Arrow validity bitmaps, `np.select` / `np.bincount`, and BigQuery Capacitor column pruning + RLE pushdown eliminate both interpreter overhead and wasted scan bytes.
8. **Scaling Deduplication, High-Cardinality Feature Hashing & Candidate Retrieval Without $O(N^2)$ Blowups:**
   - Comparing $10^6$ documents or entity records pair-by-pair requires $5.0 \times 10^{11}$ distance evaluations. Notebook 08 builds Spark-style unsigned and scikit-learn-style signed MurmurHash3 hashers, proves why `1,000` vs. `1,024` buckets show zero MurmurHash3 modulo skew, verifies Spark 4.2's `Vector.compressed` byte crossover, and implements MinHash + random-projection LSH with OR-amplification ($1 - (1 - J)^L$).
9. **Separating Map-Side Tree Aggregations from Skewed Cluster Shuffles:**
   - Naive one-pass `float32` variance ($\mathbb{E}[X^2] - \mathbb{E}[X]^2$) returns `-8.0` on shifted data (`1e4 + N(0, 1)`), unweighted partition averages lie on imbalanced shards, and a single hot key holding 30% of rows across $200$ partitions stalls a stage by $85.3\times$. Notebook 09 builds Chan's parallel `(count, mean, M2)` merge, distributed Gramian `PCA`, Greenwald–Khanna quantile summaries, chunked Ring-AllReduce (`1.50 GB` per worker for $4$ workers and a `1 GB` model), Spark AQE skew-split planning, and $16$-bucket key salting ($85.3\times \to 5.33\times$).

---

## Notebooks

| # | Notebook | Focus | Key Mathematical Primitives | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| **01** | [`01_vectors_matrices_and_shapes.ipynb`](01_vectors_matrices_and_shapes.ipynb) | Linear algebra & tensor mechanics | Dot products, L1/L2/L∞ norms, cosine vs Euclidean equivalence, matrix multiplication dualities, 4D attention einsum (`bhqd,bhkd->bhqk`), broadcasting rules & silent bugs | 60 min | ≈ 15 s | Python, basic NumPy |
| **02** | [`02_calculus_for_learning.ipynb`](02_calculus_for_learning.ipynb) | Multivariable calculus & autodiff | Forward vs central finite differences ($O(h)$ vs $O(h^2)$), the V-shaped precision curve, analytical 2-layer backprop, gradient checking (`atol=1e-7`), machine epsilon underflow | 60 min | ≈ 20 s | Notebook 01 |
| **03** | [`03_probability_and_information.ipynb`](03_probability_and_information.ipynb) | Probability & information theory | Bernoulli, Categorical, Gaussian, Bayes' theorem, Base-Rate Fallacy in toxicity detection, Shannon entropy, cross-entropy, Forward KL (SFT) vs Reverse KL (RLHF) | 60 min | ≈ 15 s | Notebooks 01, 02 |
| **04** | [`04_statistics_for_evaluation.ipynb`](04_statistics_for_evaluation.ipynb) | Statistics for evaluation | LLN, CLT, standard error of the mean, non-parametric bootstrap CIs, paired bootstrap testing ($2\text{--}5\times$ variance reduction), permutation tests, power analysis, Bonferroni & Benjamini–Hochberg FDR | 60 min | ≈ 15 s | Notebooks 01, 03 |
| **05** | [`05_linear_algebra_for_embeddings.ipynb`](05_linear_algebra_for_embeddings.ipynb) | Linear algebra for representations | Orthogonal projections, Gram–Schmidt orthonormalization, power iteration + deflation, SVD, Eckart–Young–Mirsky low-rank theorem (LoRA $\Delta W = B A$), condition numbers & Ridge regularization | 60 min | ≈ 15 s | Notebook 01 |
| **06** | [`06_numerics_and_precision.ipynb`](06_numerics_and_precision.ipynb) | Numerics & floating-point stability | IEEE 754 bit-level layouts (FP32, BF16, FP16, FP8), dynamic range vs precision, Log-Sum-Exp, safe softmax, stable logit BCE, swamping & Kahan summation, mixed-precision master weights | 60 min | ≈ 12 s | Notebooks 01, 02 |
| **07** | [`07_vectorized_vs_row_based_processing.ipynb`](07_vectorized_vs_row_based_processing.ipynb) | Vectorized vs. row-based execution | AoS vs SoA 64B cache lines, Volcano `next()` iterators vs vectorized batches, Arrow LSB 1-bit validity bitmaps, zero-decompression `DictColumn` & `RLEColumn`, small-$N$ SIMD crossover, `np.select` / `np.bincount`, RAG GEMM & BigQuery Capacitor pruning | 60 min | ≈ 10 s | Notebooks 01, 06 |
| **08** | [`08_hashing_and_similarity_sketches.ipynb`](08_hashing_and_similarity_sketches.ipynb) | Hashing & similarity sketches | Unsigned vs signed `murmurhash3_32` (`FeatureHasher`), birthday collisions, `Vector.compressed` `12 * nnz + 28 < 8 * d + 12` sparse crossover, universal MinHash ($1/\sqrt{k}$ SE), OR-amplification ($1 - (1 - J)^L$), random-projection LSH buckets | 60 min | ≈ 9 s | Notebooks 01, 03, 05 |
| **09** | [`09_distributed_aggregation_and_parallelism.ipynb`](09_distributed_aggregation_and_parallelism.ipynb) | Distributed aggregation & parallelism | Associative summary test, Chan `(count, mean, M2)` merge, Gramian $\sum_p \mathbf{X}_p^\top \mathbf{X}_p$ `Correlation`/`PCA`, Greenwald–Khanna quantiles (`rank error <= eps * N`), Ring-AllReduce ($2\frac{N-1}{N}B$), Spark AQE & $16$-salt skew mitigation | 60 min | ≈ 7 s | Notebooks 01, 04, 05, 06 |

---

## Where These Ideas Show Up at Scale

Every vector layout, sketch, mergeable summary, and optimization rule in this folder powers distributed estimators and lakehouse pipelines in the [Apache Spark ML Workshop](../../workshops/apache-spark-ml/README.md). Open the [Math Concept Index (`concept_index.md`)](concept_index.md) for a 48-concept bidirectional map across all 25 Spark ML lessons plus self-contained NumPy notes on [Weibull AFT right-censoring](concept_index.md#weibull-aft-and-right-censoring), [ALS-WR implicit feedback](concept_index.md#als-wr-and-implicit-feedback), and [OWL-QN orthant clipping](concept_index.md#owl-qn-orthant-clipping).

---

## How to Run

```bash
cd learning
uv sync               # core dependencies suffice for Notebooks 01-06 and 08-09
uv sync --group eda   # adds pyarrow & polars for Notebook 07
uv run python shared/tools/execute_notebooks.py 00-math-for-ai/*.ipynb
uv run python shared/tools/lint_notebooks.py 00-math-for-ai
```

---

## Official Documentation Links

| Topic | Documentation Link | Description |
| :--- | :--- | :--- |
| **NumPy Broadcasting** | [https://numpy.org/doc/stable/user/basics.broadcasting.html](https://numpy.org/doc/stable/user/basics.broadcasting.html) | Array shape right-alignment and broadcasting rules |
| **NumPy einsum** | [https://numpy.org/doc/stable/reference/generated/numpy.einsum.html](https://numpy.org/doc/stable/reference/generated/numpy.einsum.html) | Multi-dimensional tensor contractions and Einstein summation |
| **NumPy Universal Functions (ufunc)** | [https://numpy.org/doc/stable/reference/ufuncs.html](https://numpy.org/doc/stable/reference/ufuncs.html) | Contiguous C/SIMD universal functions, strides, and vectorized dispatch |
| **NumPy Linear Algebra** | [https://numpy.org/doc/stable/reference/routines.linalg.html](https://numpy.org/doc/stable/reference/routines.linalg.html) | Vector/matrix norms, inner products, and decompositions |
| **Apache Arrow Columnar Format** | [https://arrow.apache.org/docs/format/Columnar.html](https://arrow.apache.org/docs/format/Columnar.html) | Physical columnar memory layout, 64-byte alignment, and 1-bit validity bitmaps |
| **Polars Lazy Optimizations** | [https://docs.pola.rs/user-guide/lazy/optimizations/](https://docs.pola.rs/user-guide/lazy/optimizations/) | Projection pruning, predicate pushdown, and fused columnar execution |
| **BigQuery Storage Overview (Capacitor)** | [https://cloud.google.com/bigquery/docs/storage_overview](https://cloud.google.com/bigquery/docs/storage_overview) | Capacitor columnar blocks, RLE/dictionary encoding, and column pruning |
| **SciPy Optimize (approx_fprime)** | [https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.approx_fprime.html](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.approx_fprime.html) | Finite-difference numerical gradient estimation |
| **SciPy Stats** | [https://docs.scipy.org/doc/scipy/reference/stats.html](https://docs.scipy.org/doc/scipy/reference/stats.html) | Continuous and discrete distributions, bootstrap, and hypothesis tests |
| **SciPy Special Functions** | [https://docs.scipy.org/doc/scipy/reference/special.html](https://docs.scipy.org/doc/scipy/reference/special.html) | Numerically stable `logsumexp`, `softmax`, and `log_expit` |
| **Scikit-Learn Decompositions** | [https://scikit-learn.org/stable/modules/decomposition.html](https://scikit-learn.org/stable/modules/decomposition.html) | Matrix factorizations, PCA, and truncated SVD |
| **Scikit-Learn Model Evaluation** | [https://scikit-learn.org/stable/modules/model_evaluation.html](https://scikit-learn.org/stable/modules/model_evaluation.html) | Cross-validation, scoring metrics, and statistical validation |
| **PyTorch Autograd Mechanics** | [https://pytorch.org/docs/stable/notes/autograd.html](https://pytorch.org/docs/stable/notes/autograd.html) | Computational graph construction and reverse-mode VJPs |
| **PyTorch AMP (Mixed Precision)** | [https://pytorch.org/docs/stable/amp.html](https://pytorch.org/docs/stable/amp.html) | Automatic mixed precision, `torch.cuda.amp.GradScaler`, and FP16/BF16 mechanics |
| **Python Floating-Point Guide** | [https://docs.python.org/3/tutorial/floatingpoint.html](https://docs.python.org/3/tutorial/floatingpoint.html) | IEEE 754 floating-point limitations and rounding issues |
| **Apache Spark Locality-Sensitive Hashing (LSH)** | [https://spark.apache.org/docs/latest/ml-features.html#locality-sensitive-hashing](https://spark.apache.org/docs/latest/ml-features.html#locality-sensitive-hashing) | `MinHashLSH`, `BucketedRandomProjectionLSH`, and OR-amplification across hash tables |
| **PySpark FeatureHasher** | [https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.FeatureHasher.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.feature.FeatureHasher.html) | MurmurHash3 high-cardinality feature hashing and `numFeatures` sizing |
| **PySpark DataFrame.approxQuantile** | [https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.approxQuantile.html](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.approxQuantile.html) | Greenwald–Khanna distributed quantile summaries and deterministic `relativeError` rank bounds |
| **Apache Spark SQL Adaptive Query Execution (AQE)** | [https://spark.apache.org/docs/latest/sql-performance-tuning.html#adaptive-query-execution](https://spark.apache.org/docs/latest/sql-performance-tuning.html#adaptive-query-execution) | Runtime post-shuffle partition coalescing, `parallelismFirst`, and `optimizeSkewedJoin` splitting |
| **Mining of Massive Datasets (Ch. 3)** | [http://www.mmds.org/](http://www.mmds.org/) | Leskovec, Rajaraman & Ullman — shingling, MinHash signatures, and locality-sensitive hashing |

---

## Source Attribution & Grounding

- **Tier 1 (Primary Authority — NotebookLM & Authoritative Workspace Sources):** Grounded in NotebookLM `BigQuery Docs — P5: Core User Guides: Ingestion, Storage, Governance & Performance (Part 1/2)` (`8cba0931-7d32-44cc-860f-b097c9749084` — Capacitor columnar storage, RLE/dictionary pushdown, and vectorized vs. Volcano execution) and `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02` — `bigframes.pandas` SQL pushdown vs. `@remote_function`), plus the mathematical foundations across [`learning/01-exploratory-data-analysis/`](../01-exploratory-data-analysis/), [`learning/02-supervised-learning/`](../02-supervised-learning/), [`learning/04-gradient-descent/`](../04-gradient-descent/), [`learning/05-deep-learning/`](../05-deep-learning/), [`learning/06-attention-and-transformers/`](../06-attention-and-transformers/), [`learning/08-embeddings/`](../08-embeddings/), [`learning/09-reinforcement-learning/`](../09-reinforcement-learning/), [`learning/14-evaluation-and-llm-as-judge/`](../14-evaluation-and-llm-as-judge/), [`learning/15-fine-tuning-and-post-training/`](../15-fine-tuning-and-post-training/), and [`learning/17-inference-optimization-and-serving/`](../17-inference-optimization-and-serving/).
- **Tier 2 (Official Library Specifications):** Verified against NumPy 2.x, Apache Arrow, Polars 2.x, SciPy 1.14+, PyTorch 2.x, Scikit-Learn 1.9+, and IEEE 754-2019 specifications.
- **Tier 3 (Mathematical & Systems Pre-Training):** Classical linear algebra (Strang, Golub & Van Loan), information theory (Cover & Thomas), non-parametric bootstrap (Efron & Tibshirani), FDR control (Benjamini & Hochberg), and query execution engines (Graefe 1994 Volcano; Boncz et al. 2005 MonetDB/X100) verified against numerical unit tests.
