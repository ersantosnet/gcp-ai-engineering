# Lecture 02: Dynamic, Resilient, and Human-Interruptible Graphs

- **Module Alignment:** `m02_dynamic_and_resilient_graphs/`
- **Lessons Covered:** `l02_1_dynamic_nodes_and_parallel_workers`, `l02_2_retries_timeouts_and_errors`, `l02_3_human_input_with_request_input`, `l02_4_testing_workflows`
- **Google Cloud Services:** Vertex AI (`gemini-3.8-flash`), BigQuery (`bigquery-public-data.thelook_ecommerce`)
- **Companion Navigation:** [Workshop Home](../README.md) | [Architecture 02](../architectures/02_dynamic_resilient_and_resumable_graph_topology.md) | [Cheatsheet 01](../cheatsheets/01_workflow_edges_routes_and_node_types.md) | [Cheatsheet 04](../cheatsheets/04_hitl_lro_resume_and_event_tools.md) | [Deck 01](../slides/01_workflow_graphs_dynamic_and_resilient_execution_deck.md)

## 1. Engineering Problem & Production Stakes

Static tuple fan-out from Module 01 breaks down the moment a production pipeline meets real-world variability. In Stage 2 of the **TheLook analyst** scenario, four operational realities force engineers beyond fixed graphs:

1. **Runtime-determined worklists (`l02_1`):** An analyst asks for category-level anomalies across whichever product categories moved more than `10%` overnight — sometimes `2` categories, sometimes `24`. Hardcoding static branches fails, while launching `24` unbounded coroutines simultaneously slams Vertex AI and BigQuery per-minute quotas (`HTTP 429`), lowering net throughput below a controlled `4`-worker pool.
2. **Heterogeneous transient failures (`l02_2`):** Two completely different errors hit production agents every day: infrastructure faults (a BigQuery `503` backend reset or slow socket timing out after `5.0 s`) and semantic LLM errors (the model passes `"coats"` instead of the canonical `"Outerwear & Coats"` category name). Blindly retrying an LLM argument mistake with exponential backoff wastes seconds without changing the argument, whereas letting a transient `503` crash an entire workflow loses prior progress.
3. **Mid-graph operator checkpoints (`l02_3`):** Halfway through a workflow, a node computes that a historical backfill requires scanning `120 MB` of `order_items`. Production governance requires pausing the graph cleanly, presenting a typed approval schema (`BackfillApproval`) to an on-call lead, and resuming the exact interrupted node hours later without re-running completed upstream stages.
4. **Silent regression drift in CI (`l02_4`):** Multi-branch workflows develop subtle routing regressions whenever prompts, thresholds, or state keys change. Testing against live Gemini in every pull request is slow, non-deterministic, and billable; skipping tests lets broken routes reach production.

Module 02 solves all four challenges using ADK `2.15.0`'s dynamic node scheduler (`ctx.run_node`), bounded parallel map workers (`@node(parallel_worker=True, max_parallel_workers=k)`), dual-layer retries (`RetryConfig` + `ReflectAndRetryToolPlugin`), resumable mid-graph interrupts (`RequestInput`), and deterministic offline test harnesses.

## 2. Core Mental Model & First Principles

To reason cleanly about Module 02, separate **scheduling**, **fault recovery**, and **suspension** into three explicit mechanisms inside the ADK `2.15.0` runtime:

### Principle 1: Cooperative Dynamic Scheduling (`ctx.run_node`)

When a Python node needs to execute another node dynamically at runtime, it must never spawn raw `asyncio.create_task()` coroutines. Raw tasks bypass ADK's event stream, session state isolation, cooperative cancellation, and checkpoint persistence. Instead, the orchestrator node awaits `await ctx.run_node(child_node, node_input=...)`. Because ADK replays the parent node upon resume after a child interrupt, ADK `2.15.0` enforces a strict invariant: **any node that calls `ctx.run_node()` MUST declare `@node(rerun_on_resume=True)`**.

When mapping over a dynamic list of items, `@node(parallel_worker=True, max_parallel_workers=k)` wraps the target node in an internal semaphore-bounded worker pool that dispatches each item via `ctx.run_node(..., use_sub_branch=True)`, caps peak concurrent tasks at `k`, preserves input ordering in the returned list, and isolates retries to the single failed item rather than cancelling healthy sibling workers.

### Principle 2: Two Distinct Retry Loops Plus Deterministic Fallback

Resilient graphs separate three error scopes:

- **Node infrastructure loop (`RetryConfig` + `timeout`):** Re-executes the identical Python or LLM node with exponential backoff and jitter when transient exceptions or `NodeTimeoutError` occur.
- **Tool reflection loop (`ReflectAndRetryToolPlugin` on `App`):** Catches exceptions raised inside a tool (`ValueError("Invalid category alias...")`), feeds structured reflection guidance back into the LLM, and lets the model repair its arguments on the next turn.
- **Business-level fallback edge (`Event(route="error")`):** Routes unrecoverable or corrupt inputs deterministically to a degraded handler (`degrade_to_cached_kpi`) without cluttering `agent.py` with ad-hoc `try`/`except` blocks.

### Principle 3: Cooperative Interruption via `BaseException` (`RequestInput`)

When a `@node(rerun_on_resume=True)` checkpoint node finds that its `interrupt_id` is absent from `ctx.resume_inputs`, it returns `RequestInput(interrupt_id=..., message=..., payload=..., response_schema=...)`. Inside a resumable `App(resumability_config=ResumabilityConfig(is_resumable=True))`, ADK persists the checkpoint, raises `NodeInterruptedError(BaseException)` internally to unwind dynamic `ctx.run_node()` frames cleanly without being swallowed by ordinary `except Exception:` handlers, and emits `FunctionCall(name="adk_request_input", id=interrupt_id)`. On Turn 2, the client passes `invocation_id=paused_invocation_id` and `FunctionResponse(id=interrupt_id, name="adk_request_input", response={...})`; ADK populates `ctx.resume_inputs[interrupt_id]`, re-enters the checkpoint node, and resumes downstream execution.

## 3. Intuition & One Worked Example

Sizing `max_parallel_workers` and `RetryConfig` together prevents quota collapse and runaway tail latency.

### Operational Math: Bounded Throughput and Cumulative Backoff

Let $Q_{\text{cap}}$ be the sustainable downstream quota in requests per minute (for example, `90 QPM` shared across Vertex AI and BigQuery slots) and $\bar{t}$ the average per-item service time in seconds. Little's Law gives the saturation concurrency $k^*$:

$$k^* = \frac{Q_{\text{cap}}}{60} \cdot \bar{t}$$

With $Q_{\text{cap}} = 90\text{ QPM}$ (`1.5` items/s) and $\bar{t} = 2.6\text{ s}$ per category slice, $k^* \approx 3.9 \approx 4$ workers. Setting `max_parallel_workers = 4` achieves `84` categories/min with zero HTTP `429` rejections, whereas setting `k = 16` triggers repeated `429` throttling and backoff, cutting effective throughput down to `62` categories/min.

For node-level exponential backoff under `RetryConfig(initial_delay=d_0, backoff_factor=b, max_delay=d_{\max}, max_attempts=n)` with deterministic `jitter = 0.0`, total worst-case wait time across $n$ delays is:

$$W_{\text{total}} = \sum_{j=0}^{n-1} \min\left(d_0 \cdot b^j, d_{\max}\right)$$

```python
d0, b, dmax, n = 1.0, 2.0, 60.0, 5
delays = [min(d0 * (b ** j), dmax) for j in range(n)]  # [1.0, 2.0, 4.0, 8.0, 16.0]
total_wait_s = sum(delays)  # 31.0 seconds cumulative backoff budget
max_wall_s = total_wait_s + n * 5.0  # 56.0 s worst-case with 5.0 s per-attempt timeout
print(f"delays={delays}, total_wait={total_wait_s}s, worst_case={max_wall_s}s")
```

### Concrete TheLook Worked Example Table

The table below compares worker concurrency settings (`l02_1`) and retry-delay budgets (`l02_2`) on a 16-category TheLook nightly sweep:

| `max_parallel_workers` (`k`) | Observed Peak In-Flight | Effective Throughput (Cat/min) | HTTP `429` Throttle Rate | Operational Verdict |
| :---: | :---: | :---: | :---: | :--- |
| `1` | `1` | `28` | `0%` | Under-utilized; misses morning SLA window |
| `2` | `2` | `54` | `0%` | Safe conservative setting used in `l02_1` demo verification |
| **`4`** | **`4`** | **`84`** | **`0%`** | **Optimal sweet spot below `90 QPM` ceiling** |
| `8` | `8` | `90` | `8%` | At quota edge; tail jitter rises during peak traffic |
| `16` | `16` | `62` | `39%` | Quota thrashing; lower net throughput than `k = 4` |

