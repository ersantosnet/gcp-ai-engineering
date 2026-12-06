-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.4 Solution [LIVE-CORE]: Deduplicated, validated, email-masked pushdown summary
-- for Connected Sheets and Looker Studio Pro.

WITH raw_events AS (
  SELECT 'ORD-1' AS order_id, 'us-central1' AS region, 'COMPLETED' AS status, NUMERIC '150.00' AS total_usd, 'alice@acme.example.com' AS contact_email, TIMESTAMP '2026-06-01 10:00:00+00' AS event_ts
  UNION ALL
  SELECT 'ORD-1', 'us-central1', 'COMPLETED', NUMERIC '155.00', 'alice@acme.example.com', TIMESTAMP '2026-06-01 10:05:00+00'
  UNION ALL
  SELECT 'ORD-2', 'us-central1', 'COMPLETED', NUMERIC '-20.00', 'bob@acme.example.com', TIMESTAMP '2026-06-02 08:00:00+00'
  UNION ALL
  SELECT 'ORD-3', 'us-east1', 'CANCELLED', NUMERIC '300.00', 'carol@acme.example.com', TIMESTAMP '2026-06-02 09:00:00+00'
  UNION ALL
  SELECT 'ORD-4', 'us-east1', 'COMPLETED', NUMERIC '240.00', 'dave@acme.example.com', TIMESTAMP '2026-06-03 11:00:00+00'
),
deduped AS (
  SELECT
    order_id,
    region,
    status,
    total_usd,
    CONCAT('XXXXX@', SPLIT(contact_email, '@')[SAFE_OFFSET(1)]) AS masked_email
  FROM raw_events
  WHERE total_usd >= NUMERIC '0'
    AND status = 'COMPLETED'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY event_ts DESC) = 1
)
SELECT
  region,
  COUNT(*) AS order_count,
  SUM(total_usd) AS recognized_usd,
  ANY_VALUE(masked_email) AS sample_masked_email
FROM deduped
GROUP BY region
ORDER BY recognized_usd DESC, region ASC
LIMIT 25;
