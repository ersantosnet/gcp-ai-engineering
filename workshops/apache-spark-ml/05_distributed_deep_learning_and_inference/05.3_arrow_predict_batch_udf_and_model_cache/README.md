# Lesson 05.3 — Zero-Copy Apache Arrow `predict_batch_udf`, Executor `ModelCache`, and `ImageSchema` Vision Tensor Scoring

> **Module**: [`05_distributed_deep_learning_and_inference`](../README.md) · **Runtime**: Dataproc Serverless for Apache Spark (`2.3-ml` / `1.3-ml` with L4 GPU or CPU Vectorized Arrow Workers) · **Track**: PySpark 4.x `pyspark.ml.functions.predict_batch_udf`, `pyspark.ml.model_cache.ModelCache`, and `pyspark.ml.image.ImageSchema`

---

## 1. Learning Objectives

By the end of this lesson, you will be able to:

1. **Eliminate Per-Batch Model Weight Reload Thrashing** by combining `spark.python.worker.reuse=true` with `pyspark.ml.model_cache.ModelCache` (`ModelCache.get(UUID)` / `ModelCache.add(UUID, predict_fn)`), reducing worker weight initialization complexity from $\mathcal{O}(N_{\text{batches}})$ to $\mathcal{O}(1)$ per persistent Python worker process.
2. **Enforce the Keyword-Only `predict_batch_udf` Contract** (`predict_batch_udf(make_predict_fn, return_type=FloatType(), batch_size=1024, input_tensor_shapes=[[8]])`), avoiding the `TypeError` triggered when `return_type` or `batch_size` is passed positionally.
3. **Score Structured Tabular & Vision Tensor Columns with Zero-Copy Apache Arrow** by slicing contiguous `pyarrow.RecordBatch` buffers directly into `numpy.ndarray` batches (`(B, 8)` tabular features or `(B, H, W, C)` vision tensors) without row-by-row Python pickling.
4. **Inspect and Transform `ImageSchema` / `_ImageSchema` Struct Columns** (`origin`, `height`, `width`, `nChannels`, `mode`, `data`) into contiguous NumPy arrays for high-throughput batch inference.

---

## 2. The Distributed Inference Bottleneck: Why Naive Pandas UDFs Thrash GPU & CPU Workers

When data engineers deploy a trained PyTorch, ONNX, or XGBoost deep learning checkpoint (`250 MB` to `4 GB` of weights) inside a standard `@pandas_udf`, three severe performance failures occur if executor caching and batch tensor slicing are not configured:

| Failure Mode | Naive `@pandas_udf` Without `ModelCache` | `predict_batch_udf` + `ModelCache` + `spark.python.worker.reuse=true` |
| :--- | :--- | :--- |
| **Weight Deserialization Frequency** | Reloads weights on **every Arrow batch** ($\mathcal{O}(N_{\text{batches}})$ disk/GCS reads) if loaded inside the batch loop | Loads once per Python daemon process ($\mathcal{O}(1)$ via `ModelCache.get(MODEL_UUID)` / `ModelCache.add(MODEL_UUID, predict_fn)`) |
| **Python Worker Process Lifetime** | If `spark.python.worker.reuse=false`, each task forks and kills a fresh Python process, destroying in-memory caches | `spark.python.worker.reuse=true` keeps the Python worker alive across tasks on the executor |
| **Tensor Construction Overhead** | Manually converts nested `pd.Series` of Python lists (`object` dtype) into 2D/4D `np.ndarray` per batch | Automatically reshapes Arrow fixed-length arrays using `input_tensor_shapes=[[8]]` or `[[3, 32, 32]]` into contiguous `np.ndarray` slices of size `batch_size=1024` |

---

## 🧠 Intuition First

### Zero-Copy Arrow Batching & Executor `ModelCache` Amortization
- **What it does:** Loads model weights once per persistent Python worker via `ModelCache` (alongside a pre-shipped `venv-pack` archive) and slices contiguous Apache Arrow record batches directly into NumPy tensors via `predict_batch_udf`.
- **Why you care:** Reloading a `420 ms` checkpoint on every `4.45 ms` Arrow batch wastes `98.95%` of worker wall time on disk/GCS deserialization, and setting `spark.python.worker.reuse=false` silently wipes in-memory caches by respawning Python on every task.
- **Knob to turn:** `predict_batch_udf(make_cached_predict_fn, return_type=FloatType(), batch_size=1024, input_tensor_shapes=[[8]])` paired with `spark.python.worker.reuse="true"` and `spark.sql.execution.arrow.maxRecordsPerBatch="1024"`. Watch two PySpark 4.x traps: `return_type` and `batch_size` are **keyword-only** (`TypeError` if passed positionally), and `ImageSchema` stores `CV_8UC3 = 16` pixels in OpenCV **BGR** byte order (`(H, W, C)`), which RGB vision models must reverse (`img[..., ::-1]`).
- **Formula:**
  $$T_{\text{cached}}(N_b) = T_{\text{load}} + N_b \cdot T_{\text{batch}} \quad \text{vs.} \quad T_{\text{uncached}}(N_b) = N_b \cdot \left(T_{\text{load}} + T_{\text{batch}}\right)$$
