# Architecture Decision Records — Google ADK Basics

> [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [Slide Decks](../slides/README.md) | [References](../references/README.md)

This hub collects the master workshop blueprint (`00_*`) and six module-level Architecture Decision Records (ADRs) for **Google ADK Basics** (`google-adk 2.15.0`, Vertex AI default, **TheLook analyst** Stage 1 over `bigquery-public-data.thelook_ecommerce`). Every ADR pairs a Mermaid system topology diagram with a control-plane sequence diagram, explicit component contracts, trade-off analyses, and Google Cloud security and cost guardrails.

## Complete Architecture Index

| # | Architecture Document | Scope | Primary Topologies | Companion Resources |
| :-: | :--- | :---: | :--- | :--- |
| **00** | [`00_adk_basics_workshop_blueprint.md`](./00_adk_basics_workshop_blueprint.md) | All Modules (`m00`–`m06`) | 3-Layer Pure-Python Workshop Topology + Live/`--offline` 6-Stage `adk_lab` & Ledger Sequence | [Workshop README](../README.md) · [Infra Runbook](../infra/README.md) |
| **01** | [`01_agent_foundations_and_event_loop_topology.md`](./01_agent_foundations_and_event_loop_topology.md) | `m01` (`l01_1`–`l01_4`) | `NestedAgentLoader` / `App` / `Runner` / Vertex AI Runtime + Event Loop Sequence | [Lecture 01](../lectures/01_agent_foundations_on_vertex_ai.md) · [Cheatsheet 01](../cheatsheets/01_llm_agent_and_generate_content_config.md) |
| **02** | [`02_structured_contracts_and_schema_validation_topology.md`](./02_structured_contracts_and_schema_validation_topology.md) | `m02` (`l02_1`–`l02_2`) | Dual-Boundary `input_schema` / `output_schema` Pipeline + `set_model_response` Sequence | [Lecture 02](../lectures/02_structured_contracts_and_validation.md) · [Cheatsheet 02](../cheatsheets/02_runner_session_and_event_api.md) |
| **03** | [`03_bigquery_grounding_and_code_execution_topology.md`](./03_bigquery_grounding_and_code_execution_topology.md) | `m03` (`l03_1`–`l03_5`) | BigQuery Guardrails, `AgentTool`, Search Grounding, and `BuiltInCodeExecutor` Topology | [Lecture 03](../lectures/03_tools_and_grounding_on_google_cloud.md) · [Cheatsheet 03](../cheatsheets/03_tool_type_decision_matrix.md) |
| **04** | [`04_state_firestore_sessions_and_gcs_artifacts_topology.md`](./04_state_firestore_sessions_and_gcs_artifacts_topology.md) | `m04` (`l04_1`–`l04_4`) | Scoped State, `FirestoreSessionService` vs. Cloud SQL, `GcsArtifactService` vs. `GCSToolset` | [Lecture 04](../lectures/04_state_sessions_and_artifacts.md) · [Cheatsheet 04](../cheatsheets/04_state_prefixes_and_service_uris.md) |
| **05** | [`05_mcp_stdio_cloud_run_and_managed_mcp_topology.md`](./05_mcp_stdio_cloud_run_and_managed_mcp_topology.md) | `m05` (`l05_1`–`l05_4`) | 4-Pattern MCP Topology (Stdio, Cloud Run HTTP, Managed BigQuery MCP + IAM CEL, Toolbox) | [Lecture 05](../lectures/05_model_context_protocol_and_managed_mcp.md) · [Cheatsheet 05](../cheatsheets/05_mcp_transports_and_managed_mcp_endpoints.md) |
| **06** | [`06_declarative_yaml_testing_and_agent_runtime_deploy_topology.md`](./06_declarative_yaml_testing_and_agent_runtime_deploy_topology.md) | `m06` (`l06_1`–`l06_4`) | YAML Loader, Offline Testing Pyramid, Agent Runtime Deploy, Stage 1 Capstone & Teardown | [Lecture 06](../lectures/06_declarative_config_testing_and_first_deploy.md) · [Cheatsheet 06](../cheatsheets/06_adk_cli_quick_reference.md) |

## Reading Order

1. Start with [`00_adk_basics_workshop_blueprint.md`](./00_adk_basics_workshop_blueprint.md) to see how `adk_lab`, Terraform `infra/`, and the 6 curriculum modules interlock.
2. Read ADRs `01` through `06` alongside each module's companion lecture and hands-on `demo.py` runs.
3. Consult [`references/README.md`](../references/README.md) for official Google Cloud and ADK `2.15.0` specification links.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
