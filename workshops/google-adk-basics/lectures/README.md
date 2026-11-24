# Theoretical Lectures — Google ADK Basics

> [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architectures](../architectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [Slide Decks](../slides/README.md) | [References](../references/README.md)

These six textbook-depth chapters provide the architectural theory, ADK `2.15.0` runtime internals, worked quantitative cost/capacity calculations, Mermaid dataflows, annotated production code walkthroughs, and Break-It forensics behind the 23 hands-on lessons in **Google ADK Basics** (**TheLook analyst** Stage 1 over `bigquery-public-data.thelook_ecommerce`).

## Complete Lecture Catalog

| # | Lecture Chapter | Module & Lessons | Embedded Visual Chart | Core Engineering Focus |
| :-: | :--- | :---: | :--- | :--- |
| **01** | [`01_agent_foundations_on_vertex_ai.md`](./01_agent_foundations_on_vertex_ai.md) | `m01` (`l01_1`–`l01_4`) | `01_vertex_model_cost_and_token_economics.png` | `LlmAgent`, `App`, `Runner`, `RunConfig`, `event.is_final_response()`, `GenerateContentConfig`, `ThinkingConfig`, dual enterprise Vertex AI env, `adk web` / `adk telemetry`. |
| **02** | [`02_structured_contracts_and_validation.md`](./02_structured_contracts_and_validation.md) | `m02` (`l02_1`–`l02_2`) | `02_schema_validation_and_tool_contract_overhead.png` | BigQuery-row `output_schema`, `output_key`, tool-backed `set_model_response`, root `input_schema` (`BaseNode._validate_input_data()` `ValidationError`), `AgentTool` schemas, `LlmAgent.mode`. |
| **03** | [`03_tools_and_grounding_on_google_cloud.md`](./03_tools_and_grounding_on_google_cloud.md) | `m03` (`l03_1`–`l03_5`) | `03_bigquery_bytes_billed_and_tool_selection_profile.png` | Typed `FunctionTool`s, `BigQueryToolset` (`google.adk.integrations.bigquery`, `WriteMode.BLOCKED`, `10 MiB` floor), `AgentTool(include_plugins=False)`, `google_search` vs `VertexAiSearchTool`, `BuiltInCodeExecutor`. |
| **04** | [`04_state_sessions_and_artifacts.md`](./04_state_sessions_and_artifacts.md) | `m04` (`l04_1`–`l04_4`) | `04_session_backend_latency_and_storage_profile.png` | Four state scopes (`user:`, `app:`, `temp:`), `{key?}`, `ReadonlyContext.session.id`, `InstructionProvider` over GCS, `FirestoreSessionService`, `DatabaseSessionService(db_url=...)`, `GcsArtifactService` vs `GCSToolset`. |
| **05** | [`05_model_context_protocol_and_managed_mcp.md`](./05_model_context_protocol_and_managed_mcp.md) | `m05` (`l05_1`–`l05_4`) | `05_mcp_transport_latency_and_discovery_overhead.png` | MCP `2026-07-28`, camelCase `McpToolset`, Stdio vs Streamable HTTP (SSE deprecated), Cloud Run OIDC `header_provider`, Google Cloud Managed MCP (`roles/mcp.toolUser`, IAM CEL), `ToolboxToolset`. |
| **06** | [`06_declarative_config_testing_and_first_deploy.md`](./06_declarative_config_testing_and_first_deploy.md) | `m06` (`l06_1`–`l06_4`) | `06_basics_capstone_turn_cost_and_runtime_budget.png` | `root_agent.yaml` `ToolConfig`, offline testing pyramid (`pytest` + `ScriptedLlm` v2 + `adk_lab.fakes`, `adk eval`, `adk test`, `adk conformance` replay), `adk deploy agent_engine`, Stage 1 Capstone `grade.py`, zero-orphan teardown. |

## Recommended Study Flow

1. **Before Coding a Module:** Read Sections 1–4 of the module's lecture chapter (or review the companion [Marp Slide Deck](../slides/README.md)) to lock in mental models and ADK `2.15.0` invariants.
2. **During Hands-On Labs:** Keep the companion [Cheatsheet](../cheatsheets/README.md) and [Architecture ADR](../architectures/README.md) open while running `demo.py` (live and `--offline`) and completing `exercise.py`.
3. **After Completing the Module:** Answer Section 9's self-check questions before expanding the `<details>` worked solutions.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
