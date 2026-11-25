# Theoretical Lectures — Google ADK Advanced

Seven production-engineering textbook chapters accompanying **Stage 3: TheLook Governed Data Agent on Gemini Enterprise Agent Platform** (`google-adk==2.15.0`). Each lecture follows a uniform 9-section rubric covering production failure stakes, first-principles mental models, worked quantitative calculations with embedded dual-panel charts, verified ADK `2.15.0` internals, Google Cloud reference architectures, annotated code walkthroughs, Break-It diagnostics, security/cost controls, and worked self-check questions.

- **Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architectures](../architectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [Slide Decks](../slides/README.md) | [References](../references/README.md)

## Complete Lecture Index

| # | Lecture Chapter | Module & Lessons | Embedded Chart | Core Production Focus |
| :-: | :--- | :--- | :--- | :--- |
| **01** | [`01_custom_base_agents_durable_resumability_and_hitl.md`](./01_custom_base_agents_durable_resumability_and_hitl.md) | `m01_` (`l01_1`–`l01_3`) | [`01_model_cascade_cost_and_resumability_profile.png`](../assets/01_model_cascade_cost_and_resumability_profile.png) | `BaseAgent` Flash-Lite -> Flash -> Argon cascade (`86.0%` savings), `App(resumability_config=...)` cross-restart resume, structured payload HITL |
| **02** | [`02_enterprise_protocols_openapi_mcp_server_and_a2a.md`](./02_enterprise_protocols_openapi_mcp_server_and_a2a.md) | `m02_` (`l02_1`–`l02_4`) | [`02_protocol_latency_and_a2a_mcp_overhead.png`](../assets/02_protocol_latency_and_a2a_mcp_overhead.png) | `OpenAPIToolset` + OIDC `header_provider` + SSRF guard, prose-only `APIHubToolset` & deprecated `ApiRegistry` (`CL-172`), `to_mcp_server`, `to_a2a` + `AgentRegistry` |
| **03** | [`03_context_engineering_plugins_sandboxes_and_consumption_tiers.md`](./03_context_engineering_plugins_sandboxes_and_consumption_tiers.md) | `m03_` (`l03_1`–`l03_5`) | [`03_pt_burndown_context_cache_and_paygo_tiers.png`](../assets/03_pt_burndown_context_cache_and_paygo_tiers.png) | `ContextCacheConfig`, `EventsCompactionConfig`, PT burndown (`10:1` Gemini 3.x vs. `20:1` Gemini 4 Argon), `ToolCallIntegrityPlugin` HMAC & `agent_events`, Skills, Sandboxes, PayGo headers |
| **04** | [`04_agent_runtime_sessions_memory_bank_rag_and_data_agents.md`](./04_agent_runtime_sessions_memory_bank_rag_and_data_agents.md) | `m04_` (`l04_1`–`l04_5`) | [`04_knowledge_backends_latency_and_storage_economics.png`](../assets/04_knowledge_backends_latency_and_storage_economics.png) | `VertexAiSessionService` (`agentengine://`), `VertexAiMemoryBankService` & profiles, `VertexAiRagRetrieval`, read-only `DataAgentToolset`, optional `SpannerToolset` + `gemini-embedding-2` |
| **05** | [`05_zero_trust_identity_registry_gateway_and_model_armor.md`](./05_zero_trust_identity_registry_gateway_and_model_armor.md) | `m05_` (`l05_1`–`l05_4`) | [`05_defense_in_depth_guardrail_latency_and_gateway_cost.png`](../assets/05_defense_in_depth_guardrail_latency_and_gateway_cost.png) | Conceptual SPIFFE / 24h X.509 mTLS / RFC 9449 DPoP, `AGENT_IDENTITY` lock, `AgentRegistry`, Agent Gateway (`1` ingress vs. `4` egress unordered + NLC + Cross-Cloud AIR), regional `ModelArmorPlugin` + 2-gap callback + repo DLP-first rule |
| **06** | [`06_live_voice_generative_ui_and_ambient_event_agents.md`](./06_live_voice_generative_ui_and_ambient_event_agents.md) | `m06_` (`l06_1`–`l06_3`) | [`06_live_audio_bandwidth_and_ambient_trigger_profile.png`](../assets/06_live_audio_bandwidth_and_ambient_trigger_profile.png) | `LiveRequestQueue` + regional `gemini-3.8-live` WAV streaming, `UiWidget` + MCP provider in `adk web`, ambient `--trigger_sources pubsub,eventarc` + `--trigger_oidc_audience` |
| **07** | [`07_agent_evaluation_stage3_capstone_and_governance_studio.md`](./07_agent_evaluation_stage3_capstone_and_governance_studio.md) | `m07_` (`l07_1`–`l07_2`) + `studio/` | [`07_stage3_capstone_eval_variance_and_studio_telemetry.png`](../assets/07_stage3_capstone_eval_variance_and_studio_telemetry.png) | `AgentEvaluator` + `MultiRunConfig` confidence bounds, Stage 3 Governed Capstone (`l07_2` + `grade.py`), Governance Studio (`127.0.0.1:8086`), FinOps & zero-orphan teardown |

## Reading Guide

1. Read the lecture chapter before running the corresponding module's pure-Python `demo.py` and `exercise.py` labs.
2. Keep the paired Cheatsheet (`../cheatsheets/0N_*.md`) and ADR (`../architectures/0N_*.md`) open beside your editor during coding blocks.
3. Work through the four `<details>` self-check questions at the end of every chapter before advancing to the next module and Stage 3 Governance Studio (`127.0.0.1:8086`).

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
