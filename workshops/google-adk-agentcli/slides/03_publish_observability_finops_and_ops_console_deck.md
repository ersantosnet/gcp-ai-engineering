---
marp: true
theme: default
paginate: true
---

# Google ADK Agents CLI — Deck 03
## Enterprise Publishing, Observability, Online Eval, FinOps & Ops Console

- **Track:** Stage 4 — **TheLook Analyst** Production Lifecycle (`bigquery-public-data.thelook_ecommerce`)
- **Modules Covered:** M05 (`l05_1`–`l05_5`) + Stage 4 Capstone + Ops Console (`console/` `:8087`)
- **Pinned Toolchain:** Python `3.12` · `google-adk==2.15.0` · `google-agents-cli==1.15.0`
- **Author:** Eri Santos (`Apache-2.0`)

---

## The Day-2 Operations Challenge

- Shipping an endpoint on Day 1 is only half the engineering contract.
- Four Day-2 failures derail production agents:
  1. **Shadow agents:** Deployed endpoints remain invisible to enterprise users and security governance.
  2. **Blind debugging:** Without correlated Cloud Trace + BigQuery telemetry, p95 spikes and failing tools cannot be root-caused.
  3. **Silent quality drift:** Schema shifts in upstream tables degrade answers weeks after merge.
  4. **Unattributed spend & orphaned storage:** Unlabeled billing rows and unpurged `\$0.30/GiB-mo` session storage accumulate quietly.

---

## Gemini Enterprise Publishing (`1.15.0`) & Agent Registry (`l05_1`)

- **Primary `agents-cli==1.15.0` Command** (hidden backwards-compatible aliases: `publish gemini-enterprise` & `--gemini-enterprise-app-id`):

```bash
# ADK mode (Agent Runtime :streamQuery from deployment_metadata.json)
agents-cli publish gemini --gemini-app-id "$GEMINI_APP_ID" --registration-type adk

# A2A mode (Cloud Run / GKE /.well-known/agent-card.json + roles/run.invoker)
agents-cli publish gemini --gemini-app-id "$GEMINI_APP_ID" \
  --registration-type a2a --agent-card-url "https://<service>/.well-known/agent-card.json"
```

- **Agent Registry Fleet Auto-Registration:** Zero-touch discovery for Agent Runtime; label Cloud Run (`--functional-type=mcp-server`) or annotate GKE (`registry.gke.io/functional-type`).
- **R5 Safe Default:** Validate `l05_1` offline / `--dry-run` in automated workshop smoke tests.

---

## OpenTelemetry Cloud Trace (`--otel_to_cloud`) & `AutoTracingPlugin` (`l05_2`)

- Enable Cloud Trace export with `--otel_to_cloud` on `adk deploy`, `adk web`, `adk api_server`, or `get_fast_api_app(..., otel_to_cloud=True)` (and `--otel-to-cloud` on `agents-cli playground`/`run`).
- **ADK `2.15.0` OTel GenAI Semantic Convention Spans** (replacing earlier ADK 1.x `agent_run` / `call_llm` names):
  - `invocation` -> `invoke_agent <agent.name>` -> `generate_content <model>` / `execute_tool <tool.name>` / `invoke_node <node.name>`.
- **`AutoTracingPlugin`:** Automatically emits child spans for Python helper coroutines with bounded `max_repr_len=4096` and `max_walk_depth=30`.

---

## Privacy-First Telemetry: `TelemetryConfig` vs. `adk telemetry`

| Setting / Command | What It Actually Controls | Production Rule |
| :--- | :--- | :--- |
| `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` | Legacy ADK span prompt/response bodies (default ON!) | **Set `false`** in every `.env.example` (emits `"{}"`) |
| `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` | OTel GenAI span/event body capture (default `NO_CONTENT`) | Keep `NO_CONTENT`; offload multimodal blobs to GCS |
| `RunConfig(telemetry=TelemetryConfig(...))` | Per-invocation capture & semconv opt-ins | **NOT PII redaction** (use Cloud DLP + Model Armor!) |
| `adk telemetry status\|enable\|disable` | **ADK CLI usage metrics only** | Completely separate from OpenTelemetry agent tracing |

---

## `BigQueryAgentAnalyticsPlugin` & 17-Column `agent_events` SQL

- Streams via BigQuery Storage Write API + PyArrow into `agent_events` (`PARTITION BY DATE(timestamp) CLUSTER BY event_type, agent, user_id`).
- **Mandatory Production Flags on `BigQueryLoggerConfig`:**
  - `enable_otel_correlation=True` (defaults to `False` — required for Cloud Trace `trace_id`/`span_id` links!).
  - `gcs_bucket_name=...` (offloads payloads `> 500 KB`), `create_views=True`.
- **Canonical P95 Query (`APPROX_QUANTILES`):**

```sql
SELECT agent,
  APPROX_QUANTILES(SAFE_CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)] AS p95_ms,
  ROUND(100.0 * COUNTIF(status = 'ERROR') / COUNT(*), 2) AS error_rate_pct
FROM `agent_analytics.agent_events`
WHERE DATE(timestamp) >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY) AND event_type = 'LLM_RESPONSE'
GROUP BY agent;
```

---

## Continuous Online Evaluation & Quality Alerts (`l05_3`)

