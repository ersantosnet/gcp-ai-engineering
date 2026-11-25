# Google ADK Intermediate: Multi-Agent Orchestration, Workflows, and Governed Tools

> **Estimated Time:** 11–13 hours (6 Modules + Migration Appendix / 25 Pure-Python Lessons) | **Level:** Intermediate (L200–L300) | **Prerequisite:** [Google ADK Basics](../google-adk-basics/README.md) | **Runtime:** Python 3.12 + `uv` + `google-adk==2.15.0` on Vertex AI (live default + `--offline` CI) | **Estimated Live Cost:** `<\$1.50` full track (`\$0.00` offline)

Build Stage 2 of the **TheLook Analyst** platform over `bigquery-public-data.thelook_ecommerce` and project-governed copies in `adk_workshop`. You progress from single-agent basics to compiled ADK `2.15.0` `Workflow` DAGs, bounded dynamic parallel workers, multi-agent delegation (`transfer_to_agent`, `mode="task"`, `NodeTool`), eight-hook callback guardrails backed by **Knowledge Catalog** and **Cloud DLP**, resumable Human-in-the-Loop (HITL) and async BigQuery tools, event-driven **Pub/Sub + Eventarc** alert triage, and an automatically graded **Daily KPI Workflow** capstone.

- **Quick Navigation:** [Instructor Guide](./INSTRUCTOR_GUIDE.md) | [Infrastructure & Teardown](./infra/README.md) | [Lectures](./lectures/README.md) | [Architectures](./architectures/README.md) | [Cheatsheets](./cheatsheets/README.md) | [Slides](./slides/README.md) | [References](./references/README.md) | [Stage 1 Basics](../google-adk-basics/README.md)

## Stage 2 Running Scenario and Architectural Blueprint

Every module advances a single realistic analytics application — the **TheLook Daily KPI Workflow** — uniting deterministic orchestration with Google Cloud data governance and event messaging. In accordance with this repository's security standard, **Cloud DLP PII de-identification runs in `after_tool_callback` BEFORE downstream Model Armor screening or LLM synthesis** (labeled explicitly as a repository architecture rule, not a Model Armor API requirement).

```mermaid
flowchart LR
    REQ["Analyst Request /<br/>Pub/Sub Alert"] --> DRY["BigQuery Dry-Run Guard<br/>($0.00 billed, <= 50 MB)"]
    DRY --> KC["Knowledge Catalog Gate<br/>adk-data-sensitivity<br/>(blocks thelook_users_copy)"]
    KC --> FAN["Workflow Tuple Fan-Out +<br/>JoinNode / Dynamic Workers"]
    FAN --> DLP["Cloud DLP De-Identification<br/>adk-thelook-pii-deid<br/>(Repo DLP-First Rule)"]
    DLP --> HITL["HITL Confirmation /<br/>RequestInput Resume"]
    HITL --> EVT["Pub/Sub Ack + Eventarc<br/>adk-thelook-triage-bus"]
    HITL --> LOG["Cloud Logging Audit<br/>adk_thelook_lifecycle"]
```

## Seven-Module Curriculum Summary

All 25 pure-Python lessons use valid Python-identifier folder names (`mNN_slug/lNN_M_slug`) so `adk web` and `NestedAgentLoader` discover every lesson with zero import-time credentials.

