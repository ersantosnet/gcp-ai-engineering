# Appendix Module 90: Legacy Workflow Agent Migration (`m90_appendix_legacy_agent_migration`)

> **Stage 2 — Migration Appendix** | **Lessons:** `l90_1`–`l90_3` | **Estimated time:** 1.0 h | **Purpose:** Reading, maintaining, and migrating ADK 1.x `SequentialAgent`, `ParallelAgent`, and `LoopAgent` codebases to ADK `2.15.0` `Workflow` graphs

> [!WARNING]
> **Intentional Deprecation Isolation:** `SequentialAgent`, `ParallelAgent`, and `LoopAgent` in `google.adk.agents` are **deprecated** in ADK `2.15.0` in favor of `google.adk.workflow.Workflow`. These three appendix lessons are the **only** allowlisted files in the entire ADK curriculum permitted to emit workflow `DeprecationWarning`s (`GOLD_INTERMEDIATE_DEPR_PATHS` in `tools/verify_workshop.py`). Never import them in new `m01`–`m06` production code.

## Why Keep This Appendix?

Real engineering teams maintain ADK 1.x agents in production while incrementally migrating to ADK 2.x graphs. Understanding both APIs—and knowing two concrete edge cases where legacy behavior differs from `Workflow` (`LoopAgent` honors `tool_context.actions.escalate=True` via `exit_loop` whereas `Workflow` uses `Event(route=...)`; `ParallelAgent` and `LoopAgent` raise `NotImplementedError` under `run_live()`, and `Workflow` subclasses `BaseNode` rather than `BaseAgent`)—lets you migrate safely without breaking live traffic.

## Side-by-Side Legacy-to-Workflow Migration Map

```mermaid
flowchart LR
    subgraph LEG["Legacy ADK 1.x (Deprecated)"]
        S1["SequentialAgent<br/>l90_1_sequential_agent"]
        P1["ParallelAgent<br/>l90_2_parallel_agent"]
        L1["LoopAgent + exit_loop<br/>l90_3_loop_agent"]
    end
    subgraph MOD["Modern ADK 2.15 Workflow"]
        S2["Workflow Linear Chain<br/>m01 / l01_1_sequential_workflow"]
        P2["Workflow Tuple Fan-Out + JoinNode<br/>m01 / l01_3_parallel_fan_out_and_join"]
        L2["Cyclic Workflow + Event route<br/>m01 / l01_5_loops_and_self_correction"]
    end
    S1 -->|"Migrate"| S2
    P1 -->|"Migrate"| P2
    L1 -->|"Migrate"| L2
```

## Appendix Lesson Map

| Lesson | Legacy Class Demonstrated | Modern ADK 2.15 Replacement | Key Migration Fix Highlighted |
| :-: | :--- | :--- | :--- |
| [`l90_1_sequential_agent/`](l90_1_sequential_agent/README.md) | `SequentialAgent` | [`l01_1_sequential_workflow`](../m01_workflow_graphs/l01_1_sequential_workflow/README.md) | Replace `sub_agents=[a, b]` with `Workflow(edges=[("START", a, b)])` |
| [`l90_2_parallel_agent/`](l90_2_parallel_agent/README.md) | `ParallelAgent` + `SequentialAgent` | [`l01_3_parallel_fan_out_and_join`](../m01_workflow_graphs/l01_3_parallel_fan_out_and_join/README.md) | Replace `ParallelAgent` with tuple fan-out `(a, b)` + `JoinNode` (`output_schema` for persistent joins) |
| [`l90_3_loop_agent/`](l90_3_loop_agent/README.md) | `LoopAgent` + `exit_loop` | [`l01_5_loops_and_self_correction`](../m01_workflow_graphs/l01_5_loops_and_self_correction/README.md) | Fixes legacy missing `exit_loop` tool; migrate to cyclic `Workflow` with `Event(route=...)` and `output_key` |

## Behavioral Delta Matrix (`1.x` Agents vs. `2.15` `Workflow`)

| Capability | Legacy `Sequential`/`Parallel`/`LoopAgent` | ADK `2.15.0` `Workflow` (`google.adk.workflow`) |
| :--- | :--- | :--- |
| Class hierarchy | Subclasses `BaseAgent` (allowed in `LlmAgent.sub_agents`) | Subclasses `BaseNode` (wrap in `LlmAgent(tools=[wf])` -> `NodeTool`) |
| Conditional branching & loops | Relies on `exit_loop` (`EventActions.escalate=True`) | Explicit `Event(route=...)` + `RoutingMap` + `DEFAULT_ROUTE` |
| Dynamic fan-out / worker caps | Not supported natively | `@node(parallel_worker=True, max_parallel_workers=...)` + `ctx.run_node()` |
| Persistent joins & `ResumabilityConfig` | Limited; `ParallelAgent`/`LoopAgent` raise `NotImplementedError` in `run_live()` | Native `JoinNode` + `RequestInput` + `RetryConfig` + `timeout` |
| Deprecation status | Emits `DeprecationWarning` on instantiation | Active primary API (zero deprecation warnings) |

