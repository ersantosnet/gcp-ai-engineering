# Google ADK Shared Foundation (`adk_lab`)

`workshops/google-adk-shared/` provides the installable `adk-lab` (`import adk_lab`) Python package and shared Terraform base module used across all four Google ADK 2.15 workshops in this repository.

## Track Blueprint

All four workshops build a single running scenario — the **TheLook analyst** over `bigquery-public-data.thelook_ecommerce` — progressing from a single tool-using agent to a governed production service with evaluation flywheels and FinOps monitoring:

| Stage | Workshop | Focus | Primary Google Cloud Services |
| :-: | :--- | :--- | :--- |
| **1** | [`google-adk-basics`](../google-adk-basics/README.md) | Foundations, contracts, tools, state, MCP, first deploy | Vertex AI Gemini, BigQuery, Vertex AI Search, Firestore, Cloud Storage, Managed MCP, Agent Runtime |
| **2** | [`google-adk-intermediate`](../google-adk-intermediate/README.md) | Workflows, delegation, callbacks, guardrails, HITL, event tools | BigQuery dry-run, Cloud Logging, Cloud DLP, Knowledge Catalog, Pub/Sub, Eventarc |
| **3** | [`google-adk-advanced`](../google-adk-advanced/README.md) | Durable graphs, A2A/MCP servers, caching, consumption tiers, Agent Platform governance, Governance Studio (`127.0.0.1:8086`) | Agent Runtime Sessions & Memory Bank, RAG Engine, Conversational Analytics, Spanner (optional), Agent Identity, Agent Registry, Agent Gateway, Model Armor, Secret Manager, Gemini Live API |
| **4** | [`google-adk-agentcli`](../google-adk-agentcli/README.md) | Spec-driven `agents-cli` lifecycle, eval flywheel & GEPA, Cloud Run / Agent Runtime / GKE deploy, observability, FinOps, Ops Console (`127.0.0.1:8087`) | Cloud Build, WIF, Cloud Run, GKE Autopilot, Agent Runtime, Gemini Enterprise, Cloud Trace, BigQuery Agent Analytics, Cloud Billing exports |

## Topic Ownership Matrix

Each topic has one owning workshop; sibling workshops link to the owner rather than duplicating instruction:

| Topic | basics | intermediate | advanced | agentcli |
| :--- | :--- | :--- | :--- | :--- |
| Vertex AI Gemini, ADC, model choice | **owns** | uses | uses | uses |
| Function tools, BigQuery toolset, grounding | **owns** | uses | uses | uses |
| MCP client (stdio, Cloud Run, managed MCP) | **owns** | — | exposes agents as MCP servers | — |
| Sessions and artifacts | **owns** (Firestore default, Cloud SQL optional, GCS) | — | Agent Runtime Sessions & Memory Bank | session type at scaffold time |
| Workflow graphs, routing, loops | — | **owns** | durable resumability | — |
| Callbacks and plugins | preview | **owns** | plugins | — |
| Data governance (Knowledge Catalog, Cloud DLP) | catalog search tool | **owns** | Model Armor de-identification | — |
| Operational data & vector search (Spanner) | Spanner MCP catalog entry | — | **owns** (optional) | — |
| Human in the loop | — | **owns** (`require_confirmation`, `RequestInput`) | payload approvals | — |
| Event tools (`PubSubToolset`, `EventarcToolset`) | — | **owns** | — | — |
| Event triggers (`--trigger_sources`) | — | — | **owns** | Pub/Sub trigger on Cloud Run |
| A2A and OpenAPI | — | — | **owns** | publish A2A to Gemini Enterprise |
| Identity, Registry, Gateway, Model Armor, Secret Manager | — | — | **owns** | registry fleet operations |
| Request-level cost (PayGo tiers, routing, caching) | cost note | cost note | **owns** | uses |
| Deployment | first deploy (`adk deploy agent_engine`) | — | uses Agent Runtime | **owns** (Agent Runtime, Cloud Run, GKE) |
| Evaluation | pytest smoke, `adk eval`, `adk test` | graph tests, conformance replay | `AgentEvaluator`, rubrics | **owns** (`agents-cli eval`, GEPA, online monitors) |
| Observability and FinOps reporting | — | — | analytics plugin | **owns** |

