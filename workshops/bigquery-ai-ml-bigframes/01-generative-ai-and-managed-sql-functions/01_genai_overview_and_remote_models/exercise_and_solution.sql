-- ============================================================================
-- Exercise 01.1: Registering Foundation & Open Remote Models
-- ============================================================================
-- TASK:
-- 1. Explore the `bigquery-public-data.bbc_news.fulltext` table using `ML.DESCRIBE_DATA`
--    and sample 5 rows.
-- 2. Create a remote model `bq_ai_workshop.gemini_pro_remote` using the `'DEFAULT'`
--    connection pointing to `endpoint = 'gemini-2.5-pro'`.

-- TODO: Write your SQL below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS `bq_ai_workshop`;

SELECT *
FROM ML.DESCRIBE_DATA(
  (SELECT category, title, SUBSTR(body, 1, 500) AS snippet FROM `bigquery-public-data.bbc_news.fulltext` LIMIT 500)
);

SELECT filename, category, title
FROM `bigquery-public-data.bbc_news.fulltext`
LIMIT 5;

CREATE OR REPLACE MODEL `bq_ai_workshop.gemini_pro_remote`
REMOTE WITH CONNECTION DEFAULT
OPTIONS (
  endpoint = 'gemini-2.5-pro'
);
