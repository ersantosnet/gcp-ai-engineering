-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.3 [LIVE-OPT-IN]: Gemini Enterprise BigQuery `acl_info` source-ACL schema
-- contract for Workforce Identity Pool document/row visibility propagation.

-- 1. Curated ACL-annotated BigQuery view for opt-in Gemini Enterprise `aclEnabled: "true"` indexing
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.ge_revenue_briefs_acl_v`
OPTIONS (
  description = 'Synthetic ACL-annotated Gold documents demonstrating Gemini Enterprise acl_info propagation (Lesson 09.3)'
) AS
SELECT
  o.order_id AS id,
  o.region,
  o.status,
  CONCAT('Order ', o.order_id, ' (', o.region, ', ', c.tier, '): ', CAST(o.total_usd AS STRING), ' USD') AS content,
  STRUCT(
    [
      STRUCT(
        [
          STRUCT(CAST(NULL AS STRING) AS user_id, CONCAT('region-', o.region, '-analysts@acme.example.com') AS group_id),
          STRUCT(CAST(NULL AS STRING) AS user_id, 'global-finance-auditors@acme.example.com' AS group_id)
        ] AS principals
      )
    ] AS readers
  ) AS acl_info
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw` AS o
INNER JOIN `${PROJECT_ID}.lakehouse_silver.customers` AS c
  ON o.customer_id = c.customer_id
WHERE o.status = 'COMPLETED';

-- 2. Verify effective visibility for a sample Workforce Identity principal without leaking other regions
WITH caller_identity AS (
  SELECT
    'analyst.central@acme.example.com' AS user_id,
    ['region-us-central1-analysts@acme.example.com'] AS group_ids
),
docs AS (
  SELECT
    'DOC-001' AS id,
    'us-central1' AS region,
    ['region-us-central1-analysts@acme.example.com', 'global-finance-auditors@acme.example.com'] AS reader_groups,
    CAST([] AS ARRAY<STRING>) AS reader_users
  UNION ALL
  SELECT
    'DOC-002',
    'europe-west4',
    ['region-europe-west4-analysts@acme.example.com', 'global-finance-auditors@acme.example.com'],
    CAST([] AS ARRAY<STRING>)
  UNION ALL
  SELECT
    'DOC-003',
    'us-east1',
    ['region-us-east1-analysts@acme.example.com'],
    ['analyst.central@acme.example.com']
)
SELECT
  d.id,
  d.region,
  (
    c.user_id IN UNNEST(d.reader_users)
    OR EXISTS(
      SELECT 1
      FROM UNNEST(d.reader_groups) AS g
      WHERE g IN UNNEST(c.group_ids)
    )
  ) AS caller_authorized
FROM docs AS d
CROSS JOIN caller_identity AS c
ORDER BY d.id ASC
LIMIT 25;
