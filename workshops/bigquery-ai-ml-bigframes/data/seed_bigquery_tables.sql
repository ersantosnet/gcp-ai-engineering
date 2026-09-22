-- ============================================================================
-- BigQuery AI, BQML, Vector Search & BigFrames Workshop — Schema & Data Seeder
-- Dataset: `bq_ai_workshop`
-- Grounded in NotebookLM: BigQuery Docs — P1 (12841aa1-4b61-4955-9146-ed32fafadf02)
-- ============================================================================

-- 1. Create the Workshop Dataset (if not exists)
CREATE SCHEMA IF NOT EXISTS `bq_ai_workshop`
OPTIONS (
  location = 'US',
  description = 'Hands-on workshop dataset for BigQuery AI, BQML, Vector Search, and BigFrames'
);

-- 2. Seed Enterprise Support Tickets Table (Used in Modules 01 & 02)
CREATE OR REPLACE TABLE `bq_ai_workshop.support_tickets` AS
SELECT * FROM UNNEST([
  STRUCT(
    'TCK-1001' AS ticket_id, 'Enterprise' AS customer_tier, 'BigQuery Vector Search' AS product_area,
    185000.0 AS arr_usd,
    'Urgent: Our TREE_AH vector index rebuild took 42 minutes after bulk inserting 1.2M embeddings. Need STORING() and autonomous embedding guidance.' AS ticket_text
  ),
  STRUCT(
    'TCK-1002', 'Enterprise', 'BigQuery ML Forecasting', 240000.0,
    'Migrating 4,500 retail SKU forecasts to AI.FORECAST (TimesFM 2.5) and ARIMA_PLUS_XREG with promotional regressors and US holidays.'
  ),
  STRUCT(
    'TCK-1003', 'Mid-Market', 'BigFrames Python', 64000.0,
    'Calling df.to_pandas() on our 80GB clickstream table caused OOM in Colab. Need ordering_mode=partial and bigframes.ml.cluster.KMeans.'
  ),
  STRUCT(
    'TCK-1004', 'Growth', 'Billing & Slot Reservations', 28000.0,
    'We want to estimate Gemini token usage with AI.COUNT_TOKENS before running AI.GENERATE across 500,000 customer reviews.'
  ),
  STRUCT(
    'TCK-1005', 'Enterprise', 'BigLake & Spark', 310000.0,
    'Critical outage risk: Nightly Apache Spark stored procedure reading BigLake Iceberg tables failed with connection IAM error.'
  )
]);

-- 3. Seed E-Commerce Product Catalog View from `bigquery-public-data.thelook_ecommerce`
CREATE OR REPLACE VIEW `bq_ai_workshop.v_ecommerce_products` AS
SELECT
  id AS product_id,
  name AS product_name,
  category,
  brand,
  department,
  ROUND(retail_price, 2) AS retail_price,
  ROUND(cost, 2) AS cost,
  CONCAT(name, ' — Brand: ', IFNULL(brand, 'Generic'), ', Category: ', IFNULL(category, 'General'), ' (', department, ')') AS rich_description
FROM `bigquery-public-data.thelook_ecommerce.products`
WHERE name IS NOT NULL
LIMIT 5000;

-- 4. Seed News Articles View from `bigquery-public-data.bbc_news` (For Embeddings & Vector Search)
CREATE OR REPLACE VIEW `bq_ai_workshop.v_bbc_articles` AS
SELECT
  filename AS article_id,
  category,
  title,
  SUBSTR(body, 1, 1500) AS article_excerpt
FROM `bigquery-public-data.bbc_news.fulltext`
WHERE body IS NOT NULL;

-- 5. Seed Daily Retail Time-Series View from `bigquery-public-data.iowa_liquor_sales`
CREATE OR REPLACE VIEW `bq_ai_workshop.v_daily_category_sales` AS
SELECT
  date AS sale_date,
  category_name,
  ROUND(SUM(sale_dollars), 2) AS total_sales_usd,
  SUM(bottles_sold) AS total_bottles
FROM `bigquery-public-data.iowa_liquor_sales.sales`
WHERE date BETWEEN DATE('2023-01-01') AND DATE('2024-06-30')
  AND category_name IN ('AMERICAN VODKAS', 'CANADIAN WHISKIES', 'STRAIGHT BOURBON WHISKIES', 'BLENDED WHISKIES')
GROUP BY sale_date, category_name;
