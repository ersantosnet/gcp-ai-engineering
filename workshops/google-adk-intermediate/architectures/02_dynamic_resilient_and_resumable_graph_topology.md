# Architecture 02: Dynamic, Resilient, and Resumable Graphs (`m02_dynamic_and_resilient_graphs`)

Architecture Decision Record (ADR) for Module 02 (`l02_1`–`l02_4`), specifying runtime dynamic node dispatch (`ctx.run_node`), bounded parallel map workers (`max_parallel_workers`), dual-layer retry and timeout isolation, mid-graph human interruption (`RequestInput`), and deterministic CI testability.

- **Module covered:** `m02_dynamic_and_resilient_graphs/` (`l02_1`–`l02_4`)
- **Companion material:** [Lecture 02](../lectures/02_dynamic_resilient_and_human_interruptible_graphs.md) | [Cheatsheet 01](../cheatsheets/01_workflow_edges_routes_and_node_types.md) | [Cheatsheet 04](../cheatsheets/04_hitl_lro_resume_and_event_tools.md) | [Architectures Index](./README.md)

## 1. Context and Scope

Static tuple fan-out works only when branch cardinality is fixed at coding time. Production TheLook pipelines frequently discover the number of product categories, shards, or alert slices dynamically at runtime, experience transient HTTP `503` or `429` quota spikes, and require mid-graph operator approval before scanning large backfill partitions.

Module 02 addresses four production reliability problems:

1. **Variable-length fan-out without quota storms (`l02_1`):** Dispatch runtime lists via `await ctx.run_node(...)` into `@node(parallel_worker=True, max_parallel_workers=k)` so active concurrency stays strictly bounded.
2. **Layered transient-failure recovery (`l02_2`):** Separate infrastructure retries (`RetryConfig` + `timeout` on `@node`) from LLM argument self-correction (`ReflectAndRetryToolPlugin` on `App`) and graceful degradation routes.
3. **Checkpoint-and-resume mid-workflow (`l02_3`):** Suspend execution cleanly with typed `RequestInput` payloads inside `App(resumability_config=ResumabilityConfig(is_resumable=True))`.
4. **Regression-proof CI testing (`l02_4`):** Exercise every branch deterministically via `InMemoryRunner`, `ScriptedLlm` v2, and isolated session assertions.

## 2. System Topology

```mermaid
flowchart TB
    START_N["START Entry"] --> DISP["dispatch_category_fanout<br/>@node(rerun_on_resume=True)"]

    subgraph WORKERS["Dynamic Parallel Worker Pool (max_parallel_workers=2)"]
        W1["analyze_category_worker<br/>Item 1..N (item-level retry)"]
        SEM["ADK Concurrency Semaphore<br/>peak &lt;= max_parallel_workers"]
    end

    DISP -->|"await ctx.run_node(worker, categories)"| SEM
    SEM --> W1

    subgraph RESILIENCE["Dual-Layer Resilience (l02_2)"]
        NODE_R["@node(retry_config=RetryConfig, timeout=5.0)<br/>Retries Exception + NodeTimeoutError"]
        TOOL_P["App(plugins=[ReflectAndRetryToolPlugin])<br/>LLM self-corrects bad tool args"]
        DEG["degrade_to_cached_kpi<br/>route='error' fallback"]
    end

    W1 --> NODE_R
    NODE_R -->|"route='ok'"| TOOL_P
    NODE_R -->|"route='error'"| DEG

    subgraph PAUSE["Resumable Checkpoint (l02_3)"]
        REQ["request_budget_approval<br/>returns RequestInput(BackfillApproval)"]
        APP_R["ResumabilityConfig(is_resumable=True)<br/>Persists invocation_id"]
    end

    TOOL_P --> REQ
    REQ --> APP_R
    APP_R -->|"route='approved'"| EXEC["execute_approved_backfill"]
    APP_R -->|"route='rejected'"| ABORT["abort_rejected_backfill"]
```

## 3. Runtime Sequence (`RequestInput` Pause and Resume)

The sequence diagram traces the exact Turn 1 suspension and Turn 2 resumption contract in `l02_3_human_input_with_request_input`.

