# 05.3 — bigframes.ml Pipelines (Linear, KMeans, PCA, ARIMAPlus) & Model Persistence

> **Module**: [`05-bigquery-dataframes-bigframes-python`](../README.md)
> **Grounded NotebookLM Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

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
3. **[`exercise_and_solution.py`](./exercise_and_solution.py) & [`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on BigFrames Python & SQL exercises with reference solutions.

---

## Official BigQuery Documentation & NotebookLM References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Machine learning and AI with BigQuery DataFrames (bigframes.ml)](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai) | `dataframes-ml-ai` |
| [BigQuery DataFrames ML API reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes) | `reference/bigquery-dataframes` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
