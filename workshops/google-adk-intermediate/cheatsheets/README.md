# Quick-Reference Cheatsheets (`google-adk-intermediate`)

Six focused ADK `2.15.0` quick-reference sheets covering deterministic `Workflow` graphs, state passing, lifecycle and security callbacks, HITL/LRO pause-and-resume protocols, multi-agent delegation trade-offs, and legacy 1.x workflow-agent migration. Every API signature in this hub was verified directly against `google-adk==2.15.0` and the Stage 2 **TheLook analyst** curriculum (`bigquery-public-data.thelook_ecommerce`).

- **Workshop home:** [`../README.md`](../README.md)
- **Instructor guide:** [`../INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)
- **Companion hubs:** [`lectures/`](../lectures/README.md) | [`architectures/`](../architectures/README.md) | [`slides/`](../slides/README.md) | [`references/`](../references/README.md)

## Cheatsheet Index

| # | Cheatsheet | Modules Covered | Primary Reference Focus |
| :-: | :--- | :--- | :--- |
| **01** | [`01_workflow_edges_routes_and_node_types.md`](./01_workflow_edges_routes_and_node_types.md) | M01–M02 | `google.adk.workflow` imports, edge grammar (`START`, tuples, `RoutingMap`, `Edge`, `DEFAULT_ROUTE`), `@node`, `ctx.run_node`, `RetryConfig`, and `NodeTimeoutError` vs. `NodeInterruptedError` |
| **02** | [`02_workflow_data_passing_and_state_matrix.md`](./02_workflow_data_passing_and_state_matrix.md) | M01 | `parameter_binding="state"` vs. `"node_input"`, `output_key`, `{key?}` optional templating, `JoinNode` dict keying + `output_schema`, and state scope prefixes |
| **03** | [`03_callbacks_return_semantics_and_guardrails.md`](./03_callbacks_return_semantics_and_guardrails.md) | M04 | All eight `LlmAgent` callback signatures and short-circuit returns, Knowledge Catalog sensitivity gates, read-only SQL allowlists, Cloud DLP (repository DLP-before-Model-Armor rule), local cache, and `EventActions` |
| **04** | [`04_hitl_lro_resume_and_event_tools.md`](./04_hitl_lro_resume_and_event_tools.md) | M02, M05 | `FunctionTool(require_confirmation=...)` + `adk_request_confirmation` resume, `RequestInput`, `LongRunningFunctionTool` 2-vs-3 LLM call split, async parallel tools, `PubSubToolset`, and `EventarcToolset` |
| **05** | [`05_multi_agent_delegation_decision_matrix.md`](./05_multi_agent_delegation_decision_matrix.md) | M03 | Choosing between `Workflow`, `NodeTool` (`LlmAgent(tools=[wf])`), `AgentTool(..., include_plugins=False)`, `mode="task"` (`finish_task`), and `transfer_to_agent` |
| **06** | [`06_legacy_workflow_agents_to_graph_migration.md`](./06_legacy_workflow_agents_to_graph_migration.md) | M06, `m90_` | Side-by-side 1.x (`SequentialAgent`, `ParallelAgent`, `LoopAgent` + `exit_loop`) to ADK `2.15.0` `Workflow` migration recipes and deprecation allowlist rules |

## Symptom-to-Cheatsheet Quick Lookup

Use the table below during live labs or debugging sessions to jump straight to the matching verified ADK `2.15.0` contract.

| Observed Error or Design Question | Jump To |
| :--- | :--- |
| `ModuleNotFoundError` importing workflow classes, `WorkflowConfigurationError` on fan-out lists, or invalid conditional edge tuple | [`01_workflow_edges_routes_and_node_types.md`](./01_workflow_edges_routes_and_node_types.md) |
| Cyclic SQL refinement loop keeps critiquing Draft 1, or persistent `JoinNode` receives raw text instead of structured dict fields | [`02_workflow_data_passing_and_state_matrix.md`](./02_workflow_data_passing_and_state_matrix.md) |
| Need exact return types to short-circuit a tool or model call, block `RESTRICTED_PII` tables via Knowledge Catalog, or mask PII with Cloud DLP | [`03_callbacks_return_semantics_and_guardrails.md`](./03_callbacks_return_semantics_and_guardrails.md) |
| `AttributeError` checking tool confirmation on `Event`, `LongRunningFunctionTool` off-by-one turn count, or `PubSubToolset` exposing zero tools | [`04_hitl_lro_resume_and_event_tools.md`](./04_hitl_lro_resume_and_event_tools.md) |
| Pydantic `ValidationError` putting a `Workflow` in `sub_agents`, `AgentTool` deprecation warning, or choosing `mode="task"` vs. `transfer_to_agent` | [`05_multi_agent_delegation_decision_matrix.md`](./05_multi_agent_delegation_decision_matrix.md) |
| Migrating deprecated `SequentialAgent`, `ParallelAgent`, or `LoopAgent` (`exit_loop`) to ADK `2.15.0` graphs or diagnosing `run_live()` failures | [`06_legacy_workflow_agents_to_graph_migration.md`](./06_legacy_workflow_agents_to_graph_migration.md) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
