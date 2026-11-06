# 07.4 — End-to-End Continuous Training (`CT`) & Lakehouse MLOps Orchestration — Scheduled Queries vs. Dataform (`SQLX`) vs. Spark Procedures vs. KFP Pipelines

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames | **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference

> ⏱️ **Estimated Time:** 30–40 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Serves as the **Grand Finale Synthesis across all 7 Modules (`01`–`07`)**: orchestrating an automated closed-loop MLOps pipeline over `bq_ai_workshop` where `ML.VALIDATE_DATA_SKEW` (`07.3`) detects distribution shift, refreshes BigLake/Spark features (`Mod 06` + `07.1`), retrains the Challenger model (`Mod 03/04/05`), verifies `ML.EVALUATE` against the Champion, and promotes the new `'champion'` alias (`07.2`) into production.

## 🎯 Learning Objectives

By completing **07.4 — End-to-End Continuous Training (`CT`) & Lakehouse MLOps Orchestration — Scheduled Queries vs. Dataform (`SQLX`) vs. Spark Procedures vs. KFP Pipelines**, you will be able to:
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
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT1["Option 1: - BigQuery Scheduled Queries (+ Email / PubSub Notifications)"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT2["Option 2: - Dataform in BigQuery (`SQLX` Git-Backed DAGs)"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT3["Option 3: - BigQuery Multi-Statement SQL & Apache Spark Stored Procedures"]
    BQ["bq_ai_workshop - (Modules 01–06 Assets)"] --> OPT4["Option 4: - Agent Platform Pipelines (`KFP v2` + `BigqueryCreateModelJobOp`)"]
```

---

## 2. Multi-Option Trade-Off & Decision Matrix ("More Than One Way To Do It")

| Option / Pattern | SQL / SDK Syntax & Resource | Latency & Scale Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **BigQuery Scheduled Queries (+ Email / PubSub Notifications)** | Serverless Cron SQL Dispatcher inside BigQuery | Zero infrastructure spin-up | **\$0 orchestration fee** (pay only for SQL bytes scanned) | Simplest 1-click cron scheduling for daily `ML.VALIDATE_DATA_SKEW` audits, `ML.PREDICT` batch scoring, and `CREATE OR REPLACE MODEL` retraining | Single SQL script execution—no multi-file DAG dependency graph, built-in unit test assertions, or Git PR workflow | Lightweight daily batch predictions and automated skew/drift alerting queries |
| **Dataform in BigQuery (`SQLX` Git-Backed DAGs)** | `config { type: 'operations', hasOutput: true }` + `assertions` | Serverless SQL DAG execution inside BigQuery | **\$0 Dataform orchestration fee!** | **Native Git version control, schema/row assertions, `ref()` dependency lineage**, and seamless chaining of Feature Views (`07.1`) $\rightarrow$ `CREATE MODEL` (`Mod 03/04`) $\rightarrow$ `ML.EVALUATE` $\rightarrow$ `ML.PREDICT` | Executes SQL & BigQuery Stored Procedures (requires remote functions or KFP if a step needs external GPU PyTorch containers) | **Default choice for SQL-first & BigQuery ML Continuous Training (`CT`) DAGs** |
| **BigQuery Multi-Statement SQL & Apache Spark Stored Procedures** | `CREATE PROCEDURE` (`BEGIN ... IF skew_detected THEN CREATE MODEL ... END`) + `OPTIONS(engine='SPARK')` | In-warehouse SQL control flow + Serverless Spark (`Mod 06.3`) | SQL bytes + Serverless Spark DCU seconds | Encapsulates conditional retraining (`IF EXISTS (SELECT 1 FROM ML.VALIDATE_DATA_SKEW(...) WHERE is_anomaly)`) and heavy PySpark feature transformations inside a single callable `CALL bq_ai_workshop.sp_closed_loop_retrain()` procedure | Procedural script state lives in SQL catalog unless managed via Dataform | Self-contained conditional retraining transactions combining SQL + Serverless PySpark (`Module 06.3`) |
| **Agent Platform Pipelines (`KFP v2` + `BigqueryCreateModelJobOp`)** | `@dsl.pipeline` combining `google_cloud_pipeline_components.v1.bigquery` & Vertex Endpoints | Serverless container + BigQuery job orchestration | \$0.03 per pipeline run + step compute | **Bridges BigQuery ML with external Python/GPU steps**: runs `BigqueryCreateModelJobOp` in BigQuery, evaluates via `BigqueryEvaluateModelJobOp`, syncs `FeatureOnlineStore`, and deploys the winning model to an Agent Platform Online `Endpoint` (`traffic_split`) | Requires compiling Python `@dsl.pipeline` into KFP YAML | **Full hybrid Lakehouse + Agent Platform MLOps pipelines spanning BigQuery, Online Feature Store, and Real-Time Endpoints** |

---

## 3. Production GoogleSQL & Agent Platform Blueprint

```sql
-- ============================================================================
-- Lesson 07.4: End-to-End Closed-Loop Continuous Training (CT) Stored Procedure
--              Synthesizing Modules 01–07 on `bq_ai_workshop`
-- ============================================================================

CREATE OR REPLACE PROCEDURE `bq_ai_workshop.sp_closed_loop_mlops_retrain`(
  IN skew_threshold FLOAT64,
  OUT action_taken STRING
)
BEGIN
  DECLARE anomaly_count INT64 DEFAULT 0;

  -- Step 1 (Connects to 07.3): Check if serving data exhibits statistical skew
  SET anomaly_count = (
    SELECT COUNTIF(is_anomaly = TRUE)
    FROM ML.VALIDATE_DATA_SKEW(
      MODEL `bq_ai_workshop.high_margin_product_clf_v1`,
      TABLE `bq_ai_workshop.v_ecommerce_serving_batch_skewed`,
      STRUCT(skew_threshold AS categorical_default_threshold, skew_threshold AS numerical_default_threshold)
    )
  );

  -- Step 2 (Connects to 07.1, 07.2 & Mod 03): If skew > 0, retrain Challenger & register in Vertex AI
  IF anomaly_count > 0 THEN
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
      vertex_ai_model_version_aliases = ['champion', 'retrained-auto']
    ) AS
    SELECT retail_price, cost, category, department
    FROM `bq_ai_workshop.v_ecommerce_products`
    WHERE retail_price IS NOT NULL AND cost IS NOT NULL;

    SET action_taken = FORMAT('SKEW_DETECTED (%d features): Retrained & promoted new champion version.', anomaly_count);
  ELSE
    SET action_taken = 'NO_SKEW_DETECTED: Existing champion model retained.';
  END IF;
END;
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
| [Orchestrate BigQuery ML Workflows with Vertex AI / Agent Platform Pipelines](https://docs.cloud.google.com/bigquery/docs/managing-models-vertex) | `managing-models-vertex` |
| [Model Monitoring & Automated Retraining in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview) | `model-monitoring-overview` |
| [Apache Spark Stored Procedures in BigQuery (Module 06.3 Bridge)](https://docs.cloud.google.com/bigquery/docs/spark-procedures) | `spark-procedures` |
| [Agent Platform Pipelines Introduction (KFP v2 & GCPC)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction) | `introduction` |
