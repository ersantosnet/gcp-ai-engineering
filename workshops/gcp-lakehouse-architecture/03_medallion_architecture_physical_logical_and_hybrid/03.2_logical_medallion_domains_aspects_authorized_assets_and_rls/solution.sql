-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.2 Solution [LIVE-CORE]: Lookup-Table Single-Org RLS & Authorized-Dataset Gold View.

CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.l032_user_region_map` (
  user_email STRING NOT NULL,
  allowed_region STRING NOT NULL
)
CLUSTER BY user_email
OPTIONS (
  description = 'Single-organization entitlement lookup table for dynamic Row-Level Security'
);

INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.l032_user_region_map` (user_email, allowed_region)
VALUES
  ('analyst.central@acme.example.com', 'us-central1'),
  ('analyst.east@acme.example.com', 'us-east1');

EXECUTE IMMEDIATE FORMAT(
  """
  CREATE OR REPLACE ROW ACCESS POLICY rls_l032_dynamic_lookup
  ON `%s.%s.l032_orders_logical`
  GRANT TO ('%s%s')
  FILTER USING (
    region IN (
      SELECT m.allowed_region
      FROM `%s.%s.l032_user_region_map` AS m
      WHERE LOWER(m.user_email) = LOWER(SESSION_USER())
    )
  )
  """,
  '${PROJECT_ID}',
  '${BQ_DATASET}',
  IF(ENDS_WITH(SESSION_USER(), '.gserviceaccount.com'), 'serviceAccount:', 'user:'),
  SESSION_USER(),
  '${PROJECT_ID}',
  '${BQ_DATASET}'
);

-- Logical Gold summary view inside Authorized Dataset (0 extra source ACL entries).
CREATE OR REPLACE VIEW `${PROJECT_ID}.lakehouse_silver.l032_gold_regional_kpi_v`
OPTIONS (
  description = 'Logical Gold regional KPI view grouped under Authorized Dataset'
)
AS
SELECT
  region,
  COUNT(*) AS completed_orders,
  SUM(total_usd) AS gross_revenue_usd,
  ROUND(AVG(total_usd), 2) AS avg_order_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.l032_orders_logical`
WHERE status = 'COMPLETED'
GROUP BY region;

SELECT
  region,
  completed_orders,
  gross_revenue_usd,
  avg_order_usd
FROM `${PROJECT_ID}.lakehouse_silver.l032_gold_regional_kpi_v`
ORDER BY region;
