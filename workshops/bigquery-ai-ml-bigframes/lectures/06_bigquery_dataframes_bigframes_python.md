# Lecture 06: BigQuery DataFrames (BigFrames) for Python, ML, and Multimodal Pipelines

**Module Alignment:** [`06_bigquery_dataframes_bigframes`](../06_bigquery_dataframes_bigframes/) (Lessons `06.1` through `06.4`)
**Industry Vertical:** Telecom Operations and Urban Mobility (`new_york_citibike`, telecom churn events, and cell-tower inspection PDFs/PNGs)
**Runtime Contract:** `bigframes==2.54.0`, `google-cloud-bigquery==3.47.1`, `google-cloud-bigquery-storage==2.44.0`, `from bigframes import BigQueryOptions`, `bbq.obj`, `bbq.ai`, `bigframes.ml.llm`
**Companion Navigation:** [Lectures Hub](./README.md) · [ADR 06](../architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) · [Cheatsheet 05](../cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md) · [Setup Compass](../00_setup_and_bigquery_ai_compass.ipynb)

## Engineering Problem

Telecom network engineers and urban mobility analysts prototype in Python (`pandas` and `scikit-learn`) over tens of millions of CitiBike trips (`new_york_citibike`), cell-tower churn telemetry, and field-inspection photos. Moving those notebooks to warehouse scale fails in four predictable ways:

1. **Client Kernel OOM on `.to_pandas()`:** Pulling an 80 GB clickstream or mobility table into a 16 GB Colab or Workbench VM crashes the Python kernel immediately, even when the downstream chart only needs a 12-row monthly summary.
2. **Hidden Total-Ordering Sort Tax:** Naive BigFrames sessions left in `ordering_mode="strict"` inject expensive global `ROW_NUMBER()` ordering columns into generated SQL so DataFrames mimic pandas positional row indices—multiplying BigQuery slot time across filters and joins.
3. **SDK Version Drift in `bigframes==2.54.0`:** Outdated tutorials import `BigQueryOptions` from `bigframes.pandas` (which raises `AttributeError` in `2.54.0`; it lives at `from bigframes import BigQueryOptions`) or reference `bpd.Series.blob` (`_BlobAccessor` is internal rather than exposed on `bpd.Series` in `2.54.0`).
4. **Premature Remote Function Overhead:** Wrapping routine string splits or date math in `@bpd.remote_function` deploys Cloud Run HTTP containers and serializes every batch over the network when built-in `bpd` or `bigframes.bigquery` (`bbq`) pushdowns compile straight into BigQuery slots.

BigQuery DataFrames (`bigframes`) bridges Python ergonomics and warehouse execution by compiling lazy `pandas`, `scikit-learn`, and `bbq.obj`/`bbq.ai` expressions directly into optimized GoogleSQL and BigQuery ML statements.

## Core Mental Model

Think of a `bigframes.pandas.DataFrame` as a **lazy SQL expression graph disguised as a pandas object**. Until you explicitly request small local results (`.peek(10)`, `.head(20).to_pandas()`, or a scalar metric), zero rows leave BigQuery. Every `.filter()`, `.groupby()`, `bbq.ai.classify()`, and `bigframes.ml` `.fit()` call extends an immutable internal expression tree that BigFrames optimizes and submits to BigQuery slots.

```mermaid
flowchart LR
    subgraph PyClient["1. Python Client - bigframes 2.54.0"]
        OPT["from bigframes import BigQueryOptions - ordering_mode=partial"]
        DF["Lazy bpd.DataFrame and bpd.Series Expression Graph"]
        ML["bigframes.ml Pipelines plus GeminiTextGenerator and MultimodalEmbeddingGenerator"]
    end

    subgraph Compiler["2. BigFrames Query Optimizer"]
        PRUNE["Column Pruning, Filter Pushdown, Partial-Order Sort Elimination"]
        SQL["Compiled GoogleSQL, BQML DDL, bbq.obj and bbq.ai Calls"]
    end

    subgraph Warehouse["3. BigQuery and Vertex Execution"]
        SLOTS["BigQuery Slots and Temp Session Tables"]
        STORAGE["BigQuery Storage Read API - Bounded Arrow Stream for .peek(10)"]
        CR["Cloud Run - @bpd.remote_function Only for Custom Python"]
        VTX["Vertex AI - gemini-3.8-flash and multimodalembedding@001"]
    end

    OPT --> DF
    DF --> PRUNE
    ML --> PRUNE
    PRUNE --> SQL
    SQL --> SLOTS
    SLOTS --> STORAGE
    SLOTS --> CR
    SLOTS --> VTX
    STORAGE --> PyClient
```

