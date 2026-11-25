# Module 01: Advanced Agents and Durable Orchestration (`m01_advanced_agents_and_durable_orchestration`)

> **Track:** Google ADK Advanced (Stage 3 — TheLook Governed Data Agent) | **Estimated time:** 1 h 45 min | **Lessons:** 3 (`l01_1`–`l01_3`) | **Google Cloud services:** Vertex AI, Agent Runtime Sessions, BigQuery

## Overview

Module 01 moves beyond standard `LlmAgent` trees and stateless `Workflow` runs into custom execution engines, cross-restart durable checkpointing, and structured human-in-the-loop (HITL) payload approvals on ADK `2.15`. Across three focused lessons grounded in **TheLook analyst Stage 3** over `bigquery-public-data.thelook_ecommerce`, you learn when to subclass `BaseAgent` directly, how `App(resumability_config=ResumabilityConfig(is_resumable=True))` survives container restarts, and how to validate structured operator approval payloads across a full two-turn `adk_request_confirmation` resume cycle.

Every lesson runs live on Google Cloud Vertex AI by default—with `RunConfig(max_llm_calls=...)` guardrails and explicit `global` vs. regional endpoint binding—and executes deterministically under `--offline` CI mode with zero cloud calls and zero deprecation warnings.

## Module Progression

```mermaid
flowchart LR
    L1["l01_1<br/>Custom BaseAgent<br/>3-Tier Model Cascade"] --> L2["l01_2<br/>Durable Resumable<br/>Workflow Across Restarts"]
    L2 --> L3["l01_3<br/>Structured Payload<br/>HITL Approvals"]
```

## Lesson Map

| Lesson | Concept Focus | Primary ADK `2.15` APIs | Google Cloud Services | Stage | Live Smoke |
| :--- | :--- | :--- | :--- | :---: | :---: |
| [`l01_1_custom_base_agent_model_cascade`](l01_1_custom_base_agent_model_cascade/README.md) | Deterministic Flash-Lite -> Flash -> Argon escalation with persisted trace state | `BaseAgent`, `_run_async_impl`, `EventActions(state_delta=...)`, `sub_agents` | Vertex AI | GA | **Yes** |
| [`l01_2_durable_resumable_graphs`](l01_2_durable_resumable_graphs/README.md) | Mid-graph `RequestInput` suspension surviving a full Runner/DB process restart | `App`, `ResumabilityConfig`, `Workflow`, `FunctionNode`, `RequestInput`, `DatabaseSessionService` | Vertex AI, Agent Runtime Sessions | GA | Optional |
| [`l01_3_structured_payload_approvals`](l01_3_structured_payload_approvals/README.md) | Dynamic cohort-export approval requesting and validating a structured JSON payload | `ToolContext.request_confirmation`, `tool_confirmation`, `adk_request_confirmation` | Vertex AI, BigQuery | GA | Optional |

## Companion Reference Hubs

- **Deep-Dive Textbook Lecture:** [Lecture 01 — Custom `BaseAgent`, Durable Resumability & Payload HITL](../lectures/01_custom_base_agents_durable_resumability_and_hitl.md)
- **Architecture Decision Record:** [Architecture 01 — Custom `BaseAgent` and Durable Resumability Topology](../architectures/01_custom_base_agent_and_durable_resumability_topology.md)
- **Quick Reference Cheatsheet:** [Cheatsheet 01 — `App`, `RunConfig`, Resumability, and `BaseAgent`](../cheatsheets/01_app_runconfig_resumability_and_base_agent.md)
- **Instructor Slide Deck:** [Deck 01 — Durable Agents and Enterprise Protocols](../slides/01_durable_agents_and_enterprise_protocols_deck.md)

## Key Intuitions and Production Guardrails

| Pattern | Operational Rule | Why It Matters in Production |
| :--- | :--- | :--- |
| **`BaseAgent` State Persistence (`l01_1`)** | Always yield `Event(author=self.name, actions=EventActions(state_delta=...))` instead of mutating `ctx.session.state` directly. | Direct dict mutation inside `_run_async_impl` is discarded by persistent `SessionService` backends because only event `state_delta` commits to storage. |
| **Explicit `sub_agents` Registration (`l01_1`)** | Pass `[lite_analyst, flash_analyst, pro_analyst]` to `sub_agents=[...]` even when custom Pydantic fields hold references. | ADK tree walkers (`adk web`, telemetry, live model location binding, and offline patching) traverse `sub_agents` to discover child nodes. |
| **Public Suspension Detection (`l01_2`)** | Inspect `event.get_function_calls()` for `fc.name == "adk_request_input"` and resume with `invocation_id` + `FunctionResponse`. | Private `_workflow_hitl_utils` helpers change across minor ADK releases; public function-call events remain stable across `DatabaseSessionService` and `VertexAiSessionService`. |
| **Named Graph Nodes (`l01_2`)** | Pass named Python functions or `FunctionNode(func=..., rerun_on_resume=True)`—never `lambda` functions—into `Workflow(edges=...)`. | ADK `2.15` validates every node name as a valid Python identifier so checkpoints rehydrate deterministically after a restart. |
| **Two-Turn Payload Confirmation (`l01_3`)** | Read `event.actions.requested_tool_confirmations` on Turn 1 and send `FunctionResponse(name="adk_request_confirmation", response={"confirmed": True, "payload": ...})` on Turn 2. | Checking a non-existent `event.tool_confirmation` attribute or skipping Turn 2 leaves exports permanently suspended and unverified. |

