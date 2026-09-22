-- ============================================================================
-- Exercise 03.2: Comparing Logistic Regression vs. Boosted Tree ROC-AUC
-- ============================================================================
-- TASK:
-- Write a single `UNION ALL` query using `ML.EVALUATE` that compares `precision`,
-- `recall`, `f1_score`, and `roc_auc` between `bq_ai_workshop.high_margin_product_clf`
-- (Logistic Regression) and the top trial (`trial_id = 1`) of `bq_ai_workshop.boosted_tree_margin_tuned`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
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
