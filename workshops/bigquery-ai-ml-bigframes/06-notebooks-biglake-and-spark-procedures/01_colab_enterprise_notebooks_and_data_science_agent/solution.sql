-- ============================================================================
-- Reference Solution (01_colab_enterprise_notebooks_and_data_science_agent)
-- ============================================================================
-- ============================================================================
DECLARE min_churn_risk_tenure INT64 DEFAULT 12;

SELECT
  c.plan_tier,
  COUNT(DISTINCT c.customer_id) AS customers_under_tenure_threshold,
  ROUND(AVG(c.churned) * 100, 2) AS churn_rate_pct,
  ROUND(AVG(c.support_calls_90d), 2) AS avg_support_calls
FROM `bq_ai_workshop.customer_churn_tabular` AS c
WHERE c.tenure_months <= min_churn_risk_tenure
GROUP BY c.plan_tier
ORDER BY churn_rate_pct DESC;
