-- ============================================================================
-- Reference Solution (01_genai_overview_and_remote_models)
-- ============================================================================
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
  endpoint = 'gemini-4-argon'
);
