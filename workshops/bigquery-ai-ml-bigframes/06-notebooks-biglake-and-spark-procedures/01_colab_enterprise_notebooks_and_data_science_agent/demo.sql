-- ============================================================================
-- Sub-Module 06.1: Queries Executed via %%bigquery Magics & Scheduled Notebooks
-- ============================================================================

-- 1. Parameterized SQL Pattern Used Inside Colab Enterprise (%%bigquery df --params $params)
DECLARE min_price FLOAT64 DEFAULT 50.0;
DECLARE target_tier STRING DEFAULT 'Enterprise';

SELECT
  t.customer_tier,
  t.category,
  COUNT(*) AS ticket_volume,
  ROUND(AVG(c.monthly_spend_usd), 2) AS avg_customer_spend
FROM `bq_ai_workshop.support_tickets` AS t
JOIN `bq_ai_workshop.customer_churn_tabular` AS c
  ON t.customer_tier = c.plan_tier
WHERE c.monthly_spend_usd >= min_price
  AND t.customer_tier = target_tier
GROUP BY t.customer_tier, t.category
ORDER BY ticket_volume DESC;

-- 2. Audit Scheduled Notebook Jobs via INFORMATION_SCHEMA.JOBS
SELECT
  job_id,
  user_email,
  creation_time,
  total_bytes_billed,
  labels
FROM `region-us`.INFORMATION_SCHEMA.JOBS
WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND EXISTS (
    SELECT 1 FROM UNNEST(labels) AS l
    WHERE l.key = 'JobType' AND l.value LIKE '%notebook%'
  )
ORDER BY creation_time DESC
LIMIT 20;
