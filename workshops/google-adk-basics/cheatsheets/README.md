# Production Cheatsheets — Google ADK Basics

> [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Architectures](../architectures/README.md) | [Slide Decks](../slides/README.md) | [References](../references/README.md)

Keep these six quick-reference sheets open beside your editor while working through the 23 hands-on lessons in **Google ADK Basics** (`google-adk 2.15.0`, Python `3.12`, Vertex AI default). Every constructor parameter, service URI scheme, IAM role, and CLI flag below was verified directly against pinned `google-adk 2.15.0` and the dated rates in `workshops/google-adk-shared/adk_lab/pricing.json`.

## Complete Cheatsheet Catalog

| # | Cheatsheet | Modules Covered | When to Open |
| :-: | :--- | :---: | :--- |
| **01** | [`01_llm_agent_and_generate_content_config.md`](./01_llm_agent_and_generate_content_config.md) | `m01`, `m02` | Configuring `LlmAgent`, `App`, `GenerateContentConfig`, `ThinkingConfig`, GA Gemini pricing, and dual enterprise env vars. |
| **02** | [`02_runner_session_and_event_api.md`](./02_runner_session_and_event_api.md) | `m01`, `m02`, `m04` | Wiring `Runner` / `InMemoryRunner`, `RunConfig`, `Session` lifecycle re-fetches, `Event` / `EventActions`, and `event.is_final_response()`. |
| **03** | [`03_tool_type_decision_matrix.md`](./03_tool_type_decision_matrix.md) | `m03`, `m04`, `m05` | Choosing between `FunctionTool`, `BigQueryToolset`, `AgentTool`, `google_search`, `VertexAiSearchTool`, `BuiltInCodeExecutor`, `load_artifacts`, `GCSToolset`, `McpToolset`, and `ToolboxToolset`. |
| **04** | [`04_state_prefixes_and_service_uris.md`](./04_state_prefixes_and_service_uris.md) | `m04` | Managing `session`, `user:`, `app:`, and `temp:` scopes, `{key?}` templating, `ServiceRegistry` URIs, `FirestoreSessionService`, `DatabaseSessionService(db_url=...)`, and `GcsArtifactService`. |
| **05** | [`05_mcp_transports_and_managed_mcp_endpoints.md`](./05_mcp_transports_and_managed_mcp_endpoints.md) | `m05` | Selecting Stdio vs Streamable HTTP (avoiding deprecated SSE), Cloud Run OIDC `header_provider`, Google Cloud Managed MCP endpoints, `roles/mcp.toolUser` IAM CEL conditions, and `ToolboxToolset`. |
| **06** | [`06_adk_cli_quick_reference.md`](./06_adk_cli_quick_reference.md) | `m01`, `m06` | Looking up verified `adk 2.15.0` subcommands (`run`, `web`, `api_server`, `deploy`, `eval`, `test`, `conformance`, `migrate session`, `telemetry`), deprecated flags to avoid, and `adk_lab` verification CLIs. |

## Core ADK 2.15 Hygiene Rules at a Glance

- **Zero Deprecation Env:** Set both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` in `.env`.
- **Span Privacy Default:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` unless explicitly inspecting prompt payloads in a sanitized dev project.
- **Identifier-Safe Folders:** Always use `mNN_slug/lNN_M_slug` so `NestedAgentLoader` and `adk web` discover every lesson cleanly.
- **BigQuery Safety First:** Import from `google.adk.integrations.bigquery`, enforce `WriteMode.BLOCKED`, and set `maximum_bytes_billed >= 10_485_760` (`10 MiB` floor).
- **Loopback Only:** Bind `adk web` and `adk api_server` strictly to `127.0.0.1`.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
