# 05.1 — BigFrames Architecture, Sessions & Partial Ordering Mode

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **BigFrames Architecture, Sessions & Partial Ordering Mode** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **BigFrames Architecture, Sessions & Partial Ordering Mode**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **BigFrames Architecture, Sessions & Partial Ordering Mode**.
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
3. **[`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) & [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on BigFrames Python & SQL exercises with reference solutions.

---

## Official BigQuery Documentation References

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
