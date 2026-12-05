# Cheatsheet 05: BigQuery DataFrames (`bigframes==2.54.0`), `bbq` & Multimodal Reference

> **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 06](../architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) | [References](../references/README.md)

## 1. Session Configuration & Empirically Verified Imports (`bigframes==2.54.0`)

BigFrames compiles familiar Pandas and Scikit-Learn expressions into lazy BigQuery SQL plans executed inside BigQuery slots — keeping petabyte datasets in the warehouse until you explicitly materialize a small summary.

> [!IMPORTANT]
> **Verified `bigframes==2.54.0` Import Lock:** Import `BigQueryOptions` from top-level **`bigframes`** (`from bigframes import BigQueryOptions`), **NOT** `bigframes.pandas.BigQueryOptions` (which does not exist in `2.54.0`).

```python
import bigframes
from bigframes import BigQueryOptions
import bigframes.pandas as bpd
import bigframes.bigquery as bbq

bpd.close_session()
session_opts = BigQueryOptions(
    project="my-project-id",
    location="US",
    ordering_mode="partial",
)
bpd.options.bigquery.project = session_opts.project
bpd.options.bigquery.location = session_opts.location
bpd.options.bigquery.ordering_mode = "partial"
bpd.options.display.repr_mode = "deferred"
```

### BigFrames Performance Golden Rules

| Rule | Recommended API | Anti-Pattern to Avoid | Why It Matters |
| :--- | :--- | :--- | :--- |
| **Partial Ordering** | `ordering_mode="partial"` | Default `"strict"` ordering on multi-million-row tables | Eliminates unnecessary global `ORDER BY` / `ROW_NUMBER()` shuffles across every transformation. |
| **Deferred Preview** | `repr_mode="deferred"` + `df.peek(5)` | Printing full `DataFrame`s or calling `df.to_pandas()` on raw tables | Prevents accidental full-table scans and client-side OOM crashes on Cloudtop/Colab. |
| **Inspect Compiled SQL** | `df.sql` / `bpd.read_gbq(..., max_results=...)` | Guessing scan cost | Lets you dry-run generated SQL and confirm partition pruning before execution. |
| **Close Sessions Cleanly** | `bpd.close_session()` in `finally:` | Leaving anonymous temp tables open | Releases session-scoped temporary tables deterministically. |
| **NumPy `2.5.3` Upstream Note** | Filter only `bigframes.operations.datetimes` if running pytest under `-W error` | Ignoring warnings in your own code | `bigframes==2.54.0` under `numpy==2.5.3` emits 3 upstream `DeprecationWarning`s on import in `bigframes/operations/datetimes.py:31-33`; keep all user code at `0` warnings. |

## 2. `bigframes.bigquery` (`bbq`) SQL Pushdown & Multimodal APIs

All functions below are empirically verified on installed `bigframes==2.54.0`:

### 2.1 `bbq.obj` (`ObjectRef` Helpers)

| Function | Purpose |
| :--- | :--- |
| `bbq.obj.make_ref(uri_series, authorizer=...)` | Builds a BigQuery `ObjectRef` column from a GCS URI `Series` and regional Cloud resource connection authorizer. |
| `bbq.obj.fetch_metadata(obj_ref_series)` | Populates `details.gcs_metadata` (`content_type`, `size`, `md5_hash`) server-side inside BigQuery. |
| `bbq.obj.get_access_url(obj_ref_series, mode="r")` | Emits `ObjectRefRuntime` signed access URLs for multimodal Gemini and downstream apps. |

### 2.2 `bbq.ai` (Complete Verified Export Surface)

| `bbq.ai` Function | Compiles to BigQuery SQL | Primary Use Case |
| :--- | :--- | :--- |
| `bbq.ai.generate` | `AI.GENERATE` | Structured `output_schema` extraction & multimodal prompts |
| `bbq.ai.generate_bool` / `_int` / `_double` / `_text` / `_table` | `AI.GENERATE_*` | Strongly typed scalar or tabular generation in Python |
| `bbq.ai.if_` | `AI.IF` | Semantic boolean filtering on BigFrames `Series` |
| `bbq.ai.classify` | `AI.CLASSIFY` | Zero-shot multi-class category labeling |
| `bbq.ai.score` | `AI.SCORE` | Rubric-based scalar ranking |
| `bbq.ai.embed` / `bbq.ai.generate_embedding` | `AI.EMBED` / `AI.GENERATE_EMBEDDING` | Text & multimodal vector embeddings |
| `bbq.ai.similarity` | `AI.SIMILARITY` | Zero-index pairwise semantic cosine similarity |
| `bbq.ai.predict` / `bbq.ai.forecast` / `bbq.ai.evaluate` | `AI.PREDICT` / `AI.FORECAST` / `AI.EVALUATE` | Zero-shot `TabFM 1.1` & `TimesFM` invocation from Python |

### 2.3 Historical `BlobAccessor` (`Series.blob`) Migration Note

