-- ============================================================================
-- Sub-Module 01.2: AI.GENERATE, AI.GENERATE_TABLE & Typed Scalar Functions
-- ============================================================================

-- 1. Scalar AI.GENERATE with output_schema (Returns a strongly typed STRUCT)
SELECT
  ticket_id,
  customer_tier,
  arr_usd,
  AI.GENERATE(
    CONCAT('Analyze this support ticket and extract structured triage fields: ', ticket_text),
    endpoint => 'gemini-3.8-flash',
    output_schema => 'severity STRING, component STRING, recommended_action STRING, escalation_needed BOOL'
  ) AS triage_struct
FROM `bq_ai_workshop.support_tickets`
LIMIT 5;

-- 2. Table-Valued AI.GENERATE_TABLE (Placed in FROM clause, requires `prompt` alias)
SELECT
  ticket_id,
  severity,
  estimated_engineering_hours,
  executive_summary
FROM AI.GENERATE_TABLE(
  MODEL `bq_ai_workshop.gemini_flash_remote`,
  (
    SELECT
      ticket_id,
      CONCAT('Triage this enterprise ticket and estimate resolution hours: ', ticket_text) AS prompt
    FROM `bq_ai_workshop.support_tickets`
    LIMIT 5
  ),
  STRUCT(
    'severity STRING, estimated_engineering_hours INT64, executive_summary STRING' AS output_schema,
    0.1 AS temperature
  )
);

-- 3. Typed Scalar Functions: AI.GENERATE_BOOL, AI.GENERATE_INT, AI.GENERATE_DOUBLE
SELECT
  ticket_id,
  AI.GENERATE_BOOL(
    CONCAT('Does this ticket describe a production outage or OOM crash? ', ticket_text),
    endpoint => 'gemini-3.8-flash'
  ).result AS is_outage_or_crash,
  AI.GENERATE_INT(
    CONCAT('Estimate priority score from 1 (lowest) to 10 (highest): ', ticket_text),
    endpoint => 'gemini-3.8-flash'
  ).result AS priority_score_1_to_10,
  AI.GENERATE_DOUBLE(
    CONCAT('Estimate churn probability between 0.0 and 1.0 if unresolved: ', ticket_text),
    endpoint => 'gemini-3.8-flash'
  ).result AS churn_risk_prob
FROM `bq_ai_workshop.support_tickets`
LIMIT 5;

-- 4. Fault-Tolerant Batch Execution (`max_error_ratio`) & Live Google Search Grounding (`model_params`)
SELECT
  ticket_id,
  AI.GENERATE(
    CONCAT('Verify current GCP service status or public release advisories relevant to: ', ticket_text),
    endpoint => 'gemini-3.8-flash',
    model_params => JSON '{"tools": [{"googleSearch": {}}]}',
    max_error_ratio => 0.05
  ) AS grounded_advisory
FROM `bq_ai_workshop.support_tickets`
LIMIT 5;