Notice how combining `max_parallel_workers=4`, `timeout=5.0`, and `RetryConfig(max_attempts=3, initial_delay=1.0, backoff_factor=2.0, jitter=1.0)` bounds both peak QPM and worst-case single-item latency (`<= 22 s`) while protecting sibling categories via item-level retry delegation.

For deeper foundations on agent evaluation trajectories and human-in-the-loop permission boundaries, review [`../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) and [`../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb`](../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb).

## 4. ADK `2.15.0` Internals & Source Contract

Every signature and internal behavior below was verified directly against `google-adk==2.15.0` (`google/adk/workflow/_dynamic_node_scheduler.py`, `_parallel_worker.py`, `_retry_config.py`, `_errors.py`, `_node_runner.py`, and `google/adk/plugins/`).

### Dynamic Execution and Parallel Workers

- **`Context.run_node` signature (`agents/context.py`):**
  `await ctx.run_node(node, node_input=None, *, use_as_output=False, run_id=None, use_sub_branch=False, override_branch=None, override_isolation_scope=None, raise_on_wait=False) -> Any`.
- **`rerun_on_resume=True` invariant (`_dynamic_node_scheduler.py:786`):** Calling `ctx.run_node(...)` from a node without `@node(rerun_on_resume=True)` raises `ValueError` immediately at runtime.
- **Parallel worker validation (`_node.py`, `_parallel_worker.py`):**
  - `@node(parallel_worker=True, max_parallel_workers=k)` wraps the function/agent in private `_ParallelWorker` (`ParallelWorker` is NOT a public export!).
  - Setting `max_parallel_workers` without `parallel_worker=True`, setting `max_parallel_workers < 1`, or setting it on `START` raises `WorkflowConfigurationError`.
  - `_node_runner.py:195` (`_delegates_item_retry`) delegates retries to individual item executions so one flaky item retries independently without cancelling sibling branches.

### `RetryConfig` and the Exception Hierarchy Trap (`_retry_config.py`, `_errors.py`)

| Symbol | Exact Base Class / Fields | Critical Behavioral Contract |
| :--- | :--- | :--- |
| `RetryConfig` | `max_attempts` (runtime default `5`; `0` or `1` disables retry), `initial_delay=1.0`, `max_delay=60.0`, `backoff_factor=2.0`, `jitter=1.0` (`0.0` disables randomness), `exceptions: list[type[Exception] \| str] \| None` | When `exceptions=None`, retries all `Exception` subclasses. Pass explicit classes such as `[ConnectionError, NodeTimeoutError]` to avoid retrying deterministic `ValueError` bugs. |
| `NodeTimeoutError` | Subclasses **`Exception`** | Intentionally a regular `Exception` so `RetryConfig` retries timed-out attempts automatically when both `timeout` and `retry_config` are set on `@node`. |
| `NodeInterruptedError` | Subclasses **`BaseException`** | Raised internally during `ctx.run_node()` when a dynamic child triggers a HITL interrupt. **Never catch `BaseException`** in workflow nodes or pause/resume breaks silently. |

### `ReflectAndRetryToolPlugin` and Zero-Deprecation Attachment

- **Import path:** `from google.adk.plugins import ReflectAndRetryToolPlugin`
- **Constructor:** `ReflectAndRetryToolPlugin(name='reflect_retry_tool_plugin', max_retries=3, throw_exception_if_retry_exceeded=True, tracking_scope=TrackingScope.INVOCATION, *, reflection_guidance=None, retry_exceeded_guidance=None)`.
- **Mandatory attachment point:** Pass `plugins=[ReflectAndRetryToolPlugin(...)]` ONLY to `App(name=..., root_agent=..., plugins=[...])`. Passing `plugins=` to `Runner(...)` is deprecated in ADK `2.15.0` and fails zero-deprecation CI gates.

### `RequestInput` and Resumable Invocation Contract

- **Import paths:** `from google.adk.events import RequestInput` and `from google.adk.apps import App, ResumabilityConfig`.
- **`RequestInput` fields:** `interrupt_id: str`, `payload: Any = None`, `message: str | None = None`, `response_schema: type[BaseModel] | None = None`.
- **Two-turn wire protocol:** Turn 1 emits `FunctionCall(name="adk_request_input", id=interrupt_id)` and preserves `event.invocation_id`. Turn 2 calls `runner.run_async(..., invocation_id=paused_invocation_id, new_message=Content(role="user", parts=[Part(function_response=FunctionResponse(id=interrupt_id, name="adk_request_input", response={...}))]))`.

### Phase 0 N02 Conformance Decision (`l02_4`)

During the Phase 0 ADK `2.15.0` CLI spike, `adk conformance` was evaluated for workflow regression testing. While `adk conformance test --mode replay` replays static recorded interaction fixtures cleanly, `adk conformance record` remains work-in-progress and `--mode live` is unimplemented in ADK `2.15.0`. Accordingly, Module 02 (`l02_4_testing_workflows`) teaches `adk conformance test --mode replay` conceptually while standardizing on **`pytest` + `InMemoryRunner` + `adk_lab.offline.ScriptedLlm` v2 + `adk_lab.fakes`** as the authoritative CI regression suite.

## 5. Google Cloud Reference Architecture & Dataflow

The architecture diagram below connects dynamic parallel category execution, dual-layer retries, mid-graph `RequestInput` checkpoints, and Google Cloud APIs.

```mermaid
flowchart TB
    START_N["START Prompt"] --> DISP["dispatch_category_fanout<br/>@node(rerun_on_resume=True)"]
    DISP -->|"await ctx.run_node(worker, categories)"| POOL["Bounded Worker Pool<br/>@node(parallel_worker=True, max_parallel_workers=4)"]

    subgraph RETRY_LAYER["Fault Isolation (l02_2)"]
        POOL -->|"item-level RetryConfig + timeout"| BQ["BigQuery Category Slices<br/>maximum_bytes_billed=100 MB"]
        BQ -->|"route='ok'"| ANALYST["resilient_analyst (LlmAgent)<br/>App(plugins=[ReflectAndRetryToolPlugin])"]
        BQ -->|"route='error'"| DEG["degrade_to_cached_kpi<br/>Graceful Fallback"]
    end

    subgraph RESUME_LAYER["Mid-Graph Human Gate (l02_3)"]
        ANALYST --> GATE["request_budget_approval<br/>returns RequestInput(BackfillApproval)"]
        GATE -->|"Turn 1: adk_request_input"| OP["On-Call Operator"]
        OP -->|"Turn 2: FunctionResponse"| GATE
        GATE -->|"route='approved'"| EXEC["execute_approved_backfill"]
        GATE -->|"route='rejected'"| ABORT["abort_rejected_backfill"]
    end

    ANALYST --> VAI["Vertex AI Gemini<br/>gemini-3.8-flash"]
```

### Empirical Performance and Backoff Visualization

The dual-panel chart below (`assets/generate_charts.py`) illustrates throughput saturation vs. `max_parallel_workers` under a `90 QPM` ceiling (left) and deterministic vs. jittered `RetryConfig` backoff curves (right):

![Module 02 Bounded Dynamic Parallel Workers and RetryConfig Backoff](../assets/02_dynamic_parallel_workers_and_retry_backoff.png)

### Infrastructure and Operational Constraints (`infra/main.tf`)

- **Shared keyless runtime:** Runs under `adk-intermediate-rt` (`roles/aiplatform.user`, `roles/bigquery.jobUser`) with `RunConfig(max_llm_calls=12)` capping reflection retries.
- **Persistent checkpoint note:** Local `demo.py` uses `InMemoryRunner(app=app)` for deterministic two-turn verification; production services swap in `DatabaseSessionService` or Vertex AI Sessions so Turn 2 can resume across container restarts.

## 6. Annotated Production Code Walkthrough

### Snippet A: Bounded Dynamic Parallel Map Worker (`l02_1`)

```python
import asyncio
from typing import Any

from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import RetryConfig, START, Workflow, node

_CONCURRENCY = {"active": 0, "peak": 0}


@node(
    parallel_worker=True,
    max_parallel_workers=2,
    retry_config=RetryConfig(max_attempts=3, initial_delay=0.02, backoff_factor=1.5, jitter=0.0),
    timeout=5.0,
)
async def analyze_category_worker(node_input: str) -> dict[str, Any]:
    """Bounded worker measuring true peak concurrency while querying BigQuery."""
    _CONCURRENCY["active"] += 1
    _CONCURRENCY["peak"] = max(_CONCURRENCY["peak"], _CONCURRENCY["active"])
    await asyncio.sleep(0.02)  # Yield to event loop so concurrent workers overlap measurably.
    revenue_row = run_category_revenue_query(node_input, maximum_bytes_billed=100_000_000)
    _CONCURRENCY["active"] -= 1
    return {"category": node_input, "revenue_usd": revenue_row["revenue_usd"]}


@node(rerun_on_resume=True)  # Required by ADK 2.15 whenever calling ctx.run_node().
async def dispatch_category_fanout(node_input: str, ctx: Context) -> Event:
    categories = ["Outerwear & Coats", "Jeans", "Sweaters", "Accessories"]
    results = await ctx.run_node(analyze_category_worker, node_input=categories)
    return Event(
        output=results,
        state={
            "category_results": results,
            "peak_parallel_workers": _CONCURRENCY["peak"],
        },
    )


dynamic_workflow = Workflow(
    name="thelook_dynamic_worker_workflow",
    edges=[(START, dispatch_category_fanout)],
)
```

### Snippet B: Mid-Graph `RequestInput` Pause and Turn 2 Resume (`l02_3`)

```python
from typing import Any

from google.adk.agents.context import Context
from google.adk.apps import App, ResumabilityConfig
from google.adk.events import Event, RequestInput
from google.adk.workflow import START, Workflow, node
from google.genai import types
from pydantic import BaseModel, Field

INTERRUPT_ID = "thelook_backfill_budget_gate"


class BackfillApproval(BaseModel):
    approved: bool = Field(description="Whether the 120 MB backfill scan is approved.")
    max_mb: int = Field(default=100, description="Approved maximum scan budget in MB.")
    reviewer_note: str = Field(default="approved")


@node(rerun_on_resume=True)
def request_budget_approval(node_input: str, ctx: Context) -> Event | RequestInput:
    if INTERRUPT_ID not in ctx.resume_inputs:
        return RequestInput(
            interrupt_id=INTERRUPT_ID,
            message="Approve 120 MB BigQuery backfill scan for TheLook order_items?",
            payload={"requested_mb": 120, "table": "bigquery-public-data.thelook_ecommerce.order_items"},
            response_schema=BackfillApproval,
        )
    reply = ctx.resume_inputs[INTERRUPT_ID]
    approved = bool(reply["approved"] if isinstance(reply, dict) else reply.approved)
    max_mb = int(reply["max_mb"] if isinstance(reply, dict) else reply.max_mb)
    return Event(
        output={"approved": approved, "max_mb": max_mb},
        route="approved" if approved else "rejected",
        state={"backfill_approved": approved, "approved_max_mb": max_mb},
    )


def execute_approved_backfill(node_input: dict[str, Any]) -> Event:
    msg = f"Backfill executed within {node_input['max_mb']} MB budget."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
        state={"backfill_status": "executed"},
    )


