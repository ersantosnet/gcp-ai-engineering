# Google ADK Advanced: Production Architecture on Gemini Enterprise Agent Platform

> **Estimated Time:** 13–15 hours (7 Modules / 26 Pure-Python Lessons + Governance Studio) | **Level:** Advanced (L300–L400) | **Prerequisite:** [Google ADK Intermediate](../google-adk-intermediate/README.md) | **Runtime:** Python 3.12 + `uv` + `google-adk==2.15.0` on Vertex AI (live default + `--offline` CI) | **Estimated Live Cost:** `<\$3.50` full track (`\$0.00` offline)

Build Stage 3 of the **TheLook Analyst** platform — the **TheLook Governed Data Agent** — over `bigquery-public-data.thelook_ecommerce`, regional Vertex AI Agent Runtime services, and a live **Governance Studio** (`127.0.0.1:8086`). You progress from intermediate workflows to custom `BaseAgent` model cascades, cross-restart durable resumability, enterprise OpenAPI/MCP/A2A federation, Vertex AI context caching and Provisioned Throughput burndown, ADK `2.15.0` plugins (`BigQueryAgentAnalyticsPlugin` and `ToolCallIntegrityPlugin`), gVisor and Cloud Run sandboxes, Agent Runtime Sessions, Memory Bank, RAG Engine, Conversational Analytics Data Agents, optional Spanner vector search, zero-trust Agent Identity, Agent Registry, Agent Gateway with Natural Language Constraints (NLC), regional Model Armor defense-in-depth, Gemini Live bidirectional voice, Generative UI (`UiWidget`), ambient Pub/Sub + Eventarc triggers, and multi-run `AgentEvaluator` release gating.

- **Quick Navigation:** [Instructor Guide](./INSTRUCTOR_GUIDE.md) | [Infrastructure & Teardown](./infra/README.md) | [Governance Studio (`:8086`)](./studio/README.md) | [Lectures](./lectures/README.md) | [Architectures](./architectures/README.md) | [Cheatsheets](./cheatsheets/README.md) | [Slides](./slides/README.md) | [References](./references/README.md) | [Stage 2 Intermediate](../google-adk-intermediate/README.md) | [Stage 4 Agents CLI](../google-adk-agentcli/README.md)

## Stage 3 Running Scenario and Platform Blueprint

Every module hardens the **TheLook Governed Data Agent** for enterprise deployment across Google Cloud's **Build**, **Scale**, **Govern**, and **Optimize** pillars. By repository engineering standard, **Cloud DLP PII de-identification runs BEFORE regional Model Armor screening** (labeled explicitly throughout this workshop as a **repository blueprint rule**, not an official Model Armor API requirement).

```mermaid
flowchart TD
    subgraph Ingress["1. Clients, Live Voice, A2UI & Ambient Triggers"]
        CLI["Web / A2UI Client<br/>(UiWidget MCP Provider)"]
        VOICE["Gemini Live Voice<br/>(gemini-3.8-live, us-central1)"]
        AMB["Pub/Sub & Eventarc Push<br/>(/apps/{app}/trigger/* + OIDC)"]
        REM["Remote A2A Consumers<br/>(to_a2a + AgentCard)"]
    end

    subgraph Security["2. Zero-Trust Identity, Gateway & Defense-in-Depth"]
        IGW["Ingress Agent Gateway<br/>(CLIENT_TO_AGENT, max 1 CONTENT_AUTHZ)"]
        DLP["Cloud DLP De-Identification<br/>(Repo Blueprint Rule: DLP First)"]
        MA["Regional Model Armor<br/>(ModelArmorPlugin + 2-Gap Callback)"]
        ID["Agent Identity (SPIFFE)<br/>(identity_type=AGENT_IDENTITY)"]
    end

    subgraph Runtime["3. ADK 2.15.0 App & Enterprise Backends"]
        APP["ADK App Container<br/>(BaseAgent Cascade, Resumability,<br/>ContextCache, ToolCallIntegrityPlugin)"]
        KNOW["Sessions + Memory Bank +<br/>RAG Engine + Data Agents +<br/>Optional Spanner Vector"]
        EGW["Egress Agent Gateway + Registry<br/>(AGENT_TO_ANYWHERE, max 4 unordered<br/>+ NLC Semantic Governance)"]
        EXT["Cloud Run OpenAPI / FastMCP /<br/>A2A Specialists + Sandboxes"]
    end

    subgraph Observe["4. Analytics, Evaluation & Governance Studio"]
        BQEV["BigQuery agent_events<br/>(BigQueryAgentAnalyticsPlugin)"]
        EVAL["AgentEvaluator + MultiRunConfig<br/>+ Stage 3 grade.py"]
        STUDIO["Governance Studio (:8086)<br/>(/policies, /identity, /events)"]
    end

    CLI --> IGW
    VOICE --> APP
    AMB --> APP
    REM --> IGW
    IGW --> DLP
    DLP --> MA
    MA --> APP
    ID -.-> APP
    APP <--> KNOW
    APP --> EGW
    EGW --> EXT
    APP --> BQEV
    BQEV --> STUDIO
    APP --> EVAL
```

