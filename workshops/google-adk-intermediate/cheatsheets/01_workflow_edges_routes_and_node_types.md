# Cheatsheet 01: Workflow Edges, Routes, and Node Types (ADK `2.15.0`)

Fast syntax reference for `google.adk.workflow` graph construction, routing, dynamic `ctx.run_node()` scheduling, bounded parallel workers, retries, and exception boundaries in Modules M01 and M02.

- **Companion material:** [Lecture 01](../lectures/01_workflow_graphs_and_stateful_dag_execution.md) | [Lecture 02](../lectures/02_dynamic_resilient_and_human_interruptible_graphs.md) | [Architecture 01](../architectures/01_workflow_graphs_and_state_flow_topology.md) | [Cheatsheets Index](./README.md)

## Canonical ADK `2.15.0` Imports

The public workflow module is singular (`google.adk.workflow`) and exports eleven symbols in `__all__`. Never import a plural `workflows` package or look for a non-existent `END` sentinel.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event, RequestInput
from google.adk.plugins import ReflectAndRetryToolPlugin
from google.adk.workflow import (
    BaseNode,
    DEFAULT_ROUTE,
    Edge,
    FunctionNode,
    JoinNode,
    Node,
    NodeTimeoutError,
    RetryConfig,
    START,
    Workflow,
    node,
)
```

## Five Common Legacy API Errors Fixed in ADK `2.15.0`

| # | Broken Pattern Seen in Legacy Notes | Why It Fails in ADK `2.15.0` | Verified ADK `2.15.0` Replacement |
| :-: | :--- | :--- | :--- |
| **1** | Importing a pluralized workflow module path (`...workflows`) | Raises `ModuleNotFoundError` because the package name is singular. | Import exclusively from `google.adk.workflow`. |
| **2** | Terminating edges with `(node_b, END)` | `END` does not exist; `Workflow` also requires `name: str`. | Omit `END`; `Graph.validate_graph()` infers terminal nodes from zero outgoing edges. Start chains from `START` (or `"START"`). |
| **3** | Passing a worker kwarg to `Edge(...)`, importing private `ParallelWorker`, or list fan-out `("START", [a, b])` | `Edge` sets `extra="forbid"` (`from_node`, `to_node`, `route` only). `ChainElement` rejects Python `list` fan-out. | Use a **tuple** `(START, (a, b), join_node)` for static fan-out; use `@node(parallel_worker=True, max_parallel_workers=4)` for dynamic map fan-out. |
| **4** | Conditional 3-tuple `(critic, refine, should_continue)` | The graph parser treats 3-tuples as sequential chains (`a -> b -> c`), not predicate guards. | Use a `RoutingMap` dict `(critic, {"revise": refine, DEFAULT_ROUTE: publish})` or `Edge(from_node=critic, to_node=refine, route="revise")` with upstream `Event(route="revise")`. |
| **5** | Putting `Workflow` in `LlmAgent(sub_agents=[wf])` or wrapping in `AgentTool(wf)` | `Workflow` subclasses `BaseNode`, not `BaseAgent`, failing Pydantic validation in `sub_agents`; `AgentTool` expects `BaseAgent`. | Pass the workflow directly in `LlmAgent(tools=[wf])` so ADK auto-wraps it in `NodeTool`; reserve `AgentTool(agent=spec, include_plugins=False)` for `BaseAgent`s. |

## Edge Declaration Grammar

Every node name must be a valid Python identifier (`lambda` functions fail validation). Never pass explicit `nodes=` to `Graph(...)` because nodes are inferred solely from `edges`.

| Topology | Verified Edge Syntax | Key Runtime Rule |
| :--- | :--- | :--- |
| **Sequential chain** | `edges=[(START, extract_kpis, narrate_brief)]` | Executes strictly left to right; `narrate_brief` is inferred as terminal. |
| **Static fan-out + fan-in** | `edges=[(START, (rev_branch, ret_branch, chan_branch), join_node, synth_agent)]` | Fan-out element MUST be a `tuple`, never a `list`. Set `Workflow(max_concurrency=3)` to bound branches. |
| **Conditional `RoutingMap`** | `edges=[(START, router), (router, {"critical": pager, "warning": digest, DEFAULT_ROUTE: steady})]` | Upstream node emits `Event(route="critical")`; unmapped routes fall through to `DEFAULT_ROUTE` (`"__DEFAULT__"`). |
| **Explicit `Edge` object** | `Edge(from_node=critic, to_node=refiner, route="revise")` | `route` accepts `bool \| int \| str \| list[RouteValue] \| None`. Never combine `DEFAULT_ROUTE` in a list with another route. |
| **Cyclic refinement loop** | `edges=[(START, draft, critic), (critic, {"revise": refiner, "approved": publish}), (refiner, critic)]` | Bound iterations in `ctx.state` (`max_attempts = 3`) and set `output_key` on `refiner` to overwrite the draft. |

## Inspecting Emitted Routes Safely

`Event(route="revise", ...)` is a constructor convenience parameter that populates `event.actions.route`. `Event` has no top-level `.route` attribute.

```python
routes = [
    ev.actions.route
    for ev in events
    if getattr(ev, "actions", None) and ev.actions.route is not None
]
```

## `@node` Decorator, Dynamic Scheduling, and Bounded Parallel Workers

| Option on `@node(...)` | Type / Default | Operational Purpose |
| :--- | :--- | :--- |
| `name` | `str \| None` (default: function name) | Overrides node identifier; must be a valid Python identifier. |
| `parameter_binding` | `Literal["state", "node_input"] = "state"` | Controls whether function arguments bind from `ctx.state` keys or edge `node_input`. |
| `rerun_on_resume` | `bool \| None` | **Mandatory `True`** on any node calling `await ctx.run_node(...)` or returning `RequestInput`. |
| `parallel_worker` | `bool = False` | Wraps node to map over a `list` `node_input` concurrently, returning results in input order. |
| `max_parallel_workers` | `int \| None` (`>= 1`) | Caps concurrent in-flight worker executions to protect Vertex AI and BigQuery quotas. |
| `retry_config` | `RetryConfig \| None` | Enables exponential backoff retries on node failure (item-level retries for parallel workers). |
| `timeout` | `float \| None` | Per-attempt execution timeout in seconds; raises `NodeTimeoutError` on expiry. |

```python
@node(
    parallel_worker=True,
    max_parallel_workers=4,
    retry_config=RetryConfig(max_attempts=3, initial_delay=0.5, backoff_factor=2.0, jitter=0.5),
    timeout=15.0,
)
async def analyze_category_worker(node_input: str) -> dict[str, object]:
    return {"category": node_input, "status": "ok"}