## `adk_lab` Package Architecture

Install editable in any workshop via `[tool.uv.sources]`:

```toml
[tool.uv.sources]
adk-lab = { path = "../google-adk-shared", editable = true }
```

| Module | Responsibility |
| :--- | :--- |
| `adk_lab.config` | Frozen `AdkLabConfig`, `.env` loader (unconditionally skips `.env.example`), placeholder rejection, identifier masking, and `apply_warning_free_env()` setting both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`. |
| `adk_lab.preflight` | Step-0 ADC, Service Usage API, and Vertex AI publisher model check (`python -m adk_lab.preflight`). Exits with code `2` and setup guidance when live credentials are absent; never falls back silently. |
| `adk_lab.offline` | Explicit offline mode gate (`activate_offline_mode`, `offline_mode_context`), `ScriptedLlm` v2 (`capabilities = LlmCapabilities(output_schema_and_tools=True)`, zero fabricated cached tokens), and recursive `patch_agent_models`. |
| `adk_lab.fakes` | Offline-only stand-ins for 9 Google Cloud services (`FakeBigQueryClient`, `FakeGcsClient`, `FakeFirestoreClient`, `FakeDlpClient`, `FakeKnowledgeCatalogClient`, `FakeModelArmorClient`, `FakeSpannerClient`, `FakePubSubClient`, `FakeEventarcClient`). Every fake raises `OfflineModeRequiredError` unless `--offline` / `ADK_OFFLINE=1` is active and prefixes output lines with `[offline] `. |
| `adk_lab.demo` | Standardized 6-stage lesson harness (`preflight`, `build`, `run`, `inspect`, `break-it`, `cleanup`) enforcing `RunConfig(max_llm_calls=...)`, `--offline`, `--keep`, sanitized printing, and `offline_script.json` `expect` assertions. |
| `adk_lab.events` | Event inspection helpers calling `event.is_final_response()` as a method and rendering sanitized Markdown event tables. |
| `adk_lab.usage` & `pricing.json` | Dated, cited Vertex AI & Agent Platform pricing (`$0.085/vCPU-hr`, `$0.009/GiB-hr`, `$0.30/GiB-month`), Provisioned Throughput cached-token burndown (`0.1` on Gemini 3.x, `0.05` on Gemini 4), and automatic `UserWarning` when any price entry is older than 90 days. |
| `adk_lab.ledger` | Thread- and process-safe (`RLock` + `fcntl.flock` + atomic `os.replace`) `.adk_lab_state.json` resource tracker keyed by `owner_tag`, honoring `ADK_LAB_LEDGER_PATH`. |
| `adk_lab.teardown` | 10-category deterministic cloud teardown (`python -m adk_lab.teardown --dry-run`), including explicit Agent Platform Sessions and Memory Bank storage purge and Model Armor floor-setting snapshot restoration. |
| `adk_lab.sanitizer` | Deterministic redaction of GCP project IDs, project numbers, service accounts, tokens, API keys, billing IDs, corporate hostnames, and local workstation paths. |

## Quickstart Commands

```bash
# Sync shared package environment
uv sync --directory workshops/google-adk-shared

# Run fast offline unit tests (< 5s)
workshops/google-adk-shared/.venv/bin/pytest workshops/google-adk-shared/tests -q

# Verify live Google Cloud ADC, APIs, and GA models (uses masked project display)
uv run --directory workshops/google-adk-shared python -m adk_lab.preflight

# Inspect planned teardown without mutating cloud resources
uv run --directory workshops/google-adk-shared python -m adk_lab.teardown --dry-run
```

## Official Documentation

- [Google ADK Documentation](https://adk.dev/)
- [Vertex AI Generative AI Pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
- [Vertex AI Agent Engine Overview and Pricing](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/overview#pricing)

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

Licensed under the Apache License, Version 2.0 (the "License"); you may not use this file except in compliance with the License. You may obtain a copy of the License at <http://www.apache.org/licenses/LICENSE-2.0>.
