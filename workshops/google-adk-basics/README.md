# Google ADK Basics: ADK Foundations on Google Cloud

> **Estimated Time:** 10–12 hours (6 Modules / 23 Lessons + Setup) | **Level:** Beginner (L100 to L200) | **Runtime:** Python 3.12, `google-adk 2.15.0`, Vertex AI Default (`--offline` CI supported) | **Cost:** \$0.00 offline / <\$0.50 typical live workshop run

[Setup Preflight](./m00_setup/verify_environment.py) · [Instructor Guide](./INSTRUCTOR_GUIDE.md) · [Infrastructure Runbook](./infra/README.md) · [Lectures](./lectures/README.md) · [Architectures](./architectures/README.md) · [Cheatsheets](./cheatsheets/README.md) · [Slide Decks](./slides/README.md) · [References](./references/README.md)

## Why This Matters

Production AI agents fail when teams treat them as unguarded prompt scripts. Without explicit Pydantic schemas, read-only BigQuery byte caps, durable session backends, least-privilege IAM, and deterministic tests, an analyst agent can issue a runaway table scan, lose conversation state on container restart, or silently return malformed output to a downstream pipeline.

**Google ADK Basics** is Stage 1 of the progressive **TheLook analyst** track over `bigquery-public-data.thelook_ecommerce`. Every lesson is a compact, one-concept pure-Python bundle (zero notebooks) built on `google-adk 2.15.0` and the shared `adk_lab` harness. Lessons execute **live on Google Cloud Vertex AI by default** with Terraform-managed infrastructure and a deterministic teardown ledger, while supporting `--offline` execution for zero-cost local CI and automated verification.

## Learning Objectives

By completing all 6 modules and the Stage 1 capstone, you will be able to:

1. **Build and Inspect ADK 2.15 Agents on Vertex AI:** Author clean declarative `agent.py` definitions (`LlmAgent`, `App`, `GenerateContentConfig`, `ThinkingConfig`), drive multi-turn loops with `Runner` and `event.is_final_response()`, and inspect live runs through `adk web` on `127.0.0.1:8000`.
2. **Enforce Deterministic Data Contracts:** Combine `output_schema` with tools via ADK's injected `set_model_response` tool, persist typed BigQuery-shaped payloads to `output_key`, and enforce pre-LLM request validation through `input_schema`.
3. **Ground Agents in Google Cloud Data Safely:** Wire typed `FunctionTool`s, `BigQueryToolset` (`WriteMode.BLOCKED`, `maximum_bytes_billed`), `AgentTool` specialists, `google_search`, `VertexAiSearchTool`, and `BuiltInCodeExecutor` without external unauthenticated APIs.
4. **Manage State, Persistent Sessions, and Artifacts:** Separate `session`, `user:`, `app:`, and `temp:` scopes with `{key?}` templating, load policies dynamically from Cloud Storage, persist sessions in `FirestoreSessionService` (or opt-in Cloud SQL `DatabaseSessionService`), and version files via `GcsArtifactService`.
5. **Connect Local, Cloud Run, and Managed Google Cloud MCP Servers:** Build Stdio FastMCP servers, deploy authenticated Streamable HTTP MCP services on Cloud Run, connect to Google Cloud Managed BigQuery MCP under `roles/mcp.toolUser` read-only IAM conditions, and expose parameterized SQL through `ToolboxToolset`.
6. **Configure, Test, Deploy, and Clean Up Reliably:** Author schema-valid `root_agent.yaml` configs, verify behavior deterministically with `pytest` + `ScriptedLlm` + `adk_lab.fakes`, deploy your Stage 1 TheLook Analyst capstone to Vertex AI Agent Runtime, and tear down every tracked resource cleanly.

## Architecture and Stage 1 Progression

Every module adds one verified production layer to the **TheLook Analyst** agent, culminating in a deployed Stage 1 capstone graded by `grade.py`.

