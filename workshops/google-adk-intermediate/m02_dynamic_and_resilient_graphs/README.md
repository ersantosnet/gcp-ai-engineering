# Module 02: Dynamic and Resilient Graphs (`m02_dynamic_and_resilient_graphs`)

> **Track:** Google ADK Intermediate (Stage 2 — TheLook Analyst Pipeline) | **Estimated time:** 2 h 00 min | **Lessons:** 4 (`l02_1`–`l02_4`) | **Google Cloud services:** Vertex AI, BigQuery

## Overview

Module 02 hardens your Module 01 `Workflow` graphs for production reliability in the **TheLook analyst Stage 2** pipeline. You move beyond fixed static edges to runtime dynamic scheduling (`ctx.run_node`) with bounded parallel workers, declarative node retries and tool self-reflection (`RetryConfig`, `NodeTimeoutError`, `ReflectAndRetryToolPlugin`), stateless mid-graph human checkpoints (`RequestInput` + `ResumabilityConfig`), and deterministic multi-branch regression testing.

Every lesson runs with zero `DeprecationWarning`s on ADK `2.15`, keeps `agent.py` strictly declarative (zero `try`/`except` blocks and zero offline branching), and verifies both happy-path and controlled Break-It failure modes deterministically under `--offline`.

## Module Progression

```mermaid
flowchart LR
    L1["l02_1<br/>ctx.run_node & Parallel Workers"] --> L2["l02_2<br/>RetryConfig, Timeout & Plugin"]
    L2 --> L3["l02_3<br/>RequestInput Pause & Resume"]
    L3 --> L4["l02_4<br/>Deterministic Workflow Tests"]
```

## Lesson Map

| Lesson | Concept Focus | Primary ADK `2.15` APIs | Live Smoke |
| :--- | :--- | :--- | :---: |
| [`l02_1_dynamic_nodes_and_parallel_workers`](l02_1_dynamic_nodes_and_parallel_workers/README.md) | Runtime category fan-out with concurrency cap | `await ctx.run_node(...)`, `@node(rerun_on_resume=True)`, `@node(parallel_worker=True, max_parallel_workers=2)` | Optional |
| [`l02_2_retries_timeouts_and_errors`](l02_2_retries_timeouts_and_errors/README.md) | Three-layer node, route, and tool resilience | `RetryConfig`, `timeout`, `NodeTimeoutError`, `App(plugins=[ReflectAndRetryToolPlugin(...)])` | Optional |
| [`l02_3_human_input_with_request_input`](l02_3_human_input_with_request_input/README.md) | Stateless mid-graph human approval checkpoint | `RequestInput`, `ResumabilityConfig(is_resumable=True)`, `adk_request_input` `FunctionResponse` | Optional |
| [`l02_4_testing_workflows`](l02_4_testing_workflows/README.md) | Multi-branch CI regression testing & conformance status | `InMemoryRunner`, `ScriptedLlm` (`turns_by_agent`), `evaluate_expectations` | Offline |

## Companion Reference Hubs

- **Deep-Dive Textbook Lecture:** [Lecture 02 — Dynamic, Resilient, and Human-Interruptible Graphs](../lectures/02_dynamic_resilient_and_human_interruptible_graphs.md)
- **Architecture Decision Record:** [Architecture 02 — Dynamic, Resilient, and Resumable Graph Topology](../architectures/02_dynamic_resilient_and_resumable_graph_topology.md)
- **Quick Reference Cheatsheets:**
  - [Cheatsheet 01 — Workflow Edges, Routes, and Node Types](../cheatsheets/01_workflow_edges_routes_and_node_types.md)
  - [Cheatsheet 04 — HITL, LRO Resume, and Event Tools](../cheatsheets/04_hitl_lro_resume_and_event_tools.md)
- **Instructor Slide Deck:** [Deck 01 — Workflow Graphs, Dynamic, and Resilient Execution](../slides/01_workflow_graphs_dynamic_and_resilient_execution_deck.md)

## Key ADK `2.15` Contracts Enforced in Module 02

1. **Mandatory `@node(rerun_on_resume=True)` for `ctx.run_node()`:** ADK `2.15`'s dynamic node scheduler rejects `await ctx.run_node(...)` from any node lacking `rerun_on_resume=True`. Always `await` directly instead of calling `asyncio.create_task()`.
2. **Exception Hierarchy (`NodeTimeoutError` vs. `NodeInterruptedError`):** `NodeTimeoutError` subclasses `Exception` (so `RetryConfig` can retry timed-out nodes), whereas `NodeInterruptedError` subclasses `BaseException` so normal `except Exception:` blocks never break human-in-the-loop pause/resume.
3. **Plugins Live on `App`, Never `Runner`:** Attach `ReflectAndRetryToolPlugin` to `App(name=..., root_agent=..., plugins=[...])`—passing `plugins=` directly to `Runner` emits a `DeprecationWarning` in ADK `2.15`.
4. **Two-Turn `RequestInput` Resume Protocol:** Capture `invocation_id` and `FunctionCall(name="adk_request_input", id=interrupt_id)` from Turn 1, then call `runner.run_async(..., invocation_id=paused_inv_id, new_message=...)` with matching `FunctionResponse(id=interrupt_id, name="adk_request_input", response={...})`.
5. **Deterministic CI Testing Decision:** Because `adk conformance record` is WIP and `adk conformance test --mode live` is unimplemented in ADK `2.15`, `InMemoryRunner` + `adk_lab.offline.ScriptedLlm` (`turns_by_agent`) + `adk_lab.fakes` is the primary CI regression harness alongside `adk conformance test --mode replay` for saved fixtures.

