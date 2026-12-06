-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.2 Exercise [LIVE-CORE, Break-It #15b]: Audit safety block rates per agent tier.
-- TODO:
--   1. Group safety events by `medallion_tier` and `agent_name`.
--   2. Compute `SAFE_DIVIDE(armor_blocks, total_screens)` as `block_rate`.
--   3. Flag rows with `block_rate > 0.05` as `'ALERT_HIGH_BLOCK_RATE'`.

WITH starter_events AS (
  SELECT 'gold' AS medallion_tier, 'gold_revenue_agent' AS agent_name, 'MATCH_NOT_FOUND' AS verdict, 1 AS dlp_hits UNION ALL
  SELECT 'gold', 'gold_revenue_agent', 'MATCH_FOUND', 2 UNION ALL
  SELECT 'silver', 'silver_steward_agent', 'MATCH_NOT_FOUND', 0
)
SELECT
  medallion_tier,
  agent_name,
  COUNT(*) AS total_screens,
  SUM(dlp_hits) AS total_dlp_hits,
  'TODO_COMPUTE_ALERT' AS alert_status
FROM starter_events
GROUP BY medallion_tier, agent_name
ORDER BY medallion_tier, agent_name;
