# ADR 06: BigFrames 2.54 Partial Ordering, Deferred Compilation, and Multimodal Python Pipelines

**Status:** Accepted
**Module Scope:** [`06_bigquery_dataframes_bigframes`](../06_bigquery_dataframes_bigframes/) (`06.1`–`06.4`) — Telecom and Urban Mobility
**Navigation:** [Architectures Hub](./README.md) | [Blueprint 00](./00_gold_standard_workshop_blueprint.md) | [Lecture 06](../lectures/06_bigquery_dataframes_bigframes_python.md) | [Cheatsheet 05](../cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md)

## Context and Architectural Problem

Python data scientists analyzing multi-gigabyte urban mobility trips (`new_york_citibike`), telecom churn telemetry, and cell-tower inspection photos want familiar `pandas` and `scikit-learn` ergonomics without downloading raw tables into a local VM. Naive BigQuery DataFrames (`bigframes`) usage triggers four production bottlenecks:

1. **Total-Ordering Sort Overhead:** By default, strict row-order emulation (`ordering_mode="strict"`) injects global `ROW_NUMBER() OVER (...)` and deterministic sort keys into compiled SQL, inflating slot time and temporary storage across joins and filters.
2. **Eager Client Materialization and Notebook OOM:** Calling `.to_pandas()` on an unaggregated DataFrame or letting Jupyter auto-render eager `repr()` previews pulls gigabytes into client RAM and burns BigQuery scan quota.
3. **Import-Path and Version Drift in `bigframes==2.54.0`:** Importing `BigQueryOptions` from `bigframes.pandas` raises `AttributeError` in `bigframes==2.54.0` because `BigQueryOptions` lives on the top-level `bigframes` package (`from bigframes import BigQueryOptions`). Similarly, `Series.blob` (`_BlobAccessor`) is internal rather than exposed as a public attribute on `bpd.Series` in `2.54.0`.
4. **Slow Row-by-Row UDF Fallbacks:** Wrapping simple vectorized string, date, or SQL expressions inside `@bpd.remote_function` adds Cloud Run network latency when native `bigframes.bigquery` (`bbq`) pushdowns execute directly inside BigQuery slots.

## Decision

Standardize Module `06` on `bigframes==2.54.0` configured with explicit `BigQueryOptions`, partial ordering, deferred reprs, native `bbq` pushdowns, `bigframes.ml` model registry round-trips, and verified multimodal `bbq.obj` / `bbq.ai` / `MultimodalEmbeddingGenerator` APIs:

1. **Session Configuration Contract:** Import `BigQueryOptions` from `bigframes` (`from bigframes import BigQueryOptions`), set `ordering_mode="partial"`, `repr_mode="deferred"`, `project=cfg.project_id`, and `location=cfg.bq_location`, and inspect bounded samples via `.peek(n=10)` rather than `.to_pandas()` on raw tables.
2. **Pushdown-First Transformation Hierarchy:** Prefer built-in `bpd.DataFrame` vectorized `str`/`dt` operations first, `bigframes.bigquery as bbq` SQL pushdowns second, BigQuery Python UDFs third, and `@bpd.remote_function` (backed by Cloud Run) only when custom external Python libraries or network dependencies are required. Pair with server-side BigFrames visualizations (histograms/aggregations computed in BigQuery before plotting) and `dbt` Python models on BigFrames for scheduled production pipelines.
3. **Scikit-Learn-Style `bigframes.ml` Lifecycle:** Build pipelines in `bigframes.ml` (`preprocessing`, `compose`, `pipeline`, `linear_model`, `ensemble`, `cluster`), persist trained models directly into BigQuery via `model.to_gbq(...)`, reload across sessions via `bpd.read_gbq_model(...)`, and manage model metadata/retirement via `ALTER MODEL`, `DROP MODEL`, and BigQuery REST v2 `models` endpoints.
4. **Empirically Verified Multimodal APIs in `bigframes==2.54.0`:** Execute live multimodal pipelines over Object Tables and `ObjectRef` columns using:
   - `bigframes.bigquery.obj` (`bbq.obj.make_ref`, `bbq.obj.fetch_metadata`, `bbq.obj.get_access_url`)
   - `bigframes.bigquery.ai` (`bbq.ai.generate`, `generate_text`, `generate_bool`, `generate_int`, `generate_double`, `generate_table`, `if_`, `classify`, `score`, `embed`, `generate_embedding`, `similarity`, `predict`, `forecast`, `evaluate`)
   - `bigframes.ml.llm` (`GeminiTextGenerator`, `MultimodalEmbeddingGenerator`, `TextEmbeddingGenerator`)
   - Native SQL `AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT`, and `ML.RESIZE_IMAGE` for PDF chunking and tensor resizing (documenting that `Series.blob` / `_BlobAccessor` is internal in `2.54.0` rather than a public `bpd.Series` attribute).

