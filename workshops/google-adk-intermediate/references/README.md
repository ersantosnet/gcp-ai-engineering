# Official Reference Documentation Index (`google-adk-intermediate`)

Every curated Google ADK `2.15.0` and Google Cloud reference page supporting **Google ADK Intermediate** is organized below by module, with a concise note explaining when to consult each page during Stage 2 of the **TheLook analyst** curriculum (`bigquery-public-data.thelook_ecommerce`).

- **Workshop home:** [`../README.md`](../README.md)
- **Instructor guide:** [`../INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)
- **Reference hubs:** [`lectures/`](../lectures/README.md) | [`architectures/`](../architectures/README.md) | [`cheatsheets/`](../cheatsheets/README.md) | [`slides/`](../slides/README.md)

## Track Foundations and ADK 2.x Core

| Resource | When to Read It |
| :--- | :--- |
| [ADK 2.0 Architecture Overview](https://adk.dev/2.0/) | Read first before Module 01 to understand the shift from 1.x workflow agents to graph `Workflow` orchestration. |
| [LLM Agents Guide](https://adk.dev/agents/llm-agents/) | Consult whenever configuring `LlmAgent` modes (`chat`, `task`, `single_turn`), `output_key`, `input_schema`, `output_schema`, or callbacks. |
| [ADK Context Guide](https://adk.dev/context/) | Reference when inspecting or mutating `Context`, `CallbackContext`, `ToolContext`, or `ReadonlyContext` inside nodes and tools. |
| [ADK Events Guide](https://adk.dev/events/) | Use when working with `Event`, `EventActions`, `event.is_final_response()`, `state_delta`, and `Event(route=...)` emissions. |
| [Runtime RunConfig Reference](https://adk.dev/runtime/runconfig/) | Consult to enforce `RunConfig(max_llm_calls=...)` cost caps and runtime execution limits across all workshops. |

## Module 01: Workflow Graphs (`m01_workflow_graphs`)

| Resource | When to Read It |
| :--- | :--- |
| [ADK Workflow Graphs Overview](https://adk.dev/graphs/) | Start here in `l01_1` for `google.adk.workflow.Workflow`, `START`, terminal-node inference, and graph validation. |
| [Graph Data Handling Guide](https://adk.dev/graphs/data-handling/) | Read during `l01_2` and `l01_3` to contrast `parameter_binding="state"` vs. `"node_input"`, `output_key`, and `JoinNode` dictionaries. |
| [Graph Routing and Branching](https://adk.dev/graphs/routes/) | Read during `l01_4` and `l01_5` for `Event(route=...)`, `RoutingMap` dictionaries, `Edge(route=...)`, `DEFAULT_ROUTE`, and cycles. |
| [ADK Workflows Overview](https://adk.dev/workflows/) | High-level guide contrasting deterministic workflow orchestration with LLM-directed agent delegation. |
| [Workflow Orchestration Patterns](https://adk.dev/workflows/patterns/) | Reference catalog for sequential chains, static fan-out/fan-in joins, conditional branches, and iterative refinement loops. |
| [Session State Management](https://adk.dev/sessions/state/) | Consult for `session`, `user:`, `app:`, and `temp:` state prefixes and `{key?}` optional prompt templating. |
| [Session Rewind Guide](https://adk.dev/sessions/session/rewind/) | Reference when rolling back session state across multi-turn retries or debugging cyclic graph iterations. |
| [BigQuery Cost Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs) | Consult during `l01_5` and `l05_1` for dry-run scan estimation (`\$0.00` billed) and `maximum_bytes_billed` guardrails. |

## Module 02: Dynamic, Resilient, and Resumable Graphs (`m02_dynamic_and_resilient_graphs`)

| Resource | When to Read It |
| :--- | :--- |
| [Dynamic Graph Execution](https://adk.dev/graphs/dynamic/) | Read during `l02_1` for `await ctx.run_node(...)` and `@node(parallel_worker=True, max_parallel_workers=...)`. |
| [Graph Retries and Error Handling](https://adk.dev/graphs/retry/) | Read during `l02_2` for `RetryConfig`, exponential backoff with jitter, and `NodeTimeoutError` recovery. |
| [Graph Human Input (`RequestInput`)](https://adk.dev/graphs/human-input/) | Read during `l02_3` for mid-graph suspension with `RequestInput` and Pydantic `response_schema` validation. |
| [Reflect and Retry Tool Plugin](https://adk.dev/integrations/reflect-and-retry/) | Consult in `l02_2` when attaching `ReflectAndRetryToolPlugin` on `App(plugins=[...])` for self-correcting tool calls. |
| [Runtime Cancellation Semantics](https://adk.dev/runtime/cancel/) | Reference for cooperative cancellation semantics across parallel workflow branches and timed-out nodes. |
| [Runtime Invocation Resume](https://adk.dev/runtime/resume/) | Read during `l02_3`, `l05_1`, and `l05_2` for `ResumabilityConfig(is_resumable=True)` and two-turn invocation resume. |
| [ADK Agent Evaluation Overview](https://adk.dev/evaluate/) | Consult during `l02_4` to pair deterministic pytest workflow suites with ADK evaluation runners. |
| [ADK Evaluation Criteria](https://adk.dev/evaluate/criteria/) | Reference when defining tool-trajectory, routing, and response-quality assertions for multi-node graphs. |

## Module 03: Multi-Agent Delegation (`m03_multi_agent_delegation`)

| Resource | When to Read It |
| :--- | :--- |
| [Agent Routing and Delegation](https://adk.dev/agents/routing/) | Read during `l03_1` and `l03_2` for `transfer_to_agent`, `mode="task"`, `finish_task`, and leaf-agent isolation. |
| [Multi-Agent Collaboration Patterns](https://adk.dev/workflows/collaboration/) | Consult during `l03_3` to choose among `Workflow`, `NodeTool` (`tools=[wf]`), `AgentTool`, `mode="task"`, and transfers. |
| [ADK Agent Team Tutorial](https://adk.dev/tutorials/agent-team/) | End-to-end ADK reference tutorial showing specialist sub-agent delegation, state sharing, and guardrails. |
| [ADK Multi-Tool Agent Tutorial](https://adk.dev/tutorials/multi-tool-agent/) | Baseline multi-tool coordinator guide useful when designing specialist agents and tool descriptions. |

## Module 04: Callbacks, Cloud DLP, and Knowledge Catalog (`m04_callbacks_and_guardrails`)

| Resource | When to Read It |
| :--- | :--- |
| [ADK Callbacks Overview](https://adk.dev/callbacks/) | Start here in `l04_1` to understand ADK's agent, model, and tool interception pipeline. |
| [Types of Callbacks](https://adk.dev/callbacks/types-of-callbacks/) | Read during `l04_1`–`l04_3` for exact signatures and short-circuit return contracts across all eight `LlmAgent` hooks. |
| [Callback Design Patterns and Best Practices](https://adk.dev/callbacks/design-patterns-and-best-practices/) | Consult for local response caching, structured auditing, input validation, and composable guardrail chains. |
| [ADK Observability and Logging](https://adk.dev/observability/logging/) | Read during `l04_1` when emitting structured JSON lifecycle audit records to Google Cloud Logging. |
| [ADK Safety and Guardrails](https://adk.dev/safety/) | Reference for defense-in-depth safety controls complementing the repository DLP-before-Model-Armor architecture rule. |
| [Sensitive Data Protection: Inspect Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-inspect) | Consult in `l04_2` when defining Cloud DLP inspection templates for PII infoTypes (`EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`). |
| [Sensitive Data Protection: De-Identify Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-deid) | Consult in `l04_2` and `infra/` setup to manage the `adk-thelook-pii-deid` de-identification template. |
| [De-Identifying Sensitive Data with Cloud DLP](https://docs.cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data) | Reference for `replace_with_info_type_config` redaction inside `after_tool_callback` before model synthesis. |
| [Knowledge Catalog Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview) | Start here in `l04_5` for Knowledge Catalog entries, aspect types, and table-level governance metadata. |
| [Knowledge Catalog: Add Metadata Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/add-metadata-quickstart) | Consult during `infra/bootstrap.py` setup to attach `adk-data-sensitivity` aspects to copied TheLook tables in `adk_workshop`. |
| [Knowledge Catalog: Enrich Entries with Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/enrich-entries-metadata) | Reference for reading and updating table sensitivity aspects programmatically in `before_tool_callback`. |
| [Knowledge Catalog: Search Assets](https://docs.cloud.google.com/knowledge-catalog/docs/search-assets) | Use when discovering cataloged BigQuery tables and sensitivity tiers across project datasets. |
| [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) | Bridge reference to Google Cloud's managed Knowledge Catalog remote MCP server (`dataplex.googleapis.com/mcp`). |

## Module 05: HITL, Async LRO, and Event Tools (`m05_hitl_and_async_tools`)

| Resource | When to Read It |
| :--- | :--- |
| [Tool Confirmation Guide](https://adk.dev/tools-custom/confirmation/) | Read during `l05_1` for `FunctionTool(require_confirmation=...)`, `adk_request_confirmation`, and Turn 2 resume. |
| [Custom Function Tools and LROs](https://adk.dev/tools-custom/function-tools/) | Read during `l05_2` for `FunctionTool` and `LongRunningFunctionTool` two-turn pause and resume behavior. |
| [Tool Calling Performance Guide](https://adk.dev/tools-custom/performance/) | Read during `l05_3` for concurrent `async def` parallel tool calling and single-turn latency optimization. |
| [ADK Pub/Sub Integration](https://adk.dev/integrations/pubsub/) | Read during `l05_4` for `PubSubToolset` (`pull_messages`, `acknowledge_messages`, `publish_message`) configuration. |
| [ADK Eventarc Integration](https://adk.dev/integrations/eventarc/) | Read during `l05_4` for `EventarcToolset` and `create_publish_tool` with `CloudEventAttributesBinding`. |
| [Cloud Pub/Sub Overview](https://docs.cloud.google.com/pubsub/docs/overview) | Reference for Pub/Sub topics, subscriptions, message retention, and ack deadlines provisioned in `infra/main.tf`. |
| [Cloud Pub/Sub Pull Subscriptions](https://docs.cloud.google.com/pubsub/docs/pull) | Consult in `l05_4` to compare synchronous pull vs. streaming pull delivery guarantees. |
| [Cloud Pub/Sub Pull Messages Guide](https://docs.cloud.google.com/pubsub/docs/pull-messages) | Reference for pulling alerts and acknowledging `ack_id` tokens cleanly after agent triage completes. |

## Module 06 Capstone and Appendix `m90_` Legacy Migration

| Resource | When to Read It |
| :--- | :--- |
| [ADK 1.x to 2.x Migration Guide](https://adk.dev/get-started/migrate/) | Primary migration guide supporting Lecture 06, Cheatsheet 06, and Appendix `m90_appendix_legacy_agent_migration`. |
| [Legacy Workflow Agents Overview](https://adk.dev/agents/workflow-agents/) | Reference overview for deprecated 1.x workflow agents (`SequentialAgent`, `ParallelAgent`, `LoopAgent`) isolated in `m90_`. |
| [Legacy SequentialAgent Reference](https://adk.dev/agents/workflow-agents/sequential-agents/) | Compare against `l01_1_sequential_workflow` when studying `l90_1_sequential_agent`. |
| [Legacy ParallelAgent Reference](https://adk.dev/agents/workflow-agents/parallel-agents/) | Compare against `l01_3_parallel_fan_out_and_join` when studying `l90_2_parallel_agent`. |
| [Legacy LoopAgent Reference](https://adk.dev/agents/workflow-agents/loop-agents/) | Compare against `l01_5_loops_and_self_correction` when studying `l90_3_loop_agent` and `exit_loop`. |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
