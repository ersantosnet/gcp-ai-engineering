# 05.2 — Data Manipulation, bigframes.bigquery (bbq) Pushdowns & @remote_function

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Data Manipulation, bigframes.bigquery (bbq) Pushdowns & @remote_function** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Data Manipulation, bigframes.bigquery (bbq) Pushdowns & @remote_function**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Data Manipulation, bigframes.bigquery (bbq) Pushdowns & @remote_function**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

> **Module**: [`05-bigquery-dataframes-bigframes-python`](../README.md)
> **Grounded Theme Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`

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
3. **[`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) & [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on BigFrames Python & SQL exercises with reference solutions.

---

## Official BigQuery Documentation References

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