## Seven-Module Curriculum Summary

All 26 pure-Python lessons use valid Python-identifier folder names (`mNN_slug/lNN_M_slug`) so `adk web` (`NestedAgentLoader`) discovers every lesson cleanly with zero import-time cloud credentials.

| Module | Directory | Lessons | Core ADK `2.15.0` & Google Cloud Capabilities | Reference Companions |
| :---: | :--- | :---: | :--- | :--- |
| **M01** | [`m01_advanced_agents_and_durable_orchestration/`](./m01_advanced_agents_and_durable_orchestration/README.md) | `3` | Custom `BaseAgent` Flash-Lite -> Flash -> Argon cascade, `App(resumability_config=...)` cross-restart resume, structured payload HITL | [Lecture 01](./lectures/01_custom_base_agents_durable_resumability_and_hitl.md) · [Arch 01](./architectures/01_custom_base_agent_and_durable_resumability_topology.md) · [CS 01](./cheatsheets/01_app_runconfig_resumability_and_base_agent.md) |
| **M02** | [`m02_protocols_openapi_mcp_a2a/`](./m02_protocols_openapi_mcp_a2a/README.md) | `4` | `OpenAPIToolset` + OIDC `header_provider` + SSRF guard, `to_mcp_server`, `to_a2a` ASGI + `AgentCardBuilder`, `RemoteA2aAgent` via `AgentRegistry` | [Lecture 02](./lectures/02_enterprise_protocols_openapi_mcp_server_and_a2a.md) · [Arch 02](./architectures/02_openapi_mcp_server_and_a2a_federation_topology.md) · [CS 02](./cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md) |
| **M03** | [`m03_context_engineering_and_extensibility/`](./m03_context_engineering_and_extensibility/README.md) | `5` | `ContextCacheConfig`, `EventsCompactionConfig`, `BigQueryAgentAnalyticsPlugin` -> `agent_events`, `ToolCallIntegrityPlugin`, `SkillToolset` (Preview), Sandboxes (Preview), PayGo tiers & PT burndown | [Lecture 03](./lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md) · [Arch 03](./architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md) · [CS 03](./cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md) |
| **M04** | [`m04_state_memory_and_knowledge/`](./m04_state_memory_and_knowledge/README.md) | `5` | `VertexAiSessionService` (`agentengine://`), `VertexAiMemoryBankService` + profiles, `VertexAiRagRetrieval`, `DataAgentToolset`, optional `SpannerToolset` + `gemini-embedding-2` | [Lecture 04](./lectures/04_agent_runtime_sessions_memory_bank_rag_and_data_agents.md) · [Arch 04](./architectures/04_runtime_sessions_memory_bank_rag_and_spanner_topology.md) · [CS 04](./cheatsheets/04_agent_runtime_service_uris_and_knowledge_backends.md) |
| **M05** | [`m05_governance_and_security/`](./m05_governance_and_security/README.md) | `4` | Agent Identity (`AGENT_IDENTITY`, SPIFFE, `SecretManagerClient`), `AgentRegistry` bindings, Agent Gateway (`CLIENT_TO_AGENT` vs. `AGENT_TO_ANYWHERE`, NLC, Cross-Cloud AIR), `ModelArmorPlugin` + 2-gap callback + DLP-first repo rule | [Lecture 05](./lectures/05_zero_trust_identity_registry_gateway_and_model_armor.md) · [Arch 05](./architectures/05_zero_trust_identity_gateway_cross_cloud_and_model_armor_topology.md) · [CS 05](./cheatsheets/05_identity_registry_and_agent_gateway_matrix.md) · [CS 06](./cheatsheets/06_model_armor_layers_and_endpoints.md) |
| **M06** | [`m06_multimodal_and_event_driven_agents/`](./m06_multimodal_and_event_driven_agents/README.md) | `3` | `LiveRequestQueue` + `gemini-3.8-live` WAV streaming, `UiWidget` + MCP provider in `adk web`, ambient `--trigger_sources pubsub,eventarc` + `--trigger_oidc_audience` | [Lecture 06](./lectures/06_live_voice_generative_ui_and_ambient_event_agents.md) · [Arch 06](./architectures/06_live_voice_a2ui_and_ambient_triggers_topology.md) · [CS 07](./cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md) |
| **M07** | [`m07_quality_and_capstone/`](./m07_quality_and_capstone/README.md) | `2` | `AgentEvaluator` + `MultiRunConfig` rubric gating, **Stage 3 Capstone** (`l07_2` + `grade.py`), **Governance Studio** (`studio/` on `127.0.0.1:8086`) | [Lecture 07](./lectures/07_agent_evaluation_stage3_capstone_and_governance_studio.md) · [Arch 07](./architectures/07_evaluation_stage3_capstone_and_governance_studio_topology.md) · [CS 07](./cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md) |

