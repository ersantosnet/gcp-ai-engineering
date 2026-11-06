# 07.2 — Unified Model Registry (`MODEL_REGISTRY='VERTEX_AI'`), Version Aliases (`champion`/`challenger`), `EXPORT MODEL` & Hybrid Serving

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames | **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference

> ⏱️ **Estimated Time:** 30–40 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Connects directly to **Module 03 (`BOOSTED_TREE_CLASSIFIER` on `v_ecommerce_products`)**, **Module 04 (`ARIMA_PLUS_XREG` on `v_daily_category_sales`)**, and **Module 05 (`bigframes.ml` `model.to_gbq()`)** by registering warehouse-trained models into **Agent Platform Model Registry** with semantic aliases (`['champion', 'challenger']`) and comparing **In-Warehouse Batch (`ML.PREDICT`)** against **Online Endpoints (`ScaleToZeroSpec` vs. `DeploymentResourcePool` Co-Hosting)**.

## 🎯 Learning Objectives

By completing **07.2 — Unified Model Registry (`MODEL_REGISTRY='VERTEX_AI'`), Version Aliases (`champion`/`challenger`), `EXPORT MODEL` & Hybrid Serving**, you will be able to:
1. **Connect Warehouse AI/ML to Production MLOps:** Operationalize the `bq_ai_workshop` tables and models from Modules 01–06 without data duplication.
2. **Compare All Competing Options ("More Than One Way To Do It"):** Use the structured trade-off matrix below to choose between in-warehouse SQL functions and managed **Gemini Enterprise Agent Platform** services based on latency SLAs, scale, and TCO.
3. **Execute & Verify End-to-End Code:** Run the annotated GoogleSQL (`demo.sql`), Python/BigFrames runner (`demo.py`), interactive notebook (`demo.ipynb`), and hands-on exercise (`exercise.sql` & `solution.sql`).

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect the quantitative multi-option trade-off table locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API** and **Vertex AI / Agent Platform API** enabled (`bq_ai_workshop` schema).

---

## 1. Architecture & Seamless Connection to Modules 01–06

```mermaid
flowchart LR
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT1["Option 1: - In-Warehouse Batch Serving (`ML.PREDICT` / `AI.PREDICT` / `ML.FORECAST`)"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT2["Option 2: - Agent Platform Online `Endpoint` via `MODEL_REGISTRY = 'VERTEX_AI'` + `ScaleToZeroSpec`"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT3["Option 3: - Agent Platform `DeploymentResourcePool` (Multi-Model Co-Hosting)"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT4["Option 4: - `EXPORT MODEL` to Cloud Storage (`ML_TF_SAVED_MODEL` / `ML_XGBOOST_BOOSTER`)"]
```

---

## 2. Multi-Option Trade-Off & Decision Matrix ("More Than One Way To Do It")

| Option / Pattern | SQL / SDK Syntax & Resource | Latency & Scale Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **In-Warehouse Batch Serving (`ML.PREDICT` / `AI.PREDICT` / `ML.FORECAST`)** | Distributed BigQuery Slots over Columnar Storage | 1–15s for millions of rows (analytical batch) | BigQuery SQL bytes / slot reservation (\$0 idle VM cost!) | Zero data movement out of `bq_ai_workshop`, automatically executes embedded `TRANSFORM(...)` clauses, scales effortlessly to 100M+ rows | 1–3 second minimum SQL query startup latency makes it unsuitable for `<20ms` synchronous web checkout calls | Nightly churn scoring, catalog price optimization (`v_ecommerce_products`), and demand forecasts (`v_daily_category_sales`) |
| **Agent Platform Online `Endpoint` via `MODEL_REGISTRY = 'VERTEX_AI'` + `ScaleToZeroSpec`** | `CREATE MODEL ... OPTIONS(model_registry='VERTEX_AI', vertex_ai_model_id=...)` | `~5–15ms` warm inference (`10–25s` cold start after idle) | **\$0 when scaled to zero**; VM replica rate when active | One-line SQL registration (`MODEL_REGISTRY='VERTEX_AI'`) makes your BQML or `bigframes.ml` model immediately deployable to a low-latency REST/gRPC `Endpoint` | First request after `idle_scaledown_period` incurs container wake-up delay | Spiky online microservice APIs, internal tools, and regional B2B endpoints |
| **Agent Platform `DeploymentResourcePool` (Multi-Model Co-Hosting)** | Multiple registered BQML / Sklearn / XGBoost models sharing one VM pool | **0 ms cold start** (`~5–12ms` p99) | **~\$7–\$15/model/month** when packing 20–50 models | **Cuts multi-model online serving TCO by 70–95%** while keeping all co-hosted models warm 24/7 with zero cold start | Shared node CPU/RAM ceiling across co-hosted models | Serving 10–50+ regional or category-specific BQML / BigFrames models online simultaneously |
| **`EXPORT MODEL` to Cloud Storage (`ML_TF_SAVED_MODEL` / `ML_XGBOOST_BOOSTER`)** | `EXPORT MODEL ... OPTIONS(URI='gs://...')` | Sub-millisecond in-process (Cloud Run / GKE / Edge) | GCS storage (\$0.02/GB/mo) + target runtime | Exports both the trained model weights AND the `/transform` TensorFlow SavedModel preprocessing graph for portable container or edge execution | Requires managing your own serving container lifecycle outside Model Registry | Air-gapped edge inference, on-device deployment, or custom FastAPI/Cloud Run microservices |

