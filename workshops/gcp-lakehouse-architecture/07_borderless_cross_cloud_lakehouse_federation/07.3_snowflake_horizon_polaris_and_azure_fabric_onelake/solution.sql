-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 07.3 [LIVE-EXTERNAL] — Reference Solution SQL (Snowflake Horizon & Azure OneLake Join).

SELECT
  inv.sku_category,
  pos.store_region,
  SUM(inv.on_hand_units) AS on_hand_units,
  SUM(pos.units_sold) AS units_sold_oct,
  ROUND(
    SAFE_DIVIDE(SUM(inv.on_hand_units), NULLIF(SUM(pos.units_sold), 0)),
    3
  ) AS months_of_supply
FROM `${PROJECT_ID}.snowflake_horizon_catalog.supply_chain.inventory_iceberg` AS inv
INNER JOIN `${PROJECT_ID}.${BQ_DATASET}.ext_azure_onelake_retail_pos` AS pos
  ON inv.sku_id = pos.sku_id
WHERE inv.snapshot_date = DATE '2026-10-31'
  AND pos.sale_date BETWEEN DATE '2026-10-01' AND DATE '2026-10-31'
GROUP BY inv.sku_category, pos.store_region
HAVING SUM(pos.units_sold) > 0
ORDER BY months_of_supply ASC
LIMIT 20;
