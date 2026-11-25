# Module 03: Multi-Agent Delegation (`m03_multi_agent_delegation`)

> **Track:** Google ADK Intermediate (Stage 2 — TheLook Analyst Pipeline) | **Estimated time:** 1 h 25 min | **Lessons:** 3 (`l03_1`–`l03_3`) | **Google Cloud services:** Vertex AI, BigQuery, Vertex AI Search (optional)

## Overview

Module 03 teaches when and how to let LLMs coordinate specialist agents and deterministic workflows in the **TheLook analyst Stage 2** architecture. You progress from conversational handoffs (`transfer_to_agent`) to strict Pydantic task-mode contracts (`mode="task"` + `finish_task` + leaf `SingleFlow` isolation), culminating in hybrid orchestration that wraps a deterministic `Workflow` directly as a **`NodeTool`** alongside **`AgentTool(..., include_plugins=False)`**.

Every lesson enforces verified ADK `2.15` runtime contracts—correcting legacy documentation bugs around fabricated prefixed task-request tool names, invalid `LlmAgent(sub_agents=[workflow])` nesting, and default `AgentTool(include_plugins=True)` deprecation warnings.

## Module Progression

```mermaid
flowchart LR
    L1["l03_1<br/>LLM Routing (transfer_to_agent)"] --> L2["l03_2<br/>Task Mode (mode=task + finish_task)"]
    L2 --> L3["l03_3<br/>Workflow as NodeTool + AgentTool"]
```

## Lesson Map

| Lesson | Concept Focus | Primary ADK `2.15` APIs | Live Smoke |
| :--- | :--- | :--- | :---: |
| [`l03_1_llm_routing_with_transfer`](l03_1_llm_routing_with_transfer/README.md) | Conversational triage across BigQuery & Policy specialists | `LlmAgent(sub_agents=[...])`, built-in `transfer_to_agent`, optional `VertexAiSearchTool` | Yes |
| [`l03_2_task_mode_delegation`](l03_2_task_mode_delegation/README.md) | Schema-validated SQL audit delegation with leaf isolation | `mode="task"`, `input_schema`, `output_schema`, `sub_agent.name`, `finish_task`, `SingleFlow` | Optional |
| [`l03_3_workflows_as_tools_and_decision_matrix`](l03_3_workflows_as_tools_and_decision_matrix/README.md) | Hybrid orchestrator combining `Workflow` + `AgentTool` | `LlmAgent(tools=[workflow])` (`NodeTool`), `AgentTool(..., include_plugins=False)` | Optional |

## Companion Reference Hubs

- **Deep-Dive Textbook Lecture:** [Lecture 03 — Multi-Agent Delegation and Hybrid Coordination](../lectures/03_multi_agent_delegation_and_hybrid_coordination.md)
- **Architecture Decision Record:** [Architecture 03 — Multi-Agent Delegation and NodeTool Topology](../architectures/03_multi_agent_delegation_and_node_tool_topology.md)
- **Quick Reference Cheatsheet:** [Cheatsheet 05 — Multi-Agent Delegation Decision Matrix](../cheatsheets/05_multi_agent_delegation_decision_matrix.md)
- **Instructor Slide Deck:** [Deck 02 — Delegation, Callbacks, DLP, and Knowledge Catalog](../slides/02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md)

## ADK `2.15` Coordination Decision Matrix

| Coordination Pattern | When to Choose It | Synthesized / Explicit Tool | Control Returns to Parent? |
| :--- | :--- | :--- | :---: |
| Deterministic `Workflow` (`m01`–`m02`) | Fixed DAG order, joins, retries, or cost-capped SQL loops | Graph edges (`START`, `RoutingMap`, `JoinNode`) | N/A (graph-driven) |
| Chat handoff (`l03_1`) | Open-ended specialist conversation where specialist owns user reply | Built-in `transfer_to_agent(agent_name=...)` | No (unless transferred back) |
| Task mode (`l03_2`) | Typed coordinator-to-worker audit/review returning Pydantic JSON | Parent calls `sub_agent.name`; leaf calls `finish_task` | Yes (validated payload) |
| Workflow as tool (`l03_3`) | Chat orchestrator triggers deterministic multi-node pipeline | `NodeTool` via `LlmAgent(tools=[my_workflow])` | Yes (workflow output) |
| Agent as tool (`l03_3`) | Stateless helper specialist (glossary, formatter) inside one turn | `AgentTool(agent=spec, include_plugins=False)` | Yes (tool response) |

