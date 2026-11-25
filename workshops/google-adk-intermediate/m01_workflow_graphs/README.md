# Module 01: Workflow Graphs (`m01_workflow_graphs`)

> **Track:** Google ADK Intermediate (Stage 2 — TheLook Analyst Pipeline) | **Estimated time:** 2 h 15 min | **Lessons:** 5 (`l01_1`–`l01_5`) | **Google Cloud services:** Vertex AI, BigQuery

## Overview

Module 01 replaces prompt-only sequencing and legacy 1.x workflow agents with ADK `2.15`'s declarative **`Workflow`** graph engine (`google.adk.workflow`). Across five progressive lessons built around `bigquery-public-data.thelook_ecommerce`, you progress from linear two-stage pipelines to explicit state channels, concurrent tuple fan-out with `JoinNode`, deterministic `RoutingMap` branching with `DEFAULT_ROUTE`, and cyclic BigQuery dry-run SQL self-correction.

Every lesson runs live on Google Cloud Vertex AI and BigQuery by default (with `maximum_bytes_billed` and `RunConfig(max_llm_calls=...)` guardrails) and executes deterministically in `--offline` CI mode with zero cloud calls and zero deprecation warnings.

## Module Progression

```mermaid
flowchart LR
    L1["l01_1<br/>Sequential Workflow"] --> L2["l01_2<br/>Data Passing & State"]
    L2 --> L3["l01_3<br/>Tuple Fan-Out & JoinNode"]
    L3 --> L4["l01_4<br/>Conditional Routing"]
    L4 --> L5["l01_5<br/>Cyclic Dry-Run Loop"]
```

## Lesson Map

| Lesson | Concept Focus | Primary ADK `2.15` APIs | Live Smoke |
| :--- | :--- | :--- | :---: |
| [`l01_1_sequential_workflow`](l01_1_sequential_workflow/README.md) | Linear BigQuery extract + executive narration | `Workflow`, `("START", fn, agent)`, `Event(state=...)` | Yes |
| [`l01_2_data_passing_and_state`](l01_2_data_passing_and_state/README.md) | Three graph data channels compared side-by-side | `node_input`, `output_key`, `@node(parameter_binding="state")` | Optional |
| [`l01_3_parallel_fan_out_and_join`](l01_3_parallel_fan_out_and_join/README.md) | Static concurrent fan-out & barrier join | Tuple fan-out `(a, b, c)`, `JoinNode`, `output_schema`, `max_concurrency` | Yes |
| [`l01_4_conditional_routing`](l01_4_conditional_routing/README.md) | Deterministic anomaly triage & safe fallback | `Event(route=...)`, `RoutingMap`, `DEFAULT_ROUTE`, `e.actions.route` | Optional |
| [`l01_5_loops_and_self_correction`](l01_5_loops_and_self_correction/README.md) | Bounded cyclic SQL dry-run refinement | Cyclic `Workflow` edges, BigQuery `dry_run=True`, `output_key` parity | Yes |

## Companion Reference Hubs

- **Deep-Dive Textbook Lecture:** [Lecture 01 — Workflow Graphs and Stateful DAG Execution](../lectures/01_workflow_graphs_and_stateful_dag_execution.md)
- **Architecture Decision Record:** [Architecture 01 — Workflow Graphs and State Flow Topology](../architectures/01_workflow_graphs_and_state_flow_topology.md)
- **Quick Reference Cheatsheets:**
  - [Cheatsheet 01 — Workflow Edges, Routes, and Node Types](../cheatsheets/01_workflow_edges_routes_and_node_types.md)
  - [Cheatsheet 02 — Workflow Data Passing and State Matrix](../cheatsheets/02_workflow_data_passing_and_state_matrix.md)
- **Instructor Slide Deck:** [Deck 01 — Workflow Graphs, Dynamic, and Resilient Execution](../slides/01_workflow_graphs_dynamic_and_resilient_execution_deck.md)

## Key ADK `2.15` Contracts Enforced in Module 01