| Module | Directory | Lessons | Core ADK `2.15.0` & Google Cloud Capabilities | Reference Companions |
| :---: | :--- | :---: | :--- | :--- |
| **M01** | [`m01_workflow_graphs/`](./m01_workflow_graphs/README.md) | `5` | `Workflow`, `START`, `node_input`/`state`/`output_key`, tuple fan-out + `JoinNode`, `RoutingMap`, `DEFAULT_ROUTE`, cyclic BigQuery dry-run critic | [Lecture 01](./lectures/01_workflow_graphs_and_stateful_dag_execution.md) · [Arch 01](./architectures/01_workflow_graphs_and_state_flow_topology.md) · [CS 01](./cheatsheets/01_workflow_edges_routes_and_node_types.md) · [CS 02](./cheatsheets/02_workflow_data_passing_and_state_matrix.md) |
| **M02** | [`m02_dynamic_and_resilient_graphs/`](./m02_dynamic_and_resilient_graphs/README.md) | `4` | `await ctx.run_node(...)`, `@node(parallel_worker=True, max_parallel_workers=...)`, `RetryConfig`, `NodeTimeoutError`, `ReflectAndRetryToolPlugin`, `RequestInput`, pytest & N02 conformance | [Lecture 02](./lectures/02_dynamic_resilient_and_human_interruptible_graphs.md) · [Arch 02](./architectures/02_dynamic_resilient_and_resumable_graph_topology.md) · [CS 01](./cheatsheets/01_workflow_edges_routes_and_node_types.md) |
| **M03** | [`m03_multi_agent_delegation/`](./m03_multi_agent_delegation/README.md) | `3` | `transfer_to_agent`, `mode="task"` + `finish_task` + `SingleFlow` leaf isolation, `LlmAgent(tools=[wf])` (`NodeTool`), `AgentTool(..., include_plugins=False)` | [Lecture 03](./lectures/03_multi_agent_delegation_and_hybrid_coordination.md) · [Arch 03](./architectures/03_multi_agent_delegation_and_node_tool_topology.md) · [CS 05](./cheatsheets/05_multi_agent_delegation_decision_matrix.md) |
| **M04** | [`m04_callbacks_and_guardrails/`](./m04_callbacks_and_guardrails/README.md) | `5` | 8 `LlmAgent` callbacks, Cloud Logging, read-only SQL allowlist, Cloud DLP (`adk-thelook-pii-deid`, repo DLP-first rule), local response cache, `EventActions`, Knowledge Catalog (`adk-data-sensitivity`) | [Lecture 04](./lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md) · [Arch 04](./architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) · [CS 03](./cheatsheets/03_callbacks_return_semantics_and_guardrails.md) |
| **M05** | [`m05_hitl_and_async_tools/`](./m05_hitl_and_async_tools/README.md) | `4` | `FunctionTool(require_confirmation=...)` bool & dry-run callable, `LongRunningFunctionTool` (2-vs-3 LLM call split), concurrent async tools (BQ/GCS/Monitoring), `PubSubToolset` & `EventarcToolset` | [Lecture 05](./lectures/05_hitl_confirmation_async_lro_and_event_tools.md) · [Arch 05](./architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md) · [CS 04](./cheatsheets/04_hitl_lro_resume_and_event_tools.md) |
| **M06** | [`m06_capstone/`](./m06_capstone/README.md) | `1` | Stage 2 **TheLook Daily KPI Workflow** capstone combining all five pillars + 100-point automated `grade.py` | [Lecture 06](./lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md) · [Arch 06](./architectures/06_daily_kpi_capstone_and_legacy_migration_topology.md) |
| **`m90_`** | [`m90_appendix_legacy_agent_migration/`](./m90_appendix_legacy_agent_migration/README.md) | `3` | Isolated deprecation appendix migrating `SequentialAgent`, `ParallelAgent`, and `LoopAgent` (`exit_loop`) to ADK `2.15.0` `Workflow` graphs | [Lecture 06](./lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md) · [CS 06](./cheatsheets/06_legacy_workflow_agents_to_graph_migration.md) |

## Complete 25-Lesson Index

