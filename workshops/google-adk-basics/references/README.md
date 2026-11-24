# Official Documentation References — Google ADK Basics

> [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Architectures](../architectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [Slide Decks](../slides/README.md)

This hub provides the complete module-grouped official documentation catalog for **Google ADK Basics** (`google-adk 2.15.0`, Vertex AI default, **TheLook analyst** Stage 1 over `bigquery-public-data.thelook_ecommerce`). Every link below points directly to a canonical page on `adk.dev`, `docs.cloud.google.com`, or `modelcontextprotocol.io`.

## 1. Track Foundations and Environment Setup (`m00_setup`)

| Official Documentation Link | When to Read It |
| :--- | :--- |
| [Google ADK Documentation](https://adk.dev/) | Start here for top-level navigation across the Google Agent Development Kit ecosystem and SDK portals. |
| [ADK 2.0 Architecture and Migration Overview](https://adk.dev/2.0/) | Read before starting to see how ADK `2.x` organizes `LlmAgent`, `App`, workflows, and Google Cloud integrations. |
| [ADK Get Started Hub](https://adk.dev/get-started/) | Use as the onboarding index for local installation, project configuration, and quickstarts. |
| [About Google Agent Development Kit](https://adk.dev/get-started/about/) | Review core ADK design principles and how ADK fits in the Google Cloud AI and Agent Platform stack. |
| [ADK Get Started on Google Cloud](https://adk.dev/get-started/google-cloud/) | Follow when configuring Vertex AI project IDs, regions, and dual enterprise environment variables. |
| [ADK Python Installation Guide](https://adk.dev/get-started/installation/) | Reference for Python `3.12` compatibility and `google-adk` extras (`db`, `eval`, `gcp`, `mcp`, `toolbox`). |
| [Google Cloud Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials) | Consult when setting up keyless `gcloud auth application-default login` authentication or diagnosing credential discovery. |

## 2. Module 01 — Agent Foundations on Vertex AI (`m01_agent_foundations`)

| Official Documentation Link | When to Read It |
| :--- | :--- |
| [ADK Python Quickstart](https://adk.dev/get-started/python/) | Read alongside `l01_1` to see the canonical minimal Python `agent.py` package structure. |
| [ADK Agents Overview](https://adk.dev/agents/) | Use to contrast `LlmAgent` against workflow graphs and custom `BaseAgent` orchestrators. |
| [ADK LlmAgent Guide](https://adk.dev/agents/llm-agents/) | Reference across `l01_1`–`l02_2` for `instruction`, `tools`, `mode`, `input_schema`, `output_schema`, and `output_key`. |
| [ADK Model Integrations Overview](https://adk.dev/agents/models/) | Consult when selecting Gemini backends or wiring custom `BaseLlm` adapters such as `ScriptedLlm`. |
| [ADK Google Gemini Model Configuration](https://adk.dev/agents/models/google-gemini/) | Reference in `l01_1` and `l01_3` for Vertex AI routing, `GenerateContentConfig`, `ThinkingConfig`, and safety settings. |
| [Gemini 3.8 Flash Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-flash) | Check context windows, tool-calling capabilities, and regional availability for the default workshop model. |
| [Gemini 3.5 Flash-Lite Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash-lite) | Check latency and cost trade-offs when choosing the lightweight GA tier for simple routing or triage turns. |
| [ADK App Container and Plugins Guide](https://adk.dev/apps/) | Read in `l01_4` and `l04_4` to wrap `root_agent` in `App` and attach plugins without `Runner(plugins=...)` deprecation warnings. |
| [ADK Events and EventActions Guide](https://adk.dev/events/) | Reference in `l01_2` for `Event` fields, calling `event.is_final_response()` as a method, and `state_delta` / `artifact_delta`. |
| [ADK Runtime Overview](https://adk.dev/runtime/) | Read to understand how `Runner` coordinates agents, sessions, artifacts, and Vertex AI invocations. |
| [ADK Runtime Event Loop](https://adk.dev/runtime/event-loop/) | Deep-dive in `l01_2` on the asynchronous yield-commit-resume loop inside `Runner.run_async()`. |
| [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/) | Consult in `l01_2`–`l01_3` for `max_llm_calls`, `streaming_mode`, billing `labels`, and per-run overrides. |
| [ADK Command-Line Interface Runtime Guide](https://adk.dev/runtime/command-line/) | Reference in `l01_4` when executing single-turn or interactive terminal runs via `adk run`. |
| [ADK Web Interface (adk web) Guide](https://adk.dev/runtime/web-interface/) | Read in `l01_4` to launch `adk web --host 127.0.0.1` and inspect event timelines and session state diffs visually. |
| [ADK FastAPI Server (adk api_server) Guide](https://adk.dev/runtime/api-server/) | Use in `l01_4` to expose local REST endpoints for client testing on loopback `127.0.0.1`. |
| [ADK CLI API Reference](https://adk.dev/api-reference/cli/) | Keep open alongside [Cheatsheet 06](../cheatsheets/06_adk_cli_quick_reference.md) for exact `adk` subcommand flags. |

## 3. Module 02 — Structured Contracts and Schema Validation (`m02_structured_contracts`)

| Official Documentation Link | When to Read It |
| :--- | :--- |
| [ADK Tool and Schema Limitations](https://adk.dev/tools/limitations/) | Read in `l02_1`–`l03_4` for exact constraints when combining structured Pydantic schemas, built-in grounding tools, and function tools. |

Also cross-reference [ADK LlmAgent Guide](https://adk.dev/agents/llm-agents/) for `input_schema`, `output_schema`, `output_key`, and `set_model_response`, and [ADK Function Tools and AgentTool Guide](https://adk.dev/tools-custom/function-tools/) for `AgentTool` schema declarations.

## 4. Module 03 — Tools and Grounding on Google Cloud (`m03_tools_on_google_cloud`)

| Official Documentation Link | When to Read It |
| :--- | :--- |
| [ADK Custom Tools Overview](https://adk.dev/tools-custom/) | Start here in `l03_1` to see how ADK converts Python functions, agents, and toolsets into Gemini tool schemas. |
| [ADK Function Tools and AgentTool Guide](https://adk.dev/tools-custom/function-tools/) | Reference in `l03_1` and `l03_3` for docstring schemas, `ToolContext`, and wrapping specialists in `AgentTool`. |
| [ADK BigQuery Integration and BigQueryToolset](https://adk.dev/integrations/bigquery/) | Read in `l03_2` for `google.adk.integrations.bigquery`, `BigQueryToolConfig`, `WriteMode.BLOCKED`, and `maximum_bytes_billed`. |
| [BigQuery Public Datasets Quickstart](https://docs.cloud.google.com/bigquery/docs/quickstarts/query-public-dataset-console) | Consult when exploring `bigquery-public-data.thelook_ecommerce` tables in BigQuery Studio. |
| [BigQuery Cost Control Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs) | Read in `l03_1`–`l03_2` for dry-run estimation, column pruning, and the 10 MiB minimum billing floor. |
| [ADK Grounding Overview](https://adk.dev/grounding/) | Review in `l03_4` to choose between public web grounding and private enterprise Vertex AI Search stores. |
| [ADK Google Search Grounding Guide](https://adk.dev/grounding/google_search_grounding/) | Reference in `l03_4` for grounding metadata citations returned alongside Gemini answers. |
| [ADK Google Search Tool Integration](https://adk.dev/integrations/google-search/) | Use in `l03_4` for wiring the built-in `google_search` tool onto an `LlmAgent`. |
| [ADK Vertex AI Search (Agent Search) Integration](https://adk.dev/integrations/agent-search/) | Read in `l03_4` for `VertexAiSearchTool`, `data_store_id`, and `bypass_multi_tools_limit`. |
| [Vertex AI Grounding with Google Search](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-google-search) | Check service-level Google Search grounding behavior, citation requirements, and quotas. |
| [Vertex AI Grounding with Vertex AI Search](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/grounding/grounding-with-vertex-ai-search) | Consult when configuring private Discovery Engine data stores for synthetic TheLook policy documents. |
| [ADK Code Execution Integration](https://adk.dev/integrations/code-execution/) | Read in `l03_5` for `BuiltInCodeExecutor` deterministic Python execution on Vertex AI Gemini. |

## 5. Module 04 — State, Persistent Sessions, and Cloud Storage Artifacts (`m04_state_sessions_artifacts`)

| Official Documentation Link | When to Read It |
| :--- | :--- |
| [ADK Sessions Overview](https://adk.dev/sessions/) | Start here in `l04_1`–`l04_3` to understand conversation continuity across turns and storage backends. |
| [ADK Session Lifecycle and Services](https://adk.dev/sessions/session/) | Read in `l04_3` for `DatabaseSessionService(db_url=...)`, `InMemorySessionService`, and re-fetching updated sessions via `get_session()`. |
| [ADK Session State and Scope Prefixes](https://adk.dev/sessions/state/) | Reference in `l04_1`–`l04_2` for session, `user:`, `app:`, and `temp:` scopes plus `{key?}` optional templating. |
| [ADK FirestoreSessionService Integration](https://adk.dev/integrations/firestore-session-service/) | Follow in `l04_3` to persist workshop sessions in the named `adk-basics-sessions` Firestore Native database. |
| [ADK Artifacts and GcsArtifactService Guide](https://adk.dev/artifacts/) | Read in `l04_4` for versioned artifacts, `GcsArtifactService`, `load_artifacts`, and `SaveFilesAsArtifactsPlugin`. |
| [ADK Google Cloud Storage (GCSToolset) Integration](https://adk.dev/integrations/gcs/) | Consult in `l04_2` and `l04_4` to contrast general bucket operations (`GCSToolset`) with session-scoped artifacts. |

## 6. Module 05 — Model Context Protocol and Managed MCP (`m05_model_context_protocol`)

| Official Documentation Link | When to Read It |
| :--- | :--- |
| [ADK MCP Tools (McpToolset) Guide](https://adk.dev/tools-custom/mcp-tools/) | Start here in `l05_1` for connecting `LlmAgent` to local Stdio and remote Streamable HTTP MCP servers. |
| [ADK Advanced MCP Patterns](https://adk.dev/tools-custom/mcp-tools/advanced/) | Read in `l05_2`–`l05_3` for `header_provider`, `tool_filter`, `tool_list_cache_ttl_seconds`, and OIDC authentication. |
| [ADK Deploying MCP Servers](https://adk.dev/tools-custom/mcp-tools/deployment/) | Consult in `l05_2` when packaging a custom FastMCP server for remote Streamable HTTP hosting. |
| [Hosting Remote MCP Servers on Cloud Run](https://docs.cloud.google.com/run/docs/host-mcp-servers) | Follow in `l05_2` to deploy authenticated Streamable HTTP MCP services behind Cloud Run IAM. |
| [Google Cloud Managed MCP Servers Overview](https://docs.cloud.google.com/mcp/overview) | Read in `l05_3` for the GA catalog of Google-hosted remote MCP servers and OAuth header requirements. |
| [Controlling Google Cloud MCP Access with IAM](https://docs.cloud.google.com/mcp/control-mcp-use-iam) | Consult in `l05_3` for granting `roles/mcp.toolUser` and auditing MCP tool invocations. |
| [Preventing Write Tool Use via MCP IAM Conditions](https://docs.cloud.google.com/mcp/prevent-read-write-tool-use) | Reference in `l05_3` to enforce read-only `tool.isReadOnly == true` IAM CEL conditions. |
| [Using the Google Cloud Managed BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp) | Follow in `l05_3` to wire `https://bigquery.googleapis.com/mcp` into an ADK agent with ADC headers. |
| [BigQuery Managed MCP Tool Reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp) | Keep open in `l05_3` for exact schemas of `execute_sql_readonly`, `list_table_ids`, and `get_table_info`. |
| [Using the Managed Service for Apache Spark MCP Server](https://docs.cloud.google.com/managed-spark/docs/guides/use-dataproc-mcp) | Reference in the `l05_3` catalog and [Spark MCP Lab](../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/README.md) for `https://dataproc.googleapis.com/mcp`. |
| [ADK MCP Toolbox for Databases (ToolboxToolset)](https://adk.dev/integrations/mcp-toolbox-for-databases/) | Read in `l05_4` to load pre-validated parameterized SQL tools via `ToolboxToolset`. |
| [BigQuery Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/bigquery/docs/pre-built-tools-with-mcp-toolbox) | Follow in `l05_4` to configure `tools.yaml` BigQuery sources and bound parameters. |
| [Model Context Protocol Specification (2026-07-28)](https://modelcontextprotocol.io/specification/2026-07-28) | Consult for normative JSON-RPC 2.0 protocol semantics and Streamable HTTP transport rules. |
| [Model Context Protocol Architecture Specification](https://modelcontextprotocol.io/specification/2026-07-28/architecture) | Review Host, Client, and Server lifecycles, capability negotiation, and security boundaries. |

## 7. Module 06 — Declarative Config, Testing, and First Deploy (`m06_config_testing_and_first_deploy`)

| Official Documentation Link | When to Read It |
| :--- | :--- |
| [ADK Declarative Agent Configuration (YAML)](https://adk.dev/agents/config/) | Read in `l06_1` for defining agents via `root_agent.yaml` without boilerplate Python. |
| [ADK AgentConfig and ToolConfig Reference](https://adk.dev/api-reference/agentconfig/) | Check in `l06_1` for exact YAML schema keys (confirming `ToolConfig` forbids `module:`). |
| [ADK Evaluation and Agent Testing Guide](https://adk.dev/evaluate/) | Reference in `l06_2` for `adk eval`, `adk test`, and evaluation set JSON schemas. |
| [ADK Deployment to Agent Runtime Overview](https://adk.dev/deploy/agent-runtime/) | Read in `l06_3` for how Vertex AI Agent Runtime packages, scales, and isolates deployed ADK apps. |
| [Deploying ADK Agents to Agent Runtime (adk deploy)](https://adk.dev/deploy/agent-runtime/deploy/) | Follow in `l06_3`–`l06_4` for exact `adk deploy agent_engine` flags (`--python_version 3.12`, `--otel_to_cloud`). |
| [Agent Platform Runtime Quickstart for ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk) | Consult in `l06_3`–`l06_4` for remote query verification, IAM configuration, and session cleanup on Agent Platform. |

## Related Track and Curriculum Links

- [Google ADK Shared Foundation (`adk_lab`)](../../google-adk-shared/README.md)
- [Google ADK Intermediate Workshop](../../google-adk-intermediate/README.md)
- [Google ADK Advanced Workshop](../../google-adk-advanced/README.md)
- [Google ADK Agents CLI Workshop](../../google-adk-agentcli/README.md)
- [Agents and Tool Use Curriculum](../../../learning/16-agents-and-tool-use/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
