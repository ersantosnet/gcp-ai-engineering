# 05.2 — Data Manipulation, bigframes.bigquery (bbq) Pushdowns & @remote_function

> **Module**: [`05-bigquery-dataframes-bigframes-python`](../README.md)
> **Grounded NotebookLM Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

## 1. Executive Summary
Transforming columns using vectorized .str and .dt accessors (never Python lambdas), invoking native BigQuery array/struct operators via import bigframes.bigquery as bbq, deploying Cloud Run Python UDFs with @bpd.remote_function, and visualizing distributions server-side.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    DF["BigFrames DataFrame"] --> ACC["Vectorized Accessors<br/>(df['title'].str.lower(), df['ts'].dt.dayofweek)"]
    DF --> BBQ["bigframes.bigquery as bbq<br/>(bbq.array_agg, bbq.array_length, bbq.struct)"]
    DF --> RF["@bpd.remote_function<br/>(Auto-Deploys Cloud Run Service + BQ Remote Function)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Vectorized Accessors & `bigframes.bigquery as bbq` over Lambdas
Per the **`bigquery-bigframes` skill**:
- **Do NOT use Python lambdas** with `Series.map()` or `DataFrame.apply()` when built-in accessors exist:
  - Use `df["product_name"].str.upper()`, `df["product_name"].str.contains(...)`, and `df["sale_date"].dt.month`.
- When you need BigQuery-specific nested `ARRAY` and `STRUCT` operations, use **`import bigframes.bigquery as bbq`**:
  - `bbq.array_agg()`, `bbq.array_length()`, `bbq.array_to_string()`, and `bbq.struct()`.

### 2. Custom Cloud Run Microservices via `@bpd.remote_function`
When you genuinely need a third-party PyPI library (e.g., `scipy`, `nltk`, custom cryptographic hashing) on a column, decorate a typed Python function with `@bpd.remote_function(packages=["..."], reuse=False)`. BigFrames automatically builds a Cloud Run Function and registers the BigQuery `REMOTE FUNCTION`!

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.py`](./demo.py)** — Executable `bigframes` Python runner (`--dry-run` local verification + `--live` BigQuery session).
2. **[`demo.sql`](./demo.sql)** — Underlying compiled BigQuery GoogleSQL equivalent.
3. **[`exercise_and_solution.py`](./exercise_and_solution.py) & [`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on BigFrames Python & SQL exercises with reference solutions.

---

## Official BigQuery Documentation & NotebookLM References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Data manipulation with BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-data-manipulation) | `dataframes-data-manipulation` |
| [Custom Python functions (@remote_function) in BigFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-custom-python-functions) | `dataframes-custom-python-functions` |
| [Visualizations with BigFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-visualizations) | `dataframes-visualizations` |
| [Geospatial visualization in Colab with BigFrames](https://docs.cloud.google.com/bigquery/docs/geospatial-visualize-colab) | `geospatial-visualize-colab` |
| [Use BigFrames with dbt Python models](https://docs.cloud.google.com/bigquery/docs/dataframes-dbt) | `dataframes-dbt` |
| [BigQuery DataFrames Python API Reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes) | `reference/bigquery-dataframes` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
