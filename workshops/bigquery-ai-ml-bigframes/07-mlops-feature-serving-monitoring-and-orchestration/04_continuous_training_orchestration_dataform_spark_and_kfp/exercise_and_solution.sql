-- ============================================================================
-- Hands-On Exercise & Reference Solution: 07.4 — End-to-End Continuous Training (`CT`) & Lakehouse MLOps Orchestration — Scheduled Queries vs. Dataform (`SQLX`) vs. Spark Procedures vs. KFP Pipelines
-- Dataset: `bq_ai_workshop` (Connects to Modules 01–06)
-- ============================================================================

-- [EXERCISE PROMPT]:
-- Using the `bq_ai_workshop` schema from Modules 01–06, implement and verify the
-- production MLOps query pattern for 07.4.

-- [REFERENCE SOLUTION]:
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