```mermaid
flowchart LR
    M0["m00_setup<br/>ADC Preflight & Terraform"] --> M1["m01: Foundations<br/>LlmAgent, Runner, App, CLI"]
    M1 --> M2["m02: Contracts<br/>output_schema & input_schema"]
    M2 --> M3["m03: Cloud Tools<br/>BigQuery, Search & Code Exec"]
    M3 --> M4["m04: State & Storage<br/>Firestore Sessions & GCS Artifacts"]
    M4 --> M5["m05: MCP Ecosystem<br/>Stdio, Cloud Run, Managed MCP & Toolbox"]
    M5 --> M6["m06: Test & Deploy<br/>YAML, pytest/eval & Agent Runtime Capstone"]
```

## How Every Lesson Bundle Works

Each of the 23 lessons follows a uniform, small-surface pure-Python contract so you focus on one ADK concept at a time:

| File in `mNN_slug/lNN_M_slug/` | Purpose and Engineering Contract |
| :--- | :--- |
| `agent.py` (or `root_agent.yaml`) | Declarative agent definition (`<= 60` logical lines; `<= 150` for capstone) with zero `try`/`except` blocks and zero offline branches, discoverable by `adk web` and `NestedAgentLoader`. |
| `demo.py` | Standardized 6-stage `adk_lab.demo` runner (**Preflight -> Build -> Run -> Inspect -> Break-It -> Cleanup**) supporting live Vertex AI execution by default and `--offline` / `--keep` flags. |
| `offline_script.json` | Deterministic turns and `expect` assertions consumed by `adk_lab.offline.ScriptedLlm` v2 under `--offline` CI mode (zero fabricated cache tokens). |
| `exercise.py` & `solution.py` | Guided hands-on challenge raising `NotImplementedError` until completed, paired with a verified deterministic `--offline` reference solution (`demo.py` runs live on Vertex AI by default). |
| `README.md` | Intuition-first guide with Mermaid topology, automated unified `diff` from the prior lesson (`## What Changed`), Break-It diagnostics, cost breakdown, and official deep links. |
| `grade.py` *(capstone `l06_4`)* | Deterministic 5x20 (`100`-point) automated rubric verifying Stage 1 TheLook Analyst behavior under `--offline` (and failing fast via `adk_lab.preflight` with exit code `2` if invoked live without GCP credentials). |

## Required Resources, Prerequisites, and Quickstart

