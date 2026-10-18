-- ============================================================================
-- Sub-Module 03.6: Zero-Shot Tabular Foundation Model (TabFM) vs Boosted Trees
-- ============================================================================

-- 1. Prepare a Context Cohort (Labeled Reference Rows) & Target Cohort (Cold-Start Rows)
WITH labeled_context AS (
  SELECT
    ticket_id,
    customer_tier,
    arr_usd,
    product_area,
    IF(arr_usd >= 50000 AND customer_tier = 'Enterprise', 1, 0) AS high_retention_risk
  FROM `bq_ai_workshop.support_tickets`
  WHERE MOD(ABS(FARM_FINGERPRINT(ticket_id)), 10) < 7
),
target_cohort AS (
  SELECT
    ticket_id,
    customer_tier,
    arr_usd,
    product_area
  FROM `bq_ai_workshop.support_tickets`
  WHERE MOD(ABS(FARM_FINGERPRINT(ticket_id)), 10) >= 7
)
-- 2. Zero-Shot Tabular Foundation Model Inference (TabFM) over Structured Columns
SELECT
  t.ticket_id,
  t.customer_tier,
  t.arr_usd,
  t.product_area,
  AI.GENERATE_INT(
    CONCAT(
      'Using TabFM in-context tabular reasoning for tier=', t.customer_tier,
      ', arr_usd=', CAST(t.arr_usd AS STRING),
      ', area=', t.product_area,
      ', predict high_retention_risk (0 or 1):'
    ),
    endpoint => 'gemini-3.8-flash'
  ).result AS predicted_risk_label
FROM target_cohort AS t
LIMIT 10;

-- 3. Supervised Baseline Comparison: Train a Boosted Tree Classifier when >1,000 rows exist
CREATE OR REPLACE MODEL `bq_ai_workshop.retention_risk_xgb`
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['high_retention_risk'],
  max_iterations = 20,
  learn_rate = 0.1
) AS
SELECT
  customer_tier,
  arr_usd,
  product_area,
  IF(arr_usd >= 50000 AND customer_tier = 'Enterprise', 1, 0) AS high_retention_risk
FROM `bq_ai_workshop.support_tickets`;