## Key ADK `2.15` Contracts Enforced in Module 03

1. **Real Task-Mode Tool Names:** Attaching `LlmAgent(name="sql_audit_worker", mode="task", ...)` in `sub_agents` synthesizes a parent tool named **`sql_audit_worker`** (`sub_agent.name`), with zero added task prefix. The worker commits results via **`finish_task`**.
2. **Task Leaf Isolation (`SingleFlow`):** Always configure `disallow_transfer_to_parent=True, disallow_transfer_to_peers=True` with `sub_agents=[]` on `mode="task"` workers so ADK compiles `SingleFlow` and excludes the worker from `transfer_to_agent`.
3. **Why `Workflow` Goes in `tools=[...]`, Not `sub_agents=[...]`:** `Workflow` subclasses `BaseNode` (not `BaseAgent`). Passing a `Workflow` in `sub_agents` raises Pydantic `ValidationError`; passing it in `tools=[kpi_workflow]` natively wraps it as `NodeTool`.
4. **Warning-Free `AgentTool`:** Always pass `include_plugins=False` on `AgentTool(agent=..., include_plugins=False)` to avoid ADK `2.15`'s internal `Runner(plugins=...)` deprecation warning.

## Quickstart Commands

```bash
# Run Module 03 lessons live against Google Cloud Vertex AI + BigQuery
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/demo.py

# Run all Module 03 lessons deterministically offline (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_2_task_mode_delegation/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/demo.py --offline

# Explore Module 03 agents interactively in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Common Pitfalls & Remediation

- **Prompting coordinators to call a prefixed task-request tool name:** Causes tool-not-found failures on live Gemini models. Always reference the worker's exact `name` (`sql_audit_worker`).
- **Overlapping specialist `description` strings in `l03_1`:** Causes inconsistent `transfer_to_agent` routing; keep quantitative BigQuery descriptions disjoint from policy/SLA descriptions.
- **Omitting `input_schema` on a `NodeTool` workflow:** Leaves the LLM guessing argument keys; always declare a Pydantic `input_schema` on workflows exposed in `tools=[...]`.
- **Leaving default `include_plugins=True` on `AgentTool`:** Emits a `DeprecationWarning` in ADK `2.15`; set `include_plugins=False` explicitly.

## TheLook Stage 2 Delegation Architecture

In the **TheLook analyst Stage 2** scenario over `bigquery-public-data.thelook_ecommerce`, each Module 03 pattern solves a distinct real-world coordination boundary:

| Analyst Request Type | Module 03 Pattern | Runtime Guarantee |
| :--- | :--- | :--- |
| Open-ended revenue vs. return-policy questions | `transfer_to_agent` (`l03_1`) | Coordinator hands conversation to the specialist with minimal overlapping tools |
| Structured SQL budget and safety audit | `mode="task"` + `finish_task` (`l03_2`) | Leaf `SingleFlow` worker returns Pydantic `SqlAuditReport` back to the manager |
| Combined KPI workflow + glossary explanation | `NodeTool` + `AgentTool` (`l03_3`) | Orchestrator runs a deterministic 2-step `Workflow` and a stateless helper in one turn |

## Module Completion Checklist

- [ ] Executed `demo.py --offline` and `solution.py --offline` across `l03_1`–`l03_3` with zero errors and zero deprecation warnings.
- [ ] Verified `transfer_to_agent` routing (`l03_1`), `sql_audit_worker` + `finish_task` + `SingleFlow` isolation (`l03_2`), and `["NodeTool", "AgentTool"]` hybrid wiring (`l03_3`).
- [ ] Completed all three `exercise.py` tasks and verified parity with `solution.py`.
- [ ] Proceeded to [Module 04: Callbacks and Guardrails](../m04_callbacks_and_guardrails/README.md).

## Official Documentation

- [ADK Agent Routing and Transfers](https://adk.dev/agents/routing/)
- [ADK LLM Agents Reference](https://adk.dev/agents/llm-agents/)
- [ADK Multi-Agent Collaboration](https://adk.dev/workflows/collaboration/)
- [ADK Agent Team Tutorial](https://adk.dev/tutorials/agent-team/)
- [ADK Function Tools](https://adk.dev/tools-custom/function-tools/)
- [ADK 2.0 Architecture Overview](https://adk.dev/2.0/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