> [!NOTE]
> In `bigframes==2.54.0`, `Series.blob` (`BlobAccessor`) is **not** exposed as a public attribute on `bpd.Series` (`_BlobAccessor` is internal). Use **`bbq.obj`** (`make_ref`, `fetch_metadata`, `get_access_url`), **`bbq.ai`** (`generate`, `embed`, `classify`), **`bigframes.ml.llm.MultimodalEmbeddingGenerator`**, and direct SQL `AI.PARSE_DOCUMENT` / `AI.CHUNK_DOCUMENT` / `ML.RESIZE_IMAGE` for live multimodal pipelines (`Lesson 06.4`).

## 3. `bigframes.ml` & `bigframes.ml.llm` Patterns (`06.3`, `06.4`)

### 3.1 Scikit-Learn-Style Warehouse Pipelines & Registry Persistence

```python
import bigframes.pandas as bpd
from bigframes.ml.compose import ColumnTransformer
from bigframes.ml.ensemble import XGBClassifier
from bigframes.ml.pipeline import Pipeline
from bigframes.ml.preprocessing import OneHotEncoder, StandardScaler

df = bpd.read_gbq("my-project-id.bq_ai_workshop.telecom_churn_events")
train_df = df[df["split_bucket"] == "TRAIN"]
test_df = df[df["split_bucket"] == "TEST"]

pre = ColumnTransformer([
    ("num", StandardScaler(), ["tenure_months", "monthly_charges"]),
    ("cat", OneHotEncoder(), ["contract_type", "plan_tier"]),
])
pipe = Pipeline([
    ("pre", pre),
    ("clf", XGBClassifier(max_iterations=30)),
])

pipe.fit(train_df[["tenure_months", "monthly_charges", "contract_type", "plan_tier"]], train_df[["churned"]])
metrics = pipe.score(test_df[["tenure_months", "monthly_charges", "contract_type", "plan_tier"]], test_df[["churned"]])
pipe.to_gbq("my-project-id.bq_ai_workshop.demo_bf_telecom_churn", replace=True)

# Reload persisted BQML model back into BigFrames
reloaded = bpd.read_gbq_model("my-project-id.bq_ai_workshop.demo_bf_telecom_churn")
```

### 3.2 Verified `bigframes.ml.llm` Classes (`2.54.0`)

| Class | Purpose | Typical Model Endpoint |
| :--- | :--- | :--- |
| **`GeminiTextGenerator`** | Batch LLM text & multimodal inference via BigQuery remote model | `gemini-3.8-flash` / `gemini-3.5-flash-lite` |
| **`TextEmbeddingGenerator`** | Batch text embedding generation over DataFrames | `text-embedding-005` / `gemini-embedding-2` |
| **`MultimodalEmbeddingGenerator`** | Batch image/video/text embedding over `ObjectRef` columns | `multimodalembedding@001` / `gemini-embedding-2` |

## 4. Custom Python Functions (`@bpd.remote_function` vs. `@bpd.udf`), Visualization & dbt

| Capability | Pattern | Execution Engine |
| :--- | :--- | :--- |
| **BigQuery Python UDF** | `@bpd.udf(dataset="bq_ai_workshop", name="...", packages=[...])` | Managed persistent BigQuery `LANGUAGE python` UDF (no Cloud Run service needed). |
| **Cloud Run Remote Function** | `@bpd.remote_function(dataset="bq_ai_workshop", bigquery_connection="us.bq_ai_conn", packages=[...])` | Deploys/reuses a Cloud Run service when external HTTP/network access or custom native packages are required. |
| **Server-Side Plotting** | `df["col"].plot.hist(bins=20)` / `df.plot.line(...)` | Computes histogram bins and downsampled aggregates inside BigQuery before transferring tiny summary arrays to Matplotlib (`dpi=100`). |
| **dbt Python Models** | `materialized='table'`, `submission_method='bigframes'` | Compiles Python dbt transformations directly into BigQuery SQL using BigFrames sessions. |

## 5. Official Documentation References

- [BigQuery DataFrames Introduction](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction)
- [BigQuery DataFrames Quickstart](https://docs.cloud.google.com/bigquery/docs/dataframes-quickstart)
- [Sessions & I/O](https://docs.cloud.google.com/bigquery/docs/dataframes-sessions-io)
- [Data Manipulation](https://docs.cloud.google.com/bigquery/docs/dataframes-data-manipulation)
- [Performance & Partial Ordering](https://docs.cloud.google.com/bigquery/docs/dataframes-performance)
- [Custom Python Functions (`@udf` & `@remote_function`)](https://docs.cloud.google.com/bigquery/docs/dataframes-custom-python-functions)
- [BigFrames ML & AI (`bigframes.ml` / `bigframes.ml.llm`)](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai)
- [BigFrames Visualizations](https://docs.cloud.google.com/bigquery/docs/dataframes-visualizations)
- [BigFrames with dbt](https://docs.cloud.google.com/bigquery/docs/dataframes-dbt)
- [BigQuery DataFrames API Reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes)