def abort_rejected_backfill(node_input: dict[str, Any]) -> Event:
    msg = "Backfill cancelled by operator."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
        state={"backfill_status": "cancelled"},
    )


resumable_workflow = Workflow(
    name="thelook_request_input_workflow",
    edges=[
        (START, request_budget_approval),
        (
            request_budget_approval,
            {"approved": execute_approved_backfill, "rejected": abort_rejected_backfill},
        ),
    ],
)

app = App(
    name="l02_3_human_input_with_request_input",
    root_agent=resumable_workflow,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

On Turn 2, the caller passes `invocation_id=paused_invocation_id` and a `FunctionResponse(id=INTERRUPT_ID, name="adk_request_input", response={"approved": True, "max_mb": 150, "reviewer_note": "On-call lead approved"})` and inspects final output via `if event.is_final_response():`.

### Snippet C: Dual-Layer Retries (`RetryConfig` + `ReflectAndRetryToolPlugin`) (`l02_2`)

This production pattern keeps `agent.py` free of manual `try/except` loops while combining infrastructure backoff (`RetryConfig`), timeout enforcement (`timeout=5.0`), LLM tool-argument self-correction (`ReflectAndRetryToolPlugin` on `App`), and a deterministic `"error"` degradation branch:

```python
import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.events import Event
from google.adk.plugins import ReflectAndRetryToolPlugin
from google.adk.workflow import RetryConfig, START, Workflow, node
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
VALID_CATEGORIES = frozenset({"Outerwear & Coats", "Jeans", "Sweaters", "Accessories"})
_RETRY_STATE = {"node_attempts": 0, "tool_attempts": 0}


def fetch_category_kpi(category: str) -> dict[str, Any]:
    """Tool raising ValueError on invalid alias so ReflectAndRetryToolPlugin guides repair."""
    _RETRY_STATE["tool_attempts"] += 1
    if category not in VALID_CATEGORIES:
        raise ValueError(
            f"Unknown category '{category}'. Valid TheLook categories: {sorted(VALID_CATEGORIES)}"
        )
    return query_thelook_category_revenue(category, maximum_bytes_billed=100_000_000)


@node(
    retry_config=RetryConfig(
        max_attempts=3,
        initial_delay=0.05,
        backoff_factor=2.0,
        jitter=0.0,
        exceptions=[RuntimeError, TimeoutError],
    ),
    timeout=5.0,
)
async def extract_with_retry(node_input: str, ctx: Context) -> Event:
    """Retries transient backend errors and routes corrupt payloads to fallback."""
    _RETRY_STATE["node_attempts"] += 1
    if "corrupt" in node_input.lower():
        return Event(
            output="corrupt_payload",
            route="error",
            state={"extract_attempts": _RETRY_STATE["node_attempts"], "degraded": True},
        )
    return Event(
        output=node_input,
        route="ok",
        state={"extract_attempts": _RETRY_STATE["node_attempts"], "degraded": False},
    )


resilient_analyst = LlmAgent(
    name="resilient_analyst",
    model=MODEL_ID,
    instruction="ROLE:RESILIENT_ANALYST Call fetch_category_kpi for the requested TheLook category.",
    tools=[fetch_category_kpi],
)


def degrade_to_cached_kpi(node_input: str) -> Event:
    msg = "Degraded mode: returning last verified TheLook KPI snapshot."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
    )


resilient_workflow = Workflow(
    name="thelook_resilient_kpi_workflow",
    edges=[
        (START, extract_with_retry),
        (extract_with_retry, {"ok": resilient_analyst, "error": degrade_to_cached_kpi}),
    ],
)

# Attach ReflectAndRetryToolPlugin ONLY on App (never deprecated Runner(plugins=...)).
resilient_app = App(
    name="l02_2_retries_timeouts_and_errors",
    root_agent=resilient_workflow,
    plugins=[ReflectAndRetryToolPlugin(max_retries=2, throw_exception_if_retry_exceeded=False)],
)
```

### Snippet D: Deterministic Multi-Branch Workflow Testing (`l02_4`)

Testing multi-branch graphs cleanly in CI requires fresh session IDs per test case, `ScriptedLlm` v2 (`turns_by_agent`), `RunConfig(max_llm_calls=12)`, and explicit inspection of both `event.actions.route` and re-fetched `session_service.get_session()` state:

```python
from google.adk.runners import InMemoryRunner, RunConfig
from google.genai import types
from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models


async def run_branch_assertion(workflow, prompt: str, expected_route: str, script: dict) -> None:
    with offline_mode_context(True):
        llm = ScriptedLlm.from_script(script)
        patch_agent_models(workflow, llm)
        runner = InMemoryRunner(agent=workflow, app_name="test_kpi_triage")
        session = await runner.session_service.create_session(
            app_name="test_kpi_triage", user_id="ci-tester"
        )
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        events = []
        async for ev in runner.run_async(
            user_id="ci-tester",
            session_id=session.id,
            new_message=msg,
            run_config=RunConfig(max_llm_calls=12),
        ):
            events.append(ev)
            if ev.is_final_response():
                assert ev.content is not None
        routes = [e.actions.route for e in events if getattr(e, "actions", None) and e.actions.route]
        assert routes[-1] == expected_route
        fresh = await runner.session_service.get_session(
            app_name="test_kpi_triage", user_id="ci-tester", session_id=session.id
        )
        assert fresh is not None and fresh.state["audit_logged"] is True
```

### Module 02 Lesson-by-Lesson Progression Map

| Lesson Folder | Core Runtime Primitive | Key Offline Assertion (`tests/test_offline_behaviors.py`) | Stage 5 Break-It Proof |
| :--- | :--- | :--- | :--- |
| `l02_1_dynamic_nodes_and_parallel_workers` | `await ctx.run_node(...)` + `@node(parallel_worker=True, max_parallel_workers=2)` | `1 <= peak_parallel_workers <= 2`; `len(category_results) == 4` | Omitting `rerun_on_resume=True` raises `ValueError`; `max_parallel_workers` without `parallel_worker=True` raises `WorkflowConfigurationError` |
| `l02_2_retries_timeouts_and_errors` | `RetryConfig` + `timeout` + `ReflectAndRetryToolPlugin` on `App` | `extract_attempts == 2`; `tool_attempts == 2`; `0` deprecation warnings | Slow node raises `NodeTimeoutError` (`Exception`); `"corrupt"` input takes `"error"` route |
| `l02_3_human_input_with_request_input` | `RequestInput(response_schema=BackfillApproval)` + `ResumabilityConfig` | Turn 1 pauses on `adk_request_input`; Turn 2 sets `backfill_status="executed"` | Operator rejection sets `route="rejected"` and `backfill_status="cancelled"` |
| `l02_4_testing_workflows` | `InMemoryRunner` + `ScriptedLlm` v2 + N02 conformance replay guidance | Isolated `"alert"` and `DEFAULT_ROUTE` branch checks; `audit_logged=True` | Wrong expected route causes `evaluate_expectations()` to return non-empty failures |

## 7. Failure Modes, Break-It Forensics & Security Controls

| Symptom / Exception | Root Cause in Code | Break-It Proof (`Stage 5`) | Remediation |
| :--- | :--- | :--- | :--- |
| `ValueError` calling `ctx.run_node()` | Parent node omitted `@node(rerun_on_resume=True)` | `l02_1` Stage 5 omits decorator on parent | Add `@node(rerun_on_resume=True)` on every dynamic orchestrator node. |
| `WorkflowConfigurationError` on `max_parallel_workers` | Set `max_parallel_workers=2` without `parallel_worker=True` (or `< 1`) | `l02_1` Stage 5 validates config rejection | Pair `parallel_worker=True` with `max_parallel_workers >= 1`. |
| `NodeTimeoutError` crashes workflow | Slow call exceeded `timeout` with no `RetryConfig` | `l02_2` Stage 5 sleeps `0.2 s` under `timeout=0.03` | Pair `timeout` with `RetryConfig` and an `"error"` fallback route. |
| `DeprecationWarning: plugins argument in Runner...` | Attached `ReflectAndRetryToolPlugin` to `Runner(plugins=...)` | Caught by `-W error::DeprecationWarning` | Move plugins to `App(name=..., root_agent=..., plugins=[...])`. |
| Mid-graph `RequestInput` never pauses or crashes | `except BaseException:` caught `NodeInterruptedError` | `l02_3` Stage 5 explains `BaseException` trap | Catch only `Exception` subclasses; never catch `BaseException`. |
| Rejection still mutates downstream state | Caller forgets to branch on `approved` boolean after resume | `l02_3` Stage 5 sends `{"approved": False}` | Route `"rejected"` to an explicit cancellation node (`backfill_status="cancelled"`). |
| Silent CI false positive on broken route | Test ignores `event.actions.route` or shares session state across tests | `l02_4` Stage 5 proves `evaluate_expectations` fails wrong route | Isolate sessions per test case and assert `event.actions.route` explicitly. |

### Security and Cost Controls for Module 02

- **Quota protection:** Always set `max_parallel_workers` explicitly on dynamic map nodes to stay inside project Vertex AI and BigQuery QPM limits.
- **Reflection cap:** Set `ReflectAndRetryToolPlugin(max_retries=2)` together with `RunConfig(max_llm_calls=12)` so repeated tool errors cannot spin indefinitely.
- **Trace privacy & keyless IAM:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and run under ADC / keyless `adk-intermediate-rt`.

## 8. Architectural Decision Matrix, Testing & Observability

### Choosing Between Module 01 Static Fan-Out and Module 02 Dynamic Resilience Patterns

| Production Need | Chosen Pattern | Alternative Considered | Decision Rationale |
| :--- | :--- | :--- | :--- |
| Fixed `3` heterogeneous domain branches (`revenue`, `returns`, `channels`) | Static tuple fan-out + `JoinNode` (`l01_3`) | Dynamic `ctx.run_node` | Static edges are self-documenting in `adk web` and require zero dynamic scheduler code. |
| Runtime-variable list of `N` homogeneous categories (`l02_1`) | `ctx.run_node` + `@node(parallel_worker=True, max_parallel_workers=k)` | Static tuple or `asyncio.gather` | Bounds peak QPM cleanly, delegates retries per item, and preserves ADK checkpoints. |
| Transient HTTP `503` / timeout recovery (`l02_2`) | `@node(retry_config=RetryConfig(...), timeout=...)` | `ReflectAndRetryToolPlugin` | Network resets do not need LLM reasoning; backoff retries are faster and bill `\$0.00` in model tokens. |
| Malformed LLM tool arguments (`l02_2`) | `App(plugins=[ReflectAndRetryToolPlugin(max_retries=2)])` | Node-level `RetryConfig` | Blindly re-calling the tool with the same invalid `"coats"` argument fails every time; reflection fixes the argument. |
| Approval gate between workflow nodes (`l02_3`) | `RequestInput` + `ResumabilityConfig(is_resumable=True)` | `FunctionTool(require_confirmation=...)` | `RequestInput` supports rich Pydantic `response_schema` fields (`max_mb`, `reviewer_note`) at graph boundaries rather than binary tool confirmation. |

### Deterministic CI Testing (`l02_4`) and Observability

1. **Isolated session testing:** Every test case in `l02_4_testing_workflows` and `tests/test_offline_behaviors.py` constructs a fresh session ID on `InMemoryRunner`, runs against `ScriptedLlm` v2 (`turns_by_agent`) + `adk_lab.fakes` (which refuse to load without `--offline`), and asserts both `"alert"` and `DEFAULT_ROUTE` branches with zero cross-session state bleed.
2. **Expectation validation:** `adk_lab.demo.evaluate_expectations()` checks `route_taken`, `max_parallel_workers`, `state_equals`, `tools_called`, and `final_contains`, failing loudly when any contract regresses.
3. **Observability signals:** Track `peak_parallel_workers`, `extract_attempts`, `paused_invocation_id` age, and fallback-route frequency via `adk_lab.events` and Cloud Logging.

## 9. Self-Check Review Questions & Official References

### Review Questions

1. **Why does ADK `2.15.0` require `@node(rerun_on_resume=True)` on any node calling `await ctx.run_node(...)`?**
   <details><summary>Worked Answer</summary>
   If a dynamically invoked child triggers an interrupt (`RequestInput` or HITL confirmation), ADK replays the parent node on Turn 2 resume so the parent can retrieve the child's cached result and continue execution. `_dynamic_node_scheduler.py` raises `ValueError` if `rerun_on_resume=True` is not explicitly declared.
   </details>

2. **Why does `NodeInterruptedError` inherit from `BaseException` while `NodeTimeoutError` inherits from `Exception`?**
   <details><summary>Worked Answer</summary>
   `NodeTimeoutError` inherits from `Exception` intentionally so `RetryConfig` can catch and retry timed-out node attempts automatically. Conversely, `NodeInterruptedError` inherits from `BaseException` so ordinary `except Exception:` blocks inside dynamic parent nodes cannot accidentally swallow a cooperative HITL pause signal.
   </details>

3. **When should you use `RetryConfig` on `@node` versus `ReflectAndRetryToolPlugin` on `App`?**
   <details><summary>Worked Answer</summary>
   Use `RetryConfig` for transient infrastructure failures (HTTP `503`, connection resets, `NodeTimeoutError`) where repeating the exact call after exponential backoff succeeds at `\$0.00` extra token cost. Use `ReflectAndRetryToolPlugin` on `App(plugins=[...])` when the LLM supplied invalid tool arguments (`ValueError`) and needs error feedback to generate a corrected call.
   </details>

4. **Why does Module 02 rely on `pytest` + `ScriptedLlm` v2 rather than `adk conformance record` as its primary CI gate on ADK `2.15.0`?**
   <details><summary>Worked Answer</summary>
   Phase 0's N02 conformance spike verified that while `adk conformance test --mode replay` replays static recorded fixtures, `adk conformance record` is still WIP and `--mode live` is unimplemented in ADK `2.15.0`. Pairing `pytest` with `InMemoryRunner`, `ScriptedLlm` v2 (`turns_by_agent`), and `adk_lab.fakes` exercises real graph routing, concurrency caps, retries, and pause/resume deterministically in CI.
   </details>

### Official Documentation

- [Dynamic Graph Execution](https://adk.dev/graphs/dynamic/)
- [Graph Retries and Error Handling](https://adk.dev/graphs/retry/)
- [Graph Human Input (`RequestInput`)](https://adk.dev/graphs/human-input/)
- [Reflect and Retry Tool Plugin](https://adk.dev/integrations/reflect-and-retry/)
- [Runtime Cancellation Semantics](https://adk.dev/runtime/cancel/)
- [Runtime Invocation Resume](https://adk.dev/runtime/resume/)
- [ADK Agent Evaluation Overview](https://adk.dev/evaluate/)
- [ADK Evaluation Criteria](https://adk.dev/evaluate/criteria/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
