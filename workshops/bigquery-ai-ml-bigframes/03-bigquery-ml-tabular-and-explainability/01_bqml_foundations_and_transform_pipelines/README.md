# 03.1 — BQML Foundations, ML.DESCRIBE_DATA & Leakage-Free TRANSFORM Pipelines

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **BQML Foundations, ML.DESCRIBE_DATA & Leakage-Free TRANSFORM Pipelines** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **BQML Foundations, ML.DESCRIBE_DATA & Leakage-Free TRANSFORM Pipelines**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **BQML Foundations, ML.DESCRIBE_DATA & Leakage-Free TRANSFORM Pipelines**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

> **Module**: [`03-bigquery-ml-tabular-and-explainability`](../README.md)
> **Grounded Theme Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`

## 1. Executive Summary
Profiling training distributions with ML.DESCRIBE_DATA and encapsulating feature scaling, bucketization, and categorical feature crosses inside CREATE MODEL ... TRANSFORM(...) so inference queries automatically apply identical transformations without training-serving skew.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    RAW["Raw Table Columns<br/>(monthly_spend_usd, support_tickets_90d, region)"] --> DESC["1. ML.DESCRIBE_DATA<br/>(Audit Min/Max/Median/Nulls)"]
    DESC --> TR["2. CREATE MODEL ... TRANSFORM(<br/>ML.STANDARD_SCALER(monthly_spend_usd),<br/>ML.QUANTILE_BUCKETIZE(days_since_last_login, 5),<br/>ML.FEATURE_CROSS(STRUCT(customer_tier, region)))"]
    TR --> PRED["3. ML.PREDICT<br/>(Automatically Re-Applies Exact Train Statistics!)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Eliminating Training-Serving Skew with the `TRANSFORM` Clause
Just as Scikit-Learn uses `Pipeline` + `ColumnTransformer` to prevent data leakage and training-serving skew, BigQuery ML embeds preprocessing statistics inside the model artifact via the **`TRANSFORM(...)` clause**:
- When `ML.STANDARD_SCALER(monthly_spend_usd) OVER ()` or `ML.QUANTILE_BUCKETIZE(days_since_last_login, 4) OVER ()` is placed inside `TRANSFORM(...)`, BigQuery computes the mean, standard deviation, and quantile cutoffs **exclusively on the training split** (`AUTO_SPLIT`) and freezes them inside the `MODEL` object.
- During `ML.PREDICT(MODEL ..., TABLE raw_test_data)`, callers pass the **raw, untransformed columns**, and BigQuery automatically applies the frozen `TRANSFORM` graph!
- You can also inspect the transformed feature vector directly using `ML.TRANSFORM(MODEL ..., TABLE ...)` or create standalone preprocessing models (`MODEL_TYPE = 'TRANSFORM_ONLY'`).

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `BQML Foundations, ML.DESCRIBE_DATA & Leakage-Free TRANSFORM Pipelines`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Introduction to BigQuery ML](https://docs.cloud.google.com/bigquery/docs/bqml-introduction) | `bqml-introduction` |
| [Create machine learning models in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/create-machine-learning-model) | `create-machine-learning-model` |
| [Create models using the Google Cloud console](https://docs.cloud.google.com/bigquery/docs/create-machine-learning-model-console) | `create-machine-learning-model-console` |
| [Feature preprocessing overview (TRANSFORM)](https://docs.cloud.google.com/bigquery/docs/transform-intro) | `transform-intro` |
| [Use the TRANSFORM clause for feature engineering](https://docs.cloud.google.com/bigquery/docs/bigqueryml-transform) | `bigqueryml-transform` |
| [CREATE MODEL for TRANSFORM_ONLY models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-transform) | `reference/standard-sql/bigqueryml-syntax-create-transform` |
| [ML.TRANSFORM syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-transform) | `reference/standard-sql/bigqueryml-syntax-transform` |
| [Logistic regression prediction tutorial](https://docs.cloud.google.com/bigquery/docs/logistic-regression-prediction) | `logistic-regression-prediction` |
| [BigQuery Docs — Display Video Transformation](https://docs.cloud.google.com/bigquery/docs/display-video-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Doubleclick Campaign Transformation](https://docs.cloud.google.com/bigquery/docs/doubleclick-campaign-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Doubleclick Publisher Transformation](https://docs.cloud.google.com/bigquery/docs/doubleclick-publisher-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Facebook Ads Transformation](https://docs.cloud.google.com/bigquery/docs/facebook-ads-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Google Ads Transformation](https://docs.cloud.google.com/bigquery/docs/google-ads-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Google Analytics 4 Transformation](https://docs.cloud.google.com/bigquery/docs/google-analytics-4-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Play Transformation](https://docs.cloud.google.com/bigquery/docs/play-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Search Ads Transformation](https://docs.cloud.google.com/bigquery/docs/search-ads-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Youtube Channel Transformation](https://docs.cloud.google.com/bigquery/docs/youtube-channel-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Youtube Content Owner Transformation](https://docs.cloud.google.com/bigquery/docs/youtube-content-owner-transformation) | Official BigQuery Documentation (`P1` Theme Grounded) |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
