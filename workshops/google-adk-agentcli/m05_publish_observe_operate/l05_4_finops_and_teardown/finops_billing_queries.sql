-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- Licensed under the Apache License, Version 2.0
--
-- Production FinOps BigQuery Billing Export Queries:
--   1. Detailed Usage Cost Export (`gcp_billing_export_resource_v1_*`) with LEFT JOIN UNNEST(labels)
--   2. Preview FOCUS Export (`gcp_billing_export_focus_*`) with LEFT JOIN UNNEST(x_Labels)
-- Replace `my-project-id` and `000000_000000_000000` with your Cloud Billing export dataset and account ID.

-- Query 1: Detailed Billing Export — Net Cost per Agent & Service (Preserving Unlabeled Spend)
-- Uses LEFT JOIN UNNEST(labels) so requests without an `agent` label roll up into 'unattributed'
-- instead of being silently dropped from FinOps totals.
SELECT
  COALESCE(lbl.value, 'unattributed') AS agent_name,
  service.description AS service_name,
  currency,
  ROUND(SUM(cost), 4) AS gross_cost_usd,
  ROUND(
    SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) AS c), 0.0)),
    4
  ) AS credits_usd,
  ROUND(
    SUM(cost) + SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) AS c), 0.0)),
    4
  ) AS net_cost_usd
FROM `my-project-id.billing_export.gcp_billing_export_resource_v1_000000_000000_000000` AS b
LEFT JOIN UNNEST(b.labels) AS lbl
  ON lbl.key = 'agent'
WHERE DATE(usage_start_time) >= CURRENT_DATE() - 30
GROUP BY agent_name, service_name, currency
ORDER BY net_cost_usd DESC;

-- Query 2: Preview FOCUS Billing Export — Billed vs Effective Cost by Agent & PricingCategory
-- FOCUS tables include a 2-year free storage TTL and unify Standard, Dynamic (Flex PayGo), and Committed pricing.
SELECT
  COALESCE(lbl.value, 'unattributed') AS agent_name,
  PricingCategory AS pricing_category,
  ServiceName AS service_name,
  Currency AS currency,
  ROUND(SUM(BilledCost), 4) AS billed_cost_usd,
  ROUND(SUM(EffectiveCost), 4) AS effective_cost_usd,
  ROUND(SUM(ListCost) - SUM(EffectiveCost), 4) AS discount_savings_usd
FROM `my-project-id.gcp_billing_immutable_000000_000000_000000_US.gcp_billing_export_focus_000000_000000_000000` AS f
LEFT JOIN UNNEST(f.x_Labels) AS lbl
  ON lbl.key = 'agent'
WHERE DATE(ChargePeriodStart) >= CURRENT_DATE() - 30
GROUP BY agent_name, pricing_category, service_name, currency
ORDER BY effective_cost_usd DESC;