## Companion Reference Hubs

- **Migration Cheatsheet:** [`../cheatsheets/06_legacy_workflow_agents_to_graph_migration.md`](../cheatsheets/06_legacy_workflow_agents_to_graph_migration.md)
- **Lecture 06 (Capstone + Migration):** [`../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md`](../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md)
- **Architecture 06:** [`../architectures/06_daily_kpi_capstone_and_legacy_migration_topology.md`](../architectures/06_daily_kpi_capstone_and_legacy_migration_topology.md)
- **Slide Deck 03:** [`../slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md`](../slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md)

## Quickstart Commands

```bash
# Run all three migration appendix lessons offline (expected to emit DeprecationWarning)
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_1_sequential_agent/demo.py --offline
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_2_parallel_agent/demo.py --offline
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_3_loop_agent/demo.py --offline
```

## Step-by-Step Migration Checklist

1. **Detach `sub_agents` and set `mode="single_turn"`:** ADK 1.x `SequentialAgent` / `ParallelAgent` coerce child `LlmAgent`s into `mode="chat"`. When moving those agents into a `Workflow`, instantiate them with `mode="single_turn"` (or leave `mode=None` on fresh unparented nodes) so downstream graph nodes can consume upstream outputs.
2. **Swap wrapper classes for `Workflow(edges=...)`:** Replace `SequentialAgent(sub_agents=[a, b])` with `Workflow(edges=[("START", a, b)])` and `ParallelAgent(sub_agents=[a, b])` with tuple fan-out `("START", (a, b), JoinNode(name="join"), merger)` (never a Python `list`).
3. **Replace `exit_loop` (`escalate=True`) with `Event(route=...)`:** `Workflow` ignores `EventActions.escalate`; move stop criteria into a deterministic Python critic returning `Event(route="approved" | "revise")` and ensure the refiner writes `output_key`.
4. **Wrap `Workflow` as a tool, not a sub-agent:** Because `Workflow` subclasses `BaseNode` rather than `BaseAgent`, attach it via `LlmAgent(tools=[my_workflow])` (automatically wrapped in `NodeTool`) instead of `sub_agents=[my_workflow]`.

## Common Migration Gotchas

| Legacy Pattern | Error When Migrating Naively | Verified ADK 2.15 Resolution |
| :--- | :--- | :--- |
| Reusing `SequentialAgent` sub-agents directly in `Workflow` | `ValueError: mode='chat' following node ...` | Instantiate fresh `LlmAgent(..., mode="single_turn")` nodes |
| Using Python `list` `[a, b]` for static parallel fan-out | `WorkflowConfigurationError` | Use a Python **tuple** `("START", (a, b), JoinNode(...), merger)` |
| Keeping `exit_loop` (`escalate=True`) inside a cyclic `Workflow` | Loop ignores `escalate` and never exits via route | Emit `Event(route="approved" \| "revise")` from a deterministic critic node |
| Placing `Workflow` inside `LlmAgent(sub_agents=[wf])` | Pydantic `ValidationError` (`Workflow` is `BaseNode`, not `BaseAgent`) | Pass `Workflow` directly in `LlmAgent(tools=[wf])` (auto-wrapped in `NodeTool`) |

## Deprecation Gate Enforcement

- Every non-appendix module (`m01`–`m06`) runs under `-W error::DeprecationWarning` and MUST emit **0** deprecation warnings.
- Only the three paths in `GOLD_INTERMEDIATE_DEPR_PATHS` (`l90_1_sequential_agent`, `l90_2_parallel_agent`, `l90_3_loop_agent`) are allowlisted—and tested in `tests/test_deprecations_and_stubs.py`—to emit caller-line `SequentialAgent`, `ParallelAgent`, and `LoopAgent` `DeprecationWarning`s.
- Because `m90_` is a standalone migration appendix rather than a continuation of `m06_capstone`, `tools/adk_lesson_diff.py` resets the canonical diff baseline at `l90_1_sequential_agent` (`l90_2` diffs against `l90_1`; `l90_3` diffs against `l90_2`).

```bash
# Verify allowlisted deprecation warnings and stub integrity via pytest
uv run --directory workshops/google-adk-intermediate pytest -p no:cacheprovider tests/test_deprecations_and_stubs.py -v
```

## Official Documentation

- [ADK Workflow Agents Overview (Legacy)](https://adk.dev/agents/workflow-agents/)
- [ADK Sequential Agents](https://adk.dev/agents/workflow-agents/sequential-agents/)
- [ADK Parallel Agents](https://adk.dev/agents/workflow-agents/parallel-agents/)
- [ADK Loop Agents](https://adk.dev/agents/workflow-agents/loop-agents/)
- [ADK 2.0 Migration Guide](https://adk.dev/get-started/migrate/)
- [ADK Graphs Overview](https://adk.dev/graphs/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