## Complete 26-Lesson Index and Governance Studio

| # | Lesson | Module & Path | Primary ADK `2.15.0` / GCP Pattern | Stage / Live Smoke |
| :-: | :--- | :--- | :--- | :---: |
| 01 | Custom `BaseAgent` Cascade | [`m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade`](./m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/README.md) | Flash-Lite -> Flash -> Argon `BaseAgent._run_async_impl` cascade | GA / Yes |
| 02 | Durable Resumable Graphs | [`m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs`](./m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/README.md) | `App(resumability_config=ResumabilityConfig(is_resumable=True))` | GA / Optional |
| 03 | Structured Payload Approvals | [`m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals`](./m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/README.md) | Two-turn structured payload HITL confirmation + resume | GA / Optional |
| 04 | OpenAPI Toolset for Cloud Run | [`m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis`](./m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/README.md) | `OpenAPIToolset` + OIDC `header_provider` + SSRF private-net guard | GA / Optional |
| 05 | Expose Agent as MCP Server | [`m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server`](./m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/README.md) | `to_mcp_server()` FastMCP + `_reap_orphaned_sessions()` | GA / Optional |
| 06 | A2A Server on Cloud Run | [`m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run`](./m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run/README.md) | `to_a2a()` ASGI + `AgentCardBuilder` + `adk generate_agent_card` | GA / Optional |
| 07 | A2A Client via Agent Registry | [`m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry`](./m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/README.md) | `RemoteA2aAgent` resolved via `AgentRegistry` | GA / Optional |
| 08 | Context Caching & Compaction | [`m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction`](./m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/README.md) | `ContextCacheConfig` + `EventsCompactionConfig` (real measured tokens) | GA / Yes |
| 09 | Plugins & BQ Agent Analytics | [`m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics`](./m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/README.md) | Custom `BasePlugin` + `BigQueryAgentAnalyticsPlugin` -> `agent_events` | GA / Yes |
| 10 | Agent Skills & Skill Registry | [`m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry`](./m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry/README.md) | `SkillToolset` L1/L2/L3 + Skill Registry scan policies | Preview (`v1alpha`) / Dry-Run |
| 11 | Agent Sandbox Code Execution | [`m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution`](./m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution/README.md) | `AgentEngineSandboxCodeExecutor` + `CloudRunSandboxCodeExecutor` | Preview / Dry-Run or Live |
| 12 | Consumption Tiers & Routing | [`m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing`](./m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/README.md) | Standard/Flex (`global`)/Priority PayGo headers + `trafficType` check | GA / Yes |
| 13 | Agent Runtime Sessions | [`m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions`](./m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions/README.md) | `VertexAiSessionService` & `agentengine://` service URIs | GA / Yes |
| 14 | Long-Term Memory Bank | [`m04_state_memory_and_knowledge/l04_2_memory_bank`](./m04_state_memory_and_knowledge/l04_2_memory_bank/README.md) | `VertexAiMemoryBankService` + `PreloadMemoryTool` / `LoadMemoryTool` / profiles | GA / Yes |
| 15 | RAG Engine Grounding | [`m04_state_memory_and_knowledge/l04_3_rag_engine_grounding`](./m04_state_memory_and_knowledge/l04_3_rag_engine_grounding/README.md) | `VertexAiRagRetrieval` over TheLook policy docs | GA / Optional |
| 16 | Conversational Analytics Agents | [`m04_state_memory_and_knowledge/l04_4_conversational_analytics_data_agents`](./m04_state_memory_and_knowledge/l04_4_conversational_analytics_data_agents/README.md) | `DataAgentToolset` + read-only `DataAgentToolConfig` | GA / Optional |
| 17 | Spanner Operational & Vector *(Optional)* | [`m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search`](./m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search/README.md) | Read-only `SpannerToolset` (`SpannerToolSettings`) + `gemini-embedding-2` | Optional (Off Smoke) |
| 18 | Agent Identity & Least Privilege | [`m05_governance_and_security/l05_1_agent_identity_and_least_privilege`](./m05_governance_and_security/l05_1_agent_identity_and_least_privilege/README.md) | `identity_type=AGENT_IDENTITY`, `GcpAuthProvider`, `SecretManagerClient` | IAM GA / Runtime Preview |
| 19 | Agent Registry & Bindings | [`m05_governance_and_security/l05_2_agent_registry_and_bindings`](./m05_governance_and_security/l05_2_agent_registry_and_bindings/README.md) | `AgentRegistry` (`v1`), URNs, bindings, Cloud Run & GKE auto-reg | GA / Optional |
| 20 | Agent Gateway Ingress & Egress | [`m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress`](./m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress/README.md) | `CLIENT_TO_AGENT` (1 max) vs. `AGENT_TO_ANYWHERE` (4 unordered) + NLC | Preview / Dry-Run |
| 21 | Model Armor Defense-in-Depth | [`m05_governance_and_security/l05_4_model_armor_defense_in_depth`](./m05_governance_and_security/l05_4_model_armor_defense_in_depth/README.md) | 2.15 `ModelArmorPlugin` + 2-gap callback + DLP-first repo rule | GA (`IMAGE` Preview) / Yes* |
| 22 | Live Voice Agent | [`m06_multimodal_and_event_driven_agents/l06_1_live_voice_agent`](./m06_multimodal_and_event_driven_agents/l06_1_live_voice_agent/README.md) | `LiveRequestQueue` + `StreamingMode.BIDI` + `gemini-3.8-live` WAV | GA / Optional |
| 23 | Generative UI (A2UI) | [`m06_multimodal_and_event_driven_agents/l06_2_generative_ui`](./m06_multimodal_and_event_driven_agents/l06_2_generative_ui/README.md) | `UiWidget(id, provider, payload)` + MCP provider in `adk web` | GA / Offline |
| 24 | Ambient Pub/Sub & Eventarc | [`m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc`](./m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc/README.md) | `--trigger_sources pubsub,eventarc` + `--trigger_oidc_audience` | GA / Yes |
| 25 | Agent Evaluation with ADK | [`m07_quality_and_capstone/l07_1_agent_evaluation_with_adk`](./m07_quality_and_capstone/l07_1_agent_evaluation_with_adk/README.md) | `AgentEvaluator`, `MultiRunConfig`, rubric criteria | GA / Optional |
| 26 | **Capstone: Governed Data Agent** | [`m07_quality_and_capstone/l07_2_capstone_governed_data_agent`](./m07_quality_and_capstone/l07_2_capstone_governed_data_agent/README.md) | End-to-end Stage 3 governed agent + 100-point `grade.py` | Mixed / Yes |
| — | **Governance Studio (`:8086`)** | [`studio/`](./studio/README.md) | FastAPI app via `get_fast_api_app` (`127.0.0.1:8086`, 3 audit views) | GA / `test_studio.py` |