| # | Lesson | Module & Path | Primary Pattern / Service | Live Smoke |
| :-: | :--- | :--- | :--- | :---: |
| 01 | Sequential Workflow | [`m01_workflow_graphs/l01_1_sequential_workflow`](./m01_workflow_graphs/l01_1_sequential_workflow/README.md) | `(START, extract_thelook_kpis, narrate_kpi_brief)` over BigQuery | Yes |
| 02 | Data Passing & State | [`m01_workflow_graphs/l01_2_data_passing_and_state`](./m01_workflow_graphs/l01_2_data_passing_and_state/README.md) | `node_input`, `output_key`, `@node(parameter_binding="state")` | Optional |
| 03 | Parallel Fan-Out & `JoinNode` | [`m01_workflow_graphs/l01_3_parallel_fan_out_and_join`](./m01_workflow_graphs/l01_3_parallel_fan_out_and_join/README.md) | Tuple fan-out, `max_concurrency=3`, `JoinNode`, `output_schema` | Yes |
| 04 | Conditional Routing | [`m01_workflow_graphs/l01_4_conditional_routing`](./m01_workflow_graphs/l01_4_conditional_routing/README.md) | `Event(route=...)`, `RoutingMap`, `DEFAULT_ROUTE` fallback | Optional |
| 05 | Loops & Self-Correction | [`m01_workflow_graphs/l01_5_loops_and_self_correction`](./m01_workflow_graphs/l01_5_loops_and_self_correction/README.md) | Cyclic BigQuery `dry_run=True` SQL critic + shared `output_key` | Yes |
| 06 | Dynamic Nodes & Workers | [`m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers`](./m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/README.md) | `ctx.run_node`, `@node(parallel_worker=True, max_parallel_workers=2)` | Optional |
| 07 | Retries, Timeouts & Errors | [`m02_dynamic_and_resilient_graphs/l02_2_retries_timeouts_and_errors`](./m02_dynamic_and_resilient_graphs/l02_2_retries_timeouts_and_errors/README.md) | `RetryConfig`, `NodeTimeoutError`, `ReflectAndRetryToolPlugin` on `App` | Optional |
| 08 | Human Input (`RequestInput`) | [`m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input`](./m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/README.md) | Mid-graph `RequestInput(response_schema=BackfillApproval)` + resume | Optional |
| 09 | Testing Workflows | [`m02_dynamic_and_resilient_graphs/l02_4_testing_workflows`](./m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/README.md) | Deterministic `InMemoryRunner` + `ScriptedLlm` v2 + N02 replay notes | Offline |
| 10 | LLM Routing (`transfer_to_agent`) | [`m03_multi_agent_delegation/l03_1_llm_routing_with_transfer`](./m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/README.md) | Coordinator triage to BigQuery & Policy specialists | Yes |
| 11 | Task-Mode Delegation | [`m03_multi_agent_delegation/l03_2_task_mode_delegation`](./m03_multi_agent_delegation/l03_2_task_mode_delegation/README.md) | `mode="task"`, `_TaskAgentTool(worker.name)`, `finish_task`, `SingleFlow` | Optional |
| 12 | Workflows as Tools & Matrix | [`m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix`](./m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/README.md) | `LlmAgent(tools=[wf])` (`NodeTool`) + `AgentTool(..., include_plugins=False)` | Optional |
| 13 | Agent Lifecycle Callbacks | [`m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks`](./m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/README.md) | `before/after_agent_callback`, Cloud Logging, maintenance short-circuit | Yes |
| 14 | Tool Guardrails & Cloud DLP | [`m04_callbacks_and_guardrails/l04_2_tool_guardrails`](./m04_callbacks_and_guardrails/l04_2_tool_guardrails/README.md) | Read-only SQL `before_tool` + Cloud DLP `after_tool` (repo DLP-first rule) | Yes |
| 15 | Model Callbacks & Local Cache | [`m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache`](./m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/README.md) | `before_model` prompt cap & local cache + `after_model` token metrics | Optional |
| 16 | Event Actions & State Deltas | [`m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas`](./m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas/README.md) | `skip_summarization=True`, atomic `state_delta`, `escalate=True` | Optional |
| 17 | Knowledge Catalog Guardrails | [`m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog`](./m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/README.md) | `adk-data-sensitivity` check on copied `adk_workshop` tables | Yes |
| 18 | Tool Confirmation with Resume | [`m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume`](./m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/README.md) | `require_confirmation` bool & `> 50 MB` dry-run callable + Turn 2 resume | Yes |
| 19 | Long-Running BigQuery Jobs | [`m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs`](./m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/README.md) | `LongRunningFunctionTool` 3-call vs. 2-call split + `FunctionResponse` | Optional |
| 20 | Parallel Tool Calling | [`m05_hitl_and_async_tools/l05_3_parallel_tool_calling`](./m05_hitl_and_async_tools/l05_3_parallel_tool_calling/README.md) | Concurrent `async def` tools across BigQuery, GCS & Cloud Monitoring | Optional |
| 21 | Pub/Sub & Eventarc Tools | [`m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc`](./m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/README.md) | `PubSubToolset` pull/ack + `EventarcToolset.create_publish_tool` | Yes |
| 22 | **Capstone: Daily KPI Workflow** | [`m06_capstone/l06_1_daily_kpi_workflow`](./m06_capstone/l06_1_daily_kpi_workflow/README.md) | All 5 Stage 2 pillars united + automated 100-point `grade.py` | Yes |
| 23 | Legacy `SequentialAgent` | [`m90_appendix_legacy_agent_migration/l90_1_sequential_agent`](./m90_appendix_legacy_agent_migration/l90_1_sequential_agent/README.md) | Deprecated 1.x reference compared against `l01_1` | Offline (`m90_`) |
| 24 | Legacy `ParallelAgent` | [`m90_appendix_legacy_agent_migration/l90_2_parallel_agent`](./m90_appendix_legacy_agent_migration/l90_2_parallel_agent/README.md) | Deprecated 1.x reference compared against `l01_3` (`run_live()` caveat) | Offline (`m90_`) |
| 25 | Legacy `LoopAgent` (`exit_loop`) | [`m90_appendix_legacy_agent_migration/l90_3_loop_agent`](./m90_appendix_legacy_agent_migration/l90_3_loop_agent/README.md) | Deprecated 1.x reference with `exit_loop` fix compared against `l01_5` | Offline (`m90_`) |