## Quickstart Commands

```bash
# Run Module 01 lessons live on Google Cloud Vertex AI (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/demo.py
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/demo.py
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/demo.py

# Run all Module 01 lessons deterministically offline (zero cloud calls)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/demo.py --offline
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/demo.py --offline
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/demo.py --offline

# Inspect Module 01 agents interactively in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## TheLook Stage 3 Role

In the **TheLook analyst** progression across the four ADK workshops, Module 01 upgrades the Stage 2 workflow into an economically routed, crash-resilient control plane:

| Stage 3 Requirement | Module 01 Lesson | Production Guarantee |
| :--- | :--- | :--- |
| Cost-bounded multi-model routing | `l01_1_custom_base_agent_model_cascade` | Routes simple questions on `gemini-3.5-flash-lite` (\$0.25/1M in), escalating to `gemini-3.8-flash` and `gemini-4-argon` only when required |
| Crash-safe operational backfills | `l01_2_durable_resumable_graphs` | Suspends mid-workflow in `DatabaseSessionService` / `VertexAiSessionService` and resumes in a fresh process without re-running upstream nodes |
| Auditable bulk export governance | `l01_3_structured_payload_approvals` | Blocks `> 10,000`-row exports until an operator supplies a verified `approval_code` and `cost_center` payload on Turn 2 |

## Common Pitfalls and Remediation

- **Mutating `ctx.session.state` directly inside `BaseAgent._run_async_impl`:** Changes disappear once `session_service.get_session()` reloads state from SQLite or `VertexAiSessionService`. Always yield `Event(author=self.name, actions=EventActions(state_delta={...}))`.
- **Omitting `sub_agents=[...]` on a custom `BaseAgent`:** Even if child agents are stored as custom Pydantic attributes (`lite_agent`, `flash_agent`, `pro_agent`), ADK tree walkers (`adk web`, live Vertex AI `global` endpoint routing, and `patch_agent_models`) only discover children declared in `sub_agents`.
- **Importing private `_workflow_hitl_utils` helpers:** Private helpers are removed across ADK releases. Detect suspension exclusively via public `event.get_function_calls()` (`fc.name == "adk_request_input"`).
- **Passing anonymous `lambda` functions into `Workflow(edges=...)`:** ADK `2.15` validates every node name as a valid Python identifier so durable checkpoints can rehydrate reliably across process restarts.
- **Checking non-existent `event.tool_confirmation` or skipping Turn 2 resume:** Turn 1 emits `adk_request_confirmation` and populates `event.actions.requested_tool_confirmations`; you must resume `invocation_id` with a `FunctionResponse` carrying `{"confirmed": True, "payload": ...}` and validate the structured fields server-side inside the tool.

## Verification Quickstart

```bash
# Run offline unit solutions and exercise stubs across Module 01
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/solution.py --offline
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/solution.py --offline
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/solution.py --offline

# Confirm zero orphaned cloud resources in the teardown ledger
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Module Completion Checklist

- [ ] Executed `demo.py --offline` and `solution.py --offline` for `l01_1`, `l01_2`, and `l01_3` with zero errors and zero deprecation warnings.
- [ ] Completed `exercise.py` in all three lessons and verified parity against `solution.py`.
- [ ] Confirmed Process 1 -> Process 2 SQLite checkpoint resume (`l01_2`) and Turn 1 -> Turn 2 structured payload approval & rejection (`l01_3`).
- [ ] Proceeded to [Module 02: Enterprise Protocols — OpenAPI, MCP Server, and A2A](../m02_protocols_openapi_mcp_a2a/README.md).

## Official Documentation

- [ADK Custom Agents (`BaseAgent`)](https://adk.dev/agents/custom-agents/)
- [ADK Model Routing](https://adk.dev/agents/models/routing/)
- [ADK Runtime Resumability](https://adk.dev/runtime/resume/)
- [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)
- [Gemini 4 Argon Model Reference](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-argon)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