## BigFrames Compilation and Multimodal Execution Topology

```mermaid
flowchart LR
    subgraph Client["1. Thin Python Client - bigframes 2.54.0"]
        OPT["BigQueryOptions - ordering_mode=partial, repr_mode=deferred"]
        API["bpd.DataFrame, bbq.obj, bbq.ai, bigframes.ml.llm"]
        VIS["Bounded .peek(10) and Server-Side Histograms dpi=100"]
    end

    subgraph Compiler["2. BigFrames Expression Graph and SQL Compiler"]
        DAG["Lazy ArrayValue / Block Expression Tree"]
        OPT2["Predicate Pushdown, Column Pruning, Partial-Order Elimination"]
        SQL["Generated GoogleSQL plus BQML / AI.* Calls"]
    end

    subgraph Engine["3. BigQuery and Vertex AI Execution"]
        BQ["BigQuery Slots - Storage Read API and Temp Session Cache"]
        CR["Cloud Run Remote Function - @bpd.remote_function only when needed"]
        VX["Vertex AI - gemini-3.8-flash and multimodalembedding@001"]
        REG["BigQuery Dataset Model Store - to_gbq and read_gbq_model"]
    end

    OPT --> API
    API --> DAG
    DAG --> OPT2
    OPT2 --> SQL
    SQL --> BQ
    BQ --> CR
    BQ --> VX
    BQ --> REG
    BQ --> VIS
```

## Partial vs. Strict Ordering and Extension Trade-Off Matrix

The table compares BigFrames ordering modes and Python extension paths across compilation cost and feature coverage.

| Choice | SQL Overhead | Supported Operations | Best Production Fit |
| :--- | :--- | :--- | :--- |
| **`ordering_mode="partial"` + `repr_mode="deferred"`** | Minimal; omits global `ROW_NUMBER()` unless explicitly sorted | Filters, joins, `groupby`, aggregations, `bigframes.ml`, `bbq.obj`/`bbq.ai` | Default for all analytical, ETL, and ML pipelines on multi-GB tables |
| **`ordering_mode="strict"`** | Higher; preserves deterministic total row order via window sorts | Positional `.iloc` slicing, order-sensitive `.shift()` / `.diff()` without explicit key | Small curated tables or strict pandas drop-in ports requiring positional indexing |
| **Native `bpd` / `bbq` Pushdown** | Lowest; 100% inside BigQuery slots | Vectorized `str`/`dt`, `bbq.obj.*`, `bbq.ai.*`, SQL expressions | Default transformation path |
| **`@bpd.remote_function`** | Medium; Cloud Run HTTP batching + serialization | Arbitrary PyPI packages, external SDKs, custom nonlinear business logic | Specialized Python logic unavailable in GoogleSQL |
| **`dbt` Python Models on BigFrames** | Scheduled BigQuery SQL compilation via dbt DAG | Governed incremental transforms, schema tests, lineage | Productionizing notebook BigFrames pipelines into CI/CD |

## Reference Python Pattern (`bigframes==2.54.0`)