## Intuition First

Two performance principles explain why `ordering_mode="partial"` and server-side aggregation turn a crashing 10-minute notebook into a 3-second warehouse job.

### Partial Ordering vs. Strict Ordering Sort Cost

- **What it does:** Drops BigFrames' synthetic total row-order key (`ordering_mode="partial"`) unless a query explicitly calls `.sort_values()`, eliminating global sort shuffles across distributed BigQuery workers.
- **Why you care:** Global sorting over $N$ rows requires $O(N \log N)$ comparisons and cross-slot data redistribution, whereas partitioned `WHERE` filtering and `GROUP BY` hash aggregation run in $O(N)$ linear streaming passes.
- **Knob to turn:** Always initialize sessions with `BigQueryOptions(project=..., location="US", ordering_mode="partial")` and set `bpd.options.display.repr_mode = "deferred"` so interactive notebook cells do not fire surprise queries just to print a table preview.
- **Python intuition:**
  ```python
  import math
  n = 10_000_000
  linear_ops = n                          # ~1.0e7 ops (partial mode scan/filter)
  sort_ops = int(n * math.log2(n))        # ~2.3e8 ops (~23x more comparison work)
  ```
- **Go deeper:** [Vectorized vs. row-based processing (`00/07`)](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Distributed aggregation and parallelism (`00/09`)](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

### Pushdown Ratio (Warehouse Compute vs. Client Transfer)

- **What it does:** Quantifies the bytes reduced inside BigQuery before calling `.peek()` or `.to_pandas()` for visualization.
- **Why you care:** Calling `.to_pandas()` on 50 million CitiBike rows transfers gigabytes over the network and crashes client RAM. Computing `df.groupby("start_station_name")["tripduration"].agg(["count", "mean"])` inside BigQuery shrinks `50,000,000` rows down to `~1,500` station summaries (`< 200 KB`), achieving a `> 30,000x` data reduction before Matplotlib renders a single pixel.
- **Python intuition:**
  ```python
  raw_rows, grouped_stations = 50_000_000, 1_500
  reduction_factor = raw_rows / grouped_stations  # 33,333x fewer rows over the wire
  ```
- **Go deeper:** [First look and EDA checklist (`01/01`)](../../../learning/01-exploratory-data-analysis/01_first_look_and_eda_checklist.ipynb) · [Scale on GCP BigQuery EDA (`01/07`)](../../../learning/01-exploratory-data-analysis/07_scale_on_gcp_bigquery_eda.ipynb)

### Worked Example: Inspecting Compiled SQL Before Paying Scan Bytes

Suppose a telecom analyst writes a 3-step churn feature pipeline over `telecom_churn_events` (`12` columns, `250 MB` stored) selecting only `3` columns (`subscriber_id`, `monthly_drop_rate`, `tenure_months`) for active accounts (`status == "ACTIVE"`).

| Execution Choice | Columns Scanned | Global Sort Added? | Client RAM Needed |
| :--- | :---: | :---: | :---: |
| `pd.read_gbq("SELECT * ...")` | `12 / 12` (`250 MB`) | No | `~750 MB` local RAM (`3x` pandas overhead) |
| BigFrames `strict` mode + eager `repr` | `3 / 12` (`~62 MB`) | **Yes** (`ROW_NUMBER()` overhead) | `< 10 MB` |
| BigFrames `partial` mode + `deferred` + `.peek(10)` | `3 / 12` (`~62 MB`) | **No** | **`< 1 MB`** (10-row sample only) |

Inspecting `df.sql` prints the exact generated GoogleSQL before execution, confirming that column pruning (`SELECT subscriber_id, ...`) and filter pushdown (`WHERE status = 'ACTIVE'`) happen inside BigQuery without a synthetic ordering window.

## BigQuery Engine Internals

### Verified `bigframes==2.54.0` Surface and Imports

Empirical verification on `bigframes==2.54.0` locked four exact API surfaces used across Module `06`:

1. **Session & Options (`06.1`):**
   - Import `BigQueryOptions` from top-level `bigframes` (`from bigframes import BigQueryOptions`), NEVER from `bigframes.pandas`.
   - Set `ordering_mode="partial"` and `bpd.options.display.repr_mode = "deferred"`.
   - Use `df.peek(n=10)` for fast zero-sort sampling and `df.sql` to audit generated GoogleSQL.
2. **Vectorized Pushdowns, `bbq`, Remote Functions, Visualizations, and `dbt` (`06.2`):**
   - `bigframes.bigquery as bbq` exposes direct GoogleSQL pushdowns (`bbq.sql_scalar`, array/struct helpers, `bbq.obj`, `bbq.ai`).
   - `@bpd.remote_function(input_types=[...], output_type=..., bigquery_connection=...)` deploys custom Python logic as a BigQuery Remote Function backed by Cloud Run when SQL pushdowns cannot express the computation.
   - BigFrames plotting (`df.plot.hist()`, `df.plot.bar()`) computes bin aggregations server-side inside BigQuery before returning compact histogram counts to Matplotlib (`dpi=100`).
   - **`dbt` Python Models on BigFrames:** Compile BigFrames transformations directly inside `dbt-bigquery` Python model nodes for scheduled CI/CD DAGs.
3. **Scikit-Learn-Compatible `bigframes.ml` & Model Lifecycle (`06.3`):**
   - `bigframes.ml.preprocessing`, `compose.ColumnTransformer`, `pipeline.Pipeline`, `linear_model`, `ensemble.XGBClassifier`, and `cluster.KMeans` compile `.fit()` directly into `CREATE MODEL ... TRANSFORM(...)` and `.predict()` into `ML.PREDICT`.
   - Persist fitted models with `model.to_gbq(f"{project}.{dataset}.telecom_churn_bf", replace=True)`, reload in SQL or Python via `bpd.read_gbq_model(...)`, and govern lifecycle via `ALTER MODEL`, `DROP MODEL`, and BigQuery REST v2 `models`.
4. **Multimodal & LLM Pipelines (`06.4` — Verified `2.54.0` Exports):**
   - **`bigframes.bigquery.obj`:** Verified public functions `make_ref`, `fetch_metadata`, `get_access_url`.
   - **`bigframes.bigquery.ai`:** Verified public functions `classify`, `embed`, `evaluate`, `forecast`, `generate`, `generate_bool`, `generate_double`, `generate_embedding`, `generate_int`, `generate_table`, `generate_text`, `if_`, `predict`, `score`, `similarity`.
   - **`bigframes.ml.llm`:** Verified classes `GeminiTextGenerator`, `MultimodalEmbeddingGenerator`, `TextEmbeddingGenerator`.
   - **Important `2.54.0` Compatibility Note:** In `bigframes==2.54.0`, `Series.blob` (`_BlobAccessor`) is internal and NOT exposed as a public attribute on `bpd.Series`. Execute live multimodal operations via `bbq.obj` + `bbq.ai` + `MultimodalEmbeddingGenerator` and call BigQuery SQL `AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT`, and `ML.RESIZE_IMAGE` for PDF chunking and image tensor transforms.

## Production Reference Architecture

```mermaid
sequenceDiagram
    autonumber
    participant Py as "Telecom Python Script - bigframes 2.54.0"
    participant Sess as "bigframes.Session - ordering_mode=partial"
    participant BQ as "BigQuery Engine - US"
    participant Reg as "bq_ai_workshop Model Registry"

    Py->>Sess: "connect(BigQueryOptions(project, location='US', ordering_mode='partial'))"
    Py->>Sess: "Build ColumnTransformer + XGBClassifier Pipeline"
    Sess->>BQ: "Compile to CREATE MODEL TRANSFORM + BOOSTED_TREE_CLASSIFIER"
    BQ-->>Reg: "Persist model via model.to_gbq('bq_ai_workshop.telecom_churn_bf')"
    Py->>Sess: "Call bbq.obj.get_access_url + bbq.ai.classify + MultimodalEmbeddingGenerator"
    Sess->>BQ: "Execute ObjectRef + AI.CLASSIFY + AI.GENERATE_EMBEDDING in slots"
    BQ-->>Py: "Stream 10-row .peek(10) Arrow sample to client (< 1 MB)"
```

## Annotated Code Walkthrough

```python
import bigframes
import bigframes.bigquery as bbq
import bigframes.pandas as bpd
from bigframes import BigQueryOptions
from bigframes.ml.compose import ColumnTransformer
from bigframes.ml.ensemble import XGBClassifier
from bigframes.ml.llm import GeminiTextGenerator, MultimodalEmbeddingGenerator
from bigframes.ml.pipeline import Pipeline
from bigframes.ml.preprocessing import OneHotEncoder, StandardScaler

from bq_ai_lab.config import BqAiConfig


def run_telecom_bigframes_workflow(cfg: BqAiConfig) -> None:
    # 1. Partial-ordering session with deferred repr (BigQueryOptions from top-level bigframes)
    opts = BigQueryOptions(
        project=cfg.project_id,
        location=cfg.bq_location,
        ordering_mode="partial",
    )
    bpd.options.display.repr_mode = "deferred"
    session = bigframes.connect(opts)

    # 2. Lazy table read and warehouse-side feature engineering
    churn_df = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.telecom_churn_events")
    active = churn_df[churn_df["tenure_months"] >= 1]

    # 3. Leakage-free bigframes.ml Pipeline compiled into BQML TRANSFORM + XGBoost
    preprocess = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), ["monthly_bill_usd", "dropped_call_rate", "tenure_months"]),
            ("cat", OneHotEncoder(), ["plan_tier", "region"]),
        ]
    )
    pipe = Pipeline([
        ("prep", preprocess),
        ("clf", XGBClassifier(max_iterations=25)),
    ])

    train_df = active[active["split"] == "TRAIN"]
    test_df = active[active["split"] == "TEST"]
    feature_cols = ["monthly_bill_usd", "dropped_call_rate", "tenure_months", "plan_tier", "region"]

    pipe.fit(train_df[feature_cols], train_df["churned"])
    model_id = f"{cfg.project_id}.{cfg.bq_dataset}.telecom_churn_bf"
    pipe.to_gbq(model_id, replace=True)

    # Reload persisted BQML model from BigQuery and inspect bounded score sample
    reloaded = session.read_gbq_model(model_id)
    scored = reloaded.predict(test_df[feature_cols])
    print(scored.peek(n=10))

    # 4. Multimodal tower-inspection pipeline using verified 2.54.0 bbq.obj + bbq.ai + llm
    towers = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.telecom_tower_inspections")
    towers["ref_meta"] = bbq.obj.fetch_metadata(towers["photo_ref"])
    towers["ref_runtime"] = bbq.obj.get_access_url(towers["ref_meta"], mode="r")
    towers["fault_label"] = bbq.ai.classify(
        towers["ref_runtime"],
        categories=["antenna_tilt", "corrosion", "cable_wear", "normal"],
        endpoint=cfg.gemini_lite_model,
    )
    embedder = MultimodalEmbeddingGenerator(model_name=cfg.multimodal_embedding_model)
    tower_embs = embedder.predict(towers[["tower_id", "ref_runtime"]])
    print(tower_embs.peek(n=5))
```

### Why Every Line Matters

- **`from bigframes import BigQueryOptions`:** Avoids the `AttributeError` raised in `bigframes==2.54.0` when importing `BigQueryOptions` from `bigframes.pandas`.
- **`ordering_mode="partial"` + `repr_mode="deferred"`:** Eliminates hidden `ROW_NUMBER()` sort shuffles and stops notebook cell reprs from triggering unexpected scans.
- **`pipe.to_gbq(..., replace=True)` + `read_gbq_model(...)`:** Persists the compiled BQML model (including its `ColumnTransformer` preprocessing) inside BigQuery so downstream SQL jobs can score it immediately via `ML.PREDICT`.
- **`bbq.obj` + `bbq.ai` + `MultimodalEmbeddingGenerator`:** Uses the exact public multimodal APIs verified in `bigframes==2.54.0`.

## Break-It Forensics

| Lesson | Failure Mode | Symptom / Error Signature | Root Cause | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`06.1`** | `from bigframes.pandas import BigQueryOptions` | `ImportError` / `AttributeError` on `bigframes==2.54.0` | `BigQueryOptions` is exported from top-level `bigframes` | Import `from bigframes import BigQueryOptions` |
| **`06.1`** | Calling `.to_pandas()` on raw `new_york_citibike` table | Kernel OOM crash or multi-minute download | Materializes tens of millions of rows into local Python RAM | Filter and aggregate in BigFrames first; inspect samples with `.peek(10)` |
| **`06.2`** | Using `@bpd.remote_function` for simple lowercase/regex column cleaning | 10x–30x latency overhead and Cloud Run deployment failures | Forces network RPCs to Cloud Run instead of native SQL compilation | Use built-in `s.str.lower()`, `s.str.replace()`, or `bbq.sql_scalar()` |
| **`06.4`** | Calling `df["ref"].blob.pdf_chunk(...)` directly in `bigframes==2.54.0` | `AttributeError: 'Series' object has no attribute 'blob'` | `_BlobAccessor` is internal in `2.54.0` rather than a public `Series` property | Use `bbq.obj` + `bbq.ai` + `MultimodalEmbeddingGenerator` + SQL `AI.PARSE_DOCUMENT`/`AI.CHUNK_DOCUMENT`/`ML.RESIZE_IMAGE` |

## Decision Matrix

| Python Requirement | Recommended BigFrames Construct | Alternative When Needed |
| :--- | :--- | :--- |
| Fast warehouse ETL & aggregations | `bpd.DataFrame` (`ordering_mode="partial"`) | Pure GoogleSQL pipe syntax `\|>` |
| Native BigQuery SQL expressions from Python | `bigframes.bigquery as bbq` (`bbq.sql_scalar`, `bbq.obj`, `bbq.ai`) | `session.read_gbq(sql)` |
| Custom external PyPI library transformation | `@bpd.remote_function` | Persistent BigQuery `LANGUAGE python` UDF (`02.4`) |
| Tabular ML pipelines persisted to BigQuery | `bigframes.ml.pipeline.Pipeline` + `to_gbq()` | Native BQML `CREATE MODEL ... TRANSFORM(...)` |
| Scheduled production Python transforms in CI | `dbt` Python models on BigFrames | Dataform `SQLX` or Vertex Pipelines `KFP v2` |
| Multimodal PDF chunking & image transforms | `bbq.obj` + `bbq.ai` + `MultimodalEmbeddingGenerator` + SQL `AI.PARSE_DOCUMENT` | Pure SQL multimodal pipeline (`02.2`–`02.3`) |

## Lesson Implementation Map

| Lesson Directory | Core Primitives | Datasets and Assets | Verification Invariants |
| :--- | :--- | :--- | :--- |
| `06.1_bigframes_sessions_partial_ordering_and_io` | `BigQueryOptions`, `ordering_mode="partial"`, `repr_mode="deferred"`, `.peek()`, `.sql` inspection | `new_york_citibike` | Top-level `BigQueryOptions` import; zero unaggregated `.to_pandas()` |
| `06.2_transformations_bbq_udfs_viz_and_dbt` | Vectorized `str`/`dt`, `bbq` pushdowns, `@bpd.remote_function`, server-side plots (`dpi=100`), `dbt` Python models | `new_york_citibike`, `telecom_churn_events` | Pushdown SQL verified; compact plot output scrubbed |
| `06.3_bigframes_ml_pipelines_and_registry` | `bigframes.ml` (`ColumnTransformer`, `Pipeline`, `XGBClassifier`, `KMeans`), `to_gbq()`, `read_gbq_model()`, `ALTER MODEL`/`DROP MODEL`, REST v2 `models` | `telecom_churn_events` | Round-trip `to_gbq()` -> `read_gbq_model()` predictions match |
| `06.4_bigframes_ai_multimodal_and_llm_pipelines` | `bbq.obj`, `bbq.ai`, `GeminiTextGenerator`, `MultimodalEmbeddingGenerator`, SQL `AI.PARSE_DOCUMENT`/`AI.CHUNK_DOCUMENT`/`ML.RESIZE_IMAGE` | `telecom_tower_inspection_042.pdf`, `tower_antenna_inspection.png` | Verified `2.54.0` exports used; `Series.blob` migration documented |

## Self-Check Review Questions

1. **Ordering Mode Cost:** Why does switching a BigFrames session from `ordering_mode="strict"` to `ordering_mode="partial"` reduce BigQuery slot time on large joins and filters?
2. **SDK Migration Check:** Your team upgrades from an older BigFrames 1.x notebook to `bigframes==2.54.0`. Name two breaking API assumptions to audit immediately.
3. **Model Interoperability:** After calling `pipe.to_gbq("my-project-id.bq_ai_workshop.telecom_churn_bf")`, can a pure SQL analyst score new rows using `ML.PREDICT` without installing Python? Why?
4. **Visualization Safety:** Why does `df["tripduration"].plot.hist()` succeed on a 50-million-row table without crashing a 4 GB notebook kernel?

## Worked Review Solutions

1. **Ordering Mode Cost:** Strict mode injects deterministic total-ordering keys (`ROW_NUMBER() OVER (...)`) to emulate pandas positional indices, forcing distributed sort shuffles across workers. Partial mode drops synthetic global ordering when explicit sorts are unnecessary, letting BigQuery execute filters, joins, and aggregations in streaming passes.
2. **SDK Migration Check:** First, import `BigQueryOptions` from top-level `bigframes` (`from bigframes import BigQueryOptions`), not `bigframes.pandas`. Second, do not rely on a public `bpd.Series.blob` attribute in `2.54.0`—use `bbq.obj`, `bbq.ai`, `MultimodalEmbeddingGenerator`, and SQL `AI.PARSE_DOCUMENT`/`AI.CHUNK_DOCUMENT`/`ML.RESIZE_IMAGE`.
3. **Model Interoperability:** Yes. `bigframes.ml` compiles `Pipeline` and `ColumnTransformer` into a native BigQuery ML model with embedded `TRANSFORM(...)` preprocessing, so any SQL query can invoke `ML.PREDICT(MODEL ...)` directly.
4. **Visualization Safety:** BigFrames pushes histogram binning and counting down to BigQuery slots and transfers only the small aggregated bin-count table (dozens of numbers) back to the local Matplotlib renderer.

## Official Documentation References

- [BigQuery DataFrames Introduction](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction)
- [Install BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/install-dataframes)
- [BigQuery DataFrames Quickstart](https://docs.cloud.google.com/bigquery/docs/dataframes-quickstart)
- [BigQuery DataFrames Sessions and I/O](https://docs.cloud.google.com/bigquery/docs/dataframes-sessions-io)
- [BigQuery DataFrames Performance Guide](https://docs.cloud.google.com/bigquery/docs/dataframes-performance)
- [BigQuery DataFrames Data Manipulation](https://docs.cloud.google.com/bigquery/docs/dataframes-data-manipulation)
- [Custom Python Functions in BigFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-custom-python-functions)
- [BigQuery DataFrames ML and AI](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai)
- [BigQuery DataFrames Visualizations](https://docs.cloud.google.com/bigquery/docs/dataframes-visualizations)
- [BigQuery DataFrames with dbt](https://docs.cloud.google.com/bigquery/docs/dataframes-dbt)
- [BigQuery DataFrames API Reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes)
