# Lesson 01.2 — Catalyst Query Optimizer, Tungsten Memory Layout & Distributed Linear Algebra (`pyspark.ml.linalg`)

> **Lesson Metadata:** **Module 01 (`01_spark_connect_and_pipelines`)** · **Estimated Time:** 50 minutes · **Level:** Intermediate / Advanced Cloud AI Engineering · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.1.2` over gRPC Spark Connect) · **Est. Cloud Cost:** `\$0.05 – \$0.12` per shared 1-hour session (`ttl="3600s"`)

## 💡 Why This Matters

Distributed machine learning pipelines spend 60%–85% of their wall-clock execution time moving feature vectors through memory hierarchies, serializing arrays between execution engines, and computing inner products across partitions. When engineers treat `pyspark.ml.linalg` vectors as opaque Python objects—or worse, manipulate them via custom Python `@udf` functions—they trigger three severe performance and memory traps:
1. **Sparse/Dense Memory Crossover Explosion:** Choosing `SparseVector` for moderately dense features ($\text{nnz}/d > 0.667$, or 66.7%) consumes up to $1.5\times$ more memory than `DenseVector`, whereas choosing `DenseVector` for high-cardinality one-hot or hashed features ($d = 2^{18}, \text{nnz} = 12$) inflates RAM consumption by $>18{,}000\times$.
2. **Python UDF Serialization & Tungsten Escape:** Passing a `VectorUDT` column into a standard Python `@udf` forces Tungsten to unpack off-heap `UnsafeRow` binary buffers into JVM heap objects, pickle them over a socket to a Python worker process (`BatchEvalPython`), and re-serialize them back—destroying **Whole-Stage Code Generation**.
3. **Matrix Broadcast & Layout Mismatches:** Failing to distinguish column-major `DenseMatrix` and Compressed Sparse Column (`SparseMatrix` CSC) layouts breaks local projection operators (`ElementwiseProduct`, Gramian matrix updates, and custom BLAS steps).

In this lesson, you will master the exact byte-level layouts of all 8 `pyspark.ml.linalg` classes (`Vector`, `DenseVector`, `SparseVector`, `Vectors`, `Matrix`, `DenseMatrix`, `SparseMatrix`, `Matrices`), derive the exact $2/3$ density crossover theorem, and use Catalyst-native `array_to_vector` and `vector_to_array` functions on **Google Cloud Managed Service for Apache Spark**.

## 🎯 Learning Objectives

By completing this lesson, you will be able to:
1. Trace how the **Catalyst 4-Phase Optimizer** (Analysis -> Logical Optimization -> Physical Planning -> Whole-Stage CodeGen) and **Tungsten `UnsafeRow`** binary memory format represent `VectorUDT` columns.
2. Derive and compute the exact memory byte crossover between `DenseVector` and `SparseVector` as a function of dimension $d$ and non-zero count $\text{nnz}$.
3. Construct and manipulate column-major `DenseMatrix` and Compressed Sparse Column (`SparseMatrix`) instances using `Matrices.dense` and `Matrices.sparse`.
4. Convert native Spark SQL `ARRAY<DOUBLE>` columns to and from `pyspark.ml.linalg.Vector` columns entirely inside the JVM/C++ engine using `array_to_vector` and `vector_to_array`.
5. Diagnose and eliminate the `BatchEvalPython` UDF bottleneck on `VectorUDT` columns in **Stage 5 ("💥 Break-It at Scale")**.

## 🧠 Intuition First

### Sparse vs. Dense Vectors (`Vector.compressed` Two-Thirds Rule)

- **What it does:** Compares the memory cost of storing `(index, value)` pairs for non-zero entries against storing a contiguous `float64` slot for every feature dimension, picking whichever representation is smaller on each row.
- **Why you care:** Each active sparse entry costs `12` bytes (`4 B` `int32` index + `8 B` `float64` value) versus `8` bytes per dense slot, so `SparseVector` saves massive memory on one-hot or hashed features below two-thirds non-zero and wastes up to `1.5x` RAM when density exceeds two-thirds.
- **Knob to turn:** Let `VectorAssembler` invoke Spark's `Vector.compressed` per row automatically instead of forcing `Vectors.dense(...)` on sparse encodings, and use Catalyst-native `array_to_vector` / `vector_to_array` rather than Python `@udf` wrappers so execution stays inside Tungsten Whole-Stage CodeGen (`*(1) Project`).
- **Formula:**
  $$12 \cdot \text{nnz} + 28 < 8d + 12 \iff \text{nnz} < \frac{2d - 4}{3} \approx \frac{2}{3}d$$
- **Python intuition:**
  ```python
  # Spark 4.2 Vector.compressed JVM footprint rule (includes object + array headers):
  sparse_bytes = 12 * nnz + 28 < 8 * dim + 12
  # Raw array payload bytes printed by compute_vector_payload_bytes in 01.2/demo.py:55:
  payload_dense_b, payload_sparse_b = 8 * dim, 12 * nnz + 4
  ```
- **Worked example:** At `dim = 1024` and `nnz = 64` (`6.25%` non-zero), full JVM `Vector.compressed` compares `12 * 64 + 28 = 796 B` sparse against `8 * 1024 + 12 = 8,204 B` dense (`10.3x` smaller). Note that `compute_vector_payload_bytes` in `01.2/demo.py:55` prints **payload-only** array bytes (`772 B` sparse payload vs. `8,192 B` dense payload, omitting the `24 B` / `12 B` JVM object headers); both `12 * nnz + 28 < 8 * d + 12` and the payload-only count yield the same two-thirds sparsity rule.
- **Go deeper:** [Vectors, matrices, and shapes (`00/01`)](../../../../learning/00-math-for-ai/01_vectors_matrices_and_shapes.ipynb) · [Hashing and similarity sketches (`00/08`)](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) · [Vectorized vs. row-based processing (`00/07`)](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [From one-hot to dense vectors (`08/01`)](../../../../learning/08-embeddings/01_from_one_hot_to_dense_vectors.ipynb)

### Column-Major `DenseMatrix` & CSC `SparseMatrix` Layouts

- **What it does:** Stores local projection and covariance matrices in BLAS-native column-major order (`DenseMatrix`) or Compressed Sparse Column pointers (`SparseMatrix` CSC).
- **Why you care:** Flattening a NumPy row-major array (`order="C"`) directly into `Matrices.dense(m, n, values)` silently transposes off-diagonal weights unless `isTransposed=True` or Fortran column-major flattening (`order="F"`) is used.
- **Knob to turn:** Pass `isTransposed=True` when wrapping C-contiguous NumPy arrays without copying, or flatten column-first via `arr.ravel(order="F")`; use `Matrices.sparse` CSC whenever non-zero matrix entries stay well below two-thirds of `m * n`.
- **Python intuition:**
  ```python
  col_major_offset = row_idx + col_idx * num_rows  # default isTransposed=False
  csc_payload_bytes = 4 * (num_cols + 1) + 12 * nnz
  ```
- **Go deeper:** [Vectors, matrices, and shapes (`00/01`)](../../../../learning/00-math-for-ai/01_vectors_matrices_and_shapes.ipynb) · [Linear algebra for embeddings (`00/05`)](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb)

### `pyspark.ml.linalg` Type & Storage Comparison Matrix

| Class / Function | Storage Layout | Memory Footprint (JVM / Payload) | Optimal Workload Regime | Catalyst / Tungsten Integration |
| :--- | :--- | :--- | :--- | :--- |
| **`DenseVector`** | Contiguous `float64[d]` | `8d + 12` B JVM (`8d` B payload) | Continuous tabular & embedding features ($\rho \ge 2/3$) | Backed by `UnsafeArrayData` inside `VectorUDT` `UnsafeRow` |
| **`SparseVector`** | `(size: int32, indices: int32[nnz], values: float64[nnz])` | `12·nnz + 28` B JVM (`12·nnz + 4` B payload) | One-Hot, `FeatureHasher`, TF-IDF, n-grams ($\rho < 2/3$) | Sorted indices allow $O(\text{nnz})$ sparse dot products |
| **`DenseMatrix`** | Column-major `float64[m * n]` (BLAS-native) | `8mn` B payload | PCA loadings, GLM covariance, dense linear projections | Directly compatible with netlib-java / native BLAS `dgemm` |
| **`SparseMatrix`** | Compressed Sparse Column (`colPtrs`, `rowIndices`, `values`) | `12·nnz + 4(n + 1)` B payload | Graph adjacency projections, sparse random projections | $O(\text{nnz})$ matrix-vector multiply $\mathbf{A}\mathbf{x}$ |
| **`array_to_vector`** | Native Catalyst expression (`ARRAY<DOUBLE>` -> `VectorUDT`) | Zero Python copy | Converting SQL/Iceberg arrays into ML `features` column | Runs inside `*(1) Project` Whole-Stage CodeGen |
| **`vector_to_array`** | Native Catalyst expression (`VectorUDT` -> `ARRAY<DOUBLE>`) | Zero Python copy | Extracting probabilities or feature slices back to SQL/Iceberg | Eliminates `BatchEvalPython` Python UDF barrier |

## 🏗️ Distributed Execution & Architecture

The diagram below contrasts the Catalyst/Tungsten Whole-Stage CodeGen path (`array_to_vector` / `vector_to_array`) against the Python UDF serialization anti-pattern:

```mermaid
flowchart LR
    subgraph IcebergScan["BigLake Iceberg REST Scan"]
        P["project_lakehouse.silver.penguins_curated<br/>(Columnar Parquet -> UnsafeRow)"]
    end

    subgraph FastPath["Catalyst + Tungsten Fast Path (Zero Python Worker Copy)"]
        A2V["array_to_vector(array(cols))<br/>(*(1) Project in JVM / Native Engine)"]
        V2A["vector_to_array(features)[0]<br/>(Direct UnsafeRow Array Slice)"]
    end

    subgraph SlowPath["Stage 5 Anti-Pattern: Python @udf on VectorUDT"]
        Ser["Unpack UnsafeRow -> Pickle VectorUDT<br/>(JVM-to-Python Socket Copy)"]
        Py["BatchEvalPython Worker<br/>(Deserialize DenseVector -> float(v[0]))"]
        Des["Pickle Result -> Re-pack UnsafeRow"]
    end

    P --> A2V --> V2A
    P -. "Anti-Pattern (Avoid!)" .-> Ser --> Py --> Des