- **Local Toolchain:** Python `3.12+`, [`uv`](https://docs.astral.sh/uv/), Terraform `1.6+` (for live GCP bootstrap), and editable `adk-lab` from [`workshops/google-adk-shared/`](../google-adk-shared/README.md).
- **Live Google Cloud Defaults:** Keyless Application Default Credentials (`gcloud auth application-default login`), a Google Cloud project configured in local git-ignored `.env` (copied from `.env.example`), `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and active GA Gemini models (`gemini-3.8-flash` default, `gemini-3.5-flash-lite`, `gemini-4-argon`).
- **Offline CI Mode:** Every `demo.py`, `solution.py`, and `grade.py` supports `--offline`, which activates `adk_lab.offline.ScriptedLlm` and `adk_lab.fakes` with zero cloud calls (\$0.00). Live mode (`demo.py` default and live `grade.py`) fails fast with exit code `2` when ADC or project config is missing—it never silently simulates cloud responses.

```bash
# 1. Install workshop dependencies and editable adk_lab
uv sync --directory workshops/google-adk-basics

# 2. Configure local environment (never commit .env)
cp workshops/google-adk-basics/.env.example workshops/google-adk-basics/.env

# 3. Run pre-flight checks (live ADC or deterministic --offline)
uv run --directory workshops/google-adk-basics python m00_setup/verify_environment.py --offline
gcloud auth application-default login
uv run --directory workshops/google-adk-basics python m00_setup/verify_environment.py

# 4. Preview or apply Terraform foundation (GCS bucket, BigQuery datasets, Firestore DB, keyless SA)
python3 workshops/google-adk-basics/infra/bootstrap.py --dry-run
uv run --directory workshops/google-adk-basics python infra/bootstrap.py --apply

# 5. Run Lesson l01_1 offline (deterministic CI) or live on Vertex AI
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/demo.py --offline
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/demo.py

# 6. Inspect all 23 lessons interactively on loopback (never bind 0.0.0.0)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .

# 7. Tear down ephemeral cloud resources tracked in .adk_lab_state.json
python3 workshops/google-adk-basics/infra/teardown.py --dry-run
uv run --directory workshops/google-adk-basics python infra/teardown.py
```

## 6-Module Curriculum Overview

| Module | Directory | Lessons | Google Cloud Services | Companion Lecture & Architecture |
| :---: | :--- | :---: | :--- | :--- |
| **00** | [`m00_setup/`](./m00_setup/README.md) | Setup | Service Usage, IAM ADC, Billing | [Workshop Blueprint](./architectures/00_adk_basics_workshop_blueprint.md) |
| **01** | [`m01_agent_foundations/`](./m01_agent_foundations/README.md) | 4 | Vertex AI Gemini, Billing Labels | [Lecture 01](./lectures/01_agent_foundations_on_vertex_ai.md) · [Arch 01](./architectures/01_agent_foundations_and_event_loop_topology.md) |
| **02** | [`m02_structured_contracts/`](./m02_structured_contracts/README.md) | 2 | BigQuery Row Contracts | [Lecture 02](./lectures/02_structured_contracts_and_validation.md) · [Arch 02](./architectures/02_structured_contracts_and_schema_validation_topology.md) |
| **03** | [`m03_tools_on_google_cloud/`](./m03_tools_on_google_cloud/README.md) | 5 | BigQuery, Knowledge Catalog, Vertex AI Search, Gemini Code Exec | [Lecture 03](./lectures/03_tools_and_grounding_on_google_cloud.md) · [Arch 03](./architectures/03_bigquery_grounding_and_code_execution_topology.md) |
| **04** | [`m04_state_sessions_artifacts/`](./m04_state_sessions_artifacts/README.md) | 4 | Cloud Storage, Firestore Native, Cloud SQL (opt-in) | [Lecture 04](./lectures/04_state_sessions_and_artifacts.md) · [Arch 04](./architectures/04_state_firestore_sessions_and_gcs_artifacts_topology.md) |
| **05** | [`m05_model_context_protocol/`](./m05_model_context_protocol/README.md) | 4 | Cloud Run, Managed BigQuery MCP, IAM CEL, MCP Toolbox | [Lecture 05](./lectures/05_model_context_protocol_and_managed_mcp.md) · [Arch 05](./architectures/05_mcp_stdio_cloud_run_and_managed_mcp_topology.md) |
| **06** | [`m06_config_testing_and_first_deploy/`](./m06_config_testing_and_first_deploy/README.md) | 4 | Vertex AI Agent Runtime, BigQuery, GCS, Cloud Trace | [Lecture 06](./lectures/06_declarative_config_testing_and_first_deploy.md) · [Arch 06](./architectures/06_declarative_yaml_testing_and_agent_runtime_deploy_topology.md) |

## Complete 23-Lesson Directory and Capability Catalog

Every lesson uses valid Python identifier names (`mNN_slug/lNN_M_slug`) so ADK `2.15.0` `NestedAgentLoader` discovers all 23 lessons cleanly from the workshop root. Legacy flat folders retain moved-to `README.md` pointers for backwards compatibility.

| # | Lesson | Core ADK 2.15 APIs | Google Cloud Services |
| :-: | :--- | :--- | :--- |
| 1 | [`l01_1_hello_agent_on_vertex_ai`](./m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/README.md) | Minimal `LlmAgent`, ADC, `gemini-3.8-flash` | Vertex AI Gemini |
| 2 | [`l01_2_runner_sessions_and_events`](./m01_agent_foundations/l01_2_runner_sessions_and_events/README.md) | `Runner`, `InMemorySessionService`, `event.is_final_response()`, multi-turn | Vertex AI Gemini |
| 3 | [`l01_3_generation_config_and_labels`](./m01_agent_foundations/l01_3_generation_config_and_labels/README.md) | `GenerateContentConfig`, `ThinkingConfig`, safety, `RunConfig(labels=...)` | Vertex AI, Billing Labels |
| 4 | [`l01_4_app_and_adk_cli`](./m01_agent_foundations/l01_4_app_and_adk_cli/README.md) | `App`, `adk run`, `adk web`, `adk api_server`, `.adk/`, `adk telemetry` | Local Runtime |
| 5 | [`l02_1_output_schema_and_output_key`](./m02_structured_contracts/l02_1_output_schema_and_output_key/README.md) | `output_schema`, `output_key`, `set_model_response` with tools | BigQuery Row Shape |
| 6 | [`l02_2_input_schema_validation`](./m02_structured_contracts/l02_2_input_schema_validation/README.md) | Root `input_schema` (`BaseNode._validate_input_data()` `ValidationError`), `AgentTool` schemas | Vertex AI |
| 7 | [`l03_1_function_tools_over_bigquery`](./m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/README.md) | Typed `FunctionTool` over `thelook_ecommerce`, error dicts, `maximum_bytes_billed` | BigQuery |
| 8 | [`l03_2_bigquery_toolset`](./m03_tools_on_google_cloud/l03_2_bigquery_toolset/README.md) | `BigQueryToolset` (`google.adk.integrations.bigquery`), `WriteMode.BLOCKED`, `>= 10 MiB` floor | BigQuery, Knowledge Catalog |
| 9 | [`l03_3_agents_as_tools`](./m03_tools_on_google_cloud/l03_3_agents_as_tools/README.md) | `AgentTool(agent=..., include_plugins=False)` specialist delegation | BigQuery |
| 10 | [`l03_4_google_search_and_vertex_ai_search`](./m03_tools_on_google_cloud/l03_4_google_search_and_vertex_ai_search/README.md) | `google_search` vs `VertexAiSearchTool(bypass_multi_tools_limit=True)` | Vertex AI Search |
| 11 | [`l03_5_code_execution`](./m03_tools_on_google_cloud/l03_5_code_execution/README.md) | `BuiltInCodeExecutor` deterministic Python analytics | Vertex AI Gemini |
| 12 | [`l04_1_session_state_and_templating`](./m04_state_sessions_artifacts/l04_1_session_state_and_templating/README.md) | Scopes (`user:`, `app:`, `temp:`), `{key?}`, `ToolContext`, `get_session()` re-fetch | Local / Session State |
| 13 | [`l04_2_dynamic_instructions`](./m04_state_sessions_artifacts/l04_2_dynamic_instructions/README.md) | `InstructionProvider` reading TheLook policy from GCS, `context.session.id` | Cloud Storage |
| 14 | [`l04_3_persistent_sessions`](./m04_state_sessions_artifacts/l04_3_persistent_sessions/README.md) | `FirestoreSessionService` (default), `DatabaseSessionService(db_url=...)`, `agentengine://` | Firestore, Cloud SQL (opt-in) |
| 15 | [`l04_4_artifacts_on_cloud_storage`](./m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage/README.md) | `GcsArtifactService`, `load_artifacts`, `SaveFilesAsArtifactsPlugin`, vs `GCSToolset` | Cloud Storage |
| 16 | [`l05_1_local_mcp_stdio`](./m05_model_context_protocol/l05_1_local_mcp_stdio/README.md) | FastMCP Stdio subprocess server with `McpToolset` and `StdioConnectionParams` | Local Stdio MCP |
| 17 | [`l05_2_remote_mcp_on_cloud_run`](./m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/README.md) | `StreamableHTTPConnectionParams` + OIDC `header_provider` (SSE marked deprecated) | Cloud Run |
| 18 | [`l05_3_google_cloud_managed_mcp`](./m05_model_context_protocol/l05_3_google_cloud_managed_mcp/README.md) | Managed BigQuery MCP (`roles/mcp.toolUser`, `tool.isReadOnly` CEL) + GCP MCP catalog | BigQuery MCP, IAM |
| 19 | [`l05_4_mcp_toolbox_for_databases`](./m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/README.md) | `ToolboxToolset` with parameterized `tools.yaml` BigQuery queries | BigQuery, MCP Toolbox |
| 20 | [`l06_1_declarative_yaml_agents`](./m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/README.md) | `root_agent.yaml` and schema-valid `ToolConfig` (no `module:` key) | Local / YAML Loader |
| 21 | [`l06_2_testing_agents`](./m06_config_testing_and_first_deploy/l06_2_testing_agents/README.md) | `pytest` + `InMemoryRunner` + `ScriptedLlm`, `adk eval`, `adk test`, `adk conformance` replay | Local CI |
| 22 | [`l06_3_first_deploy_to_agent_runtime`](./m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime/README.md) | `adk deploy agent_engine --python_version 3.12 --otel_to_cloud`, remote query, teardown | Vertex AI Agent Runtime |
| 23 | [`l06_4_capstone_thelook_analyst`](./m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/README.md) | **Stage 1 Capstone:** BigQuery toolset, state, GCS artifacts, Agent Runtime deploy, `grade.py` | BigQuery, GCS, Agent Runtime |

## Reference Hub

- **Theoretical Lectures ([`lectures/README.md`](./lectures/README.md)):**
  - [Lecture 01 — Agent Foundations on Vertex AI](./lectures/01_agent_foundations_on_vertex_ai.md)
  - [Lecture 02 — Structured Contracts and Validation](./lectures/02_structured_contracts_and_validation.md)
  - [Lecture 03 — Tools and Grounding on Google Cloud](./lectures/03_tools_and_grounding_on_google_cloud.md)
  - [Lecture 04 — State, Sessions, and Artifacts](./lectures/04_state_sessions_and_artifacts.md)
  - [Lecture 05 — Model Context Protocol and Managed MCP](./lectures/05_model_context_protocol_and_managed_mcp.md)
  - [Lecture 06 — Declarative Config, Testing, and First Deploy](./lectures/06_declarative_config_testing_and_first_deploy.md)
- **Architecture Decision Records ([`architectures/README.md`](./architectures/README.md)):**
  - [00 — Google ADK Basics Workshop Blueprint](./architectures/00_adk_basics_workshop_blueprint.md)
  - [01 — Agent Foundations and Event Loop Topology](./architectures/01_agent_foundations_and_event_loop_topology.md)
  - [02 — Structured Contracts and Schema Validation Topology](./architectures/02_structured_contracts_and_schema_validation_topology.md)
  - [03 — BigQuery Grounding and Code Execution Topology](./architectures/03_bigquery_grounding_and_code_execution_topology.md)
  - [04 — State, Firestore Sessions, and GCS Artifacts Topology](./architectures/04_state_firestore_sessions_and_gcs_artifacts_topology.md)
  - [05 — MCP Stdio, Cloud Run, and Managed MCP Topology](./architectures/05_mcp_stdio_cloud_run_and_managed_mcp_topology.md)
  - [06 — Declarative YAML, Testing, and Agent Runtime Deploy Topology](./architectures/06_declarative_yaml_testing_and_agent_runtime_deploy_topology.md)
- **Production Cheatsheets ([`cheatsheets/README.md`](./cheatsheets/README.md)):**
  - [01 — `LlmAgent` and `GenerateContentConfig`](./cheatsheets/01_llm_agent_and_generate_content_config.md) · [02 — `Runner`, `Session`, and `Event` API](./cheatsheets/02_runner_session_and_event_api.md) · [03 — Tool Type Decision Matrix](./cheatsheets/03_tool_type_decision_matrix.md) · [04 — State Prefixes and Service URIs](./cheatsheets/04_state_prefixes_and_service_uris.md) · [05 — MCP Transports and Managed Endpoints](./cheatsheets/05_mcp_transports_and_managed_mcp_endpoints.md) · [06 — `adk` CLI Quick Reference](./cheatsheets/06_adk_cli_quick_reference.md)
- **Presentation Decks ([`slides/README.md`](./slides/README.md)):**
  - [Deck 01 — Foundations and Structured Contracts](./slides/01_foundations_and_structured_contracts_deck.md) · [Deck 02 — Tools, State, Sessions, and Artifacts](./slides/02_tools_state_sessions_and_artifacts_deck.md) · [Deck 03 — MCP, Config, Testing, and First Deploy](./slides/03_mcp_config_testing_and_first_deploy_deck.md)
- **Operations and Official Docs:** [Instructor Guide](./INSTRUCTOR_GUIDE.md) · [Infrastructure Runbook](./infra/README.md) · [Official References Hub](./references/README.md)

## Continuing the Track and Go Deeper

- **ADK Track Progression:**
  - [Shared Foundation (`google-adk-shared` / `adk_lab`)](../google-adk-shared/README.md)
  - [Intermediate: Workflows, Delegation, and Guardrails](../google-adk-intermediate/README.md) (Stage 2)
  - [Advanced: Production ADK on Gemini Enterprise Agent Platform](../google-adk-advanced/README.md) (Stage 3)
  - [Agents CLI: Production Lifecycle on Google Cloud](../google-adk-agentcli/README.md) (Stage 4)
- **Cross-Workshop Lakehouse and MCP Companion:**
  - [Managed Spark and BigQuery MCP Servers (`apache-spark-ml` 07.3)](../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/README.md)
  - [ADK 2 Agentic Lakehouse ML Capstone (`apache-spark-ml` 07.4)](../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.4_adk2_agentic_lakehouse_ml_capstone/README.md)
- **Go Deeper (`learning/`):**
  - [Agents and Tool Use Curriculum](../../learning/16-agents-and-tool-use/README.md)
  - [Prompt and Context Engineering](../../learning/12-prompt-and-context-engineering/README.md)
  - [Retrieval-Augmented Generation](../../learning/13-retrieval-augmented-generation/README.md)
  - [Evaluation and LLM-as-Judge](../../learning/14-evaluation-and-llm-as-judge/README.md)
- **See Also (`demos/`):**
  - [ADK Tools Showcase](../../demos/adk-tools-showcase/README.md)
  - [ADK Model Routing](../../demos/adk-model-routing/README.md)
  - [ADK Context Caching](../../demos/adk-context-caching/README.md)

## Verify This Workshop

Run the verification suite from the repository root:

```bash
# Full static, documentation, structure, and offline gate checks
python3 tools/verify_workshop.py google-adk-basics --strict-docs

# Offline execution across all 23 lessons and setup scripts
python3 tools/run_workshop_scripts.py --workshop google-adk-basics

# Pytest suite (verifies AgentLoader across all 23 lessons and offline assertions)
workshops/google-adk-basics/.venv/bin/pytest workshops/google-adk-basics/tests -q

# Curated live Google Cloud smoke suite (requires ADC and live .env)
python3 tools/verify_workshop.py google-adk-basics --live-gcp
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).

All analytical exercises query the public `bigquery-public-data.thelook_ecommerce` dataset (provided by Google Cloud Public Datasets under Looker's sample e-commerce schema).