```python
import bigframes
import bigframes.bigquery as bbq
import bigframes.pandas as bpd
from bigframes import BigQueryOptions
from bigframes.ml.llm import GeminiTextGenerator, MultimodalEmbeddingGenerator

from bq_ai_lab.config import BqAiConfig

def build_bigframes_session(cfg: BqAiConfig) -> bigframes.Session:
    options = BigQueryOptions(
        project=cfg.project_id,
        location=cfg.bq_location,
        ordering_mode="partial",
    )
    bpd.options.display.repr_mode = "deferred"
    return bigframes.connect(options)

def run_multimodal_tower_pipeline(session: bigframes.Session, cfg: BqAiConfig):
    # Read ObjectRef-backed telecom tower inspection table lazily
    df = session.read_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.telecom_tower_inspections")
    # Enrich GCS metadata and time-limited runtime access URL inside BigQuery
    df["meta_ref"] = bbq.obj.fetch_metadata(df["photo_ref"])
    df["runtime_ref"] = bbq.obj.get_access_url(df["meta_ref"], mode="r")

    # Multimodal classification via bbq.ai (compiles to BigQuery AI.CLASSIFY)
    df["damage_class"] = bbq.ai.classify(
        df["runtime_ref"],
        categories=["corrosion", "loose_mount", "weather_shield_crack", "healthy"],
        endpoint=cfg.gemini_lite_model,
    )

    # Multimodal embeddings via bigframes.ml.llm.MultimodalEmbeddingGenerator
    embedder = MultimodalEmbeddingGenerator(model_name=cfg.multimodal_embedding_model)
    emb_df = embedder.predict(df[["tower_id", "runtime_ref"]])
    return emb_df.peek(n=10)
```

## Anti-Patterns and Remediation

1. **Anti-Pattern — Importing `from bigframes.pandas import BigQueryOptions`:** Fails in `bigframes==2.54.0` with `ImportError`/`AttributeError`. Always import `from bigframes import BigQueryOptions`.
2. **Anti-Pattern — Calling `series.blob.pdf_chunk(...)` Directly on `bpd.Series` in `2.54.0`:** `Series.blob` is not exposed as a public attribute in `bigframes==2.54.0`. Use `bbq.obj.*`, `bbq.ai.*`, `MultimodalEmbeddingGenerator`, and SQL `AI.PARSE_DOCUMENT`/`AI.CHUNK_DOCUMENT`/`ML.RESIZE_IMAGE`.
3. **Anti-Pattern — Calling `.to_pandas()` Before Filtering or Aggregating:** Triggers client OOM and heavy BigQuery Storage Read egress. Push `.groupby()`, `.agg()`, and filters to BigQuery first, inspect via `.peek(10)`, and only materialize bounded summaries (`.head(1000).to_pandas()`).
4. **Anti-Pattern — Ignoring Upstream `bigframes.operations.datetimes` NumPy Warnings in Strict Test Runners:** `bigframes==2.54.0` under `numpy==2.5.3` emits three upstream `DeprecationWarning`s on import inside `bigframes/operations/datetimes.py`. Keep workshop code warning-free and scope any test warning filter strictly to `bigframes.operations.datetimes`.

## Module 06 Lesson Alignment

| Lesson Directory | Architectural Responsibility |
| :--- | :--- |
| `06.1_bigframes_sessions_partial_ordering_and_io` | `from bigframes import BigQueryOptions`, `ordering_mode="partial"`, `repr_mode="deferred"`, `.peek()`, SQL inspection, performance tuning |
| `06.2_transformations_bbq_udfs_viz_and_dbt` | Vectorized `str`/`dt`, `bbq` SQL pushdowns, `@bpd.remote_function`, server-side visualizations, `dbt` Python models |
| `06.3_bigframes_ml_pipelines_and_registry` | `bigframes.ml` estimators and pipelines, `to_gbq()`, `read_gbq_model()`, `ALTER MODEL`/`DROP MODEL`, REST v2 `models` |
| `06.4_bigframes_ai_multimodal_and_llm_pipelines` | Multimodal DataFrames, `bbq.obj`, `bbq.ai`, `GeminiTextGenerator`, `MultimodalEmbeddingGenerator`, and SQL `AI.PARSE_DOCUMENT`/`ML.RESIZE_IMAGE` interop |

## Official Documentation References

- [BigQuery DataFrames Introduction](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction)
- [BigQuery DataFrames Sessions and I/O](https://docs.cloud.google.com/bigquery/docs/dataframes-sessions-io)
- [BigQuery DataFrames Performance Guide](https://docs.cloud.google.com/bigquery/docs/dataframes-performance)
- [BigQuery DataFrames Data Manipulation](https://docs.cloud.google.com/bigquery/docs/dataframes-data-manipulation)
- [Custom Python Functions in BigFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-custom-python-functions)
- [BigQuery DataFrames ML and AI](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai)
- [BigQuery DataFrames Visualizations](https://docs.cloud.google.com/bigquery/docs/dataframes-visualizations)
- [BigQuery DataFrames with dbt](https://docs.cloud.google.com/bigquery/docs/dataframes-dbt)
- [BigQuery DataFrames API Reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes)
