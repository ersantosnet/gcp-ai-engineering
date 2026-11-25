# Official Reference Documentation Index (`google-adk-advanced`)

Every curated Google ADK `2.15.0`, A2A, Agent Skills, and Google Cloud reference page supporting **Google ADK Advanced** is organized below by module, with a concise note explaining when to consult each page during Stage 3 of the **TheLook Governed Data Agent** curriculum (`bigquery-public-data.thelook_ecommerce`).

- **Workshop home:** [`../README.md`](../README.md)
- **Instructor guide:** [`../INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)
- **Reference hubs:** [`lectures/`](../lectures/README.md) | [`architectures/`](../architectures/README.md) | [`cheatsheets/`](../cheatsheets/README.md) | [`slides/`](../slides/README.md)

## Module 01: Advanced Agents and Durable Orchestration (`m01_advanced_agents_and_durable_orchestration`)

| Resource | When to Read It |
| :--- | :--- |
| [ADK Custom Agents Guide](https://adk.dev/agents/custom-agents/) | Read during `l01_1` when subclassing `BaseAgent` (`_run_async_impl`) to build the three-tier model cascade. |
| [ADK Runtime Resume Guide](https://adk.dev/runtime/resume/) | Read during `l01_2` and `l01_3` for `ResumabilityConfig(is_resumable=True)`, checkpoint persistence, and cross-restart resume. |
| [ADK Runtime RunConfig Reference](https://adk.dev/runtime/runconfig/) | Consult across `l01_2`, `l03_5`, and `l06_1` for `RunConfig` bounds (`max_llm_calls`, `http_options`, `streaming_mode`, and interactions-only `service_tier`). |
| [Vertex AI Gemini 4 Argon Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-argon) | Reference during `l01_1` and Lecture 03 for `gemini-4-argon` escalation capabilities, `global` location routing, and `20:1` PT cached-token burndown. |

## Module 02: Enterprise Protocols — OpenAPI, MCP Server, and A2A (`m02_protocols_openapi_mcp_a2a`)

| Resource | When to Read It |
| :--- | :--- |
| [ADK OpenAPI Toolset Guide](https://adk.dev/tools-custom/openapi-tools/) | Read during `l02_1` for `OpenAPIToolset`, OIDC ID-token `header_provider`, and `allow_private_network_access=False` SSRF protection. |
| [ADK Apigee API Hub Integration](https://adk.dev/integrations/apigee-api-hub/) | Reference in Lecture 02 and Cheatsheet 02 when integrating governed enterprise REST catalogs through `APIHubToolset`. |
| [ADK API Registry Integration (Legacy)](https://adk.dev/integrations/api-registry/) | Consult in Lecture 02 and Cheatsheet 02 for legacy `ApiRegistry` deprecation context in ADK `2.15.0` and migration to `AgentRegistry`. |
| [ADK Expose Agent as MCP Server](https://adk.dev/tools-custom/mcp-tools/agent-as-server/) | Read during `l02_2` when exposing an ADK agent as a FastMCP Streamable HTTP server via `to_mcp_server()`. |
| [ADK Agent2Agent (A2A) Overview](https://adk.dev/a2a/) | Start here in Module 02 for ADK's Agent2Agent architecture, `AgentCard` discovery, and protocol transport bindings. |
| [ADK A2A Quickstart: Exposing an Agent](https://adk.dev/a2a/quickstart-exposing/) | Read during `l02_3` for exposing an ADK agent via `to_a2a()`, `AgentCardBuilder`, and `adk generate_agent_card`. |
| [ADK A2A Quickstart: Consuming a Remote Agent](https://adk.dev/a2a/quickstart-consuming/) | Read during `l02_4` for consuming remote A2A specialists with `RemoteA2aAgent`. |
| [A2A Protocol Specification (Latest)](https://a2a-protocol.org/latest/specification) | Authoritative open A2A protocol specification covering `AgentCard`, tasks, artifacts, messages, and streaming transport contracts. |
| [A2A and MCP Protocol Comparison](https://a2a-protocol.org/latest/topics/a2a-and-mcp) | Consult in Lecture 02 and Cheatsheet 02 to decide when to expose an integration as MCP tools vs. remote A2A agents. |
| [Cloud Run: Deploy A2A Agents](https://docs.cloud.google.com/run/docs/deploy-a2a-agents) | Follow during `l02_3` when deploying A2A ASGI services onto Cloud Run with IAM authentication and keyless identities. |

## Module 03: Context Engineering, Plugins, Sandboxes, and Consumption Tiers (`m03_context_engineering_and_extensibility`)

| Resource | When to Read It |
| :--- | :--- |
| [ADK Context Caching Guide](https://adk.dev/context/caching/) | Read during `l03_1` to configure `ContextCacheConfig` on `App` and measure real cached token counts. |
| [ADK Event Compaction Guide](https://adk.dev/context/compaction/) | Read during `l03_1` to configure `EventsCompactionConfig` (`compaction_interval`, `overlap_size`, `token_threshold`). |
| [Vertex AI Context Caching Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview) | Consult in `l03_1` and Lecture 03 for implicit vs. explicit context caching discounts (`90%`), TTL storage fees, and minimum prefix sizes. |
| [ADK Plugins Guide](https://adk.dev/plugins/) | Read during `l03_2` and Cheatsheet 03 for `BasePlugin`, `App(plugins=[...])`, `ToolCallIntegrityPlugin`, and the ADK `2.15.0` built-in plugin catalog. |
| [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/) | Read during `l03_2` to stream lifecycle telemetry into BigQuery `agent_events` via `BigQueryAgentAnalyticsPlugin`. |
| [ADK Agent Skills Guide](https://adk.dev/skills/) | Read during `l03_3` to package progressive L1/L2/L3 domain skills with `SkillToolset`. |
| [ADK Skills Registry Integration](https://adk.dev/integrations/skills-registry/) | Consult during `l03_3` to resolve versioned skills from Google Cloud Agent Registry (`v1alpha` Preview). |
| [Agent Skills Open Specification](https://agentskills.io/specification) | Open specification defining `SKILL.md` frontmatter, directory layout, and progressive reference loading. |
| [Agent Registry: Scan Skills](https://docs.cloud.google.com/agent-registry/scan-skills) | Read during `l03_3` for Skill Registry security scanning policies (`ENABLED_BLOCKING`, `ENABLED_NONBLOCKING`, `DISABLED`). |
| [ADK Agent Runtime Code Execution](https://adk.dev/integrations/code-exec-agent-runtime/) | Read during `l03_4` for `AgentEngineSandboxCodeExecutor` and `CloudRunSandboxCodeExecutor`. |
| [Agent Platform Sandbox Code Execution Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/code-execution-overview) | Consult during `l03_4` for Agent Sandbox gVisor isolation, 14-day TTL persistence, and sandbox quotas (Preview). |
| [ADK Model Routing Guide](https://adk.dev/agents/models/routing/) | Read during `l03_5` to combine ADK model selection with Vertex AI serving tiers and fallbacks. |
| [Vertex AI Model Consumption Options](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/deploy/consumption-options) | Start here in `l03_5` and Lecture 03 to compare Standard PayGo, Flex PayGo, Priority PayGo, and Provisioned Throughput. |
| [Vertex AI Standard PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/standard-paygo) | Reference in `l03_5` for Standard PayGo baseline pricing, Dynamic Shared Quota, and spend tiers. |
| [Vertex AI Flex PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/flex-paygo) | Read during `l03_5` for Flex PayGo's `50%` discount, strict `global`-only endpoint rule, supported 3.x models, and `ON_DEMAND_FLEX` verification. |
| [Vertex AI Priority PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/priority-paygo) | Read during `l03_5` for `X-Vertex-AI-LLM-Shared-Request-Type: priority`, `X-Vertex-AI-LLM-Request-Type: shared`, and `ON_DEMAND_PRIORITY` verification. |
| [Vertex AI Provisioned Throughput Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/provisioned-throughput/overview) | Consult in Lecture 03 for GSU capacity planning and per-model cached-token burndown (`10:1` Gemini 3.x vs. `20:1` Gemini 4). |

## Module 04: State, Memory, and Knowledge Backends (`m04_state_memory_and_knowledge`)

| Resource | When to Read It |
| :--- | :--- |
| [Agent Runtime Sessions with ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sessions/manage-with-adk) | Read during `l04_1` to back ADK sessions with `VertexAiSessionService` and `agentengine://` URIs. |
| [ADK Memory Guide](https://adk.dev/sessions/memory/) | Read during `l04_2` for ADK memory abstractions (`PreloadMemoryTool`, `LoadMemoryTool`, and Memory Bank integration). |
| [Vertex AI Memory Bank ADK Quickstart](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/adk-quickstart) | Follow during `l04_2` to attach `VertexAiMemoryBankService` and trigger asynchronous `GenerateMemories` extraction. |
| [Vertex AI Memory Bank User Profiles](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/profiles) | Read during `l04_2` for typed user profiles, ambient `InstructionProvider` preloading, and `VertexAiLoadProfilesTool`. |
| [Vertex AI RAG Engine Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/rag-engine/rag-overview) | Read during `l04_3` to provision a Vertex AI RAG corpus and ground queries with `VertexAiRagRetrieval`. |
| [ADK Data Agent Toolset Integration](https://adk.dev/integrations/data-agent/) | Read during `l04_4` for `DataAgentToolset` and read-only `DataAgentToolConfig` settings. |
| [BigQuery Conversational Analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics) | Consult during `l04_4` for Conversational Analytics API architecture and IAM prerequisites (`roles/cloudaicompanion.user`). |
| [BigQuery: Create Data Agents](https://docs.cloud.google.com/bigquery/docs/create-data-agents) | Follow during `l04_4` to author grounded BigQuery Data Agents with verified business context over TheLook tables. |
| [ADK Spanner Integration](https://adk.dev/integrations/spanner/) | Read during optional `l04_5` for `SpannerToolset`, `SpannerToolSettings`, and `vector_store_similarity_search`. |
| [Vertex AI Gemini Embedding 2 Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/embedding-2) | Reference during optional `l04_5` for `gemini-embedding-2` multimodal embeddings in Spanner vector search. |

## Module 05: Zero-Trust Identity, Registry, Gateway, and Model Armor (`m05_governance_and_security`)

| Resource | When to Read It |
| :--- | :--- |
| [ADK Agent Identity Integration](https://adk.dev/integrations/agent-identity/) | Read during `l05_1` to register `GcpAuthProvider` and `GcpAuthProviderScheme` with ADK `CredentialManager`. |
| [IAM Agent Identity Overview](https://docs.cloud.google.com/iam/docs/agent-identity-overview) | Consult in `l05_1` and Lecture 05 for SPIFFE `principal://` URIs, creation-time identity locking, and non-impersonable agent principals. |
| [Context-Aware Access for Agent Security](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security) | Read in Lecture 05 and Architecture 05 for 24-hour X.509 mTLS, RFC 9449 DPoP proofs past Agent Gateway, and CAA defaults. |
| [ADK Secret Manager Integration](https://adk.dev/integrations/secret-manager/) | Read during `l05_1` to fetch runtime credentials with `SecretManagerClient` without committing static secrets. |
| [Google Cloud Secret Manager Overview](https://docs.cloud.google.com/secret-manager/docs/overview) | Reference during `l05_1` and `infra/` setup for Secret Manager versioning and `roles/secretmanager.secretAccessor` least privilege. |
| [ADK Agent Registry Integration](https://adk.dev/integrations/agent-registry/) | Read during `l02_4` and `l05_2` to resolve remote A2A agents and MCP toolsets via `AgentRegistry`. |
| [Google Cloud Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview) | Start here in `l05_2` for the Agent Registry `v1` data model (`services/*`, `agents/*`, `mcpServers/*`, `endpoints/*`) and auto-registration. |
| [Agent Registry: Manage Bindings](https://docs.cloud.google.com/agent-registry/manage-bindings) | Read during `l05_2` to bind source agent URNs to target MCP/A2A URNs with auth providers and OAuth scopes. |
| [Agent Gateway Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/agent-gateway-overview) | Start here in `l05_3` for `CLIENT_TO_AGENT` ingress vs. `AGENT_TO_ANYWHERE` egress governance topologies (Preview). |
| [Set Up Agent Gateway](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-agent-gateway) | Follow during `l05_3` for `agent_gateway_config`, `gcloud network-services agent-gateways import`, and ingress (`1`) vs. egress (`4`) policy limits. |
| [Cross-Cloud Agent Gateway Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agents/governance/agent-gateway-cross-cloud/overview) | Read in Architecture 05 for the Preview three-plane cross-cloud gateway and satellite Envoy proxies running the AIR sidecar. |
| [Configure Semantic Governance Policies](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/policies/configure-semantic-governance) | Read during `l05_3` for Natural Language Constraint (NLC) semantic policies, `DRY_RUN` mode, and `gcloud beta ai semantic-governance-policies`. |
| [ADK Model Armor Integration](https://adk.dev/integrations/model-armor/) | Read during `l05_4` for ADK `2.15.0` `ModelArmorPlugin` and `ModelArmorConfig` integration. |
| [Google Cloud Model Armor Overview](https://docs.cloud.google.com/model-armor/overview) | Start here in `l05_4` for Model Armor filter architecture, `ByteDataItem` bounds, and SDP inspection/de-identification configurations. |
| [Model Armor: Manage Templates](https://docs.cloud.google.com/model-armor/manage-templates) | Follow during `l05_4` and `infra/` setup to create regional Model Armor templates on `modelarmor.<LOCATION>.rep.googleapis.com`. |
| [Model Armor: Sanitize Prompts and Responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) | Consult during `l05_4` when implementing the two-gap callback (`ByteDataItem` `69 B`–`4 MB`, `IMAGE` Preview `us`/`eu`, `SdpAdvancedConfig`). |
| [Model Armor: Configure Floor Settings](https://docs.cloud.google.com/model-armor/configure-floor-settings) | Reference in `l05_4` and Cheatsheet 06 for global-endpoint (`modelarmor.googleapis.com`) opt-in Floor Settings and MCP server enforcement (never mutated in live smoke). |
| [Model Armor and Agent Gateway Integration](https://docs.cloud.google.com/model-armor/model-armor-agent-gateway-integration) | Consult in `l05_3` and `l05_4` to bind Model Armor templates to Agent Gateway via Service Extensions (`roles/modelarmor.calloutUser`). |

## Module 06: Live Voice, Generative UI, and Ambient Event Agents (`m06_multimodal_and_event_driven_agents`)

| Resource | When to Read It |
| :--- | :--- |
| [ADK Live Bidirectional Streaming in Python](https://adk.dev/live/get-started/streaming-python/) | Read during `l06_1` for `LiveRequestQueue`, `Runner.run_live()`, and bidirectional audio streaming in Python. |
| [Vertex AI Gemini 3.8 Live Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-live) | Consult during `l06_1` for `gemini-3.8-live` regional WebSocket session limits, VAD, and native audio pricing. |
| [ADK Generative UI (A2UI) Integration](https://adk.dev/integrations/a2ui/) | Read during `l06_2` to emit declarative `UiWidget` payloads backed by an MCP widget provider in `adk web`. |
| [ADK Ambient Event-Driven Agents](https://adk.dev/runtime/ambient-agents/) | Read during `l06_3` for `--trigger_sources pubsub,eventarc`, `--trigger_oidc_audience`, and OIDC-authenticated `/apps/{app_name}/trigger/*` endpoints. |

## Module 07: Agent Evaluation and Stage 3 Capstone (`m07_quality_and_capstone`)

| Resource | When to Read It |
| :--- | :--- |
| [ADK Agent Evaluation Guide](https://adk.dev/evaluate/) | Read during `l07_1` and `l07_2` for `AgentEvaluator`, `MultiRunConfig`, rubric evaluation criteria, and release gating. |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
