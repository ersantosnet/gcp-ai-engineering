# Module 06 — BigQuery DataFrames (`bigframes==2.54.0`) for Python, ML & Multimodal Pipelines

**Industry Vertical:** Telecom Operations & Urban Mobility (`bigquery-public-data.new_york_citibike` + `bq_ai_workshop.v_citibike_daily_trips` + `bq_ai_workshop.telecom_churn_events` + cell-tower inspection PDFs/PNGs)
**Runtime Contract:** Google Cloud BigQuery (`US`), `bigframes==2.54.0`, `from bigframes import BigQueryOptions`, `ordering_mode="partial"`, `repr_mode="deferred"`, `bbq.obj`, `bbq.ai`, `bigframes.ml`, `bigframes.ml.llm`, `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Workshop README](../README.md) · [Lecture 06](../lectures/06_bigquery_dataframes_bigframes_python.md) · [ADR 06](../architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) · [Cheatsheet 05](../cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md) · [Slides Deck 02](../slides/02_bqml_tabfm_timesfm3_and_bigframes_deck.md) · [References](../references/README.md)

## Overview

Module `06` shows Python data scientists and ML engineers how to scale `pandas`, `scikit-learn`, and multimodal GenAI workflows to petabyte BigQuery tables without pulling raw datasets into local VM RAM. Every lesson uses the empirically verified **`bigframes==2.54.0`** surface: top-level `from bigframes import BigQueryOptions`, `ordering_mode="partial"`, `bigframes.bigquery` (`bbq`) SQL pushdowns, `@bpd.udf` / `@bpd.remote_function`, `dbt` Python models, `bigframes.ml` model registry round-trips (`to_gbq()` / `read_gbq_model()`), and multimodal `bbq.obj` + `bbq.ai` + `bigframes.ml.llm` pipelines paired with SQL `AI.PARSE_DOCUMENT` / `AI.CHUNK_DOCUMENT` / `ML.RESIZE_IMAGE`.

```mermaid
flowchart LR
    L1["06.1 Sessions, Partial Ordering and I/O"] --> L2["06.2 Vectorized Transforms, bbq, UDFs, Viz and dbt"]
    L2 --> L3["06.3 bigframes.ml Pipelines and Model Registry"]
    L3 --> L4["06.4 Multimodal bbq.obj, bbq.ai and LLM Pipelines"]
```

## Lesson Progression

| Lesson | Focus & Key BigFrames / SQL Primitives | Primary Data Sources |
| :--- | :--- | :--- |
| **[06.1 — BigFrames Sessions, Partial Ordering & I/O](./06.1_bigframes_sessions_partial_ordering_and_io/README.md)** | `from bigframes import BigQueryOptions`, `ordering_mode="partial"`, `repr_mode="deferred"`, `.peek()` vs. `.to_pandas()`, `.sql` inspection, performance & Arrow types | `new_york_citibike`, `v_citibike_daily_trips`, `telecom_churn_events` |
| **[06.2 — Transformations, `bbq`, Custom Python UDFs, Viz & `dbt`](./06.2_transformations_bbq_udfs_viz_and_dbt/README.md)** | Vectorized `.str` / `.dt`, `bigframes.bigquery as bbq`, `@bpd.udf` vs. `@bpd.remote_function`, server-side visualizations (`dpi=100`), `dbt` Python models on BigFrames | `v_citibike_daily_trips`, `telecom_churn_events` |
| **[06.3 — `bigframes.ml` Pipelines & BigQuery Model Registry](./06.3_bigframes_ml_pipelines_and_registry/README.md)** | `ColumnTransformer`, `Pipeline`, `XGBClassifier`, `KMeans`, `model.to_gbq()`, `bpd.read_gbq_model()`, SQL `ALTER MODEL` / `DROP MODEL`, REST v2 `models` | `telecom_churn_events` |
| **[06.4 — BigFrames AI, Multimodal `ObjectRef` & LLM Pipelines](./06.4_bigframes_ai_multimodal_and_llm_pipelines/README.md)** | Verified `2.54.0` `bbq.obj` (`make_ref`, `fetch_metadata`, `get_access_url`), `bbq.ai` (`generate`, `classify`, `embed`), `GeminiTextGenerator`, `MultimodalEmbeddingGenerator`, SQL `AI.PARSE_DOCUMENT`/`AI.CHUNK_DOCUMENT`/`ML.RESIZE_IMAGE`, `Series.blob` migration note | `telecom_tower_inspection_042.pdf`, `tower_antenna_inspection.png`, `telecom_churn_events` |

## Execution Quickstart

Every lesson ships an identical cloud-native, live-first bundle (`README.md`, `demo.ipynb`, `demo.sql`, `demo.py`, `exercise.sql`, `exercise.py`, `solution.sql`, `solution.py`):

```bash
# Offline rendered SQL + BigFrames session plan (zero GCP credentials required)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/06_bigquery_dataframes_bigframes/06.1_bigframes_sessions_partial_ordering_and_io/demo.py \
  --print-plan

# Free live BigQuery dry-run byte estimation ($0 billed)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/06_bigquery_dataframes_bigframes/06.1_bigframes_sessions_partial_ordering_and_io/demo.py \
  --sql-dry-run

# Guarded live BigFrames + BigQuery execution (maximum_bytes_billed >= 50 MiB)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/06_bigquery_dataframes_bigframes/06.1_bigframes_sessions_partial_ordering_and_io/demo.py
```

## Foundational Math & Engineering Bridges

- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md)
- [Vectorized vs. Row-Based Processing](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb)
- [Distributed Aggregation & Parallelism](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)
- [Scale on GCP BigQuery EDA](../../../learning/01-exploratory-data-analysis/07_scale_on_gcp_bigquery_eda.ipynb)
- [Document Understanding & Multimodal AI](../../../learning/20-multimodal-ai/03_document_understanding.ipynb)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