```

## 🛠️ Google Cloud Managed Spark & Open Lakehouse Implementation

On Managed Spark `3.0` (`get_spark_session`), we combine `pyspark.ml.linalg` and `pyspark.ml.functions` directly over BigLake Iceberg tables:

```python
from pyspark.ml.functions import array_to_vector, vector_to_array
from pyspark.ml.linalg import (
    DenseMatrix,
    DenseVector,
    Matrices,
    Matrix,
    SparseMatrix,
    SparseVector,
    Vector,
    Vectors,
)
from pyspark.sql import functions as F

# 1. Exact byte crossover calculation & local linalg verification
dv: DenseVector = Vectors.dense([40.3, 18.0, 195.0, 3250.0])
sv: SparseVector = Vectors.sparse(100, [1, 42, 99], [40.3, 195.0, 3250.0])
dm: DenseMatrix = Matrices.dense(2, 2, [1.0, 0.0, 0.0, 1.0])
sm: SparseMatrix = Matrices.sparse(3, 3, [0, 1, 2, 3], [0, 1, 2], [1.0, 2.0, 3.0])

# 2. Zero-copy Catalyst conversion on remote Managed Spark 3.0 executors
penguins_vec_df = (
    spark.read.format("iceberg")
    .load("`project_lakehouse`.silver.penguins_curated")
    .dropna(subset=["culmen_length_mm", "culmen_depth_mm", "flipper_length_mm", "body_mass_g"])
    .withColumn(
        "feature_array",
        F.array(
            F.col("culmen_length_mm").cast("double"),
            F.col("culmen_depth_mm").cast("double"),
            F.col("flipper_length_mm").cast("double"),
            F.col("body_mass_g").cast("double"),
        ),
    )
    .withColumn("features", array_to_vector(F.col("feature_array")))
    .withColumn("restored_array", vector_to_array(F.col("features")))
    .withColumn("l2_norm_sq", F.expr("aggregate(restored_array, 0.0D, (acc, x) -> acc + x * x)"))
)
```

## 💥 Stage 5: Break-It at Scale — Python UDF Serialization vs. `vector_to_array`

### The Failure Mode
Engineers frequently write a Python `@F.udf(returnType=DoubleType())` to extract the positive-class probability `float(prob_vec[1])` from a `LogisticRegression` `probability` column (`VectorUDT`).
- **Physical Plan Symptom:** Calling `df._explain_string()` reveals a `BatchEvalPython` (or `ArrowEvalPython`) operator that breaks Whole-Stage Code Generation (`*(1)`), spawns external Python worker processes on every executor, and serializes every row across the JVM/Python boundary.
- **Production Remediation:** Always convert `VectorUDT` columns with `from pyspark.ml.functions import vector_to_array`:
  ```python
  df_fast = df.withColumn("first_feature", vector_to_array(F.col("features"))[0])
  ```
  Inspecting `df_fast._explain_string()` confirms a pure `*(1) Project` operator with zero `BatchEvalPython` stage barriers.

## 📂 Lesson Files & Execution Runbook

| File | Role | How to Run |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | 5-badge 8-stage interactive cloud notebook with sanitized live GCP outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio or run locally |
| [`demo.py`](./demo.py) | Headless CLI execution of `DenseVector`/`SparseVector` crossover, `Matrices`, and `array_to_vector` / `vector_to_array` plan analysis | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.2_catalyst_tungsten_and_distributed_linalg/demo.py` |
| [`exercise.py`](./exercise.py) | Learner exercise stub (`status == "EXERCISE_STUB"`) for sparse crossover and native vector-array projection | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.2_catalyst_tungsten_and_distributed_linalg/exercise.py` |
| [`solution.py`](./solution.py) | Complete reference solution verifying byte crossover math and `vector_to_array` Catalyst execution | `uv run --directory workshops/apache-spark-ml python 01_spark_connect_and_pipelines/01.2_catalyst_tungsten_and_distributed_linalg/solution.py` |

## Official Apache Spark ML Documentation References

The table below covers all **9** official Apache Spark ML Linear Algebra (`ml-linalg-guide.html` and `pyspark.ml.linalg.*`) documentation references assigned to Lesson `01.2`:

| # | Symbol / Guide | Official Apache Spark Documentation URL | Primary Purpose |
| :- | :--- | :--- | :--- |
| 1 | **MLlib Linear Algebra Guide** | `https://spark.apache.org/docs/latest/ml-linalg-guide.html` | Distributed & local linear algebra concepts in Spark ML |
| 2 | **`pyspark.ml.linalg.DenseMatrix`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.linalg.DenseMatrix.html` | Column-major dense matrix ($8mn$ bytes payload) |
| 3 | **`pyspark.ml.linalg.DenseVector`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.linalg.DenseVector.html` | Contiguous `float64` feature vector ($8d$ bytes payload) |
| 4 | **`pyspark.ml.linalg.Matrices`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.linalg.Matrices.html` | Factory methods `Matrices.dense` and `Matrices.sparse` |
| 5 | **`pyspark.ml.linalg.Matrix`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.linalg.Matrix.html` | Abstract base class for local matrices in `pyspark.ml` |
| 6 | **`pyspark.ml.linalg.SparseMatrix`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.linalg.SparseMatrix.html` | Compressed Sparse Column (CSC) matrix layout |
| 7 | **`pyspark.ml.linalg.SparseVector`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.linalg.SparseVector.html` | Indexed non-zero vector ($12 \cdot \text{nnz} + 4$ bytes payload) |
| 8 | **`pyspark.ml.linalg.Vector`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.linalg.Vector.html` | Abstract base class for `DenseVector` and `SparseVector` |
| 9 | **`pyspark.ml.linalg.Vectors`** | `https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.linalg.Vectors.html` | Factory methods `Vectors.dense`, `Vectors.sparse`, `Vectors.norm`, `Vectors.squared_distance` |

---
**Navigation:** [⬅️ Previous: Lesson 01.1 — Spark Connect & Serverless Architecture](../01.1_spark_connect_and_serverless_architecture/README.md) · [Back to Module 01 Overview](../README.md) · [Next: Lesson 01.3 — Distributed Statistical Testing & Single-Pass EDA ➡️](../01.3_distributed_statistical_testing_and_eda/README.md)
