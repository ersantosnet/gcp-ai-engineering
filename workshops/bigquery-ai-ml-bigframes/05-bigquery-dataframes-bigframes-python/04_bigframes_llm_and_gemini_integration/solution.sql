-- ============================================================================
-- Reference Solution (04_bigframes_llm_and_gemini_integration)
-- ============================================================================
SELECT
  ticket_id,
  AI.GENERATE(
    CONCAT('Provide a 10-word root cause summary for: ', ticket_text),
    endpoint => 'gemini-3.8-flash'
  ).result AS summary
FROM `bq_ai_workshop.support_tickets`;
