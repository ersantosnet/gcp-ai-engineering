-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.4 Exercise [LIVE-CORE]: Build a Connected Sheets pushdown summary query that
-- deduplicates Bronze records, filters negative amounts, and masks synthetic emails.
--
-- TODO:
--   1. Deduplicate `raw_events` by `order_id` keeping the latest `event_ts` (QUALIFY ROW_NUMBER()).
--   2. Exclude rows where `total_usd < 0` or `status != 'COMPLETED'`.
--   3. Mask `contact_email` to preserve only the domain (`CONCAT('XXXXX@', domain)`).
--   4. Group by `region` returning `order_count`, `recognized_usd`, and `sample_masked_email`.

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
)
SELECT
  order_id,
  region,
  status,
  total_usd
FROM raw_events
ORDER BY order_id ASC, event_ts DESC
LIMIT 25;
