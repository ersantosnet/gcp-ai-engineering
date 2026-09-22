-- ============================================================================
-- Sub-Module 03.2: Tree Ensembles, DNNs & Automated Hyperparameter Tuning
-- ============================================================================

-- 1. Train a Gradient Boosted Tree Classifier with Automated Hyperparameter Tuning
CREATE OR REPLACE MODEL `bq_ai_workshop.boosted_tree_margin_tuned`
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['is_high_margin'],
  num_trials = 4,
  max_parallel_trials = 2,
  hparam_tuning_algorithm = 'VIZIER_DEFAULT',
  hparam_tuning_objectives = ['ROC_AUC'],
  learn_rate = HPARAM_RANGE(0.05, 0.3),
  max_tree_depth = HPARAM_CANDIDATES([4, 6, 8]),
  subsample = 0.8
) AS
SELECT
  cost,
  department,
  category,
  brand,
  IF((retail_price - cost) / NULLIF(retail_price, 0) >= 0.55, 1, 0) AS is_high_margin
FROM `bq_ai_workshop.v_ecommerce_products`
WHERE retail_price > 0 AND cost > 0;

-- 2. Evaluate Model Performance Metrics using ML.EVALUATE
SELECT
  trial_id,
  precision,
  recall,
  accuracy,
  f1_score,
  log_loss,
  roc_auc
FROM ML.EVALUATE(MODEL `bq_ai_workshop.boosted_tree_margin_tuned`);
