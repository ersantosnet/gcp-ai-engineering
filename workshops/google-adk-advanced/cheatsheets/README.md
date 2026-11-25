# Production Cheatsheets (`google-adk-advanced`)

Verified `google-adk==2.15.0` API syntax, Pydantic constructor tables, serving-tier headers, URI schemes, security boundaries, and CLI recipes for **Stage 3: TheLook Governed Data Agent on Gemini Enterprise Agent Platform**.

- **Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Architectures](../architectures/README.md) | [Slide Decks](../slides/README.md) | [References](../references/README.md)

## Master Cheatsheet Index

| # | Cheatsheet File | Module Alignment | Primary Quick-Reference Coverage |
| :-: | :--- | :---: | :--- |
| **01** | [`01_app_runconfig_resumability_and_base_agent.md`](./01_app_runconfig_resumability_and_base_agent.md) | M01 | `App`, `RunConfig` (`extra='forbid'`), `ResumabilityConfig`, `BaseAgent._run_async_impl`, structured payload HITL resume |
| **02** | [`02_protocol_matrix_openapi_mcp_and_a2a.md`](./02_protocol_matrix_openapi_mcp_and_a2a.md) | M02 | `OpenAPIToolset`, `APIHubToolset`, deprecated `ApiRegistry` (`CL-172` -> `AgentRegistry`), `to_mcp_server`, `to_a2a`, `AgentCardBuilder`, `RemoteA2aAgent` |
| **03** | [`03_context_cache_consumption_tiers_and_builtin_plugins.md`](./03_context_cache_consumption_tiers_and_builtin_plugins.md) | M03 | `ContextCacheConfig`, `EventsCompactionConfig`, PayGo headers & PT burndown (`10:1` vs. `20:1`), full ADK `2.15.0` built-in plugin catalog (`ToolCallIntegrityPlugin`), `SkillToolset`, Sandboxes |
| **04** | [`04_agent_runtime_service_uris_and_knowledge_backends.md`](./04_agent_runtime_service_uris_and_knowledge_backends.md) | M04 | `ServiceRegistry` URI schemes (`agentengine://`, `gs://`, `rag://`, `sqlite://`), `VertexAiSessionService`, `VertexAiMemoryBankService`, `VertexAiRagRetrieval`, `DataAgentToolset`, optional `SpannerToolset` |
| **05** | [`05_identity_registry_and_agent_gateway_matrix.md`](./05_identity_registry_and_agent_gateway_matrix.md) | M05 (`l05_1`–`l05_3`) | SPIFFE `principal://`, `AGENT_IDENTITY` creation-time lock, 24h X.509 mTLS & RFC 9449 DPoP, `GcpAuthProvider`, `SecretManagerClient`, `AgentRegistry`, Agent Gateway (`1` vs. `4` limits), NLC, Cross-Cloud AIR |
| **06** | [`06_model_armor_layers_and_endpoints.md`](./06_model_armor_layers_and_endpoints.md) | M05 (`l05_4`) | Regional (`modelarmor.<LOCATION>.rep.googleapis.com` + PSC) vs. Global (`modelarmor.googleapis.com` Floor Settings ONLY), `ModelArmorPlugin`, 2-gap callback, `ByteDataItem`, `SdpBasicConfig` vs. `SdpAdvancedConfig`, repo DLP-first rule |
| **07** | [`07_live_voice_generative_ui_ambient_and_eval.md`](./07_live_voice_generative_ui_ambient_and_eval.md) | M06–M07 + `studio/` | `LiveRequestQueue`, `gemini-3.8-live`, `UiWidget`, `--trigger_sources pubsub,eventarc`, `--trigger_oidc_audience`, `AgentEvaluator`, `MultiRunConfig`, Governance Studio (`127.0.0.1:8086`) |

## Production Symptom to Cheatsheet Lookup

| Observed Production / Lab Symptom | Open This Cheatsheet |
| :--- | :--- |
| `RunConfig` raises Pydantic `ValidationError`, or restart drops HITL confirmation | [`01_app_runconfig_resumability_and_base_agent.md`](./01_app_runconfig_resumability_and_base_agent.md) |
| `OpenAPIToolset` blocks private IP, `ApiRegistry` emits `DeprecationWarning`, or `/.well-known/agent-card.json` returns `404` | [`02_protocol_matrix_openapi_mcp_and_a2a.md`](./02_protocol_matrix_openapi_mcp_and_a2a.md) |
| `RunConfig.service_tier="flex"` ignored, `ToolCallIntegrityError`, or PT GSU burndown sizing | [`03_context_cache_consumption_tiers_and_builtin_plugins.md`](./03_context_cache_consumption_tiers_and_builtin_plugins.md) |
| Wrong `VertexAiLoadProfilesTool` or `SpannerToolSettings` import, or `$0.30/GiB-month` storage drift | [`04_agent_runtime_service_uris_and_knowledge_backends.md`](./04_agent_runtime_service_uris_and_knowledge_backends.md) |
| Gateway rejects second ingress policy, `AGENT_IDENTITY` missing at creation, or CEL rejected in NLC | [`05_identity_registry_and_agent_gateway_matrix.md`](./05_identity_registry_and_agent_gateway_matrix.md) |
| Model Armor HTTP `403` on global endpoint, `ByteDataItem` rejected, or tool-output PII not redacted | [`06_model_armor_layers_and_endpoints.md`](./06_model_armor_layers_and_endpoints.md) |
| `gemini-3.8-live` fails on `global`, ambient trigger returns `401`, or Studio `TestClient` fails | [`07_live_voice_generative_ui_ambient_and_eval.md`](./07_live_voice_generative_ui_ambient_and_eval.md) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
