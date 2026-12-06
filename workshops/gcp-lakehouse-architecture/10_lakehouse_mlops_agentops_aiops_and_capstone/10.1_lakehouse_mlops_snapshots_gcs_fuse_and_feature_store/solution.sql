-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.1 Solution [LIVE-CORE]: Feature-level PSI drift & regional basket skew audit.

WITH baseline_vs_serving AS (
  SELECT 'avg_basket_usd' AS feature_name, 'low' AS bucket, 0.30 AS train_share, 0.15 AS serve_share UNION ALL
  SELECT 'avg_basket_usd', 'mid', 0.45, 0.40 UNION ALL
  SELECT 'avg_basket_usd', 'high', 0.25, 0.45 UNION ALL
  SELECT 'order_frequency_30d', 'low', 0.50, 0.48 UNION ALL
  SELECT 'order_frequency_30d', 'mid', 0.35, 0.36 UNION ALL
  SELECT 'order_frequency_30d', 'high', 0.15, 0.16
),
bucket_contrib AS (
  SELECT
    feature_name,
    bucket,
    GREATEST(train_share, 1e-6) AS p,
    GREATEST(serve_share, 1e-6) AS q
  FROM baseline_vs_serving
),
feature_psi AS (
  SELECT
    feature_name,
    SUM((p - q) * LN(p / q)) AS psi_score,
    MAX(ABS(p - q)) AS max_abs_share_shift
  FROM bucket_contrib
  GROUP BY feature_name
)
SELECT
  feature_name,
  ROUND(psi_score, 4) AS psi_score,
  ROUND(max_abs_share_shift, 4) AS l_inf_distance,
  CASE
    WHEN psi_score >= 0.25 THEN 'CRITICAL_RETRAIN'
    WHEN psi_score >= 0.10 THEN 'WARN_INVESTIGATE'
    ELSE 'OK_STABLE'
  END AS drift_status
FROM feature_psi
ORDER BY psi_score DESC;
