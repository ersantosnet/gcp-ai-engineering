-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.2 [LIVE-OPT-IN] — Exercise SQL Starter (Break-It #9a Silver CDC Deduplication).
-- TODO 1: Query `${PROJECT_ID}.lakehouse_bronze.datastream_orders_append` and keep only
--         the latest non-deleted row per order_id using QUALIFY ROW_NUMBER() OVER (...).
-- TODO 2: Query APPENDS() on `${PROJECT_ID}.lakehouse_bronze.orders_raw` for the past 1 hour
--         and aggregate appended count + revenue per region.

SELECT
  'TODO_IMPLEMENT_CDC_DEDUP_AND_APPENDS' AS exercise_status,
  '${BQ_REGION}' AS target_region;
