# 🏛️ Module 07: Lakehouse & Agent Platform MLOps — Point-in-Time Feature Serving, Unified Model Registry, SQL Skew/Drift Monitoring & Continuous Orchestration

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames | **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference

> ⏱️ **Estimated Time:** 30–40 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

In **Modules 01 through 06**, you built an end-to-end suite of AI and Machine Learning assets inside `bq_ai_workshop`—from **Generative AI (`AI.GENERATE` on `support_tickets`)** and **Vector Search (`TREE_AH` / `IVF` on `v_bbc_articles`)** to **Tabular BQML (`v_ecommerce_products`)**, **Time-Series Forecasting (`v_daily_category_sales`)**, **BigFrames Python Pipelines (`bigframes.ml`)**, and **BigLake / Serverless Apache Spark Procedures**.

**Module 07** unites every single one of those assets into a **production-hardened, closed-loop MLOps architecture** bridging **BigQuery** and the **Gemini Enterprise Agent Platform (Vertex AI)**. Even better, every sub-module includes **comprehensive Multi-Option Trade-Off & Comparison Matrices** (`Pros`, `Cons`, `Latency`, `Cost`, `When to Choose`) so you know when to run an MLOps operation purely in BigQuery SQL versus delegating to **Agent Platform `FeatureOnlineStore`, `Model Registry`, `DeploymentResourcePool` Co-Hosting, or `KFP v2` Pipelines**.

---

## 🎯 Learning Objectives

By completing **Module 07 (`07.1`–`07.4`)**, you will be able to:
1. **Eliminate Training-Serving Leakage (`07.1`):** Compare `ML.FEATURES_AT_TIME`, `MODEL_TYPE = 'TRANSFORM_ONLY'` (`ML.TRANSFORM`), and **Agent Platform `FeatureOnlineStore` (Optimized `<2ms` vs. Bigtable `~6ms`)** over `bq_ai_workshop` tables.
2. **Govern & Serve Models Across Batch & Online (`07.2`):** Register BQML and `bigframes.ml` models into **Agent Platform Model Registry** (`MODEL_REGISTRY = 'VERTEX_AI'`, `VERTEX_AI_MODEL_VERSION_ALIASES = ['champion', 'challenger']`), export models with `/transform` graphs (`EXPORT MODEL`), and compare **In-Warehouse Batch (`ML.PREDICT`)** vs. **Online `Endpoint` (`ScaleToZeroSpec`)** vs. **`DeploymentResourcePool` Co-Hosting**.
3. **Detect Skew, Drift & Vector/GenAI Anomalies in SQL (`07.3`):** Compare **`ML.VALIDATE_DATA_SKEW`**, **`ML.VALIDATE_DATA_DRIFT`**, and **`ML.TFDV_VALIDATE`** alongside `INFORMATION_SCHEMA.VECTOR_INDEXES` coverage and `AI.COUNT_TOKENS` budget monitoring.
4. **Automate Closed-Loop Continuous Training (`07.4`):** Compare **BigQuery Scheduled Queries**, **Dataform (`SQLX` DAGs)**, **SQL/Spark Stored Procedures**, and **Agent Platform Pipelines (`KFP v2` `BigqueryCreateModelJobOp`)** to trigger automated retraining whenever skew or drift is detected.

---

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate all SQL statements, inspect trade-off comparison matrices, and verify simulated outputs locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - Google Cloud Project with `bigquery.googleapis.com` and `aiplatform.googleapis.com` enabled and dataset `bq_ai_workshop` seeded via [`data/seed_bigquery_tables.sql`](../data/seed_bigquery_tables.sql).

---

## 🔗 How Module 07 Connects Seamlessly to Modules 01–06

```mermaid
flowchart LR
    subgraph PREV["Modules 01–06 Assets in `bq_ai_workshop`"]
        M12["Mod 01 & 02: `support_tickets` GenAI<br/>& `v_bbc_articles` Vector Indexes"]
        M35["Mod 03 & 05: `v_ecommerce_products`<br/>BQML & `bigframes.ml` Models"]
        M46["Mod 04 & 06: `v_daily_category_sales`<br/>Forecasts & Spark Procedures"]
    end

    subgraph M07["Module 07: Unified Lakehouse + Agent Platform MLOps"]
        L71["07.1: `ML.FEATURES_AT_TIME`,<br/>`TRANSFORM_ONLY` & `FeatureOnlineStore`"]
        L72["07.2: `MODEL_REGISTRY='VERTEX_AI'`,<br/>Aliases (`champion`) & Co-Hosting"]
        L73["07.3: `ML.VALIDATE_DATA_SKEW`,<br/>`ML.VALIDATE_DATA_DRIFT` & Vector Audit"]
        L74["07.4: Closed-Loop Retraining<br/>(Dataform vs Spark Proc vs KFP v2)"]
    end

    M12 & M35 & M46 --> L71 --> L72 --> L73 --> L74
    L74 -.->|"Auto-Promotes New Champion"| L72
```

---

## 🗺️ Sub-Modules in Module 07

| Lesson | Sub-Module Directory | Core MLOps Capabilities & Multi-Option Comparisons |
| :---: | :--- | :--- |
| **07.1** | [`01_point_in_time_features_transform_only_and_online_store`](./01_point_in_time_features_transform_only_and_online_store/README.md) | `ML.FEATURES_AT_TIME`, `MODEL_TYPE='TRANSFORM_ONLY'`, `ML.TRANSFORM` vs. `FeatureOnlineStore` (**Optimized `<2ms`** vs. **Bigtable `~6ms`**). |
| **07.2** | [`02_unified_model_registry_aliases_export_and_hybrid_serving`](./02_unified_model_registry_aliases_export_and_hybrid_serving/README.md) | `MODEL_REGISTRY='VERTEX_AI'`, `VERTEX_AI_MODEL_VERSION_ALIASES`, `EXPORT MODEL` (`/transform`) vs. Batch `ML.PREDICT` vs. Online `ScaleToZeroSpec` & Co-Hosting. |
| **07.3** | [`03_sql_data_skew_drift_tfdv_and_vector_genai_monitoring`](./03_sql_data_skew_drift_tfdv_and_vector_genai_monitoring/README.md) | `ML.VALIDATE_DATA_SKEW` vs. `ML.VALIDATE_DATA_DRIFT` vs. `ML.TFDV_VALIDATE` + `INFORMATION_SCHEMA.VECTOR_INDEXES` & GenAI token monitoring. |
| **07.4** | [`04_continuous_training_orchestration_dataform_spark_and_kfp`](./04_continuous_training_orchestration_dataform_spark_and_kfp/README.md) | Closed-loop retraining comparing **Scheduled Queries** vs. **Dataform (`SQLX`)** vs. **SQL/Spark Stored Procedures** vs. **Agent Platform `KFP v2` Pipelines**. |

---

## Official BigQuery Documentation References

| Guide / Syntax Reference | Official URL |
| :--- | :--- |
| **Manage BigQuery ML Models in Vertex AI / Agent Platform** | [https://docs.cloud.google.com/bigquery/docs/managing-models-vertex](https://docs.cloud.google.com/bigquery/docs/managing-models-vertex) |
| **Model Monitoring Overview in BigQuery ML** | [https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview) |
| **ML.FEATURES_AT_TIME Syntax** | [https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-features-at-time](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-features-at-time) |
| **ML.VALIDATE_DATA_SKEW Syntax** | [https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew) |
