-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.3 [LIVE-EXTERNAL] — Exercise SQL Stub (Snowflake Horizon & Azure OneLake Join).
-- TODO:
--   1. Join `${PROJECT_ID}.snowflake_horizon_catalog.supply_chain.inventory_iceberg` (`inv`)
--      with `${PROJECT_ID}.${BQ_DATASET}.ext_azure_onelake_retail_pos` (`pos`) on `sku_id`.
--   2. Restrict `inv.snapshot_date = DATE '2026-10-31'` and `pos.sale_date` to October 2026.
--   3. Flag low-stock categories using `SAFE_DIVIDE(SUM(inv.on_hand_units), NULLIF(SUM(pos.units_sold), 0))`
--      as `months_of_supply` and return the 20 tightest category/region pairs.

SELECT
  inv.sku_category,
  SUM(inv.on_hand_units) AS on_hand_units
FROM `${PROJECT_ID}.snowflake_horizon_catalog.supply_chain.inventory_iceberg` AS inv
WHERE inv.snapshot_date = DATE '2026-10-31'
GROUP BY inv.sku_category
LIMIT 10;
