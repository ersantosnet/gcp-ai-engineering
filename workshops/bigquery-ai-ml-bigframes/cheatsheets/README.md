# 📋 BigQuery AI, BQML, Vector Search & BigFrames Cheatsheet (`bigquery-ai-ml-bigframes`)

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames

---

## 1. Managed AI & Generative SQL Function Quick Reference

| Function | Return Type & Placement | Mandatory Syntax Rule | When to Use |
| :--- | :--- | :--- | :--- |
| **`AI.GENERATE`** | Scalar `STRUCT` in `SELECT` | Pass `endpoint => 'gemini-3.8-flash'`, `output_schema => '...'`, `max_error_ratio => 0.05`; **omit** `connection_id` for default connection. | Structured multi-field extraction, Google Search grounding (`model_params`), and multimodal analysis. |
| **`AI.IF`** | Scalar `BOOL` in `WHERE` / `SELECT` | Wrap multi-part prompt inputs in a single tuple/struct: `AI.IF(('Prompt: ', col), optimization_mode => 'MINIMIZE_COST')`. | Semantic filtering and joins (`WHERE AI.IF(...)`). |
| **`AI.CLASSIFY`** | Scalar `STRING` in `SELECT` / `GROUP BY` | Pass candidate labels array `['A', 'B']` and optional `optimization_mode => 'MINIMIZE_COST'`. | Zero-shot taxonomy routing and aggregation (`GROUP BY AI.CLASSIFY(...)`). |
| **`AI.SCORE`** | Scalar `FLOAT64` in `SELECT` / `ORDER BY` | Wrap prompt and column in a single tuple: `AI.SCORE(('Rubric: ', col))`. | Rubric-based ranking (`ORDER BY AI.SCORE(...) DESC`). |
| **`AI.EMBED`** | Scalar `STRUCT<result ARRAY<FLOAT64>, status STRING>` | Use `endpoint => 'text-embedding-005'`, `'gemini-embedding-2'`, or `'embeddinggemma-300m'`. | Autonomous embedding columns (`GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous=TRUE)`). |
| **`VECTOR_SEARCH`** | Table-Valued Function (`FROM`) | Use `TREE_AH` (ScaNN) or `IVF` index + `STORING(...)` columns; monitor via `VECTOR_INDEX.STATISTICS`. | Sub-50ms ANN semantic retrieval at petabyte scale. |
| **`AI.FORECAST`** | Table-Valued Function (`FROM`) | Pass `model => 'TimesFM 2.5'` or `'TimesFM 3.0'`, `data_col => '...'`, `timestamp_col => '...'`. | Zero-shot univariate and multivariate covariate time-series forecasting. |

---

## 2. BigFrames (`bigframes.pandas` & `bigframes.ml`) Golden Rules

1. **Always Enable Partial Ordering Mode:** `bpd.options.bigquery.ordering_mode = "partial"` and `bpd.options.display.repr_mode = "deferred"` before reading tables.
2. **Never Call `.to_pandas()` on Full Tables:** Use `.peek(5)` or server-side `.groupby().agg()` first.
3. **Model Persistence:** Save fitted `bigframes.ml` pipelines directly to the BigQuery Model Registry via `model.to_gbq("bq_ai_workshop.my_model", replace=True)`.
