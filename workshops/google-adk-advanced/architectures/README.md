# Architecture Decision Records (`google-adk-advanced`)

System topologies, runtime sequence diagrams, IAM boundaries, trade-off tables, and cost guardrails for **Stage 3: TheLook Governed Data Agent on Gemini Enterprise Agent Platform** (`google-adk==2.15.0`).

- **Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [Slide Decks](../slides/README.md) | [References](../references/README.md)

## Architecture Index

| # | Architecture Decision Record | Scope / Module | Primary Mermaid Topologies |
| :-: | :--- | :--- | :--- |
| **00** | [`00_advanced_track_blueprint.md`](./00_advanced_track_blueprint.md) | Master Track Blueprint | 3-layer pure-Python workshop topology + live vs. `--offline` 6-stage `adk_lab.demo` & 10-category `fcntl.flock` teardown sequence |
| **01** | [`01_custom_base_agent_and_durable_resumability_topology.md`](./01_custom_base_agent_and_durable_resumability_topology.md) | Module 01 (`m01_`) | 3-tier `BaseAgent` Flash-Lite -> Flash -> Argon cascade + cross-restart checkpoint & structured payload HITL resume sequence |
| **02** | [`02_openapi_mcp_server_and_a2a_federation_topology.md`](./02_openapi_mcp_server_and_a2a_federation_topology.md) | Module 02 (`m02_`) | `OpenAPIToolset` + `to_mcp_server` + `to_a2a` Cloud Run federation + `AgentRegistry` -> `RemoteA2aAgent` delegation sequence |
| **03** | [`03_context_cache_plugins_sandbox_and_paygo_topology.md`](./03_context_cache_plugins_sandbox_and_paygo_topology.md) | Module 03 (`m03_`) | `ContextCacheConfig`, `EventsCompactionConfig`, `ToolCallIntegrityPlugin` HMAC & `agent_events` telemetry + Sandboxes & PayGo tiers |
| **04** | [`04_runtime_sessions_memory_bank_rag_and_spanner_topology.md`](./04_runtime_sessions_memory_bank_rag_and_spanner_topology.md) | Module 04 (`m04_`) | `VertexAiSessionService`, `VertexAiMemoryBankService`, `VertexAiRagRetrieval`, `DataAgentToolset` & optional `SpannerToolset` vector search |
| **05** | [`05_zero_trust_identity_gateway_cross_cloud_and_model_armor_topology.md`](./05_zero_trust_identity_gateway_cross_cloud_and_model_armor_topology.md) | Module 05 (`m05_`) | Agent Gateway ingress (`1`) & egress (`<= 4` unordered), DLP-first repo rule + Model Armor, Preview Cross-Cloud 3-Plane + AIR sidecar, and SPIFFE/24h X.509/mTLS/DPoP sequence |
| **06** | [`06_live_voice_a2ui_and_ambient_triggers_topology.md`](./06_live_voice_a2ui_and_ambient_triggers_topology.md) | Module 06 (`m06_`) | Bidirectional `LiveRequestQueue` (`gemini-3.8-live`), `UiWidget` MCP provider & ambient Pub/Sub + Eventarc OIDC push trigger sequence |
| **07** | [`07_evaluation_stage3_capstone_and_governance_studio_topology.md`](./07_evaluation_stage3_capstone_and_governance_studio_topology.md) | Module 07 (`m07_`) + `studio/` | `AgentEvaluator` + `MultiRunConfig` rubric gating, Stage 3 Governed Capstone & Governance Studio (`127.0.0.1:8086`) 3-view audit sequence |

## How to Use These ADRs

1. Read **`00_advanced_track_blueprint.md`** first to understand the global vs. regional Vertex AI split, Terraform `L1` billing override, `--offline` fake isolation, and zero-orphan teardown sequence.
2. Open the module ADR (`01_`–`07_`) alongside its companion Lecture (`../lectures/0N_*.md`) and Cheatsheet (`../cheatsheets/0N_*.md`) before implementing `exercise.py`.
3. Every Mermaid diagram in this directory renders natively on GitHub and is validated by `tools/check_markdown.py`.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
