-- ============================================================================
-- Sub-Module 01.3: Managed AI Functions (AI.IF, AI.CLASSIFY, AI.SCORE, AI.AGG)
-- ============================================================================

-- 1. Semantic Filtering (`WHERE AI.IF`) + Rubric Ranking (`ORDER BY AI.SCORE`)
SELECT
  ticket_id,
  customer_tier,
  arr_usd,
  AI.SCORE(
    ('Rate technical severity and production outage risk on a scale from 1 to 100: ', ticket_text)
  ) AS severity_score,
  ticket_text
FROM `bq_ai_workshop.support_tickets`
WHERE AI.IF(
  ('The ticket describes a performance bottleneck, memory crash, or permission failure: ', ticket_text)
)
ORDER BY severity_score DESC;

-- 2. Zero-Shot Taxonomy Bucketing (`GROUP BY AI.CLASSIFY`) + Multi-Row Synthesis (`AI.AGG`)
SELECT
  AI.CLASSIFY(
    ticket_text,
    ['Vector Search & Indexing', 'Time-Series Forecasting', 'BigFrames & Memory', 'Lakehouse & Cost Governance']
  ) AS routed_engineering_team,
  COUNT(*) AS ticket_count,
  SUM(arr_usd) AS total_impacted_arr_usd,
  AI.AGG(
    ticket_text,
    'Synthesize a concise 2-sentence engineering action plan for all tickets in this category'
  ) AS team_action_plan
FROM `bq_ai_workshop.support_tickets`
GROUP BY routed_engineering_team
ORDER BY total_impacted_arr_usd DESC;

-- 3. Automatic Model Distillation (`optimization_mode => 'MINIMIZE_COST'`) for High-Volume Batch Filtering
SELECT
  ticket_id,
  customer_tier,
  AI.CLASSIFY(
    ticket_text,
    ['Billing & Quotas', 'IAM & Security', 'Query Performance'],
    optimization_mode => 'MINIMIZE_COST',
    max_error_ratio => 0.02
  ) AS distilled_category
FROM `bq_ai_workshop.support_tickets`
WHERE AI.IF(
  ('Is this an enterprise customer escalation requiring immediate SRE triage? ', ticket_text),
  optimization_mode => 'MINIMIZE_COST'
);