```mermaid
sequenceDiagram
    participant Client as Caller / demo.py
    participant Runner as InMemoryRunner(app)
    participant Node as request_budget_approval
    participant Exec as execute_approved_backfill

    Client->>Runner: Turn 1: run_async(prompt='Run 120 MB backfill')
    Runner->>Node: execute (@node rerun_on_resume=True)
    Note over Node: interrupt_id not in ctx.resume_inputs
    Node-->>Runner: return RequestInput(id='thelook_backfill_budget_gate', schema=BackfillApproval)
    Runner-->>Client: Event(FunctionCall name='adk_request_input', id='thelook_backfill_budget_gate')
    Note over Client: Capture paused_invocation_id while backfill remains unexecuted
    Client->>Runner: Turn 2: run_async(invocation_id=paused_id, FunctionResponse approved=True, max_mb=150)
    Runner->>Node: re-execute node with ctx.resume_inputs populated
    Node-->>Runner: Event(route='approved', state={'backfill_approved': True, 'approved_max_mb': 150})
    Runner->>Exec: follow route='approved'
    Exec-->>Client: final Event(state={'backfill_status': 'executed'})
```

## 4. Control-Plane, Data-Plane, and IAM Mapping

| Layer | Component | Responsibility | Operational Constraint |
| :--- | :--- | :--- | :--- |
| **Control Plane** | `_DynamicNodeScheduler` (`ctx.run_node`) | Schedules child nodes dynamically and tracks sub-branch checkpoints | Parent node MUST declare `@node(rerun_on_resume=True)` or ADK raises `ValueError` |
| **Control Plane** | `_ParallelWorker` (`parallel_worker=True`) | Maps list input across sub-branches capped at `max_parallel_workers`, preserving input order | Delegates item retries to the item node so one retry does not cancel sibling workers |
| **Control Plane** | `ResumabilityConfig` & `RequestInput` | Serializes graph checkpoint state and validates human reply against Pydantic `response_schema` | Never wrap `ctx.run_node()` in `except BaseException:` because `NodeInterruptedError` subclasses `BaseException` |
| **Control Plane** | `ReflectAndRetryToolPlugin` on `App` | Catches tool exceptions and instructs the LLM to repair malformed arguments | Attach ONLY to `App(plugins=[...])`, never deprecated `Runner(plugins=...)` |
| **Data Plane** | Vertex AI Gemini + BigQuery | Executes bounded category revenue slices and resilient analyst synthesis | `roles/aiplatform.user`, `roles/bigquery.jobUser`; `maximum_bytes_billed=100_000_000` |

## 5. Architectural Trade-Offs and Anti-Patterns

| Decision | Chosen Pattern (ADK `2.15.0`) | Rejected Anti-Pattern | Rationale |
| :--- | :--- | :--- | :--- |
| **Dynamic scheduling** | `await ctx.run_node(worker, node_input=items)` inside `@node(rerun_on_resume=True)` | Spawning raw `asyncio.create_task()` inside a node | Raw asyncio tasks bypass ADK event streaming, state isolation, cancellation, and checkpoint resumption. |
| **Exception catching** | Catch specific `Exception` subclasses; let `NodeInterruptedError` propagate | Bare `except BaseException:` around dynamic child calls | `NodeInterruptedError` subclasses `BaseException` intentionally so ordinary `except Exception:` blocks never break HITL pause/resume. |
| **Timeout recovery** | Configure `timeout` together with `RetryConfig` (`NodeTimeoutError` subclasses `Exception`) | Writing manual `asyncio.wait_for` retry loops in `agent.py` | Declarative `RetryConfig` keeps `agent.py` under the 60-line budget with zero `try/except` boilerplate and supports jittered backoff. |
| **Offline regression CI** | `InMemoryRunner` + `ScriptedLlm` v2 (`turns_by_agent`) + `adk_lab.fakes` | Relying solely on `adk conformance` live recording | Phase 0 N02 spike verified `adk conformance record` is WIP and `--mode live` is unimplemented in ADK `2.15.0`; `ScriptedLlm` v2 provides full deterministic branch coverage today. |

## 6. Verification and Break-It Contract

1. **`l02_1`:** Concurrency meter asserts `1 <= peak_parallel_workers <= 2` across 4 categories with `max_parallel_workers=2`. Stage 5 confirms `ctx.run_node` without `rerun_on_resume=True` raises `ValueError` and setting `max_parallel_workers` without `parallel_worker=True` raises `WorkflowConfigurationError`.
2. **`l02_2`:** Verifies node retry recovers on attempt 2 (`extract_attempts == 2`) and `ReflectAndRetryToolPlugin` repairs an invalid category alias on tool attempt 2 (`0` deprecation warnings). Stage 5 proves `NodeTimeoutError` fires on a slow node (`issubclass(NodeTimeoutError, Exception) is True`) and `"corrupt"` input routes to `degrade_to_cached_kpi`.
3. **`l02_3`:** Verifies Turn 1 emits `adk_request_input` without mutating `backfill_status`, Turn 2 approval completes `"executed"`, and Stage 5 rejection routes `"cancelled"`.
4. **`l02_4`:** Verifies both `"alert"` and `DEFAULT_ROUTE` branches in isolated sessions and proves `evaluate_expectations` catches intentionally wrong route assertions.