*\*Live smoke safety default:* `l05_4` screens strictly against **regional** Model Armor templates (`modelarmor.<REGION>.rep.googleapis.com`) and **never mutates project-wide global floor settings**. Optional Spanner lesson `l04_5` stays excluded from `tests/live_smoke.txt`.

*Legacy Directory Compatibility:* All 23 pre-upgrade lesson directories remain on disk as clean `README.md`-only moved-to stubs pointing to their new locations — including the four cross-workshop and replaced pointers: `task_mode_00_delegation` -> Intermediate `l03_2`, `mcp_00_client_toolset` -> Basics `m05`, `deploy_00_fastapi_server` -> Agent CLI `l04_2`, and `agent_platform_00_gemini_enterprise` -> `m04` and Capstone `l07_2`.

## Prerequisites and Setup (Vertex AI Global vs. Regional Split)

This workshop defaults to **live Google Cloud Vertex AI** via Application Default Credentials (ADC) and supports `--offline` for deterministic zero-cost CI runs. Separate the Vertex AI **global** model endpoint from the **regional** GCP service region cleanly in `.env`:

```bash
# 1. Install isolated Python 3.12 dependencies with uv (never use global package installers)
uv sync --directory workshops/google-adk-advanced

# 2. Authenticate Application Default Credentials
gcloud auth application-default login

# 3. Copy the environment template and fill in your GCP project ID (never commit .env)
cp workshops/google-adk-advanced/.env.example workshops/google-adk-advanced/.env
```