## TheLook Stage 2 Resilience Matrix

| Failure Mode in Production | Module 02 Defense | Verified Proof in Lesson |
| :--- | :--- | :--- |
| Unbounded dynamic category fan-out | `@node(parallel_worker=True, max_parallel_workers=2)` | `1 <= peak_parallel_workers <= 2` across 4 categories |
| Transient BigQuery 503 + bad tool alias | `RetryConfig` + `ReflectAndRetryToolPlugin` on `App` | `extract_attempts == 2` and `tool_attempts == 2` |
| High-cost backfill needing human sign-off | `RequestInput(response_schema=BackfillApproval)` | Pause Turn 1 -> resume Turn 2 approved & rejected paths |
| Silent routing regression on PRs | `turns_by_agent` + negative `evaluate_expectations` check | Wrong-route assertion returns `2` explicit failures |

## Quickstart Commands

```bash
# Run all Module 02 lessons deterministically offline (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_2_retries_timeouts_and_errors/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/demo.py --offline

# Inspect interactive graphs in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Common Pitfalls & Diagnostics

- **Calling `ctx.run_node()` without `rerun_on_resume=True`:** ADK `2.15`'s dynamic node scheduler immediately raises `ValueError` because resumable workflows must replay dynamic dispatch deterministically.
- **Swallowing `NodeInterruptedError` with `except BaseException:`:** Catching `BaseException` traps internal pause signals and breaks human-in-the-loop checkpoints; always catch `Exception` or explicit subclasses.
- **Attaching `ReflectAndRetryToolPlugin` to `Runner(plugins=[...])`:** Emits a `DeprecationWarning` in ADK `2.15`. Always attach plugins via `App(name=..., root_agent=..., plugins=[...])`.
- **Sharing one session across parameterized branch tests:** Session state persists across invocations; allocate a fresh `session_id` per test case to guarantee zero state bleed.
- **Hardcoding positional `turns` in multi-branch `offline_script.json`:** Prefer `turns_by_agent` keyed on explicit role markers so branch scheduling order never breaks CI assertions.

## Module Completion Checklist

- [ ] Executed `demo.py --offline` and `solution.py --offline` across `l02_1`–`l02_4` with zero errors and zero deprecation warnings.
- [ ] Verified `1 <= peak <= 2` bounded parallelism (`l02_1`), node + tool reflection retries (`l02_2`), Turn 1 pause -> Turn 2 resume (`l02_3`), and negative regression detection (`l02_4`).
- [ ] Completed all four `exercise.py` tasks and verified parity with `solution.py`.
- [ ] Proceeded to [Module 03: Multi-Agent Delegation](../m03_multi_agent_delegation/README.md).

## Resumability and Cost Guardrails

- **Bounded dynamic fan-out:** Always pass an explicit `max_parallel_workers` cap (`l02_1`) so runtime input growth never triggers Vertex AI 429 or BigQuery slot throttling.
- **Deterministic retry delays in CI:** Use small `initial_delay` values (`0.01–0.02s`) and `jitter=0.0` in tests (`l02_2`), then enable non-zero jitter in live deployments to avoid synchronized retry storms.
- **Resumable checkpoint scope:** Keep `RequestInput` payloads JSON-serializable (`l02_3`) so session backends such as Firestore or Cloud SQL can checkpoint and resume across process restarts.
- **Zero-network PR validation:** Keep all four Module 02 `offline_script.json` contracts active in CI (`l02_4`) while reserving live smoke execution for Vertex AI / BigQuery integration checks.

## Official Documentation

- [ADK Dynamic Workflow Nodes](https://adk.dev/graphs/dynamic/)
- [ADK Workflow Retry and Error Handling](https://adk.dev/graphs/retry/)
- [ADK Workflow Human Input](https://adk.dev/graphs/human-input/)
- [ADK Reflect and Retry Tool Plugin](https://adk.dev/integrations/reflect-and-retry/)
- [ADK Runtime Resume](https://adk.dev/runtime/resume/)
- [ADK Agent Evaluation Overview](https://adk.dev/evaluate/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
