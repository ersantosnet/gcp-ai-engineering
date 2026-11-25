# Module 05 — Publish, Observe, and Operate (`m05_publish_observe_operate`)

Module 05 completes the Stage 4 production lifecycle for **TheLook Analyst** (`../reference_app/`). Once an agent is deployed to Vertex AI Agent Runtime, Cloud Run, or GKE (Module 04), Day-2 engineering requires publishing it into enterprise catalogs, correlating OpenTelemetry traces with BigQuery `agent_events` analytics, detecting quality drift through online evaluation, attributing cloud spend per agent, and operating everything from a single loopback **Production Ops Console** (`../console/` on `127.0.0.1:8087`).

## Day-2 Operational Loop

```mermaid
flowchart LR
    Deploy["Module 04 Deployed Agent<br/>reference_app/ (Agent Runtime / Cloud Run)"]
    Pub["l05_1: Publish & Fleet Registry<br/>agents-cli 1.15 publish gemini --gemini-app-id<br/>Agent Registry (ADK / A2A)"]
    Obs["l05_2: Observability Plane<br/>--otel_to_cloud + AutoTracingPlugin<br/>BigQuery agent_events (17 cols)"]
    Eval["l05_3: Online Eval & Alerts<br/>OnlineEvaluatorService (10m, 5% sample)<br/>agents-cli eval analyze"]
    FinOps["l05_4: FinOps & Teardown<br/>Detailed + Preview FOCUS Exports<br/>adk_lab.teardown (10 categories)"]
    Cap["l05_5: Stage 4 Capstone & Ops Console<br/>console/ on 127.0.0.1:8087 + grade.py"]

    Deploy --> Pub
    Deploy --> Obs
    Obs --> Eval
    Obs --> FinOps
    Pub --> Cap
    Eval --> Cap
    FinOps --> Cap
```

## Five Operational Pillars

| Pillar | Primary Tooling & APIs | Key Production Guardrail |
| :--- | :--- | :--- |
| **Publishing & Fleet Discovery (`l05_1`)** | `agents-cli 1.15.0 publish gemini --gemini-app-id` (hidden legacy alias `publish gemini-enterprise`), `--registration-type [adk\|a2a]`, `--agent-card-url`, Agent Registry | R5 Safe Default: offline / dry-run only so unowned registrations never pollute enterprise catalogs |
| **Distributed Tracing & Analytics (`l05_2`)** | `--otel_to_cloud`, ADK 2.15 OTel spans (`invocation`, `invoke_agent`, `generate_content`, `execute_tool`), `AutoTracingPlugin`, `TelemetryConfig`, `BigQueryAgentAnalyticsPlugin` -> `agent_events` | `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT` |
| **Continuous Quality Monitoring (`l05_3`)** | `OnlineEvaluatorService` (~10-minute loop), Cloud Monitoring metric `aiplatform.googleapis.com/online_evaluator/scores`, `agents-cli eval analyze` & `eval run --fail-under` | 5% default sampling rate cuts AutoRater spend by 95%; minimum 600s alert alignment prevents paging fatigue |
| **Agent FinOps & Cost Hygiene (`l05_4`)** | `adk_lab/pricing.json`, Detailed (`gcp_billing_export_resource_v1_*`) & Preview FOCUS (`gcp_billing_export_focus_*`) exports, `LEFT JOIN UNNEST(labels)`, 10-category teardown | Preserve `unattributed` spend buckets; explicitly purge `$0.30/GiB-month` Sessions & Memory Bank storage |
| **Production Readiness & Ops Console (`l05_5`)** | `console/app.py` (`get_fast_api_app` on `127.0.0.1:8087`), `l05_5/grade.py` (100-point anti-cheater grader) | Loopback binding only, `GET /health` only, accessible inline `role="status"`/`role="alert"` banners |

## Lessons in Module 05

| # | Lesson | Core Capabilities & Guardrails | Companion Artifacts |
| :-: | :--- | :--- | :--- |
| 5.1 | [Publish to Gemini Enterprise and Agent Registry](l05_1_publish_to_gemini_enterprise_and_registry/README.md) | `agents-cli 1.15.0 publish gemini --gemini-app-id` (`GEMINI_APP_ID`), ADK vs A2A (`--registration-type`, `--agent-card-url`, `roles/run.invoker`), Agent Registry discovery (dry-run ONLY per R5) | `demo.py`, `exercise.py`, `solution.py`, `offline_script.json` |
| 5.2 | [Observability, Cloud Trace, and BigQuery Analytics](l05_2_observability_trace_and_bigquery_analytics/README.md) | `--otel_to_cloud`, ADK 2.15 span names, `AutoTracingPlugin`, `TelemetryConfig` vs CLI `adk telemetry`, 17-column `agent_events` SQL (`APPROX_QUANTILES`) | `demo.py`, `exercise.py`, `solution.py`, `offline_script.json`, `bigquery_queries.sql` |
| 5.3 | [Online Evaluation and Quality Alerts](l05_3_online_evaluation_and_quality_alerts/README.md) | `OnlineEvaluatorService` 10-minute sampling loop, Cloud Monitoring alerts on `aiplatform.googleapis.com/online_evaluator/scores`, `agents-cli eval analyze` loss clusters | `demo.py`, `exercise.py`, `solution.py`, `offline_script.json` |
| 5.4 | [FinOps Billing Exports and Teardown](l05_4_finops_and_teardown/README.md) | `adk_lab/pricing.json` unit economics, Flex PayGo (`global`), PT burndown (`10:1` vs `20:1`), synthetic Detailed + Preview FOCUS exports, `finops_billing_queries.sql`, 10-category teardown | `demo.py`, `exercise.py`, `solution.py`, `offline_script.json`, `finops_billing_queries.sql` |
| 5.5 | [Capstone: Production Ops Console](l05_5_capstone_production_ops_console/README.md) | End-to-end Stage 4 readiness verification, live in-process `TestClient` probe of `console/` (`127.0.0.1:8087`), and 100-point automated `grade.py` | `demo.py`, `exercise.py`, `solution.py`, `offline_script.json`, `grade.py` |

