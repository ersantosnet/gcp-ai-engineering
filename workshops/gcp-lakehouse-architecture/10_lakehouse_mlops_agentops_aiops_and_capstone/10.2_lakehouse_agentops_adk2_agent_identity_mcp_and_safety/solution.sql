-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.2 Solution [LIVE-CORE, Break-It #15b]: Safety block-rate & DLP compliance alert SQL.

WITH safety_events AS (
  SELECT 'gold' AS medallion_tier, 'gold_revenue_agent' AS agent_name, 'MATCH_NOT_FOUND' AS verdict, 1 AS dlp_hits, 1 AS dlp_seq, 2 AS ma_seq UNION ALL
  SELECT 'gold', 'gold_revenue_agent', 'MATCH_FOUND', 2, 1, 2 UNION ALL
  SELECT 'silver', 'silver_steward_agent', 'MATCH_NOT_FOUND', 0, 1, 2 UNION ALL
  SELECT 'bronze', 'bronze_triage_agent', 'MATCH_NOT_FOUND', 1, 2, 1
),
rolled AS (
  SELECT
    medallion_tier,
    agent_name,
    COUNT(*) AS total_screens,
    COUNTIF(verdict = 'MATCH_FOUND') AS armor_blocks,
    COUNTIF(dlp_seq >= ma_seq OR dlp_seq IS NULL) AS order_violations,
    SUM(dlp_hits) AS total_dlp_redactions
  FROM safety_events
  GROUP BY medallion_tier, agent_name
)
SELECT
  medallion_tier,
  agent_name,
  total_screens,
  armor_blocks,
  order_violations,
  total_dlp_redactions,
  ROUND(SAFE_DIVIDE(armor_blocks, total_screens), 4) AS block_rate,
  CASE
    WHEN order_violations > 0 THEN 'CRITICAL_DLP_ORDER_VIOLATION'
    WHEN SAFE_DIVIDE(armor_blocks, total_screens) > 0.05 THEN 'ALERT_HIGH_BLOCK_RATE'
    ELSE 'OK'
  END AS alert_status
FROM rolled
ORDER BY order_violations DESC, block_rate DESC;
