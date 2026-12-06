-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.1 Solution [LIVE-CORE]: Zero-Copy QA Clone, 14-Day Audit Snapshot & Delta Diff.

CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.l031_ex_qa_clone`
CLONE `${PROJECT_ID}.lakehouse_bronze.l031_orders_base`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 48 HOUR),
  description = 'Lesson 03.1 solution writable QA clone (48h TTL)'
);

INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.l031_ex_qa_clone`
  (order_id, customer_id, region, status, total_usd, order_date)
VALUES
  ('ORD-3199-EX', 'CUST-199', 'us-central1', 'COMPLETED', NUMERIC '540.00', DATE '2026-06-03');

CREATE SNAPSHOT TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.l031_ex_audit_snap`
CLONE `${PROJECT_ID}.lakehouse_bronze.l031_orders_base`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 14 DAY),
  description = 'Lesson 03.1 solution immutable 14-day compliance snapshot'
);

-- Identify delta rows introduced strictly inside the QA clone relative to the immutable snapshot.
SELECT
  c.order_id,
  c.region,
  c.status,
  c.total_usd,
  'ADDED_IN_CLONE' AS delta_status
FROM `${PROJECT_ID}.${BQ_DATASET}.l031_ex_qa_clone` AS c
LEFT OUTER JOIN `${PROJECT_ID}.${BQ_DATASET}.l031_ex_audit_snap` AS s
  ON c.order_id = s.order_id
WHERE s.order_id IS NULL
ORDER BY c.order_id;