## Companion Reference Hubs & Ops Console

- **Production Ops Console:** [Ops Console Runbook (`127.0.0.1:8087`)](../console/README.md)
- **Deep-Dive Lecture:** [Lecture 05 — Publish, Observability, Online Evaluation, and FinOps](../lectures/05_publish_observability_online_eval_and_finops.md)
- **Architecture Decision Record:** [Architecture 05 — Publish, Observability, Online Eval, FinOps, and Ops Console Topology](../architectures/05_publish_observability_online_eval_finops_and_console_topology.md)
- **Observability Cheatsheet:** [Cheatsheet 04 — Observability, `agent_events` SQL, and Traces](../cheatsheets/04_observability_agent_events_sql_and_traces.md)
- **FinOps Cheatsheet:** [Cheatsheet 05 — FinOps Billing Exports, Budgets, and Teardown](../cheatsheets/05_finops_billing_exports_budgets_and_teardown.md)
- **Instructor Slide Deck:** [Deck 03 — Publish, Observability, FinOps, and Ops Console](../slides/03_publish_observability_finops_and_ops_console_deck.md)
- **Official Documentation Index:** [Workshop References](../references/README.md)

## Quick Offline Verification

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_3_online_evaluation_and_quality_alerts/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_4_finops_and_teardown/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_5_capstone_production_ops_console/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_5_capstone_production_ops_console/grade.py --offline
```

## Reference App Continuity & Thin-Lesson Architecture

Every lesson in Module 05 imports and audits the single canonical `../reference_app/` package (`agents-cli-manifest.yaml` -> `app/agent.py`) rather than duplicating `agent.py` files per lesson.

- **Zero per-lesson agents:** None of `l05_1` through `l05_5` contains an `agent.py` or `__init__.py` file. All operational scripts operate directly on `../reference_app/`, `../data/synthetic_billing_export_*`, and `../console/app.py`.
- **Dynamic agent discovery:** `l05_5` and `console/app.py` load the target agent dynamically via `NestedAgentLoader` (`google.adk.cli.utils._nested_agent_loader`) and `agents-cli-manifest.yaml` (`agent_directory`), guaranteeing that changes made in Modules 01–04 immediately surface in Day-2 telemetry and Ops Console checks.
- **Deterministic offline fixtures:** Every lesson pairs live GCP telemetry/billing commands with `--offline` deterministic fixtures (`offline_script.json`, synthetic Detailed JSON and Preview FOCUS CSV exports) so learners can validate SQL, alert policies, and unit economics with zero cloud spend.

## Operational Guardrails (Privacy, Safety & Cost Control)

Before running any Module 05 command against a live Google Cloud project, confirm these four Day-2 safeguards:

1. **PII-safe span capture:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT` in `.env` and container specs so prompts and customer responses are never leaked into Cloud Trace attributes.
2. **Safe-by-default publishing (R5):** Lesson `l05_1` runs exclusively in dry-run / offline validation mode so workshop runs never mutate shared Gemini Enterprise apps or enterprise Agent Registries.
3. **Bounded online evaluation budgets:** Sample `5%` of production traffic on a `600s` (`10m`) minimum alignment period so AutoRater LLM judge costs stay predictable and Cloud Monitoring alerts avoid paging fatigue.
4. **Zero-orphan FinOps teardown:** Record every provisioned resource in `adk_lab.ledger` (`ResourceLedger`) before use, verify `unattributed` spend buckets in billing exports, and execute `infra/teardown.py` at the end of every lab session so `remaining_active == 0`.

## Live Execution & Ops Console Launch

To launch the local Production Ops Console on `127.0.0.1:8087` (automatically forwarded by VS Code Remote SSH on Cloudtop) and inspect live health, deployments, evaluations, traces, and FinOps attribution:

```bash
uv run --directory workshops/google-adk-agentcli python console/app.py
```

When running live-verified scripts in Module 05 (`l05_2` and `l05_5`, listed in `../tests/live_smoke.txt`), set `GOOGLE_CLOUD_PROJECT` in `../.env` while keeping `GOOGLE_CLOUD_LOCATION=global`, `GOOGLE_CLOUD_REGION=us-central1`, and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`. After live validation completes, confirm zero active cloud resources remain in the ledger:

```bash
uv run --directory workshops/google-adk-agentcli python infra/teardown.py --dry-run
```

## Module Completion Checklist

- [ ] Built valid `agents-cli 1.15.0 publish gemini` commands for both `adk` and `a2a` registration modes in dry-run mode.
- [ ] Validated `bigquery_queries.sql` against the 17-column `agent_events` schema using `APPROX_QUANTILES` and OTel trace correlation.
- [ ] Constructed a Cloud Monitoring quality alert policy targeting `aiplatform.googleapis.com/online_evaluator/scores` and clustered evaluation failures.
- [ ] Aggregated both Detailed JSON and Preview FOCUS CSV billing exports (preserving `unattributed` spend) and verified zero-orphan teardown.
- [ ] Scored `100/100` on `l05_5_capstone_production_ops_console/grade.py --offline` and verified all Ops Console routes on `127.0.0.1:8087`.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