---

## 3. Production GoogleSQL & Agent Platform Blueprint

```sql
-- ============================================================================
-- Lesson 07.2: Unified Model Registry (MODEL_REGISTRY='VERTEX_AI'), Version Aliases,
--              EXPORT MODEL & Hybrid Batch/Online Serving
-- Connects to: `bq_ai_workshop.v_ecommerce_products` (Mod 03 & Mod 05)
-- ============================================================================

-- 1. Train & Register a BQML Model directly into Agent Platform Model Registry
--    with semantic Version Aliases ('champion', 'production')
CREATE OR REPLACE MODEL `bq_ai_workshop.high_margin_product_clf_v1`
TRANSFORM (
  ML.STANDARD_SCALER(retail_price) OVER () AS scaled_price,
  ML.STANDARD_SCALER(cost) OVER () AS scaled_cost,
  category,
  department,
  IF(retail_price - cost > 25.0, 1, 0) AS is_high_margin
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['is_high_margin'],
  model_registry = 'VERTEX_AI',
  vertex_ai_model_id = 'bq_ecommerce_high_margin_classifier',
  vertex_ai_model_version_aliases = ['champion', 'production-v1']
) AS
SELECT retail_price, cost, category, department
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price IS NOT NULL AND cost IS NOT NULL;

-- 2. Register an existing BQML model post-creation (or update aliases to 'challenger') via ALTER MODEL
ALTER MODEL `bq_ai_workshop.high_margin_product_clf_v1`
SET OPTIONS (
  vertex_ai_model_version_aliases = ['champion', 'verified-prod']
);

-- 3. Export the BQML Model (including its automatic `/transform` preprocessing graph!) to Cloud Storage
-- EXPORT MODEL `bq_ai_workshop.high_margin_product_clf_v1`
-- OPTIONS (URI = 'gs://enterprise-mlops-staging/exported_bqml_models/high_margin_v1/');

-- 4. Run In-Warehouse Batch Inference via ML.PREDICT (Zero-Copy Batch Mode)
SELECT
  product_id,
  product_name,
  category,
  retail_price,
  predicted_is_high_margin,
  predicted_is_high_margin_probs[OFFSET(0)].prob AS high_margin_confidence
FROM ML.PREDICT(
  MODEL `bq_ai_workshop.high_margin_product_clf_v1`,
  (SELECT * FROM `bq_ai_workshop.v_ecommerce_products` LIMIT 25)
);
```

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.ipynb`](./demo.ipynb)** — Interactive BigQuery Studio / Colab Enterprise Notebook (`%%bigquery` + `bigframes` + Trade-Off Chart + `df_exercise` & `df_solution`).
2. **[`demo.sql`](./demo.sql)** — Annotated GoogleSQL script operating directly on `bq_ai_workshop`.
3. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
4. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** & **[`exercise.py`](./exercise.py) & [`solution.py`](./solution.py)** — Hands-on MLOps challenge and verified reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Official URL |
| :--- | :--- |
| [Manage BigQuery ML Models in Vertex AI / Agent Platform Model Registry](https://docs.cloud.google.com/bigquery/docs/managing-models-vertex) | `managing-models-vertex` |
| [ALTER MODEL Statement Syntax (vertex_ai_model_id & Aliases)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-alter-model) | `bigqueryml-syntax-alter-model` |
| [Export BigQuery ML Models to Cloud Storage (EXPORT MODEL)](https://docs.cloud.google.com/bigquery/docs/exporting-models) | `exporting-models` |
| [BigFrames ML Model Persistence (to_gbq & read_gbq_model)](https://docs.cloud.google.com/bigquery/docs/bigframes-ml-intro) | `bigframes-ml-intro` |
| [Agent Platform DeploymentResourcePool (Multi-Model Co-Hosting)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.deploymentResourcePools) | `projects.locations.deploymentResourcePools` |
