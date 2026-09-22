# 🐼 Module 05: BigQuery DataFrames (`bigframes`) — Petabyte-Scale Pandas & Python ML


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Module 05: BigQuery DataFrames (`bigframes`) — Petabyte-Scale Pandas & Python ML** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Module 05: BigQuery DataFrames (`bigframes`) — Petabyte-Scale Pandas & Python ML**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 05: BigQuery DataFrames (`bigframes`) — Petabyte-Scale Pandas & Python ML**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

Welcome to **Module 05** of the **BigQuery AI, BQML, Vector Search & BigFrames Workshop**!

**BigQuery DataFrames (`bigframes`)** provides a Pythonic `pandas` (`import bigframes.pandas as bpd`) and `scikit-learn` (`import bigframes.ml as bml`) interface that compiles DataFrame transformations and ML pipelines directly into distributed BigQuery SQL and Cloud Run remote functions—allowing you to process multi-terabyte tables without ever hitting client-side Out-Of-Memory (`OOM`) crashes.

---

## 🗺️ Module 05 Architecture & Learning Flow

```mermaid
flowchart LR
    subgraph L1["05.1 Sessions & Partial Ordering"]
        A1["bpd.options.bigquery.ordering_mode = 'partial'"] --> A2["df.peek() vs df.to_pandas()"]
    end
    subgraph L2["05.2 bbq Pushdowns & @remote_function"]
        B1["bigframes.bigquery (bbq.array_agg, struct)"] --> B2["@bpd.remote_function (Cloud Run)"]
    end
    subgraph L3["05.3 bigframes.ml Pipelines"]
        C1["LogisticRegression / KMeans / PCA / ARIMAPlus"] --> C2["model.to_gbq() & bpd.read_gbq_model()"]
    end
    subgraph L4["05.4 bigframes.ml.llm (Gemini)"]
        D1["GeminiTextGenerator"] --> D2["Hybrid Python ML + GenAI Enrichment"]
    end
    L1 --> L2 --> L3 --> L4
```

---

## 📚 Sub-Module Catalog

| Sub-Module | Lesson Title | Folder | Key `bigframes` Python Classes & Methods |
| :---: | :--- | :--- | :--- |
| **05.1** | **BigFrames Architecture, Sessions & Partial Ordering Mode** | [`01_bigframes_architecture_sessions_and_ordering`](./01_bigframes_architecture_sessions_and_ordering/README.md) | `import bigframes.pandas as bpd`, `ordering_mode="partial"`, `repr_mode="deferred"`, `df.peek()`, `bpd.read_gbq()`. |
| **05.2** | **Data Manipulation, `bigframes.bigquery` (`bbq`) & `@remote_function`** | [`02_data_manipulation_bbq_sql_and_remote_functions`](./02_data_manipulation_bbq_sql_and_remote_functions/README.md) | Vectorized `.str`/`.dt`, `bbq.array_agg()`, `bbq.struct()`, `@bpd.remote_function`, server-side plotting & `dbt`. |
| **05.3** | **`bigframes.ml` Pipelines, PCA/KMeans/ARIMAPlus & Model Persistence** | [`03_bigframes_ml_pipelines_and_persistence`](./03_bigframes_ml_pipelines_and_persistence/README.md) | `bigframes.ml.linear_model`, `KMeans`, `PCA.predict()`, `ARIMAPlus`, `model.to_gbq()`, `bpd.read_gbq_model()`. |
| **05.4** | **LLM Orchestration in Python with `GeminiTextGenerator`** | [`04_bigframes_llm_and_gemini_integration`](./04_bigframes_llm_and_gemini_integration/README.md) | `bigframes.ml.llm.GeminiTextGenerator`, DataFrame batch prompt scoring, hybrid ML + GenAI pipelines. |