- **`OnlineEvaluatorService`** runs on a scheduled ~10-minute loop sampling Cloud Trace/Logging and emitting `aiplatform.googleapis.com/online_evaluator/scores` to Cloud Monitoring.
- **Worked Sampling Economics (`100,000` monthly turns, 2 AutoRaters @ `\$0.006/turn`):**
  - `100%` grading: **`\$600/month`**.
  - **`5%` stratified sampling (`5,000` turns):** **`\$30/month`** -> **`95.0%` savings** with **`±1.4%`** worst-case 95% confidence interval half-width!
- Pair Cloud Monitoring threshold alerts (`< 0.85` for `30m`) with `eval analyze` loss clusters to close the production Quality Flywheel.

---

## FinOps Attribution: Detailed & Preview FOCUS Billing Exports (`l05_4`)

- **Detailed Export (`gcp_billing_export_resource_v1_<ID>`):** Resource-level spend queried via `LEFT JOIN UNNEST(labels)`.
- **FOCUS Export — Preview (`gcp_billing_export_focus_<ID>`):** Normalized multi-cloud schema in `gcp_billing_immutable_<ID>_<Location>` (`LEFT JOIN UNNEST(x_Labels)`, **2-year free storage TTL**).
- **Operational Realities:**
  - Labels apply **forward-only** (tag deployments early with `agents-cli deploy --update-labels`) and propagate in up to 1 day (multi-region backfill `<= 5` days; no regional backfill).
  - Learners without Billing Admin seamlessly query `data/synthetic_billing_export_{detailed.json,focus.csv}`.

---

## PayGo Consumption Tiers, PT Burndown, Budgets & Quotas

- **Verified `adk_lab/pricing.json` (`2026-11-24`, 90-day staleness alert):**
  - `gemini-3.5-flash-lite` (`\$0.25/\$1.50`), `gemini-3.8-flash` (`\$0.75/\$3.75`), `gemini-4-argon` (`\$4.00/\$20.00`), `gemini-embedding-2` (`\$0.15`).
- **Optimization Levers:**
  - **Context Caching:** `90%` off cached input tokens across Gemini 3.x and Gemini 4.
  - **Flex PayGo (`50%` off):** `global` endpoint only on supported models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`; NOT `gemini-4-argon`) via `X-Vertex-AI-LLM-Shared-Request-Type: flex`; assert `trafficType`.
  - **PT Burndown:** `10:1` (`0.10`) on Gemini 3.x vs. `20:1` (`0.05`) on `gemini-4-argon`.
- **Quotas & Budgets:** Standard `90 QPM` vs. Express `10 QPM`; optional `\$25` Terraform budget alert (`50%/80%/100%`).

---

## Stage 4 Capstone & Ops Console (`console/` on `127.0.0.1:8087`)

- Capstone `l05_5_capstone_production_ops_console` validates the full Stage 4 lifecycle with automated `grade.py` (`100/100` on `solution.py`).
- **Ops Console (`workshops/google-adk-agentcli/console/`):**
  - Built on ADK `get_fast_api_app` bound strictly to **`http://127.0.0.1:8087`** (automatic Cloudtop VS Code port forwarding).
  - Four live/offline views: **Deployment Status**, **Latest Eval Scores**, **Cloud Trace Deep Links**, and **Cost per Agent** (live BQ export or synthetic `data/`).
  - Accessible inline status banners (`role="status"` / `role="alert"`) — **zero native browser dialogs**; verified by `tests/test_console.py`.

---

## 10-Category Zero-Orphan Teardown Ledger

- Idle Agent Runtime compute costs `\$0.00`, **but Sessions and Memory Bank storage continue billing `\$0.30/GiB-month` until purged!**
- `adk_lab.ledger` (`fcntl.flock` + `owner_tag`) tracks and tears down **10 resource categories**:
  - Agent Runtime engines (+ Sessions/Memory Bank purge), Cloud Run services, Pub/Sub topics/subscriptions, Eventarc triggers/buses, Model Armor templates, Agent Registry entries, context caches, GCS prefixes, BQ tables, and Firestore/Spanner resources.

```bash
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
uv run --directory workshops/google-adk-agentcli python infra/teardown.py
```

---

## Track Graduation & Official References

- **Completed 4-Stage Google ADK Engineering Track (`90` Lessons):**
  1. [`google-adk-basics`](../../google-adk-basics/README.md) — Foundations, Tools, Sessions, MCP & First Deploy (`23` lessons)
  2. [`google-adk-intermediate`](../../google-adk-intermediate/README.md) — Workflows, Delegation, DLP/Catalog Guardrails & HITL (`25` lessons)
  3. [`google-adk-advanced`](../../google-adk-advanced/README.md) — Governance, Model Armor, Agent Identity, A2A & Governance Studio (`26` lessons)
  4. **`google-adk-agentcli`** — Production Lifecycle, GEPA, WIF CI/CD, Multi-Target Deploy, FinOps & Ops Console (`16` lessons)
- **Next Steps:** Explore [`references/README.md`](../references/README.md), [`BigQuery-Agent-Analytics-SDK`](https://github.com/GoogleCloudPlatform/BigQuery-Agent-Analytics-SDK), and standalone [`demos/`](../../../demos/vertex-consumption-options/README.md).

<!-- License: Apache-2.0 | Copyright 2026 Eri Santos -->
