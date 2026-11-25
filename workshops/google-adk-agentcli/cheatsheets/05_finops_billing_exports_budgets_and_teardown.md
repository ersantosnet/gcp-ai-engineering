# Cheatsheet 05 — FinOps, Billing Exports (Detailed & FOCUS), Budgets & Teardown

- **Verified Against:** `workshops/google-adk-shared/adk_lab/pricing.json` (retrieved `2026-11-24`), `adk_lab.teardown`, Cloud Billing Export schemas
- **Module Covered:** `m05_publish_observe_operate` (`l05_4`–`l05_5`) + `console/`
- **Companion Navigation:** [Cheatsheets Index](./README.md) | [Lecture 05](../lectures/05_publish_observability_online_eval_and_finops.md) | [Arch 05](../architectures/05_publish_observability_online_eval_finops_and_console_topology.md)

## 1. Verified Vertex AI Model & Agent Platform Pricing (`adk_lab/pricing.json`, `2026-11-24`)

`adk_lab.usage` automatically emits a staleness warning if any referenced price record is older than **90 days**.

| Model / Platform Meter | Standard PayGo Rate | Cached Input Discount | Flex PayGo (`global`-only) | PT Cached Burndown |
| :--- | :--- | :---: | :---: | :---: |
| **`gemini-3.5-flash-lite`** | `\$0.25` in / `\$1.50` out per 1M | `90%` off | `50%` off (supported) | `10:1` (`0.10`) |
| **`gemini-3.8-flash`** | `\$0.75` in / `\$3.75` out per 1M | `90%` off | `50%` off (supported) | `10:1` (`0.10`) |
| **`gemini-4-argon`** | `\$4.00` in / `\$20.00` out per 1M | `90%` off | Unsupported | `20:1` (`0.05`) |
| **`gemini-3.8-live`** | `\$0.75`/`\$3.75` text; `\$3.00`/`\$12.00` audio per 1M | `90%` off | Unsupported | `10:1` (`0.10`) |
| **`gemini-embedding-2`** | `\$0.15` per 1M input | N/A | Unsupported (`50%` batch) | `1:1` (`1.00`) |
| **Agent Runtime Compute** | `\$0.085` / vCPU-hr (idle turns unbilled) | — | — | — |
| **Agent Runtime Memory** | `\$0.009` / GiB-hr (idle turns unbilled) | — | — | — |
| **Sessions & Memory Bank Storage** | **`\$0.30` / GiB-month until purged!** | — | — | — |
| **Gateway & Session Ops** | `15,000` gateway calls / vCPU-hr; `3M` reads or `1M` writes / vCPU-hr | — | — | — |

## 2. Cloud Billing BigQuery Exports: Standard vs. Detailed vs. Preview FOCUS

| Attribute | Standard (`gcp_billing_export_v1_<ID>`) | Detailed (`gcp_billing_export_resource_v1_<ID>`) | FOCUS — Preview (`gcp_billing_export_focus_<ID>`) |
| :--- | :--- | :--- | :--- |
| **Dataset convention** | User-selected dataset | User-selected dataset | Immutable dataset `gcp_billing_immutable_<ID>_<Location>` |
| **Resource granularity** | SKU & Project only (no `resource.name`) | Includes `resource.name` & `resource.global_name` | Normalized multi-cloud FinOps `ResourceId` / `ResourceName` |
| **Label column syntax** | `UNNEST(labels)` | `LEFT JOIN UNNEST(labels)` | `LEFT JOIN UNNEST(x_Labels)` |
| **Storage cost** | Standard BigQuery storage | Standard BigQuery storage | **2-year free storage TTL** inside immutable FOCUS dataset |
| **Propagation & backfill** | First load hours; labels `<= 1d` (forward-only!); tags `~1h`; CUDs `~1.5d`; multi-region backfill `<= 5d` (no regional backfill) | Same propagation & forward-only label semantics | Same billing pipeline; synthetic mirror in `data/synthetic_billing_export_focus.csv` |
| **Workshop fallback (`l05_4`)** | — | `data/synthetic_billing_export_detailed.json` | `data/synthetic_billing_export_focus.csv` |

### Query 1 — Cost Attribution by Agent Label (Detailed Usage Export)

```sql
SELECT
  COALESCE(lbl.value, 'unlabeled') AS agent_label,
  service.description AS gcp_service,
  sku.description AS sku_name,
  ROUND(SUM(cost) + SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) c), 0)), 4) AS net_cost_usd
FROM `billing_export.gcp_billing_export_resource_v1_<BILLING_ACCOUNT_ID>`
LEFT JOIN UNNEST(labels) AS lbl
  ON lbl.key = 'workshop'
WHERE usage_start_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
  AND project.id = @project_id
GROUP BY agent_label, gcp_service, sku_name
ORDER BY net_cost_usd DESC;
```

### Query 2 — Normalized Cost Attribution (Preview FOCUS Export)

```sql
SELECT
  COALESCE(xl.value, 'unlabeled') AS agent_label,
  ServiceName,
  ChargeCategory,
  ROUND(SUM(EffectiveCost), 4) AS effective_cost_usd,
  ROUND(SUM(BilledCost), 4) AS billed_cost_usd
FROM `gcp_billing_immutable_<ID>_US.gcp_billing_export_focus_<BILLING_ACCOUNT_ID>`
LEFT JOIN UNNEST(x_Labels) AS xl
  ON xl.key = 'workshop'
WHERE BillingPeriodStart >= TIMESTAMP_TRUNC(CURRENT_TIMESTAMP(), MONTH)
GROUP BY agent_label, ServiceName, ChargeCategory
ORDER BY effective_cost_usd DESC;
```

