-- ============================================================================
-- Sub-Module 01.5: Token Estimation (AI.COUNT_TOKENS), Cost Control & Optimization
-- ============================================================================

-- 1. Pre-Flight Token & Cost Audit using AI.COUNT_TOKENS
WITH token_audit AS (
  SELECT
    ticket_id,
    customer_tier,
    AI.COUNT_TOKENS(
      CONCAT('Extract root cause and severity: ', ticket_text),
      connection_id => 'DEFAULT',
      endpoint => 'gemini-2.5-flash'
    ) AS input_tokens
  FROM `bq_ai_workshop.support_tickets`
)
SELECT
  COUNT(*) AS total_rows,
  SUM(input_tokens) AS total_prompt_tokens,
  ROUND(AVG(input_tokens), 1) AS avg_tokens_per_row,
  -- Example cost calculation at $0.15 per 1M input tokens for Gemini Flash
  ROUND(SUM(input_tokens) * 0.15 / 1000000.0, 6) AS estimated_input_cost_usd
FROM token_audit;

-- 2. Cost-Optimization Pattern: Deduplicate Distinct Values in a CTE Before AI.GENERATE
WITH distinct_categories AS (
  SELECT DISTINCT category, department
  FROM `bq_ai_workshop.v_ecommerce_products`
  WHERE category IS NOT NULL
  LIMIT 15
),
enriched_categories AS (
  SELECT
    category,
    department,
    AI.GENERATE(
      CONCAT('Provide a 5-word merchandising strategy for ', department, ' - ', category),
      connection_id => 'DEFAULT',
      endpoint => 'gemini-2.5-flash'
    ).result AS merchandising_strategy
  FROM distinct_categories
)
SELECT
  p.product_id,
  p.product_name,
  p.category,
  e.merchandising_strategy
FROM `bq_ai_workshop.v_ecommerce_products` AS p
JOIN enriched_categories AS e
  USING (category, department)
LIMIT 20;