- **Python intuition:**
  ```python
  uncached_ms = n_batches * (load_ms + batch_ms)  # O(N_b) reloads without ModelCache
  cached_ms = load_ms + n_batches * batch_ms      # O(1) singleton load per worker
  speedup = uncached_ms / cached_ms
  ```
- **Worked example:** With checkpoint load $T_{\text{load}} = 420.0\text{ ms}$ and batch forward time $T_{\text{batch}} = 4.45\text{ ms}$ (`0.35 ms` Arrow zero-copy slice + `1,024` rows at `0.004 ms/row`):

| Worker Workload (`batch_size = 1,024`) | Uncached Reload (`N_b` loads) | `ModelCache` + `worker.reuse=true` (`1` load) | End-to-End Speedup |
| :--- | :---: | :---: | :---: |
| **`20` batches (`20,480` rows in `demo.py`)** | `8,489.00 ms` | **`509.00 ms`** | **`16.68x`** |
| **`50` batches (`51,200` rows)** | `21,222.50 ms` | **`642.50 ms`** | **`33.03x`** |

- **Go deeper:** [Vectorized vs. row-based processing (`00/07`)](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md#numerics-and-systems) · [Batching and KV-cache management (`17/03`)](../../../../learning/17-inference-optimization-and-serving/03_batching_and_kv_cache_management.ipynb) · [Serving economics simulator (`17/06`)](../../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb) · [Images as tokens (`20/01`)](../../../../learning/20-multimodal-ai/01_images_as_tokens.ipynb) · [Folder 17 README](../../../../learning/17-inference-optimization-and-serving/README.md)

---

## 4. Architecture Diagram — Zero-Copy Arrow `predict_batch_udf` & `ModelCache`

```mermaid
flowchart LR
    subgraph JVM["Spark Executor JVM"]
        ICE["BigLake Iceberg / ImageSchema Table<br/>features: array&lt;float&gt; (len=8)<br/>image: struct&lt;origin,height,width,nChannels,mode,data&gt;"]
        ARR["Off-Heap Arrow RecordBatch<br/>spark.sql.execution.arrow.maxRecordsPerBatch=1024"]
        ICE --> ARR
    end

    subgraph PyWorker["Persistent Python Worker (spark.python.worker.reuse=true)"]
        MC["ModelCache Singleton Dictionary<br/>Key: UUID('05300000-0000-4000-8000-000000000053')<br/>Value: Compiled predict_fn (Loaded O(1) Once)"]
        UDF["predict_batch_udf(<br/>  make_cached_predict_fn,<br/>  return_type=FloatType(),<br/>  batch_size=1024,<br/>  input_tensor_shapes=[[8]]<br/>)"]
        NP["Zero-Copy NumPy Tensor Slice<br/>inputs.shape == (B, 8) float32"]
        OUT["Prediction Vector<br/>preds.shape == (B,) float32"]
        MC -.->|"Cache Hit on Batch 2..N"| UDF
        UDF --> NP --> OUT
    end

    ARR ==>|"Unix Socket Zero-Copy IPC"| UDF
    OUT ==>|"Arrow FloatType Vector"| JVM
```

---

## 5. PySpark 4.x `predict_batch_udf`, `ModelCache`, and `ImageSchema` Contracts

### 5.1 Keyword-Only `predict_batch_udf` Signature

In PySpark 4.x (`pyspark.ml.functions.predict_batch_udf`), `make_predict_fn` is the only positional argument; **`return_type` and `batch_size` are strictly keyword-only** (`*`):

```python
def predict_batch_udf(
    make_predict_fn: Callable[[], Callable[..., np.ndarray]],
    *,
    return_type: DataType,
    batch_size: int,
    input_tensor_shapes: list[list[int] | None] | dict[int, list[int]] | None = None,
) -> UserDefinedFunction: ...
```

Passing `predict_batch_udf(make_predict_fn, FloatType(), 1024)` positionally immediately raises:
`TypeError: predict_batch_udf() takes 1 positional argument but 3 were given`.

### 5.2 Executor Singleton Caching with `pyspark.ml.model_cache.ModelCache`

`ModelCache` (`from pyspark.ml.model_cache import ModelCache`) maintains a process-global dictionary keyed by `uuid.UUID`:
- `ModelCache.get(uuid: UUID) -> Optional[Callable]`: Returns the cached `predict_fn` if already initialized in this Python worker process, or `None` on cold start.
- `ModelCache.add(uuid: UUID, predict_fn: Callable) -> None`: Stores `predict_fn` in the process-level cache under `uuid`.

```python
from uuid import UUID
import numpy as np
from pyspark.ml.functions import predict_batch_udf
from pyspark.ml.model_cache import ModelCache
from pyspark.sql.types import FloatType

MODEL_UUID = UUID("05300000-0000-4000-8000-000000000053")

def make_cached_predict_fn():
    predict_fn = ModelCache.get(MODEL_UUID)
    if predict_fn is None:
        weights = np.array([0.35, -0.22, 0.48, 0.19, -0.31, 0.27, 0.41, -0.15], dtype=np.float32)
        bias = np.float32(0.12)

        def _predict(inputs: np.ndarray) -> np.ndarray:
            x = np.asarray(inputs, dtype=np.float32)
            logits = x @ weights + bias
            return (1.0 / (1.0 + np.exp(-logits))).astype(np.float32)

        predict_fn = _predict
        ModelCache.add(MODEL_UUID, predict_fn)
    return predict_fn

scoring_udf = predict_batch_udf(
    make_cached_predict_fn,
    return_type=FloatType(),
    batch_size=1024,
    input_tensor_shapes=[[8]],
)
```

### 5.3 Vision Tensor Ingestion with `ImageSchema` & `_ImageSchema`

PySpark's `pyspark.ml.image.ImageSchema` (backed by `pyspark.ml.image._ImageSchema`) standardizes binary image columns as a 6-field `StructType` (`ImageSchema.columnSchema`):

| Field Name (`ImageSchema.imageFields`) | Spark SQL Type | Semantics |
| :--- | :--- | :--- |
| **`origin`** | `StringType` | Source URI (`gs://.../frame_001.png`) |
| **`height`** | `IntegerType` | Image height in pixels ($H$) |
| **`width`** | `IntegerType` | Image width in pixels ($W$) |
| **`nChannels`** | `IntegerType` | Channel count ($C \in \lbrace 1, 3, 4 \rbrace$) |
| **`mode`** | `IntegerType` | OpenCV-compatible channel layout (`CV_8UC3 = 16`, BGR byte order) |
| **`data`** | `BinaryType` | Contiguous uncompressed pixel bytes ($H \times W \times C$) |

When feeding `ImageSchema` columns into `predict_batch_udf`, extract the raw `image.data` bytes or reshape via `ImageSchema.toNDArray` into `(H, W, C)` tensors with `input_tensor_shapes=[[height, width, nChannels]]`.

---

## 6. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 8-stage notebook with executed outputs (`idx >= 2`), `predict_batch_udf`, `ModelCache` $\mathcal{O}(1)$ load verification, `ImageSchema` inspection, Stage 5 Break-It, and latency chart | Open in Colab / Vertex AI Workbench / BigQuery Studio |
| [`demo.py`](./demo.py) | Standalone cloud-first CLI demo (`--dry-run` / `SPARK_ML_DRY_RUN=1` compatible) | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.3_arrow_predict_batch_udf_and_model_cache/demo.py --dry-run` |
| [`exercise.py`](./exercise.py) | Guided coding exercise stub (`NotImplementedError` checkpoints) | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.3_arrow_predict_batch_udf_and_model_cache/exercise.py` |
| [`solution.py`](./solution.py) | Complete reference solution for the Lesson 05.3 exercise | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.3_arrow_predict_batch_udf_and_model_cache/solution.py --dry-run` |

---

## 7. Official Apache Spark ML Documentation References

| Topic | Official Apache Spark Documentation URL |
| :--- | :--- |
| **Advanced Spark ML & Deep Learning Guide (`ml-advanced.html`)** | [https://spark.apache.org/docs/latest/ml-advanced.html](https://spark.apache.org/docs/latest/ml-advanced.html) |
| **`pyspark.ml.functions.predict_batch_udf` API Reference** | [https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.functions.predict_batch_udf.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.functions.predict_batch_udf.html) |
| **`pyspark.ml.image.ImageSchema` API Reference** | [https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.image.ImageSchema.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.image.ImageSchema.html) |
| **`pyspark.ml.image._ImageSchema` Internal Schema Reference** | [https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.image._ImageSchema.html](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.image._ImageSchema.html) |

### Companion Repository References
- **Module 05 Overview**: [`../README.md`](../README.md)
- **Lecture 05**: [`../../lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md`](../../lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md)
- **Architecture 05**: [`../../architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md`](../../architectures/05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md)
- **Cheatsheet 04**: [`../../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md`](../../cheatsheets/04_gpu_xgboost_torchdistributor_and_deepspeed_guide.md)