*Legacy Directory Compatibility:* The 15 pre-upgrade lesson directories (such as `sequential_agent_00_workflow/`, `callbacks_01_tool_guardrails/`, and `hitl_00_tool_confirmation/`) remain on disk as clean `README.md`-only moved-to stubs redirecting to their corresponding `mNN_slug/lNN_M_slug/` target.

## Prerequisites and Setup (Vertex AI First)

This workshop defaults to **live Google Cloud Vertex AI** via Application Default Credentials (ADC) and supports `--offline` for zero-cost deterministic CI runs.

```bash
# 1. Install isolated Python 3.12 dependencies with uv (never use global package installers)
uv sync --directory workshops/google-adk-intermediate

# 2. Authenticate Application Default Credentials
gcloud auth application-default login

# 3. Copy the environment template and fill in your GCP project ID (never commit .env)
cp workshops/google-adk-intermediate/.env.example workshops/google-adk-intermediate/.env
```

Minimum `.env` settings for warning-free ADK `2.15.0` execution and trace privacy:

```dotenv
GOOGLE_CLOUD_PROJECT=my-project-id
GOOGLE_CLOUD_LOCATION=us-central1
GOOGLE_GENAI_USE_ENTERPRISE=TRUE
GOOGLE_GENAI_USE_VERTEXAI=TRUE
ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
GEMINI_MODEL=gemini-3.8-flash
```

Verify credentials and preview or apply Terraform infrastructure (`infra/README.md`):

```bash
uv run --directory workshops/google-adk-intermediate python -m adk_lab.preflight
python3 workshops/google-adk-intermediate/infra/bootstrap.py --dry-run
uv run --directory workshops/google-adk-intermediate python infra/bootstrap.py --apply
```

## Running Any Lesson

Every lesson ships a 6-stage `demo.py` (Preflight, Build, Run, Inspect, Break-It, Cleanup), `exercise.py`, `solution.py`, and `agent.py` loadable by `adk web`:

```bash
# Live default on Google Cloud (exits with code 2 if ADC / project env is missing)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_1_sequential_workflow/demo.py

# Deterministic offline CI mode ($0.00 cost; uses ScriptedLlm v2 + adk_lab.fakes)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_1_sequential_workflow/demo.py --offline

# Interactive ADK Web UI bound strictly to loopback for Cloudtop VS Code port forwarding
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate

# Grade the Stage 2 Capstone (solution.py -> 100/100)
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/grade.py --offline --target solution.py

# Preview and execute zero-orphan resource teardown
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Reference Hubs and Engineering Charts

| Reference Hub | Purpose |
| :--- | :--- |
| [`lectures/README.md`](./lectures/README.md) | Six textbook lectures covering ADK `2.15.0` internals, operational math, annotated code, and worked review Q&A |
| [`architectures/README.md`](./architectures/README.md) | Master track blueprint (`00_`) plus six module ADRs (`01_`–`06_`) with Mermaid flowcharts and sequence diagrams |
| [`cheatsheets/README.md`](./cheatsheets/README.md) | Six verified ADK `2.15.0` syntax cheatsheets fixing every legacy `Workflow` / `JoinNode` / `NodeTool` pitfall |
| [`slides/README.md`](./slides/README.md) | Three 12-slide Marp instructor decks with HTML/PDF export commands |
| [`references/README.md`](./references/README.md) | Module-grouped official ADK `2.15.0` and Google Cloud reference documentation index |

All six headless engineering charts embedded inside Lectures 01–06 are deterministically reproducible via `assets/generate_charts.py`:
[`01_workflow_dag_vs_sequential_latency.png`](./assets/01_workflow_dag_vs_sequential_latency.png) | [`02_dynamic_parallel_workers_and_retry_backoff.png`](./assets/02_dynamic_parallel_workers_and_retry_backoff.png) | [`03_delegation_patterns_latency_and_token_overhead.png`](./assets/03_delegation_patterns_latency_and_token_overhead.png) | [`04_guardrail_pipeline_dlp_catalog_latency_and_blocks.png`](./assets/04_guardrail_pipeline_dlp_catalog_latency_and_blocks.png) | [`05_hitl_lro_and_parallel_tools_timeline.png`](./assets/05_hitl_lro_and_parallel_tools_timeline.png) | [`06_stage2_capstone_kpi_workflow_profile_and_migration.png`](./assets/06_stage2_capstone_kpi_workflow_profile_and_migration.png)

## Live-by-Default vs. `--offline` Execution and ADK `2.15.0` Guarantees

| Capability | Live Default (`python demo.py`) | Offline CI Mode (`python demo.py --offline`) |
| :--- | :--- | :--- |
| **Model & GCP Services** | Live Vertex AI (`gemini-3.8-flash`), BigQuery, Cloud DLP, Knowledge Catalog, Cloud Logging, Pub/Sub, Eventarc | `adk_lab.offline.ScriptedLlm` v2 (`cached_content_token_count == 0`) + `adk_lab.fakes` (strictly refuses live mode) |
| **Missing credentials behavior** | Exits cleanly with status code `2` and actionable remediation | Runs with zero network calls and `\$0.00` spend |
| **Deprecation posture** | `0` `DeprecationWarning`s across all 22 core lessons (`m01`–`m06`); allowlisted `DeprecationWarning`s exclusively in `m90_` | Identical warning enforcement verified by `tests/test_deprecations_and_stubs.py` |
| **Cost & privacy guardrails** | `RunConfig(max_llm_calls=12)`, BigQuery `maximum_bytes_billed=100_000_000`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, 7-day auto-expiring GCS & BQ resources | Zero billable calls; deterministic `[offline]` prefixes |

### Key ADK `2.15.0` Contracts Verified Across This Workshop

1. **Singular workflow module & inferred terminals:** Import from `google.adk.workflow` (no `END` sentinel; start chains from `START`, use tuples for static fan-out into `JoinNode`, and use `RoutingMap` or `Edge(route=...)` with `Event(route=...)`).
2. **`Workflow` as a tool (`NodeTool`):** Because `Workflow` subclasses `BaseNode` rather than `BaseAgent`, pass workflows in `LlmAgent(tools=[workflow])` (`NodeTool`) and pass `include_plugins=False` on `AgentTool` to eliminate deprecation warnings.
3. **Resumable HITL & LRO parity:** Use `App(..., resumability_config=ResumabilityConfig(is_resumable=True))`, inspect `adk_request_confirmation` and `event.actions.requested_tool_confirmations`, and match `LongRunningFunctionTool` turn scripts to the 3-call (pending dict) vs. 2-call (`return None`) split.
4. **Repository DLP-before-Model-Armor rule:** Cloud DLP PII redaction (`adk-thelook-pii-deid`) runs in `after_tool_callback` before downstream Model Armor screening or LLM synthesis (a repository engineering standard), paired with global Knowledge Catalog `adk-data-sensitivity` checks on copied `adk_workshop` tables.

## Workshop Directory Layout

```text
workshops/google-adk-intermediate/
├── README.md                                 # Workshop overview, 25-lesson index & setup
├── INSTRUCTOR_GUIDE.md                       # Dual schedules, IAM table, troubleshooting & teardown
├── m01_workflow_graphs/                      # l01_1 .. l01_5 (DAGs, JoinNode, routing, cyclic critic)
├── m02_dynamic_and_resilient_graphs/         # l02_1 .. l02_4 (ctx.run_node, retries, RequestInput, tests)
├── m03_multi_agent_delegation/               # l03_1 .. l03_3 (transfer, mode="task", NodeTool)
├── m04_callbacks_and_guardrails/             # l04_1 .. l04_5 (8 callbacks, DLP, Knowledge Catalog)
├── m05_hitl_and_async_tools/                 # l05_1 .. l05_4 (HITL resume, LRO, async tools, Pub/Sub & Eventarc)
├── m06_capstone/                             # l06_1_daily_kpi_workflow (+ 100-point grade.py)
├── m90_appendix_legacy_agent_migration/      # l90_1 .. l90_3 (isolated deprecated 1.x workflow agents)
├── lectures/                                 # 6 textbook lectures + README index
├── architectures/                            # Master blueprint (00_) + 6 module ADRs + README index
├── cheatsheets/                              # 6 verified ADK 2.15 cheatsheets + README index
├── slides/                                   # 3 Marp slide decks (12 slides each) + README index
├── references/                               # Curated ADK 2.15 + Google Cloud reference index
├── assets/                                   # Headless Agg generate_charts.py + 6 dual-panel PNGs
├── infra/                                    # Terraform stack + bootstrap.py + teardown.py
├── data/                                     # adk_docs_urls.json public documentation manifest
└── tests/                                    # AgentLoader (25 lessons), offline behaviors, deprecation & stubs, live_smoke.txt
```

## Go Deeper and See Also

- **First-Principles Learning Track:** [`learning/16-agents-and-tool-use/`](../../learning/16-agents-and-tool-use/README.md) · [`learning/18-guardrails-security-and-llmops/`](../../learning/18-guardrails-security-and-llmops/README.md) · [`learning/14-evaluation-and-llm-as-judge/`](../../learning/14-evaluation-and-llm-as-judge/README.md)
- **Standalone ADK Reference Apps:** [`demos/adk-subagent-permissions/`](../../demos/adk-subagent-permissions/README.md) · [`demos/adk-model-routing/`](../../demos/adk-model-routing/README.md) · [`demos/adk-tools-showcase/`](../../demos/adk-tools-showcase/README.md)
- **Next Stage in the ADK Track:** [`workshops/google-adk-advanced/`](../google-adk-advanced/README.md) (Plugins, Vertex Context Caching, Regional Model Armor after Cloud DLP, Agent Identity, A2A/MCP, and Governance Studio)

## Verify This Workshop

Run the repository verification gates, offline script suite, workshop pytest suite, headless chart generator, and zero-orphan teardown preview from the repository root:

```bash
# 1. Full 6-gate workshop verification (strict Markdown, links, manifest, AST & loader)
python3 tools/verify_workshop.py google-adk-intermediate --strict-docs

# 2. Execute all 25 offline demos, solutions, and exercise stub checks
python3 tools/run_workshop_scripts.py --workshop google-adk-intermediate

# 3. Run AgentLoader (25 lessons), offline behaviors, and deprecation exclusivity tests
workshops/google-adk-intermediate/.venv/bin/pytest workshops/google-adk-intermediate/tests -q

# 4. Regenerate all six headless Matplotlib (Agg) PNG charts deterministically
uv run --directory workshops/google-adk-intermediate python assets/generate_charts.py

# 5. Live Google Cloud smoke list (requires ADC + GOOGLE_CLOUD_PROJECT) and teardown check
python3 tools/verify_workshop.py google-adk-intermediate --live-gcp
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).

Sample e-commerce analytical queries target Google Cloud's public dataset `bigquery-public-data.thelook_ecommerce`.
