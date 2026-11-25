# Architecture Blueprints and Decision Records (`google-adk-intermediate`)

Architecture decision records (ADRs) and system topology blueprints for Stage 2 of the **TheLook analyst** workshop (`bigquery-public-data.thelook_ecommerce`) built on `google-adk==2.15.0` and Google Cloud data, governance, and event services.

- **Workshop home:** [`../README.md`](../README.md)
- **Instructor guide:** [`../INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)
- **Companion hubs:** [`lectures/`](../lectures/README.md) | [`cheatsheets/`](../cheatsheets/README.md) | [`slides/`](../slides/README.md) | [`references/`](../references/README.md)

## Architecture Index

| # | Architecture Document | Scope | Primary Topology & Services |
| :-: | :--- | :--- | :--- |
| **00** | [`00_intermediate_track_blueprint.md`](./00_intermediate_track_blueprint.md) | Full Stage 2 Track | Live-by-default vs. `--offline` contract, `infra/main.tf` Terraform stack, `adk_lab.ledger` teardown sequence, 7-module service map |
| **01** | [`01_workflow_graphs_and_state_flow_topology.md`](./01_workflow_graphs_and_state_flow_topology.md) | Module 01 (`l01_1`–`l01_5`) | Static DAG compilation, `START` to inferred terminals, `JoinNode` fan-in barrier, `RoutingMap`, cyclic BigQuery dry-run SQL critic |
| **02** | [`02_dynamic_resilient_and_resumable_graph_topology.md`](./02_dynamic_resilient_and_resumable_graph_topology.md) | Module 02 (`l02_1`–`l02_4`) | Dynamic `ctx.run_node()` scheduler, bounded `@node(parallel_worker=True)`, `RetryConfig` + `ReflectAndRetryToolPlugin`, `RequestInput` checkpoint/resume |
| **03** | [`03_multi_agent_delegation_and_node_tool_topology.md`](./03_multi_agent_delegation_and_node_tool_topology.md) | Module 03 (`l03_1`–`l03_3`) | `transfer_to_agent` routing vs. `mode="task"` (`finish_task`) leaf isolation vs. `LlmAgent(tools=[workflow])` (`NodeTool`) and `AgentTool` |
| **04** | [`04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md`](./04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) | Module 04 (`l04_1`–`l04_5`) | Ordered 8-callback interceptor pipeline, Knowledge Catalog aspect pre-check, read-only SQL allowlist, Cloud DLP redaction (repo DLP-first rule), Cloud Logging |
| **05** | [`05_hitl_resume_lro_and_pubsub_eventarc_topology.md`](./05_hitl_resume_lro_and_pubsub_eventarc_topology.md) | Module 05 (`l05_1`–`l05_4`) | Two-turn `adk_request_confirmation` resume, `LongRunningFunctionTool` 2-vs-3 LLM call sequence, async parallel tools, Pub/Sub pull/ack to Eventarc CloudEvent bus |
| **06** | [`06_daily_kpi_capstone_and_legacy_migration_topology.md`](./06_daily_kpi_capstone_and_legacy_migration_topology.md) | Module 06 + `m90_` (`l06_1`, `l90_1`–`l90_3`) | End-to-end Stage 2 Daily KPI Workflow capstone (`grade.py` 5-pillar architecture) and 1.x-to-2.15 legacy workflow-agent migration topology |

## How to Use These ADRs

1. Read [`00_intermediate_track_blueprint.md`](./00_intermediate_track_blueprint.md) before provisioning Terraform (`infra/bootstrap.py --dry-run`) to review IAM boundaries, Org-Policy defaults, and teardown guarantees.
2. Open the matching module ADR (`01_`–`06_`) before coding each module's `exercise.py` so control-plane vs. data-plane boundaries and break-it failure modes are clear up front.
3. Cross-check runtime syntax in [`../cheatsheets/README.md`](../cheatsheets/README.md) and deep theory in [`../lectures/README.md`](../lectures/README.md).

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