## 7. Retry Budget Sizing, Failure Isolation, and Conformance (N02) Boundary

Sizing `max_parallel_workers` and `RetryConfig` together prevents cascading retry storms under Vertex AI and BigQuery quota pressure:

| Parameter | Reference Production Setting | Mathematical Bound / Rationale |
| :--- | :--- | :--- |
| `max_parallel_workers` | `2`–`4` per worker pool | Keeps peak in-flight calls well below a `90 QPM` per-project burst quota (`k=16` degrades net throughput due to HTTP `429` throttling). |
| `RetryConfig(initial_delay=1.0, backoff_factor=2.0, max_delay=60.0, max_attempts=5)` | `31 s` cumulative deterministic backoff (`1 + 2 + 4 + 8 + 16`) | Bounded tail latency while absorbing transient HTTP `503` backend spikes; add `jitter=1.0` in production to avoid synchronized retry waves. |
| `timeout` on `@node` | `5.0 s`–`30.0 s` per attempt | Prevents hung downstream sockets from pinning semaphore slots indefinitely; raises `NodeTimeoutError` (`Exception`), which `RetryConfig` can retry cleanly. |
| `ReflectAndRetryToolPlugin(max_retries=2)` | `<= 2` tool-argument self-corrections | Bounds model reflection turns so malformed arguments fail fast instead of draining `RunConfig(max_llm_calls=12)`. |
| **ADK Conformance (N02)** | Conceptual replay coverage in `l02_4`; pytest + `ScriptedLlm` v2 as primary CI gate | `adk conformance test --mode replay` is useful for replaying static fixture recordings, while `ScriptedLlm` v2 + `adk_lab.fakes` execute full live-equivalent assertions deterministically in CI. |

### Observability Signals to Monitor in Production

- **Worker saturation:** Track `peak_parallel_workers` vs. configured `max_parallel_workers` and HTTP `429` counts across parallel map runs.
- **Retry exhaustion:** Alert whenever `extract_attempts == max_attempts` or the `"error"` degradation branch (`degrade_to_cached_kpi`) fires above baseline rate.
- **Pending interrupts:** Monitor unresumed `adk_request_input` invocations (`paused_invocation_id`) with an SLA expiration window so stale approval checkpoints do not accumulate indefinitely in persistent session storage.

### Exception-Boundary Contract and Offline Verification Commands

| Exception Class | Inheritance | Retryable by `RetryConfig`? | Handling Rule in Module 02 |
| :--- | :--- | :---: | :--- |
| `NodeTimeoutError` | `Exception` | **Yes** | Configured per attempt via `@node(timeout=5.0, retry_config=RetryConfig(...))`; escalates to fallback route after retries exhaust |
| `NodeInterruptedError` | **`BaseException`** | **No** | Propagates upward out of `ctx.run_node()` to trigger HITL pause cleanly; never catch `BaseException` in node code |
| `WorkflowConfigurationError` | `Exception` | No (construction time) | Fails fast on `max_parallel_workers < 1`, missing `parallel_worker=True`, or explicit `nodes=` |
| `ValueError` (`ctx.run_node`) | `Exception` | No (programming error) | Raised immediately if a node calling `ctx.run_node()` omits `@node(rerun_on_resume=True)` |

```bash
# Execute all four Module 02 resilience and resume lessons deterministically offline
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_2_retries_timeouts_and_errors/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/demo.py --offline
```

## Official Documentation

- [Dynamic Graph Execution](https://adk.dev/graphs/dynamic/)
- [Graph Retries and Error Handling](https://adk.dev/graphs/retry/)
- [Graph Human Input (`RequestInput`)](https://adk.dev/graphs/human-input/)
- [Reflect and Retry Tool Plugin](https://adk.dev/integrations/reflect-and-retry/)
- [Runtime Invocation Resume](https://adk.dev/runtime/resume/)
- [ADK Agent Evaluation Overview](https://adk.dev/evaluate/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