Minimum `.env` settings for warning-free ADK `2.15.0` execution, global-vs-regional routing, and trace privacy:

```dotenv
GOOGLE_CLOUD_PROJECT=your-gcp-project-id
# GA Gemini 3.x / 4 models (gemini-3.8-flash, gemini-3.5-flash-lite, gemini-4-argon, gemini-embedding-2)
GOOGLE_CLOUD_LOCATION=global
# Regional GCP services & gemini-3.8-live (Model Armor REP, DLP, Agent Engine, Pub/Sub, Eventarc, Cloud Run)
GOOGLE_CLOUD_REGION=us-central1
GOOGLE_GENAI_USE_ENTERPRISE=TRUE
GOOGLE_GENAI_USE_VERTEXAI=TRUE
ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
GEMINI_MODEL=gemini-3.8-flash
```

Verify credentials, preview Terraform (with `user_project_override = true` and `billing_project` configured on both `google` and `google-beta` providers), and bootstrap resources:

```bash
uv run --directory workshops/google-adk-advanced python -m adk_lab.preflight
python3 workshops/google-adk-advanced/infra/bootstrap.py --dry-run
uv run --directory workshops/google-adk-advanced python infra/bootstrap.py --apply
```

## Running Lessons and Governance Studio

Every lesson provides a 6-stage `demo.py` (Preflight, Build, Run, Inspect, Break-It, Cleanup), `exercise.py`, `solution.py`, and `agent.py` loadable by `adk web`:

```bash
# Live default on Google Cloud (exits with code 2 if ADC / project env is missing)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/demo.py

# Deterministic offline CI mode ($0.00 cost; uses ScriptedLlm v2 + adk_lab.fakes)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/demo.py --offline

# Interactive ADK Web UI bound strictly to loopback for Cloudtop VS Code port forwarding
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced

# Launch Governance Studio on loopback (127.0.0.1:8086; views: /policies, /identity, /events)
uv run --directory workshops/google-adk-advanced python -m studio.app

# Grade the Stage 3 Capstone (solution.py -> 100/100)
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_2_capstone_governed_data_agent/grade.py --offline --target solution.py

# Preview and execute zero-orphan resource teardown (purges Sessions & Memory Bank storage)
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Reference Hubs and Engineering Charts

| Reference Hub | Purpose |
| :--- | :--- |
| [`lectures/README.md`](./lectures/README.md) | Seven textbook lectures covering ADK `2.15.0` internals, PT cached burndown (`10:1` vs. `20:1`), SPIFFE/mTLS/DPoP, Cross-Cloud AIR, annotated code, and worked Q&A |
| [`architectures/README.md`](./architectures/README.md) | Master track blueprint (`00_`) plus seven module ADRs (`01_`–`07_`) with validated Mermaid flowcharts and sequence diagrams |
| [`cheatsheets/README.md`](./cheatsheets/README.md) | Seven production ADK `2.15.0` cheatsheets covering `App`/`RunConfig`, protocol matrix (`APIHubToolset` & legacy `ApiRegistry`), built-in plugins (`ToolCallIntegrityPlugin`), service URIs, identity/gateway, Model Armor, and Live/eval |
| [`slides/README.md`](./slides/README.md) | Three 12-slide Marp instructor decks with HTML/PDF export commands |
| [`references/README.md`](./references/README.md) | Complete module-grouped official ADK `2.15.0`, A2A, Agent Skills, and Google Cloud reference documentation catalog |

All seven headless dual-panel PNG charts embedded inside Lectures 01–07 are deterministically generated via `assets/generate_charts.py`:
[`01_model_cascade_cost_and_resumability_profile.png`](./assets/01_model_cascade_cost_and_resumability_profile.png) | [`02_protocol_latency_and_a2a_mcp_overhead.png`](./assets/02_protocol_latency_and_a2a_mcp_overhead.png) | [`03_pt_burndown_context_cache_and_paygo_tiers.png`](./assets/03_pt_burndown_context_cache_and_paygo_tiers.png) | [`04_knowledge_backends_latency_and_storage_economics.png`](./assets/04_knowledge_backends_latency_and_storage_economics.png) | [`05_defense_in_depth_guardrail_latency_and_gateway_cost.png`](./assets/05_defense_in_depth_guardrail_latency_and_gateway_cost.png) | [`06_live_audio_bandwidth_and_ambient_trigger_profile.png`](./assets/06_live_audio_bandwidth_and_ambient_trigger_profile.png) | [`07_stage3_capstone_eval_variance_and_studio_telemetry.png`](./assets/07_stage3_capstone_eval_variance_and_studio_telemetry.png)

### Key ADK `2.15.0` & Live-GCP Contracts Verified Across This Workshop

1. **Global models vs. regional services:** Route GA Gemini 3.x/4 models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) through `GOOGLE_CLOUD_LOCATION=global`, while keeping `gemini-3.8-live`, regional Model Armor (`modelarmor.<REGION>.rep.googleapis.com`), Cloud DLP, Agent Runtime, Pub/Sub, Eventarc, and Cloud Run on `GOOGLE_CLOUD_REGION=us-central1`.
2. **Plugin & API hygiene:** Register all plugins on `App(plugins=[...])` (never `Runner(plugins=...)`), call `event.is_final_response()` as a method, set `RunConfig(max_llm_calls >= 20)` on multi-branch or tool+schema workflows, aggregate Cloud DLP finding counts via `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)`, and pass `GOOGLE_CLOUD_PROJECT` as `projectId` (never `bigquery-public-data`) when calling managed BigQuery MCP endpoints.
3. **Repository DLP-before-Model-Armor rule:** Cloud DLP de-identification runs before regional Model Armor screening — explicitly labeled as a **repository blueprint rule** rather than an official Model Armor API requirement — paired with ADK `2.15.0` `ModelArmorPlugin` and the two-gap callback (`ByteDataItem` + tool-output DLP).
4. **Zero-orphan storage hygiene:** Idle Agent Runtime compute is not billed, but Sessions and Memory Bank storage incur `\$0.30/GiB-month` until purged; always run `infra/teardown.py` after live sessions.

## Live-by-Default vs. `--offline` Execution Guarantees

| Capability | Live Default (`python demo.py`) | Offline CI Mode (`python demo.py --offline`) |
| :--- | :--- | :--- |
| **Models & Services** | Live Vertex AI (`global` Gemini 3.x/4 + `us-central1` `gemini-3.8-live`), Agent Runtime, Memory Bank, RAG, BigQuery, Cloud DLP, Regional Model Armor, Secret Manager, Pub/Sub, Eventarc | `adk_lab.offline.ScriptedLlm` v2 (`cached_content_token_count == 0`) + 9 `adk_lab.fakes` (strictly refuses live mode) |
| **Missing credentials behavior** | Exits cleanly with status code `2` and actionable setup instructions | Runs deterministically with zero network calls and `\$0.00` spend |
| **Preview capabilities** | Skill Registry (`v1alpha`), Agent Sandbox, Agent Gateway / NLC, and `AGENT_IDENTITY` run live when allowlisted or emit labeled dry-run manifests | Validates real manifest schemas and dry-run invariants via `tests/test_preview_manifests.py` |
| **Cost & privacy guardrails** | `RunConfig(max_llm_calls >= 20)` on multi-branch flows, BigQuery `maximum_bytes_billed`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, regional Model Armor templates only | Zero billable calls; deterministic `[offline]` prefixes; zero floor-setting mutations |

## Workshop Directory Layout

```text
workshops/google-adk-advanced/
├── README.md                                       # Workshop overview, 26-lesson index & setup
├── INSTRUCTOR_GUIDE.md                             # Dual schedules, IAM matrix, Studio demo & teardown
├── m01_advanced_agents_and_durable_orchestration/  # l01_1 .. l01_3 (BaseAgent cascade, resumability, payload HITL)
├── m02_protocols_openapi_mcp_a2a/                  # l02_1 .. l02_4 (OpenAPI, FastMCP, A2A server & Registry client)
├── m03_context_engineering_and_extensibility/      # l03_1 .. l03_5 (Caching, plugins, skills, sandboxes, PayGo tiers)
├── m04_state_memory_and_knowledge/                 # l04_1 .. l04_5 (Sessions, Memory Bank, RAG, Data Agents, opt. Spanner)
├── m05_governance_and_security/                    # l05_1 .. l05_4 (Agent Identity, Registry, Gateway, Model Armor)
├── m06_multimodal_and_event_driven_agents/         # l06_1 .. l06_3 (Live voice, A2UI UiWidget, ambient OIDC triggers)
├── m07_quality_and_capstone/                       # l07_1 .. l07_2 (AgentEvaluator + Stage 3 Capstone & grade.py)
├── studio/                                         # Governance Studio FastAPI app on 127.0.0.1:8086
├── lectures/                                       # 7 textbook lectures + README index
├── architectures/                                  # Master blueprint (00_) + 7 module ADRs + README index
├── cheatsheets/                                    # 7 verified ADK 2.15.0 cheatsheets + README index
├── slides/                                         # 3 Marp slide decks (12 slides each) + README index
├── references/                                     # Curated ADK 2.15.0, A2A, Skills & GCP reference index
├── assets/                                         # Headless Agg generate_charts.py + 7 dual-panel PNGs
├── infra/                                          # Terraform stack (L1 billing override) + bootstrap.py + teardown.py
├── data/                                           # adk_docs_urls.json manifest & synthetic TheLook policies/WAV
└── tests/                                          # AgentLoader (26 lessons), Preview manifests, test_studio.py, live_smoke.txt
```

## Go Deeper and See Also

- **Sibling Workshops:** [`workshops/google-adk-intermediate/`](../google-adk-intermediate/README.md) · [`workshops/google-adk-agentcli/`](../google-adk-agentcli/README.md) · [`workshops/model-armor/`](../model-armor/README.md)
- **Standalone ADK Reference Apps:** [`demos/adk-context-caching/`](../../demos/adk-context-caching/README.md) · [`demos/adk-langchain-a2a/`](../../demos/adk-langchain-a2a/README.md) · [`demos/adk-model-routing/`](../../demos/adk-model-routing/README.md) · [`demos/adk-subagent-permissions/`](../../demos/adk-subagent-permissions/README.md) · [`demos/vertex-consumption-options/`](../../demos/vertex-consumption-options/README.md)
- **First-Principles Learning Track:** [`learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb`](../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb) · [`learning/13-retrieval-augmented-generation/07_scale_on_gcp_rag_engine_and_bigquery.ipynb`](../../learning/13-retrieval-augmented-generation/07_scale_on_gcp_rag_engine_and_bigquery.ipynb) · [`learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb`](../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) · [`learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb`](../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) · [`learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb`](../../learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb) · [`learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb`](../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb) · [`learning/20-multimodal-ai/04_audio_and_speech.ipynb`](../../learning/20-multimodal-ai/04_audio_and_speech.ipynb)

## Verify This Workshop

```bash
# 1. Full workshop verification (strict Markdown, links, manifest, AST & AgentLoader)
python3 tools/verify_workshop.py google-adk-advanced --strict-docs

# 2. Execute all 26 offline demos, solutions, capstone grader, and exercise stubs
python3 tools/run_workshop_scripts.py --workshop google-adk-advanced

# 3. Run AgentLoader (26 lessons), Preview manifest, and Governance Studio tests
workshops/google-adk-advanced/.venv/bin/pytest workshops/google-adk-advanced/tests -q

# 4. Regenerate all seven headless Matplotlib (Agg) PNG charts deterministically
uv run --directory workshops/google-adk-advanced python assets/generate_charts.py

# 5. Safe-default live smoke (regional Model Armor only, Spanner excluded) and teardown
python3 tools/verify_workshop.py google-adk-advanced --live-gcp
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).

Sample analytical queries target Google Cloud's public dataset `bigquery-public-data.thelook_ecommerce`.
