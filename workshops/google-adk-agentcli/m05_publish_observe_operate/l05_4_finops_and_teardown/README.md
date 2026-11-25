# Lesson 5.4 — FinOps Billing Exports and Teardown Hygiene

**Estimated Time:** 35 minutes | **Level:** Production / Advanced Ops | **Preview Badge:** Cloud Billing FOCUS export (`gcp_billing_export_focus_*`) is in Preview | **Measured Live Cost:** 0.00 USD (uses local synthetic Detailed & Preview FOCUS exports + dry-run teardown) | **GCP Services:** Cloud Billing Budgets, BigQuery Billing Exports (Detailed & Preview FOCUS), Vertex AI Pricing, Agent Platform Teardown

## Why This Matters

Production AI agents combine three distinct cost drivers: LLM token generation (Standard vs Flex PayGo vs Provisioned Throughput), active runtime compute (`0.085 USD/vCPU-hr` and `0.009 USD/GiB-hr`), and persistent Sessions/Memory Bank storage (`0.30 USD/GiB-month` until purged). Without automated cost attribution across BigQuery billing exports and disciplined ledger-backed teardown, unlabeled experimentation and lingering storage silently drain project budgets.

## Learning Objectives

By completing this lesson, you will be able to:

1. Calculate unit economics from `adk_lab/pricing.json`, comparing Standard PayGo, `90%` cached input discounts, `50%` Flex PayGo (`global`-only on Gemini 3.x), and Provisioned Throughput cached-token burndown (`10:1` on Gemini 3.x vs `20:1` on Gemini 4).
2. Query both **Detailed Usage** (`gcp_billing_export_resource_v1_*`) and **Preview FOCUS** (`gcp_billing_export_focus_*`) BigQuery billing exports in `finops_billing_queries.sql` using `LEFT JOIN UNNEST(...)` so unlabeled spend rolls up into `unattributed` rather than disappearing.
3. Aggregate per-agent spend offline using committed synthetic exports (`data/synthetic_billing_export_detailed.json` and `data/synthetic_billing_export_focus.csv`) without requiring organization Billing Admin permissions.
4. Enforce zero-orphan cleanup across all 10 resource categories in `adk_lab.teardown`, explicitly purging persistent Sessions and Memory Bank storage.

## Intuition First

Two subtle SQL and architecture traps dominate agent FinOps:

1. **Silent drop on `INNER JOIN UNNEST(labels)`:** In BigQuery, a plain comma-join `FROM billing, UNNEST(labels)` drops every row whose `labels` array is empty. Always use `LEFT JOIN UNNEST(labels) AS lbl ON lbl.key = 'agent'` with `COALESCE(lbl.value, 'unattributed')`.
2. **Storage outlives compute:** Agent Runtime bills zero USD while idle between turns, but persisted Sessions and Memory Bank data keep accruing `0.30 USD/GiB-month` until `adk_lab.teardown` deletes them.

```python
# Prompt cache + Flex PayGo savings intuition on gemini-3.8-flash (25k turns/month)
standard_in_per_1m = 0.75
cached_in_per_1m = standard_in_per_1m * (1.0 - 0.90)  # 0.075 USD / 1M cached input tokens
flex_in_per_1m = standard_in_per_1m * (1.0 - 0.50)    # 0.375 USD / 1M uncached tokens (global only)
```

## Architecture

```mermaid
flowchart LR
    Workloads["Deployed Agents & Eval Runners<br/>labels: workshop=google-adk, agent=..., target=..."]
    Detailed["Detailed Billing Export<br/>gcp_billing_export_resource_v1_*<br/>LEFT JOIN UNNEST(labels)"]
    Focus["Preview FOCUS Billing Export<br/>gcp_billing_export_focus_*<br/>LEFT JOIN UNNEST(x_Labels) | 2-yr TTL"]
    Syn["Local Synthetic Exports (data/)<br/>detailed.json + focus.csv"]
    SQL["finops_billing_queries.sql & Console :8087<br/>Per-Agent + unattributed Rollup"]
    Teardown["adk_lab.teardown (10 Categories)<br/>Purge Sessions & Memory Bank -> 0 active"]

    Workloads --> Detailed --> SQL
    Workloads --> Focus --> SQL
    Syn --> SQL
    Workloads --> Teardown
```

## What Changed

