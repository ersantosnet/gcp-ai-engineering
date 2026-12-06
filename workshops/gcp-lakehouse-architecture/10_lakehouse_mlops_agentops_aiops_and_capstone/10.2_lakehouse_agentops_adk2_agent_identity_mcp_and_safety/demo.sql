-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.2 [LIVE-CORE, Break-It #15b]: BigQuery Agent Analytics (`agent_events`) telemetry.
-- Co-located in `${BQ_REGION}` (default `us-central1`).

CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.agent_events` (
  event_ts TIMESTAMP NOT NULL,
  session_id STRING NOT NULL,
  agent_name STRING NOT NULL,
  medallion_tier STRING NOT NULL,
  spiffe_id STRING NOT NULL,
  event_type STRING NOT NULL,
  tool_name STRING,
  dlp_findings_count INT64,
  model_armor_verdict STRING,
  latency_ms FLOAT64,
  attributes_json JSON
)
PARTITION BY DATE(event_ts)
CLUSTER BY medallion_tier, agent_name, event_type
OPTIONS (
  description = 'BigQuery Agent Analytics telemetry table for Lakehouse AgentOps'
);

-- 1. Summarize tool usage, DLP redaction totals, and Model Armor block rates
SELECT
  medallion_tier,
  agent_name,
  event_type,
  COUNT(*) AS event_count,
  COALESCE(SUM(dlp_findings_count), 0) AS total_dlp_redactions,
  COUNTIF(model_armor_verdict = 'MATCH_FOUND') AS armor_blocks,
  ROUND(AVG(latency_ms), 2) AS avg_latency_ms
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
WHERE event_ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
GROUP BY medallion_tier, agent_name, event_type
ORDER BY event_count DESC
LIMIT 50;

-- 2. Verify Break-It #15b invariant: every Model Armor screen follows DLP de-identification
WITH sample_safety_trace AS (
  SELECT 'sess-001' AS session_id, 1 AS step_order, 'dlp_deidentify' AS stage, 'OK' AS verdict UNION ALL
  SELECT 'sess-001', 2, 'model_armor', 'MATCH_NOT_FOUND' UNION ALL
  SELECT 'sess-002', 1, 'dlp_deidentify', 'OK' UNION ALL
  SELECT 'sess-002', 2, 'model_armor', 'MATCH_FOUND' UNION ALL
  SELECT 'sess-bad', 1, 'model_armor', 'MATCH_FOUND' UNION ALL
  SELECT 'sess-bad', 2, 'dlp_deidentify', 'OK'
),
ordered AS (
  SELECT
    session_id,
    MIN(IF(stage = 'dlp_deidentify', step_order, NULL)) AS dlp_step,
    MIN(IF(stage = 'model_armor', step_order, NULL)) AS armor_step
  FROM sample_safety_trace
  GROUP BY session_id
)
SELECT
  session_id,
  dlp_step,
  armor_step,
  (dlp_step IS NOT NULL AND armor_step IS NOT NULL AND dlp_step < armor_step) AS order_compliant
FROM ordered
ORDER BY session_id ASC;
