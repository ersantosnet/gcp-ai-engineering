# 05.1 — BigFrames Architecture, Sessions & Partial Ordering Mode

> **Module**: [`05-bigquery-dataframes-bigframes-python`](../README.md)
> **Grounded NotebookLM Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

## 1. Executive Summary
Configuring high-performance BigQuery DataFrames sessions (ordering_mode = 'partial' and repr_mode = 'deferred'), inspecting multi-terabyte tables safely with df.peek() instead of downloading full tables via df.to_pandas(), and migrating legacy pandas scripts to server-side execution.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    PY["Python Client<br/>import bigframes.pandas as bpd"] -->|"ordering_mode='partial'<br/>repr_mode='deferred'"| COMP["BigFrames Ibis / SQL Compiler"]
    COMP -->|"Pushdown GoogleSQL"| BQ["BigQuery Distributed Engine<br/>(Petabyte Storage Scan)"]
    BQ -->|"Small Aggregated / .peek(5) Result"| PY
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Golden Rules of `bigframes.pandas` (`bigquery-bigframes` Skill)
1. **Never Call `.to_pandas()` on Unfiltered Tables**:
   - Calling `df.to_pandas()` downloads the entire BigQuery table into local Python RAM, causing immediate OOM crashes on large datasets. Always aggregate (`df.groupby(...).agg(...)`) or sample (`df.peek(10)`) in the cloud before materializing locally.
2. **Enable Partial Ordering Mode (`ordering_mode = "partial"`)**:
   - Standard pandas maintains a strict total row order (`0, 1, 2, ...`), which forces BigQuery to execute expensive global `ROW_NUMBER() OVER ()` window sorts.
   - Setting `bpd.options.bigquery.ordering_mode = "partial"` disables unnecessary row-index tracking and unlocks massive BigQuery scan parallelism!
3. **Enable Deferred Display Mode (`repr_mode = "deferred"`)**:
   - Setting `bpd.options.display.repr_mode = "deferred"` prevents Jupyter/Colab notebooks from firing dry-run/preview queries on every intermediate variable assignment.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.py`](./demo.py)** — Executable `bigframes` Python runner (`--dry-run` local verification + `--live` BigQuery session).
2. **[`demo.sql`](./demo.sql)** — Underlying compiled BigQuery GoogleSQL equivalent.
3. **[`exercise_and_solution.py`](./exercise_and_solution.py) & [`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on BigFrames Python & SQL exercises with reference solutions.

---

## Official BigQuery Documentation & NotebookLM References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Introduction to BigQuery DataFrames (BigFrames)](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction) | `bigquery-dataframes-introduction` |
| [Install BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/install-dataframes) | `install-dataframes` |
| [BigQuery DataFrames quickstart](https://docs.cloud.google.com/bigquery/docs/dataframes-quickstart) | `dataframes-quickstart` |
| [Manage BigFrames sessions and I/O](https://docs.cloud.google.com/bigquery/docs/dataframes-sessions-io) | `dataframes-sessions-io` |
| [Supported data types in BigFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-data-types) | `dataframes-data-types` |
| [Optimize BigFrames performance (ordering_mode)](https://docs.cloud.google.com/bigquery/docs/dataframes-performance) | `dataframes-performance` |
| [Migrate from pandas to BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/migrate-dataframes) | `migrate-dataframes` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
