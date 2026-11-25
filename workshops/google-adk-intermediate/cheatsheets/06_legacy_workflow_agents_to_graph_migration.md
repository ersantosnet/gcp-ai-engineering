# Cheatsheet 06: Migrating Legacy Workflow Agents (`1.x`) to ADK `2.15.0` Graphs

Side-by-side migration recipes for replacing `@deprecated` `SequentialAgent`, `ParallelAgent`, and `LoopAgent` (`exit_loop`) with `google.adk.workflow.Workflow`, plus runtime behavioral deltas and `m90_` deprecation gate rules.

- **Companion material:** [Lecture 06](../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md) | [Architecture 06](../architectures/06_daily_kpi_capstone_and_legacy_migration_topology.md) | [Cheatsheet 01](./01_workflow_edges_routes_and_node_types.md) | [Cheatsheets Index](./README.md)

## Behavioral Delta Matrix: Legacy `1.x` Agents vs. ADK `2.15.0` `Workflow`

| Capability | Legacy `SequentialAgent` / `ParallelAgent` / `LoopAgent` | ADK `2.15.0` `google.adk.workflow.Workflow` |
| :--- | :--- | :--- |
| **Deprecation status** | `@deprecated` in ADK `2.15.0` (emits `DeprecationWarning` on instantiation) | Current first-class orchestration primitive (`0` deprecation warnings) |
| **Class hierarchy** | Subclasses `BaseAgent` (can be placed directly inside `LlmAgent.sub_agents`) | Subclasses `BaseNode`, not `BaseAgent` (attach to `LlmAgent(tools=[wf])` as `NodeTool`) |
| **Conditional branching** | Not native; requires custom wrapper agent or `escalate` hack | Native `RoutingMap` dict, `Edge(route=...)`, `Event(route=...)`, and `DEFAULT_ROUTE` |
| **Loop termination** | `LoopAgent` exits early ONLY when a tool sets `tool_context.actions.escalate = True` (e.g., `exit_loop`) | Cyclic edge routes on `Event(route="approved")` vs. `Event(route="revise")`; **`escalate` is ignored inside `Workflow`** |
| **Dynamic runtime fan-out** | Not supported (`sub_agents` fixed statically at build time) | Native `await ctx.run_node(...)` and `@node(parallel_worker=True, max_parallel_workers=k)` |
| **Persistent fan-in join** | Shared state keys only (`ParallelAgent` branches overwrite state freely) | Explicit `JoinNode` barrier keyed by predecessor name (with `output_schema` for persistent rehydration) |
| **`run_live()` streaming** | `ParallelAgent` and `LoopAgent` raise `NotImplementedError` under `run_live()` | Graph execution supports modern runtime and resumability cleanly |
| **Mid-graph HITL resume** | Limited; no typed `RequestInput` checkpoint node | Native `RequestInput` + `ResumabilityConfig(is_resumable=True)` |

## Migration 1: `SequentialAgent` -> Linear `Workflow` (`l90_1` -> `l01_1`)

```python
# Legacy 1.x (emits DeprecationWarning — isolated to m90_appendix_legacy_agent_migration/l90_1_sequential_agent)
from google.adk.agents import SequentialAgent

legacy_seq = SequentialAgent(
    name="legacy_thelook_sequential_pipeline",
    sub_agents=[category_agent, brief_agent],
)

# ADK 2.15.0 Replacement (zero deprecation warnings)
from google.adk.workflow import START, Workflow

modern_seq = Workflow(
    name="thelook_sequential_kpi_workflow",
    edges=[(START, category_agent, brief_agent)],
)
```

## Migration 2: `ParallelAgent` -> Tuple Fan-Out + `JoinNode` (`l90_2` -> `l01_3`)

Always use a **tuple** `(branch_a, branch_b)` inside `edges` (never a Python `list`) and define a Pydantic `output_schema` on LLM predecessors when persistence or resumability is enabled.

```python
# Legacy 1.x (emits ParallelAgent and SequentialAgent DeprecationWarnings)
from google.adk.agents import ParallelAgent, SequentialAgent

legacy_fanout = ParallelAgent(
    name="legacy_thelook_parallel_fanout",
    sub_agents=[revenue_branch, returns_branch],
)
legacy_parallel = SequentialAgent(
    name="legacy_thelook_parallel_pipeline",
    sub_agents=[legacy_fanout, merger_agent],
)

# ADK 2.15.0 Replacement (explicit barrier + bounded concurrency)
from google.adk.workflow import JoinNode, START, Workflow

join_kpi_branches = JoinNode(name="join_kpi_branches")
modern_parallel = Workflow(
    name="thelook_parallel_kpi_workflow",
    max_concurrency=3,
    edges=[(START, (revenue_branch, returns_branch), join_kpi_branches, merger_agent)],
)
```

## Migration 3: `LoopAgent` + `exit_loop` -> Cyclic `Workflow` (`l90_3` -> `l01_5`)