Lesson 5.4 connects Module 04's deployments and Lesson 5.2's telemetry directly to Cloud Billing unit economics:

- **Synthetic billing fixtures (`data/`):** Commits `synthetic_billing_export_detailed.json` and `synthetic_billing_export_focus.csv` (10 items each, including an intentionally unlabeled row) so every learner can run end-to-end FinOps attribution offline.
- **Verified FinOps SQL (`finops_billing_queries.sql`):** Pairs Detailed net cost (`cost + credits`) with Preview FOCUS `BilledCost` vs `EffectiveCost` by `PricingCategory` (`Standard`, `Dynamic`, `Committed`).
- **Automated quota & budget awareness:** Documents Agent Platform quotas (`90 QPM` Standard vs `10 QPM` Express) alongside `50% / 80% / 100%` Cloud Billing budget alerts.

## Code Walkthrough

### 1. Detailed & Preview FOCUS Aggregator (`solution.py`)

```python
def aggregate_agent_spend(
    detailed_rows: list[dict[str, Any]],
    focus_rows: list[dict[str, Any]],
) -> dict[str, dict[str, float]]:
    ...
```

### 2. Verified FinOps SQL (`finops_billing_queries.sql`)

```sql
SELECT
  COALESCE(lbl.value, 'unattributed') AS agent_name,
  service.description AS service_name,
  ROUND(
    SUM(cost) + SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) AS c), 0.0)),
    4
  ) AS net_cost_usd
FROM `my-project-id.billing_export.gcp_billing_export_resource_v1_000000_000000_000000` AS b
LEFT JOIN UNNEST(b.labels) AS lbl
  ON lbl.key = 'agent'
WHERE DATE(usage_start_time) >= CURRENT_DATE() - 30
GROUP BY agent_name, service_name;
```

## Run It

### Offline Mode (Zero Cloud Calls)

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_4_finops_and_teardown/demo.py --offline
```

Validate `finops_billing_queries.sql` with the repository SQL validator:

```bash
python3 tools/bq_dry_run.py --workshop google-adk-agentcli
```

## Break-It

Stage 5 (`run_break_it`) demonstrates three real FinOps failure modes:
1. Requesting `flex_paygo=True` on `gemini-4-argon` (unsupported per `pricing.json`).
2. Requesting `flex_paygo=True` on a regional endpoint (`us-central1`) instead of `global`.
3. Using an `INNER JOIN` on billing `labels`, which silently hides `1.12 USD` of unlabeled ad-hoc spend from cost dashboards.

## Cost and Cleanup

- **Zero Live Spend:** Lesson 5.4 runs entirely over local synthetic exports, `adk_lab/pricing.json`, and an isolated temporary teardown ledger.
- **Zero-Orphan Verification:** Always confirm zero active resources remain across your workshop ledger:

```bash
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `aggregate_agent_spend(...)` and `estimate_monthly_turn_cost(...)` so credits, `unattributed` buckets, prompt-cache ratios, and Flex PayGo eligibility are calculated accurately.

### Solution & Verification

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_4_finops_and_teardown/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson 5.3 — Online Evaluation and Quality Alerts](../l05_3_online_evaluation_and_quality_alerts/README.md).
- **Next Lesson (Capstone):** [Lesson 5.5 — Stage 4 Capstone: Production Ops Console](../l05_5_capstone_production_ops_console/README.md).

## Official Documentation

- [Agent Platform Pricing](https://docs.cloud.google.com/gemini-enterprise-agent-platform/pricing)
- [Agent Platform Quotas and Limits](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/agent-quotas)
- [Create Cloud Billing Budgets](https://docs.cloud.google.com/billing/docs/how-to/budgets)
- [Export Cloud Billing Data to BigQuery](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery)
- [Detailed Usage Cost Export Schema](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/detailed-usage)
- [Preview FOCUS Billing Export Schema](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export)

## Go Deeper

- [Serving Economics Simulator (Notebook)](../../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb)
- [Vertex AI Consumption Options Demo](../../../../demos/vertex-consumption-options/README.md)
- [ADK Context Caching Demo](../../../../demos/adk-context-caching/README.md)
- [Cheatsheet 05 — FinOps Billing Exports, Budgets, and Teardown](../../cheatsheets/05_finops_billing_exports_budgets_and_teardown.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