@node(rerun_on_resume=True)
async def dispatch_category_fanout(node_input: str, ctx: Context) -> Event:
    categories = ["Outerwear & Coats", "Jeans", "Sweaters", "Accessories"]
    results = await ctx.run_node(analyze_category_worker, node_input=categories)
    return Event(output=results, state={"category_results": results})
```

## `RetryConfig` Fields and Exception Hierarchy Trap

| Class / Field | Base / Default | Critical Behavior |
| :--- | :--- | :--- |
| `RetryConfig.max_attempts` | `int` (runtime default `5`; `0` or `1` = no retry) | Total attempts including the initial run. |
| `RetryConfig.initial_delay` / `max_delay` | `1.0` / `60.0` seconds | Delay on attempt `k` is capped at `min(initial_delay * backoff_factor**k, max_delay)`. |
| `RetryConfig.backoff_factor` / `jitter` | `2.0` / `1.0` (`0.0` = deterministic) | Set `jitter=0.0` in deterministic unit tests; keep positive jitter in production. |
| `RetryConfig.exceptions` | `list[type[Exception] \| str] \| None` | Restricts retries to transient errors (for example `[ConnectionError, NodeTimeoutError]`). |
| `NodeTimeoutError` | Subclasses **`Exception`** | Intentionally retryable by `RetryConfig` because it inherits from `Exception`. |
| `NodeInterruptedError` | Subclasses **`BaseException`** | Raised internally during `ctx.run_node()` HITL suspension. **Never write `except BaseException:`** or pause/resume breaks. |

## Tool-Level vs. Node-Level Retries

Attach `ReflectAndRetryToolPlugin` to `App(plugins=[...])` (never deprecated `Runner(plugins=...)`) so malformed LLM tool arguments trigger model self-reflection, while `RetryConfig` on `@node` handles transient infrastructure failures such as HTTP `503` backend blips.

```python
from google.adk.apps import App

app = App(
    name="thelook_resilient_kpi_app",
    root_agent=root_agent,
    plugins=[ReflectAndRetryToolPlugin(max_retries=2, throw_exception_if_retry_exceeded=False)],
)
```

## Graph Validation Quick Checklist (`Graph.validate_graph`)

Before launching `demo.py` or `adk web`, check these six static invariants that `google.adk.workflow._graph.Graph.validate_graph()` enforces at construction time:

| Invariant | Verified Behavior in ADK `2.15.0` |
| :--- | :--- |
| **No explicit `nodes=` kwarg** | Passing `Graph(nodes=[...], edges=[...])` raises `WorkflowConfigurationError`; declare `edges` only. |
| **Identifier node names** | Every function, agent, or sub-workflow node name must satisfy `str.isidentifier()`; lambdas fail immediately. |
| **`START` reachability** | Every execution entry chain begins at `START` (or `"START"`). Terminal nodes are inferred from zero outgoing edges. |
| **No `max_parallel_workers` on `START` or `< 1`** | Raises `WorkflowConfigurationError` if `max_parallel_workers < 1` or set without `parallel_worker=True`. |
| **No `DEFAULT_ROUTE` mixed in a list** | `Edge(..., route=[DEFAULT_ROUTE, "warning"])` raises `GraphValidationError`; isolate `DEFAULT_ROUTE` on its own edge. |
| **Warning-free Vertex AI environment** | Set both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, plus `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`. |

## Official Documentation

- [ADK Workflow Graphs Overview](https://adk.dev/graphs/)
- [Graph Routing and Branching](https://adk.dev/graphs/routes/)
- [Dynamic Graph Execution](https://adk.dev/graphs/dynamic/)
- [Graph Retries and Error Handling](https://adk.dev/graphs/retry/)
- [Reflect and Retry Tool Plugin](https://adk.dev/integrations/reflect-and-retry/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
