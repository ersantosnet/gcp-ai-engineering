-- ============================================================================
-- Reference Solution (02_tree_ensembles_dnn_and_hyperparameter_tuning)
-- ============================================================================
-- ============================================================================
SELECT
  'Logistic Regression (with TRANSFORM)' AS model_name,
  precision,
  recall,
  f1_score,
  roc_auc
FROM ML.EVALUATE(MODEL `bq_ai_workshop.high_margin_product_clf`)
UNION ALL
SELECT
  'Boosted Tree (Tuned Trial #1)' AS model_name,
  precision,
  recall,
  f1_score,
  roc_auc
FROM ML.EVALUATE(MODEL `bq_ai_workshop.boosted_tree_margin_tuned`)
WHERE trial_id = 1;