1. **Singular Module Path (`google.adk.workflow`):** Never use a pluralized workflow module path. Import `Workflow`, `JoinNode`, `DEFAULT_ROUTE`, `Edge`, and `node` from `google.adk.workflow`.
2. **Automatic Terminal Inference (No `END` Constant):** ADK infers terminal nodes automatically as nodes with zero outgoing edges; `google.adk.workflow` intentionally does not export `END`.
3. **Tuple Fan-Out & `output_schema` for Joins:** Static parallel fan-out requires a Python tuple `("START", (branch_a, branch_b), join_node)`—passing a list raises a configuration error. Attach Pydantic `output_schema` to LLM predecessors feeding persistent `JoinNode` barriers.
4. **`RoutingMap` Dictionaries & `event.actions.route`:** Never use 3-tuple predicate edges `(critic, refiner, fn)`—3-tuples compile as 3-node sequential chains. Emit `Event(route=...)`, wire `{route_key: target, DEFAULT_ROUTE: fallback}`, and read emitted routes from `event.actions.route`.
5. **Cyclic State Hygiene:** Both the initial drafter and the cyclic refiner MUST write the same `output_key="current_sql"` so every loop pass evaluates the newly refined draft rather than stale Draft 1.

## Quickstart Commands

```bash
# Run any Module 01 lesson live against Google Cloud Vertex AI + BigQuery
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_1_sequential_workflow/demo.py

# Run all Module 01 lessons deterministically offline (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_1_sequential_workflow/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_2_data_passing_and_state/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_3_parallel_fan_out_and_join/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_4_conditional_routing/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_5_loops_and_self_correction/demo.py --offline

# Explore all Module 01 graphs interactively in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## TheLook Stage 2 Pipeline Role

In the **TheLook analyst** progression across the four Google ADK workshops, Module 01 transforms the single-agent BigQuery prototype from Stage 1 (`google-adk-basics`) into a deterministic multi-stage reporting graph over `bigquery-public-data.thelook_ecommerce`:

| Stage 2 Requirement | Module 01 Lesson | Production Guarantee |
| :--- | :--- | :--- |
| Guaranteed SQL extract before summary | `l01_1_sequential_workflow` | Deterministic Python node executes bounded BigQuery SQL before LLM synthesis |
| Typed metadata across pipeline stages | `l01_2_data_passing_and_state` | Session state (`ctx.state`) replaces fragile string parsing across nodes |
| Low-latency multi-slice KPI gathering | `l01_3_parallel_fan_out_and_join` | Tuple fan-out (`max_concurrency=3`) + `JoinNode` + Pydantic `output_schema` |
| Zero-token anomaly severity triage | `l01_4_conditional_routing` | `Event(route=...)` + `RoutingMap` + `DEFAULT_ROUTE` safe fallback |
| Cost-bounded SQL self-correction | `l01_5_loops_and_self_correction` | BigQuery `dry_run=True` (\$0.00) critic with `output_key="current_sql"` loop cap |

## Common Pitfalls & Remediation

- **Importing a pluralized workflow module path:** Fails with `ModuleNotFoundError`. Always import from singular `google.adk.workflow`.
- **Using Python lists `[a, b]` for fan-out:** ADK `2.15` requires tuples `(a, b)` inside `edges=[...]` so the graph parser distinguishes static fan-out from edge sequences.
- **Reading `event.route` instead of `event.actions.route`:** `Event(route="critical")` writes to `event.actions.route`; reading `getattr(event, "route", None)` always returns `None`.
- **Omitting `output_key` on a cyclic refiner:** Without matching `output_key="current_sql"` on both drafter and refiner, the critic re-evaluates Draft 1 until the iteration cap triggers.

## Module Completion Checklist

- [ ] Executed `demo.py --offline` and `solution.py --offline` across `l01_1` through `l01_5` with zero errors and zero deprecation warnings.
- [ ] Completed `exercise.py` in each lesson and confirmed parity with `solution.py`.
- [ ] Verified `JoinNode` barrier dict keys (`l01_3`), `DEFAULT_ROUTE` fallback (`l01_4`), and 2-pass `revise -> approved` BigQuery dry-run refinement (`l01_5`).
- [ ] Proceeded to [Module 02: Dynamic and Resilient Graphs](../m02_dynamic_and_resilient_graphs/README.md).

## Official Documentation

- [ADK Graphs Overview](https://adk.dev/graphs/)
- [ADK Graph Data Handling](https://adk.dev/graphs/data-handling/)
- [ADK Graph Routes](https://adk.dev/graphs/routes/)
- [ADK Workflow Patterns](https://adk.dev/workflows/patterns/)
- [BigQuery Cost Optimization Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
