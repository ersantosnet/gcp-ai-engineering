# 05.3 — bigframes.ml Pipelines (Linear, KMeans, PCA, ARIMAPlus) & Model Persistence

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **bigframes.ml Pipelines (Linear, KMeans, PCA, ARIMAPlus) & Model Persistence** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **bigframes.ml Pipelines (Linear, KMeans, PCA, ARIMAPlus) & Model Persistence**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **bigframes.ml Pipelines (Linear, KMeans, PCA, ARIMAPlus) & Model Persistence**.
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
Training cloud-scale machine learning models using familiar Scikit-Learn syntax in bigframes.ml (LogisticRegression, KMeans, PCA, ARIMAPlus), observing crucial differences from Scikit-Learn (no random_state, PCA.predict(), DataFrame returns), and persisting models to BigQuery with model.to_gbq().

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    DF["BigFrames DataFrame (X, y)"] --> EST["bigframes.ml Estimators<br/>(LogisticRegression, KMeans, PCA, ARIMAPlus)"]
    EST -->|"Compiles to CREATE MODEL"| BQM["BigQuery ML Engine"]
    BQM -->|"model.predict(X_test)<br/>Returns Full DataFrame!"| PRED["Predictions + Input Features DataFrame"]
    EST -->|"model.to_gbq('bq_ai_workshop.my_model')"| REG["Saved BQML Model<br/>Reload via bpd.read_gbq_model()"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Critical `bigframes.ml` Differences from Local Scikit-Learn (`bigquery-bigframes` Skill)
When writing `bigframes.ml` code, always adhere to these 5 rules:
1. **`model.predict(X)` Always Returns a Full `DataFrame`**: Unlike Scikit-Learn (which returns a 1D NumPy array), `bigframes.ml` returns a `DataFrame` containing **both** the prediction columns (`predicted_<label>`) AND all input feature columns!
2. **Do NOT Pass `random_state`**: `bigframes.ml` estimators (`LogisticRegression()`, `KMeans(n_clusters=4)`) do not accept `random_state`.
3. **Automatic Scaling & Encoding**: Do not manually wrap `StandardScaler` or `OneHotEncoder` unless explicitly requested; BQML handles scaling and one-hot encoding automatically.
4. **Use `pca.predict(X)` for `PCA`**: `bigframes.ml.decomposition.PCA` uses `.predict(X)` rather than `.transform(X)`.
5. **Model Persistence (`model.to_gbq()` & `bpd.read_gbq_model()`)**: Save any trained `bigframes.ml` estimator directly as a persistent BigQuery ML model using `model.to_gbq("bq_ai_workshop.bf_kmeans_model", replace=True)`.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.py`](./demo.py)** — Executable `bigframes` Python runner (`--dry-run` local verification + `--live` BigQuery session).
2. **[`demo.sql`](./demo.sql)** — Underlying compiled BigQuery GoogleSQL equivalent.
3. **[`exercise.py`](./exercise.py) & [`solution.py`](./solution.py) & [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on BigFrames Python & SQL exercises with reference solutions.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Machine learning and AI with BigQuery DataFrames (bigframes.ml)](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai) | `dataframes-ml-ai` |
| [BigQuery DataFrames ML API reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes) | `reference/bigquery-dataframes` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
