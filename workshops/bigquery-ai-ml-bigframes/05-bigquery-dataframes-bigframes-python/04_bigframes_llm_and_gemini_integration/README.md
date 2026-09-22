# 05.4 — LLM Orchestration in Python with bigframes.ml.llm.GeminiTextGenerator

> **Module**: [`05-bigquery-dataframes-bigframes-python`](../README.md)
> **Grounded NotebookLM Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

## 1. Executive Summary
Orchestrating Vertex AI Gemini models from Python DataFrames using bigframes.ml.llm.GeminiTextGenerator, combining classical bigframes.ml predictions (churn risk / cluster tier) with generative LLM explanations in a unified server-side DataFrame pipeline.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    DF["BigFrames DataFrame<br/>(Customer Features + Support Tickets)"] --> CLF["1. bigframes.ml.linear_model.LogisticRegression<br/>Predict Churn Probability"]
    CLF --> FILT["2. Filter High-Risk Customers<br/>df[df['predicted_churned'] == 1]"]
    FILT --> GEM["3. bigframes.ml.llm.GeminiTextGenerator<br/>.predict(prompt_series)"]
    GEM --> OUT["4. Save Enriched Retention Table<br/>df.to_gbq('bq_ai_workshop.retention_actions')"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Combining Classical ML (`bigframes.ml`) + Generative AI (`GeminiTextGenerator`)
One of the most powerful patterns in `bigframes` is chaining a classical predictive model (`LogisticRegression`, `KMeans`, or `ARIMAPlus`) with `bigframes.ml.llm.GeminiTextGenerator`:
1. **Stage 1 (Predictive Scoring at Scale)**: Score 10 million customers with `LogisticRegression` or `KMeans` inside BigQuery slots for pennies.
2. **Stage 2 (Targeted Generative Synthesis)**: Filter to the top 500 high-risk enterprise accounts (`df[df["predicted_churned"] == 1]`), construct a vectorized prompt column (`df["prompt"] = "Draft retention offer for: " + df["ticket_text"]`), and invoke `GeminiTextGenerator(model_name="gemini-2.5-flash").predict(df[["prompt"]])`!

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.py`](./demo.py)** — Executable `bigframes` Python runner (`--dry-run` local verification + `--live` BigQuery session).
2. **[`demo.sql`](./demo.sql)** — Underlying compiled BigQuery GoogleSQL equivalent.
3. **[`exercise_and_solution.py`](./exercise_and_solution.py) & [`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on BigFrames Python & SQL exercises with reference solutions.

---

## Official BigQuery Documentation & NotebookLM References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Generative AI with BigQuery DataFrames (bigframes.ml.llm)](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai) | `dataframes-ml-ai` |
| [Analyze data with Gemini in BigQuery](https://docs.cloud.google.com/bigquery/docs/gemini-analyze-data) | `gemini-analyze-data` |
| [Develop with Gemini CLI and BigQuery](https://docs.cloud.google.com/bigquery/docs/develop-with-gemini-cli) | `develop-with-gemini-cli` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