## 3. Agent Platform Quotas, IAM Roles & Budget Guardrails

| Quota / Control | Standard Tier | Express Mode | Operational Action |
| :--- | :---: | :---: | :--- |
| **Query rate limit** | `90` queries / min | `10` queries / min | Serialize deploy-heavy smoke tests; cap `eval run --qps` |
| **Session write rate** | `100` writes / min | `10` writes / min | Batch or coalesce state deltas inside `EventActions` |
| **Agent Sandbox execs** | `1,000` execs / min | `10` max resources | Clean up sandboxes on teardown |
| **BigQuery cost guard** | `maximum_bytes_billed >= 10 MB` | Same | Always run `dry_run=True` before large analytical scans |
| **LLM loop cap** | `RunConfig(max_llm_calls=12)` | Same | Prevents infinite tool-call retries in production |
| **Cloud Billing budget** | `enable_budget_alert = true` (`\$25` default) | `50%` / `80%` / `100%` | Wire optional Pub/Sub budget alerts to Ops Console / PagerDuty |

Required IAM roles for FinOps workflows: `roles/billing.viewer` (read budgets), `roles/billing.admin` (enable export once per billing account), `roles/bigquery.dataViewer` + `roles/bigquery.jobUser` (query export tables; learners without Billing Admin use `data/synthetic_billing_export_{detailed.json,focus.csv}`). Attach labels forward-only at deploy time via `agents-cli deploy --update-labels workshop=google-adk,agent=thelook-analyst`.

## 4. Zero-Orphan 10-Category Teardown Verification Checklist

Idle Agent Runtime compute costs `\$0.00`, **but Sessions & Memory Bank storage continues accruing `\$0.30/GiB-month` until explicitly purged**. Always run the ledger teardown check after every live session:

```bash
# 1. Inspect every ledger-tracked ephemeral resource without deleting anything
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run

# 2. Tear down all 10 resource categories registered in .adk_lab_state.json
uv run --directory workshops/google-adk-agentcli python infra/teardown.py

# 3. Confirm zero active ledger entries remain
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run

# 4. Optional: destroy persistent workshop Terraform foundation (GCS, BQ, AR, WIF)
terraform -chdir=workshops/google-adk-agentcli/infra destroy
```

| # | Teardown Category (`adk_lab.teardown`) | Orphan Risk If Skipped |
| :-: | :--- | :--- |
| 1 | Vertex AI Agent Runtime engines (+ Sessions & Memory Bank purge) | Ongoing `\$0.30/GiB-month` storage charges |
| 2 | Cloud Run services (`--min-instances >= 1` warm idle billing) | Idle instance charges (`~\$36/mo` per warm instance) |
| 3 | Pub/Sub topics & push subscriptions | Unacknowledged message retention storage |
| 4 | Eventarc triggers & buses | Unexpected invocation loops on stale topics |
| 5 | Model Armor regional templates (never mutate global floor in smoke) | Resource quota consumption |
| 6 | Agent Registry entries & bindings | Stale discovery records pointing to deleted URLs |
| 7 | Vertex AI Context Caches | Hourly cached-token storage charges |
| 8 | Ephemeral GCS object prefixes (backup: 7-day lifecycle rule) | Lingering evaluation traces & payloads |
| 9 | Ephemeral BigQuery tables (backup: dataset default expiration) | Active storage charges |
| 10 | Firestore session docs & optional Spanner instances | Document storage / Spanner node-hour charges |

## 5. PayGo Consumption Tiers (`generate_content` vs. Interactions) & Budget CLI

| Consumption Tier | Endpoint Requirement | `generate_content` Request Headers | Verified Response `trafficType` |
| :--- | :--- | :--- | :--- |
| **Standard PayGo** | `global` (GA Gemini 3.x/4) | *(default)* | `ON_DEMAND` |
| **Flex PayGo (`50%` off)** | **`global` only** (`gemini-3.8-flash`, `gemini-3.5-flash-lite`; NOT `gemini-4-argon`) | `X-Vertex-AI-LLM-Request-Type: shared` + `X-Vertex-AI-LLM-Shared-Request-Type: flex` | `ON_DEMAND_FLEX` |
| **Priority PayGo** | `global` or regional | `X-Vertex-AI-LLM-Request-Type: shared` + `X-Vertex-AI-LLM-Shared-Request-Type: priority` | `ON_DEMAND_PRIORITY` |

> [!NOTE]
> `RunConfig.service_tier` applies only to the interactions API path; `generate_content` ignores it and requires the HTTP headers above. Always inspect response `trafficType` to catch silent downgrades to `ON_DEMAND`.

```bash
# Verify pricing.json freshness (< 90 days) and inspect estimated USD spend offline
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_4_finops_and_teardown/demo.py --offline

# Inspect or apply optional $25 project budget alert via Terraform
terraform -chdir=workshops/google-adk-agentcli/infra plan \
  -var="enable_budget_alert=true" -var="billing_account=000000-000000-000000" -var="budget_amount_usd=25"
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