In legacy `LoopAgent` code, forgetting `tools=[exit_loop]` causes the loop to burn all `max_iterations`. When migrating to a cyclic `Workflow`, replace `exit_loop` (`escalate=True`) with a deterministic critic node emitting `Event(route="approved")` or `Event(route="revise")`, and verify that `sql_refiner` writes back to `output_key="current_sql"`.

```python
# Legacy 1.x (must include exit_loop tool to exit before max_iterations)
from google.adk.agents import LoopAgent, SequentialAgent
from google.adk.tools import exit_loop

critic_sql_agent = LlmAgent(
    name="thelook_sql_critic",
    model="gemini-3.8-flash",
    instruction="If {sql_draft} is read-only and has LIMIT, call exit_loop; else rewrite it.",
    tools=[exit_loop],
    output_key="sql_draft",
)
legacy_loop = SequentialAgent(
    name="legacy_thelook_loop_pipeline",
    sub_agents=[draft_sql_agent, LoopAgent(name="legacy_sql_loop", sub_agents=[critic_sql_agent], max_iterations=4)],
)

# ADK 2.15.0 Replacement (deterministic BigQuery dry-run critic + bounded cycle)
from google.adk.workflow import START, Workflow

modern_loop = Workflow(
    name="thelook_sql_refinement_loop",
    edges=[
        (START, sql_drafter, dry_run_critic),
        (dry_run_critic, {"revise": sql_refiner, "approved": publish_approved_sql}),
        (sql_refiner, dry_run_critic),
    ],
)
```

## Migration Checklist for Production Codebases

1. Replace all `SequentialAgent`, `ParallelAgent`, and `LoopAgent` imports outside migration shims with `google.adk.workflow.Workflow` and `JoinNode`.
2. Move any nested workflow previously placed in `LlmAgent(sub_agents=[legacy_seq])` into `LlmAgent(tools=[modern_wf])` (`NodeTool`) and define an explicit `input_schema`.
3. Replace `exit_loop` and `tool_context.actions.escalate = True` inside loops with explicit `Event(route=...)` transitions and a hard `loop_attempts` guard in `ctx.state`.
4. Add `output_schema` to every `LlmAgent` branch that feeds a persistent `JoinNode`.
5. Run pytest with `-W error::DeprecationWarning` on migrated modules to prove zero legacy workflow, `google.adk.tools.bigquery`, `Runner(plugins=...)`, or `AgentTool(include_plugins=True)` warnings remain.

## Workshop Deprecation Allowlist (`m90_` Exclusivity Gate)

In `workshops/google-adk-intermediate/`, automated verification (`tools/verify_workshop.py` and `tests/test_deprecations_and_stubs.py`) enforces strict deprecation exclusivity:

- **Zero `DeprecationWarning`s allowed** across all 22 core lessons (`m01_workflow_graphs` through `m06_capstone`).
- **Allowlisted & required `DeprecationWarning`s** strictly inside `m90_appendix_legacy_agent_migration/{l90_1_sequential_agent,l90_2_parallel_agent,l90_3_loop_agent}` so learners can observe and test real migration deltas.

## Appendix `m90_` Lesson-to-Modern Replacement Map

| Deprecated Appendix Lesson (`m90_`) | Legacy Class Demonstrated | Modern ADK `2.15.0` Replacement | Key Behavioral Fix |
| :--- | :--- | :--- | :--- |
| `m90_appendix_legacy_agent_migration/l90_1_sequential_agent` | `SequentialAgent` | `m01_workflow_graphs/l01_1_sequential_workflow` | Zero deprecation warnings; supports explicit state/node_input channels |
| `m90_appendix_legacy_agent_migration/l90_2_parallel_agent` | `ParallelAgent` | `m01_workflow_graphs/l01_3_parallel_fan_out_and_join` | Tuple fan-out + `JoinNode` barrier + `output_schema`; avoids `run_live()` `NotImplementedError` |
| `m90_appendix_legacy_agent_migration/l90_3_loop_agent` | `LoopAgent` (`exit_loop`) | `m01_workflow_graphs/l01_5_loops_and_self_correction` | Deterministic BigQuery dry-run critic via `Event(route=...)`; fixes missing `exit_loop` and `output_key` |

Run the deprecation exclusivity test suite from the repository root to verify that zero `DeprecationWarning`s leak outside `m90_*`:

```bash
workshops/google-adk-intermediate/.venv/bin/pytest workshops/google-adk-intermediate/tests/test_deprecations_and_stubs.py -q
```

## Official Documentation

- [ADK 1.x to 2.x Migration Guide](https://adk.dev/get-started/migrate/)
- [Legacy Workflow Agents Overview](https://adk.dev/agents/workflow-agents/)
- [Legacy SequentialAgent Reference](https://adk.dev/agents/workflow-agents/sequential-agents/)
- [Legacy ParallelAgent Reference](https://adk.dev/agents/workflow-agents/parallel-agents/)
- [Legacy LoopAgent Reference](https://adk.dev/agents/workflow-agents/loop-agents/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
