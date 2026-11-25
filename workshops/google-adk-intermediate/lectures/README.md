# Textbook Lectures (`google-adk-intermediate`)

Six in-depth engineering lectures providing the theoretical foundations, ADK `2.15.0` source-level internals, worked operational math, annotated production code, break-it forensics, and self-check review questions for Stage 2 of the **TheLook analyst** curriculum (`bigquery-public-data.thelook_ecommerce`).

- **Workshop home:** [`../README.md`](../README.md)
- **Instructor guide:** [`../INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)
- **Companion hubs:** [`architectures/`](../architectures/README.md) | [`cheatsheets/`](../cheatsheets/README.md) | [`slides/`](../slides/README.md) | [`references/`](../references/README.md)

## Lecture Index

| # | Lecture | Modules & Lessons | Embedded Chart Asset | Primary Engineering Focus |
| :-: | :--- | :--- | :--- | :--- |
| **01** | [`01_workflow_graphs_and_stateful_dag_execution.md`](./01_workflow_graphs_and_stateful_dag_execution.md) | M01 (`l01_1`–`l01_5`) | [`01_workflow_dag_vs_sequential_latency.png`](../assets/01_workflow_dag_vs_sequential_latency.png) | `Workflow`, `START`, `node_input` vs. `output_key` vs. `ctx.state`, tuple fan-out + `JoinNode`, `RoutingMap`, `DEFAULT_ROUTE`, cyclic BigQuery dry-run SQL critic |
| **02** | [`02_dynamic_resilient_and_human_interruptible_graphs.md`](./02_dynamic_resilient_and_human_interruptible_graphs.md) | M02 (`l02_1`–`l02_4`) | [`02_dynamic_parallel_workers_and_retry_backoff.png`](../assets/02_dynamic_parallel_workers_and_retry_backoff.png) | `ctx.run_node`, `@node(parallel_worker=True, max_parallel_workers=...)`, `RetryConfig`, `NodeTimeoutError`, `ReflectAndRetryToolPlugin`, `RequestInput`, pytest & N02 conformance |
| **03** | [`03_multi_agent_delegation_and_hybrid_coordination.md`](./03_multi_agent_delegation_and_hybrid_coordination.md) | M03 (`l03_1`–`l03_3`) | [`03_delegation_patterns_latency_and_token_overhead.png`](../assets/03_delegation_patterns_latency_and_token_overhead.png) | `transfer_to_agent`, `mode="task"` + `finish_task` + `SingleFlow` leaf rule, `LlmAgent(tools=[wf])` (`NodeTool`) vs. `AgentTool(..., include_plugins=False)` |
| **04** | [`04_callbacks_guardrails_dlp_and_knowledge_catalog.md`](./04_callbacks_guardrails_dlp_and_knowledge_catalog.md) | M04 (`l04_1`–`l04_5`) | [`04_guardrail_pipeline_dlp_catalog_latency_and_blocks.png`](../assets/04_guardrail_pipeline_dlp_catalog_latency_and_blocks.png) | All eight `LlmAgent` callbacks & short-circuit contracts, Cloud Logging, read-only SQL allowlist, Cloud DLP (repository DLP-before-Model-Armor rule), local cache, `EventActions`, Knowledge Catalog |
| **05** | [`05_hitl_confirmation_async_lro_and_event_tools.md`](./05_hitl_confirmation_async_lro_and_event_tools.md) | M05 (`l05_1`–`l05_4`) | [`05_hitl_lro_and_parallel_tools_timeline.png`](../assets/05_hitl_lro_and_parallel_tools_timeline.png) | `FunctionTool(require_confirmation=...)` + `adk_request_confirmation` resume, `LongRunningFunctionTool` 2-vs-3 LLM call split, concurrent async tools, `PubSubToolset` & `EventarcToolset` |
| **06** | [`06_stage2_capstone_architecture_and_legacy_workflow_migration.md`](./06_stage2_capstone_architecture_and_legacy_workflow_migration.md) | M06 (`l06_1`) + `m90_` (`l90_1`–`l90_3`) | [`06_stage2_capstone_kpi_workflow_profile_and_migration.png`](../assets/06_stage2_capstone_kpi_workflow_profile_and_migration.png) | Stage 2 Daily KPI Workflow capstone (`grade.py` 100-point rubric) and complete 1.x (`SequentialAgent`, `ParallelAgent`, `LoopAgent` + `exit_loop`) to ADK `2.15.0` graph migration |

## Recommended Study Flow

1. Read Sections 1–4 of a lecture before starting that module's first `demo.py` to build the mental model and spot ADK `2.15.0` source contracts early.
2. Keep the matching cheatsheet open while completing each lesson's `exercise.py` and verifying against `solution.py --offline`.
3. Work through Section 9's self-check questions before advancing to the next module so you can diagnose Stage 5 break-it failures independently.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
