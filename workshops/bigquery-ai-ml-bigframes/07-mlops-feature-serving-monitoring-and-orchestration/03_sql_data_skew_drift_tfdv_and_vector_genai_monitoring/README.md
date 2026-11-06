# 07.3 — In-Warehouse Statistical Monitoring (`ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`) & Vector/GenAI Health Audits

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames | **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference

> ⏱️ **Estimated Time:** 30–40 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Connects directly to **Module 01 (`support_tickets` & `AI.COUNT_TOKENS`)**, **Module 02 (`v_bbc_articles` & `INFORMATION_SCHEMA.VECTOR_INDEXES`)**, **Module 03 (`high_margin_product_clf_v1`)**, and **Module 04 (`v_daily_category_sales`)** by running statistical skew, drift, TFDV protobuf validation, vector index coverage auditing, and LLM token budget monitoring entirely in GoogleSQL.

## 🎯 Learning Objectives

By completing **07.3 — In-Warehouse Statistical Monitoring (`ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`) & Vector/GenAI Health Audits**, you will be able to:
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
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT1["Option 1: - `ML.VALIDATE_DATA_SKEW` (Against Cached BQML Model Stats)"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT2["Option 2: - `ML.VALIDATE_DATA_DRIFT` (Table-to-Table / Window-to-Window)"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT3["Option 3: - `ML.TFDV_DESCRIBE` + `ML.TFDV_VALIDATE` (Reusable JSON Protobuf Profiles)"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT4["Option 4: - Vector Index & GenAI Guardrail Auditing (`INFORMATION_SCHEMA.VECTOR_INDEXES` + `AI.COUNT_TOKENS`)"]
```

---

## 2. Multi-Option Trade-Off & Decision Matrix ("More Than One Way To Do It")

| Option / Pattern | SQL / SDK Syntax & Resource | Latency & Scale Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`ML.VALIDATE_DATA_SKEW` (Against Cached BQML Model Stats)** | `SELECT * FROM ML.VALIDATE_DATA_SKEW(MODEL m, TABLE serving_tbl)` | Seconds in BigQuery slots | BigQuery SQL bytes scanned (\$0 external monitor fee) | **Zero training table scan required!** Compares live serving table distributions (`serving_tbl`) against the training feature statistics automatically cached inside `MODEL m` using Jensen-Shannon Divergence & $L_\infty$ | Requires `MODEL m` to be a native BQML model (imported external ONNX/TF models do not have cached BQML training stats) | **Primary automated skew gate before or after running `ML.PREDICT` on native BQML models** |
| **`ML.VALIDATE_DATA_DRIFT` (Table-to-Table / Window-to-Window)** | `SELECT * FROM ML.VALIDATE_DATA_DRIFT(TABLE base_tbl, TABLE compare_tbl)` | Seconds in BigQuery slots | Scans both `base_tbl` and `compare_tbl` | **Works on ANY table or model** (including imported ONNX/PyTorch models from Lesson `03.5`, zero-shot `AI.FORECAST` inputs from `04.1`, and `AI.GENERATE` prompt tables from `01.2`!) | Scans both baseline and comparison tables unless pre-aggregated | Comparing this week's serving inputs against last week's window or monitoring non-BQML tables |
| **`ML.TFDV_DESCRIBE` + `ML.TFDV_VALIDATE` (Reusable JSON Protobuf Profiles)** | `ML.TFDV_VALIDATE(base_stats_json, cur_stats_json, 'SKEW' \| 'DRIFT')` | Instant validation over saved JSON stats | **Scans raw training data ONLY ONCE** (saves 10KB JSON profile!) | Computes the TensorFlow Data Validation (`DatasetFeatureStatisticsList`) JSON once via `ML.TFDV_DESCRIBE` and stores it in a metadata table; future validations compare two tiny JSON strings in milliseconds! | Returns nested JSON protocol buffer output requiring JSON path extraction | **Petabyte-scale enterprise tables where rescanning the baseline table on every check is too expensive** |
| **Vector Index & GenAI Guardrail Auditing (`INFORMATION_SCHEMA.VECTOR_INDEXES` + `AI.COUNT_TOKENS`)** | SQL Metadata & Token Pre-Flight Checks | Milliseconds (`INFORMATION_SCHEMA` metadata) | \$0 metadata query | Monitors `coverage_percentage` and `last_refresh_time` on `TREE_AH` / `IVF` vector indexes (Module 02) and enforces pre-flight `AI.COUNT_TOKENS` budget ceilings (Module 01) | Monitors index/token health rather than tabular feature distributions | Preventing stale RAG retrieval in Module 02 and runaway Gemini token bills in Module 01 |

---

## 3. Production GoogleSQL & Agent Platform Blueprint

```sql
-- ============================================================================
-- Lesson 07.3: In-Warehouse Data Skew (ML.VALIDATE_DATA_SKEW), Drift
--              (ML.VALIDATE_DATA_DRIFT), TFDV Profiles & Vector/GenAI Health
-- Connects to: Mod 01 (`support_tickets`), Mod 02 (`VECTOR_INDEXES`), Mod 03 (`v_ecommerce_products`)
-- ============================================================================

-- 1. Simulate a skewed production serving batch of e-commerce products (e.g. luxury price spike)
CREATE OR REPLACE VIEW `bq_ai_workshop.v_ecommerce_serving_batch_skewed` AS
SELECT
  product_id,
  retail_price * 2.85 AS retail_price,  -- Intentional distribution shift!
  cost * 2.10 AS cost,
  category,
  department
FROM `bq_ai_workshop.v_ecommerce_products`
LIMIT 500;

-- 2. Detect Training-Serving Skew against cached statistics inside `high_margin_product_clf_v1`
SELECT
  input,
  metric,
  threshold,
  value,
  is_anomaly
FROM ML.VALIDATE_DATA_SKEW(
  MODEL `bq_ai_workshop.high_margin_product_clf_v1`,
  TABLE `bq_ai_workshop.v_ecommerce_serving_batch_skewed`,
  STRUCT(0.15 AS categorical_default_threshold, 0.15 AS numerical_default_threshold)
)
WHERE is_anomaly = TRUE;

-- 3. Compare two arbitrary tables/windows directly using ML.VALIDATE_DATA_DRIFT
SELECT
  input,
  metric,
  threshold,
  value,
  is_anomaly
FROM ML.VALIDATE_DATA_DRIFT(
  TABLE `bq_ai_workshop.v_ecommerce_products`,
  TABLE `bq_ai_workshop.v_ecommerce_serving_batch_skewed`,
  STRUCT(0.15 AS categorical_default_threshold, 0.15 AS numerical_default_threshold)
);

-- 4. Audit Module 02 Vector Index Coverage & Refresh Health via INFORMATION_SCHEMA
SELECT
  table_name,
  index_name,
  index_status,
  coverage_percentage,
  last_refresh_time
FROM `bq_ai_workshop.INFORMATION_SCHEMA.VECTOR_INDEXES`;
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
| [Model Monitoring Overview in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview) | `model-monitoring-overview` |
| [ML.VALIDATE_DATA_SKEW Syntax & Thresholds](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew) | `bigqueryml-syntax-validate-data-skew` |
| [ML.VALIDATE_DATA_DRIFT Syntax & Thresholds](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-drift) | `bigqueryml-syntax-validate-data-drift` |
| [ML.TFDV_DESCRIBE & ML.TFDV_VALIDATE Statistics](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-tfdv-validate) | `bigqueryml-syntax-tfdv-validate` |
| [ML.DESCRIBE_DATA Feature Summary Statistics](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-describe-data) | `bigqueryml-syntax-describe-data` |
