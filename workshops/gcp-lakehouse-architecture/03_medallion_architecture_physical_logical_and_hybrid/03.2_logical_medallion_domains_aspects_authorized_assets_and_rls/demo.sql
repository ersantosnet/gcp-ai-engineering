-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.2 [LIVE-CORE]: Pure Logical Medallion (Authorized Dataset/View, TVF & Single-Org RLS)
-- Writable location: ${BQ_REGION} (default us-central1).

-- 1. Single physical base table in us-central1 (1.00x storage amplification).
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.l032_orders_logical` (
  order_id STRING NOT NULL,
  customer_id STRING NOT NULL,
  region STRING NOT NULL,
  channel STRING NOT NULL,
  status STRING NOT NULL,
  total_usd NUMERIC NOT NULL,
  order_date DATE NOT NULL
)
PARTITION BY order_date
CLUSTER BY region, status
OPTIONS (
  description = 'Lesson 03.2 single-copy table exposed via logical Silver/Gold layers and RLS'
);

INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.l032_orders_logical`
  (order_id, customer_id, region, channel, status, total_usd, order_date)
VALUES
  ('ORD-3201', 'CUST-201', 'us-central1', 'web', 'COMPLETED', NUMERIC '195.00', DATE '2026-06-01'),
  ('ORD-3202', 'CUST-202', 'us-east1', 'mobile', 'COMPLETED', NUMERIC '320.50', DATE '2026-06-01'),
  ('ORD-3203', 'CUST-203', 'europe-west4', 'store_pos', 'CANCELLED', NUMERIC '45.00', DATE '2026-06-02');

-- 2. Logical Silver schema destined to be registered once as an Authorized Dataset
--    (consumes 1 slot instead of 1-per-view toward the 2,500-resource dataset ACL ceiling).
CREATE SCHEMA IF NOT EXISTS `${PROJECT_ID}.lakehouse_silver`
OPTIONS (
  location = '${BQ_REGION}',
  description = 'Logical Silver authorized dataset grouping curated views'
);

CREATE OR REPLACE VIEW `${PROJECT_ID}.lakehouse_silver.l032_completed_orders_v`
OPTIONS (
  description = 'Logical Silver view filtering completed orders without duplicating storage'
)
AS
SELECT
  order_id,
  customer_id,
  region,
  channel,
  total_usd,
  order_date
FROM `${PROJECT_ID}.${BQ_DATASET}.l032_orders_logical`
WHERE status = 'COMPLETED';

-- 3. Parameterized Table-Valued Function (Authorized Routine pattern).
--    Break-It #5c warning: re-running CREATE OR REPLACE expires routine authorization on the
--    source dataset (stale ACL entry clears within 24h; remove manually to re-authorize immediately).
CREATE OR REPLACE TABLE FUNCTION `${PROJECT_ID}.lakehouse_silver.l032_orders_by_region`(
  target_region STRING
)
OPTIONS (
  description = 'Parameterized TVF returning regional completed order metrics'
)
AS (
  SELECT
    region,
    channel,
    COUNT(*) AS order_count,
    SUM(total_usd) AS revenue_usd
  FROM `${PROJECT_ID}.${BQ_DATASET}.l032_orders_logical`
  WHERE status = 'COMPLETED'
    AND region = target_region
  GROUP BY region, channel
);

-- 4. Single-organization Row-Level Security policy.
--    Automatically grants system-managed roles/bigquery.filteredDataViewer (never assign manually).
--    Keep RLS strictly within one organization (see Lesson 03.4 Break-It #6 for cross-org sharing).
--    Scoped dynamically to SESSION_USER() (matching `data/seed_lakehouse_tables.sql`) so live runs
--    pass Cloud Identity domain validation and Org Policies without hardcoding real emails.
EXECUTE IMMEDIATE FORMAT(
  """
  CREATE OR REPLACE ROW ACCESS POLICY rls_l032_us_central1
  ON `%s.%s.l032_orders_logical`
  GRANT TO ('%s%s')
  FILTER USING (region = 'us-central1')
  """,
  '${PROJECT_ID}',
  '${BQ_DATASET}',
  IF(ENDS_WITH(SESSION_USER(), '.gserviceaccount.com'), 'serviceAccount:', 'user:'),
  SESSION_USER()
);

-- 5. Reference production group-scoped DCL (commented so live runs never hit 400 BadRequest on
--    non-existent synthetic groups; substitute real Cloud Identity groups in your organization):
-- CREATE OR REPLACE ROW ACCESS POLICY rls_l032_steward_all
-- ON `${PROJECT_ID}.${BQ_DATASET}.l032_orders_logical`
-- GRANT TO ('group:data-stewards@acme.example.com')
-- FILTER USING (TRUE);
--
-- GRANT `roles/bigquery.dataViewer`
-- ON SCHEMA `${PROJECT_ID}.lakehouse_silver`
-- TO 'group:us-central-analysts@acme.example.com';

-- 6. Verify logical view and TVF execution under caller privileges.
SELECT
  region,
  channel,
  order_count,
  revenue_usd
FROM `${PROJECT_ID}.lakehouse_silver.l032_orders_by_region`('us-central1')
ORDER BY channel;
