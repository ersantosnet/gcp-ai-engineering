# Lecture 01: Workflow Graphs and Stateful DAG Execution

- **Module Alignment:** `m01_workflow_graphs/`
- **Lessons Covered:** `l01_1_sequential_workflow`, `l01_2_data_passing_and_state`, `l01_3_parallel_fan_out_and_join`, `l01_4_conditional_routing`, `l01_5_loops_and_self_correction`
- **Google Cloud Services:** Vertex AI (`gemini-3.8-flash`), BigQuery (`bigquery-public-data.thelook_ecommerce` analytical queries & `dry_run=True` byte validation)
- **Companion Navigation:** [Workshop Home](../README.md) | [Architecture 01](../architectures/01_workflow_graphs_and_state_flow_topology.md) | [Cheatsheet 01](../cheatsheets/01_workflow_edges_routes_and_node_types.md) | [Cheatsheet 02](../cheatsheets/02_workflow_data_passing_and_state_matrix.md) | [Deck 01](../slides/01_workflow_graphs_dynamic_and_resilient_execution_deck.md)

## 1. Engineering Problem & Production Stakes

A single-agent prototype works well when an analyst asks one ad-hoc question against a clean table. Production analytics workflows fail rapidly when that same prompt-only pattern tries to run a daily executive KPI pipeline across `bigquery-public-data.thelook_ecommerce`.

In Stage 2 of the **TheLook analyst** scenario, the morning KPI briefing must complete four distinct responsibilities reliably: extract top category revenue, evaluate return rates and traffic channels concurrently, classify anomalies into alert severities, and self-correct malformed or overly expensive SQL queries before a single billable BigQuery job runs. When teams implement this pipeline by packing multi-step instructions into a single `LlmAgent` system prompt, four operational failures appear immediately:

1. **Skipped pre-execution cost gates:** Under slightly different phrasing, the model omits the dry-run validation step and submits an unbounded `SELECT * FROM order_items CROSS JOIN products` scan consuming `250 MB` or more on production tables.
2. **Serialized wall-clock latency:** Asking one agent to query revenue, returns, channels, and inventory sequentially turns a `2.35 s` critical path into a `5.68 s` wait, pushing interactive analysts past responsiveness thresholds.
3. **Unreproducible alert routing:** Prompt-only triage mixes severity labels (`"high"`, `"urgent"`, `"P1"`, `"critical"`), causing downstream paging rules to miss real revenue drops.
4. **Infinite or stagnant rewrite loops:** Without deterministic state keys and an iteration counter in code, an LLM SQL refiner either re-critiques Draft 1 forever or loops until the token cap terminates the run abruptly.

Deterministic graph orchestration in `google.adk.workflow.Workflow` separates **control flow** (which belongs in tested Python edges) from **analytical synthesis** (which belongs in focused `LlmAgent` nodes). Every edge, branch condition, fan-in barrier, and iteration cap becomes statically inspectable and unit-testable before a live Gemini call ever fires.

## 2. Core Mental Model & First Principles

Think of an ADK `2.15.0` `Workflow` as a **compiled state machine over a directed graph** where each node is either a deterministic Python callable (`FunctionNode` / `@node`), a focused `LlmAgent`, a synchronization barrier (`JoinNode`), or a nested sub-`Workflow`.

Four structural invariants govern how every graph executes:

1. **Single entry sentinel (`START`), zero exit sentinel:** Execution enters through `START` (or the string literal `"START"`). There is **no `END` sentinel** in `google.adk.workflow`. Instead, `Graph.validate_graph()` identifies terminal nodes automatically as nodes with zero outgoing edges.
2. **Edges are the sole source of truth:** Nodes are never registered separately. Every node referenced inside `edges=[...]` is validated for valid Python identifier naming (`str.isidentifier()`), so anonymous `lambda` functions are rejected immediately at graph construction time.
3. **Three orthogonal data channels:**
   - **Edge payload (`node_input`):** Direct value forwarded from the upstream node (`Event(output=...)` or return value) into the immediate downstream node.
   - **Session state (`ctx.state` / `output_key`):** Shared key-value dictionary scoped to the session (plus `user:`, `app:`, and `temp:` prefixes). `LlmAgent(output_key="kpi_draft")` writes its output into `ctx.state["kpi_draft"]`; `@node(parameter_binding="state")` injects matching state keys as typed Python arguments.
   - **Fan-in dictionary (`JoinNode`):** When parallel branches converge into a `JoinNode`, the barrier waits for every incoming edge and emits a single dictionary keyed by each predecessor's exact `name` (`{"revenue_branch": ..., "returns_branch": ..., "channel_branch": ...}`).
4. **Routing via events, not predicate lambdas:** Conditional branching never passes Python callback functions inside edge tuples. An upstream router node returns `Event(output=..., route="critical", state=...)`, and the workflow engine matches `event.actions.route` against a `RoutingMap` dictionary (`{"critical": pager, "warning": digest, DEFAULT_ROUTE: steady}`) or explicit `Edge(from_node=..., to_node=..., route=...)` definitions.

### Why State Ownership Matters in Cyclic Graphs

Cycles introduce a subtle state bug that frequently trips up migrating teams. Suppose `sql_drafter` writes `output_key="current_sql"`, `dry_run_critic` inspects `ctx.state["current_sql"]`, and `sql_refiner` fixes the SQL when `route="revise"`. If `sql_refiner` forgets `output_key="current_sql"`, the refiner's improved query flows only as raw text while `ctx.state["current_sql"]` stays frozen on Draft 1. On Attempt 2 and Attempt 3, `dry_run_critic` evaluates Draft 1 again and exhausts `max_attempts` without ever approving the fix. Assigning the identical `output_key="current_sql"` to both `sql_drafter` and `sql_refiner` guarantees the critic always reads the latest revision.

## 3. Intuition & One Worked Example

Before writing edge tuples, verify the latency and billing economics of two core Module 01 design knobs: **parallel tuple fan-out** (`l01_3`) and **dry-run scan caps** (`l01_5`).

### Operational Math: Critical-Path Speedup and Dry-Run Cost Avoidance

Let $t_1, t_2, \dots, t_k$ denote wall-clock latencies for $k$ independent BigQuery KPI slices, $t_{\text{join}}$ the `JoinNode` barrier overhead, and $t_{\text{synth}}$ the final executive synthesis turn:

$$T_{\text{seq}} = \sum_{i=1}^{k} t_i + t_{\text{synth}}, \qquad T_{\text{par}} = \max_{1 \le i \le k} t_i + t_{\text{join}} + t_{\text{synth}}$$

For four TheLook slices (`Revenue = 1.35 s`, `Returns = 1.15 s`, `Channels = 1.05 s`, `Inventory = 1.25 s`) with $t_{\text{join}} = 0.12\text{ s}$ and $t_{\text{synth}} = 0.88\text{ s}$, sequential execution takes $4.80 + 0.88 = 5.68\text{ s}$, whereas tuple fan-out into `JoinNode` takes $1.35 + 0.12 + 0.88 = 2.35\text{ s}$ — a **`2.42x` critical-path speedup** with identical model token cost.

Now pair that with `adk_lab/pricing.json` (`gemini-3.8-flash` at `\$0.75 / 1M` input tokens and `\$3.75 / 1M` output tokens) and BigQuery's `10 MB` (`10,485,760` bytes) minimum billing floor per executed query (`\$0.00` for `dry_run=True` validation):

```python
slices_s = [1.35, 1.15, 1.05, 1.25]
t_seq, t_par = sum(slices_s) + 0.88, max(slices_s) + 0.12 + 0.88
speedup = t_seq / t_par  # 2.42x faster wall-clock latency
refiner_usd = (1_800 / 1e6) * 0.75 + (350 / 1e6) * 3.75  # $0.00266 per SQL revision
print(f"speedup={speedup:.2f}x, single_revision_usd=${refiner_usd:.5f}")
```

### Concrete TheLook Worked Example Table

The table below traces `l01_5_loops_and_self_correction` across two iterations on `bigquery-public-data.thelook_ecommerce` with a `50 MB` dry-run scan ceiling:

| Iteration | Active Node | SQL Pattern Evaluated | Dry-Run Estimate | Billed Scan Cost | Emitted Route (`actions.route`) | Session State Updated |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- |
| **1** | `sql_drafter` | `SELECT * FROM order_items CROSS JOIN products` | `—` | `\$0.00` | `—` | `current_sql` = Draft 1 |
| **1** | `dry_run_critic` | `dry_run=True` on `state["current_sql"]` | `250.0 MB` | `\$0.00` | `"revise"` | `loop_attempts=1`, `critic_feedback="Exceeds 50 MB"` |
| **2** | `sql_refiner` | `SELECT p.category, SUM(oi.sale_price) ... JOIN ... LIMIT 5` | `—` | `\$0.00` | `—` | `current_sql` = Draft 2 (overwrites Draft 1) |
| **2** | `dry_run_critic` | `dry_run=True` on updated `state["current_sql"]` | `14.5 MB` | `\$0.00` | `"approved"` | `loop_attempts=2`, `critic_feedback="PASS"` |
| **2** | `publish_approved_sql` | Terminal output node | `14.5 MB` | `\$0.00` | `—` | Emits final approved SQL brief |

Spending `\$0.00266` on one `gemini-3.8-flash` revision turn avoids running a `250 MB` cross-join (a `17.2x` scan reduction) while staying well above BigQuery's `10 MB` billing floor.

For deeper first-principles foundations on multi-agent graph topologies and state lifecycles, study [`../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb`](../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb) and [`../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb`](../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## 4. ADK `2.15.0` Internals & Source Contract

Every API detail in this section was verified directly against `google-adk==2.15.0` source modules under `google/adk/workflow/`.

### Module Exports and Class Hierarchy

- **Exact module path:** `google.adk.workflow` (singular; using a pluralized module name raises `ModuleNotFoundError`).
- **Public `__all__` exports:** `BaseNode`, `DEFAULT_ROUTE`, `Edge`, `FunctionNode`, `JoinNode`, `Node`, `NodeTimeoutError`, `RetryConfig`, `START`, `Workflow`, `node`.
- **`Workflow` MRO:** `Workflow -> BaseNode -> pydantic.BaseModel -> ABC`. Crucially, `issubclass(Workflow, BaseAgent)` is **`False`**. A `Workflow` can serve as `root_agent` on an `App` or `Runner` and as a tool inside `LlmAgent(tools=[wf])` (`NodeTool`), but it cannot be placed in `LlmAgent(sub_agents=[wf])`.
- **`Workflow` configuration fields:** `name` (required identifier), `description`, `rerun_on_resume=True`, `wait_for_output=False`, `retry_config`, `timeout`, `input_schema`, `output_schema`, `state_schema`, `edges`, `max_concurrency`, `graph`.

### Graph Parsing and Validation Invariants (`_graph.py`, `_graph_parser.py`, `_graph_validation.py`)

| Internal Rule | Source Behavior in ADK `2.15.0` | Practical Impact on Your Code |
| :--- | :--- | :--- |
| **No explicit `nodes=`** | `Graph.__init__` raises `WorkflowConfigurationError("Nodes are inferred from edges, do not set nodes explicitly.")` | Always declare nodes solely inside `Workflow(edges=[...])`. |
| **Identifier node names** | Every node's `.name` must pass `str.isidentifier()` | Never pass raw `lambda x: ...` functions into `edges`; define named functions or decorate with `@node(name="...")`. |
| **Static fan-out syntax** | `ChainElement` accepts nested **tuples** `(START, (a, b, c), join)` and rejects Python **lists** `[a, b, c]` | Legacy code using `("START", [a, b])` raises `WorkflowConfigurationError`; replace brackets with parentheses. |
| **`Edge` schema strictness** | `Edge` sets `model_config = ConfigDict(extra="forbid")` with fields `(from_node, to_node, route=None)` | Passing extra worker kwargs to `Edge(...)` raises Pydantic `ValidationError`; use `@node(parallel_worker=True)`. |
| **3-tuple edge parsing** | `(a, b, c)` is parsed as a 3-node sequential chain `a -> b -> c`, never a conditional predicate | Conditional routing MUST use a `RoutingMap` dict `(router, {"yes": a, DEFAULT_ROUTE: b})` or explicit `Edge(..., route="yes")`. |
| **`DEFAULT_ROUTE` isolation** | `DEFAULT_ROUTE == "__DEFAULT__"`; mixing `DEFAULT_ROUTE` into a route list `Edge(..., route=[DEFAULT_ROUTE, "warn"])` raises `GraphValidationError` | Keep `DEFAULT_ROUTE` as its own dict key or standalone `Edge`. |
| **Route storage on `Event`** | `Event(route="revise")` populates `event.actions.route`; `getattr(event, "route", None)` is always `None` | Always inspect `event.actions.route` in runners, tests, and observability hooks. |

### `JoinNode` Rehydration and Cyclic Join Semantics (`_join_node.py`, `_rehydration_utils.py`)

`JoinNode` sets `_requires_all_predecessors = True` and blocks until every incoming predecessor edge has emitted an output, then emits `Event(output=node_input, branch=...)` where `node_input` maps each predecessor node's `name` to its latest output.

Two subtle `2.15.0` internals matter in production:

1. **Persistent/resumable join rule:** When an `LlmAgent` feeds a `JoinNode` backed by persistent session storage, define a Pydantic `output_schema` on that `LlmAgent`. Without `output_schema`, `_rehydration_utils._process_rehydrated_output` receives unstructured text instead of deserialized structured JSON.
2. **Cyclic join barrier:** If a `JoinNode` sits inside a loop, each cycle waits for predecessors reachable from inside the loop while preserving values produced by one-time setup predecessors outside the loop.

### Parameter Binding Defaults (`_node.py`, `_function_node.py`)

When decorating a Python function with `@node`, `parameter_binding` defaults to `"state"`. Function arguments (other than `ctx: Context`) are pulled by name from `ctx.state`, raising a data error if a required key is missing. Set `@node(parameter_binding="node_input")` when a node should unpack fields directly from its predecessor's emitted dict or object, or declare `(node_input: str, ctx: Context)` to inspect both the edge payload and session state simultaneously.

### Zero-Deprecation Contract for Module 01

- Import `BigQueryToolset` from `google.adk.integrations.bigquery` and `BigQueryToolConfig`, `WriteMode` from `google.adk.integrations.bigquery.config` (never deprecated `google.adk.tools.bigquery`).
- Set both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` alongside `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
- Always invoke `event.is_final_response()` as a method call with parentheses — checking bare `if event.is_final_response:` evaluates a bound method object that is always truthy.

## 5. Google Cloud Reference Architecture & Dataflow

The reference topology below maps Module 01's static graph constructs onto Google Cloud services provisioned by `workshops/google-adk-intermediate/infra/main.tf` and `../../google-adk-shared/infra/modules/base`.

```mermaid
flowchart LR
    DEV["Developer CLI / adk web<br/>127.0.0.1:8000"] --> CFG["adk_lab.config + preflight<br/>Dual Enterprise Vertex Env"]
    CFG --> WF_ENG["ADK 2.15.0 Workflow Engine<br/>Graph.validate_graph() + NodeRunner"]

    subgraph GRAPH["Module 01 Graph Patterns"]
        SEQ["l01_1 / l01_2<br/>START -> normalize -> draft -> compose"]
        PAR["l01_3 Tuple Fan-Out<br/>(revenue, returns, channels) -> JoinNode"]
        COND["l01_4 RoutingMap<br/>critical / warning / DEFAULT_ROUTE"]
        LOOP["l01_5 Cyclic Critic<br/>sql_drafter <-> dry_run_critic <-> sql_refiner"]
    end

    WF_ENG --> SEQ
    WF_ENG --> PAR
    WF_ENG --> COND
    WF_ENG --> LOOP

    subgraph CLOUD["Google Cloud Data & Model Plane"]
        VAI["Vertex AI Gemini<br/>gemini-3.8-flash (roles/aiplatform.user)"]
        BQ["BigQuery<br/>bigquery-public-data.thelook_ecommerce<br/>dry_run=True + maximum_bytes_billed cap"]
    end

    SEQ --> VAI
    PAR --> VAI
    PAR --> BQ
    COND --> BQ
    LOOP --> VAI
    LOOP --> BQ
```

### Empirical Performance and Cost Visualization

The dual-panel baseline chart below (generated headlessly by `assets/generate_charts.py`) contrasts sequential vs. tuple fan-out critical-path latency (left) and dry-run scan reduction across cyclic SQL refinement drafts (right):

![Module 01 Workflow DAG Fan-Out Latency and BigQuery Dry-Run Guard](../assets/01_workflow_dag_vs_sequential_latency.png)

### Infrastructure and IAM Alignment (`infra/main.tf`)

- **Keyless runtime identity:** `module.base` provisions `adk-intermediate-rt` with zero exported JSON keys and grants `roles/aiplatform.user` and `roles/bigquery.jobUser`.
- **Storage & dataset guardrails:** Even though Module 01 reads `bigquery-public-data.thelook_ecommerce`, `module.base` enforces UBLA, PAP, and 7-day lifecycle deletion on `<project>-adk-intermediate` and 7-day table expiration on `adk_workshop`.
- **Client injection contract:** Every `agent.py` keeps `_CLIENTS` lazy so `NestedAgentLoader` imports all five Module 01 lessons with zero GCP credentials at discovery time.

## 6. Annotated Production Code Walkthrough

The two production snippets below show warning-free ADK `2.15.0` implementations mirroring `l01_3_parallel_fan_out_and_join` and `l01_5_loops_and_self_correction`.

### Snippet A: Parallel Tuple Fan-Out + Typed `JoinNode` (`l01_3`)

```python
import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.workflow import JoinNode, START, Workflow
from pydantic import BaseModel

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")


class BranchKpiMetric(BaseModel):
    """Structured branch output required for persistent/resumable JoinNode hydration."""

    slice_name: str
    headline_metric: str
    status: str


def query_thelook_slice(slice_name: str) -> dict[str, Any]:
    """Read-only BigQuery helper capped at 100 MB maximum_bytes_billed."""
    return execute_thelook_readonly_slice(slice_name, maximum_bytes_billed=100_000_000)


revenue_branch = LlmAgent(
    name="revenue_branch",
    model=MODEL_ID,
    instruction="ROLE:REV_BRANCH Query the revenue slice and return BranchKpiMetric JSON.",
    tools=[query_thelook_slice],
    output_schema=BranchKpiMetric,
    output_key="revenue_metric",
)

returns_branch = LlmAgent(
    name="returns_branch",
    model=MODEL_ID,
    instruction="ROLE:RET_BRANCH Query the returns slice and return BranchKpiMetric JSON.",
    tools=[query_thelook_slice],
    output_schema=BranchKpiMetric,
    output_key="returns_metric",
)

channel_branch = LlmAgent(
    name="channel_branch",
    model=MODEL_ID,
    instruction="ROLE:CHAN_BRANCH Query the channels slice and return BranchKpiMetric JSON.",
    tools=[query_thelook_slice],
    output_schema=BranchKpiMetric,
    output_key="channel_metric",
)

join_kpi_branches = JoinNode(
    name="join_kpi_branches",
    description="Waits for all three structured KPI slices before executive synthesis.",
)

synthesize_kpi_report = LlmAgent(
    name="synthesize_kpi_report",
    model=MODEL_ID,
    instruction=(
        "ROLE:KPI_SYNTH Synthesize the joined TheLook KPIs:\n"
        "- Revenue: {revenue_metric}\n"
        "- Returns: {returns_metric}\n"
        "- Channels: {channel_metric}"
    ),
)

# Static fan-out uses a tuple (never a list) and omits any non-existent END sentinel.
root_agent = Workflow(
    name="thelook_parallel_kpi_workflow",
    max_concurrency=3,
    edges=[
        (
            START,
            (revenue_branch, returns_branch, channel_branch),
            join_kpi_branches,
            synthesize_kpi_report,
        )
    ],
)
```

### Snippet B: Bounded Cyclic BigQuery Dry-Run Critic (`l01_5`)

```python
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.runners import RunConfig
from google.adk.workflow import START, Workflow
from google.genai import types

MAX_DRY_RUN_BYTES = 50_000_000  # 50 MB guardrail
MAX_LOOP_ATTEMPTS = 3

sql_drafter = LlmAgent(
    name="sql_drafter",
    model=MODEL_ID,
    instruction="ROLE:SQL_DRAFTER Output raw BigQuery Standard SQL for top 5 TheLook categories.",
    output_key="current_sql",
)

sql_refiner = LlmAgent(
    name="sql_refiner",
    model=MODEL_ID,
    instruction=(
        "ROLE:SQL_REFINER Rewrite this SQL to satisfy dry-run feedback. Output raw SQL only.\n"
        "Current SQL: {current_sql}\nFeedback: {critic_feedback}"
    ),
    output_key="current_sql",  # Critical: overwrites Draft 1 so next iteration critiques Draft 2.
)


def dry_run_critic(node_input: str, ctx: Context) -> Event:
    attempts = int(ctx.state.get("loop_attempts", 0)) + 1
    candidate_sql = str(ctx.state.get("current_sql", node_input)).strip()
    est_bytes = estimate_bq_dry_run_bytes(candidate_sql)  # dry_run=True -> $0.00 billed
    is_readonly = candidate_sql.upper().startswith(("SELECT", "WITH"))

    if (is_readonly and est_bytes <= MAX_DRY_RUN_BYTES) or attempts >= MAX_LOOP_ATTEMPTS:
        feedback = "PASS" if is_readonly and est_bytes <= MAX_DRY_RUN_BYTES else "MAX_ATTEMPTS"
        return Event(
            output=candidate_sql,
            route="approved",
            state={
                "loop_attempts": attempts,
                "estimated_bytes": est_bytes,
                "critic_feedback": feedback,
            },
        )

    return Event(
        output=candidate_sql,
        route="revise",
        state={
            "loop_attempts": attempts,
            "estimated_bytes": est_bytes,
            "critic_feedback": f"Estimated scan {est_bytes:,} B exceeds 50 MB or violates read-only policy.",
        },
    )


def publish_approved_sql(node_input: str, ctx: Context) -> Event:
    attempts = ctx.state.get("loop_attempts", 1)
    summary = f"SQL approved after {attempts} attempt(s):\n{ctx.state.get('current_sql', node_input)}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
        output=summary,
    )


cyclic_workflow = Workflow(
    name="thelook_sql_refinement_loop",
    edges=[
        (START, sql_drafter, dry_run_critic),
        (dry_run_critic, {"revise": sql_refiner, "approved": publish_approved_sql}),
        (sql_refiner, dry_run_critic),
    ],
)

# Always bound live and offline runs with RunConfig(max_llm_calls=12) and call is_final_response().
run_config = RunConfig(max_llm_calls=12)
```

Notice how `event.is_final_response()` is always invoked as a method when iterating `runner.run_async(..., run_config=run_config)`, and `dry_run_critic` enforces `MAX_LOOP_ATTEMPTS = 3` in code even if the LLM fails to converge.

### Snippet C: Data Passing Channels (`l01_2`) and `DEFAULT_ROUTE` Anomaly Routing (`l01_4`)

When combining `node_input`, `output_key`, and `@node(parameter_binding="state")` with conditional anomaly routing, keep router logic pure and deterministic in Python so unmapped values always land safely on `DEFAULT_ROUTE`:

```python
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import DEFAULT_ROUTE, START, Workflow, node
from google.genai import types


def normalize_request(node_input: str, ctx: Context) -> Event:
    """Extracts region and window from edge node_input into session state."""
    upper = node_input.upper()
    region = "EU" if "EU" in upper else ("GLOBAL" if "GLOBAL" in upper else "US")
    window = "30d" if "30D" in upper else "7d"
    return Event(
        output={"target_region": region, "metric_window": window},
        state={"target_region": region, "metric_window": window},
    )


@node(parameter_binding="state")
def classify_kpi_anomaly(target_region: str, metric_window: str, ctx: Context) -> Event:
    """Binds state keys directly and emits an explicit route (including unmapped 'normal')."""
    drop_pct = float(ctx.state.get("revenue_drop_pct", 0.0))
    if drop_pct >= 30.0:
        severity = "critical"
    elif drop_pct >= 10.0:
        severity = "warning"
    else:
        severity = "normal"  # Intentionally unmapped -> routed to DEFAULT_ROUTE.

    note = f"{target_region} ({metric_window}) revenue delta={drop_pct:.1f}% -> {severity}"
    return Event(
        output=note,
        route=severity,
        state={"anomaly_severity": severity, "triage_note": note},
    )


critical_pager_agent = LlmAgent(
    name="critical_pager_agent",
    model=MODEL_ID,
    instruction="ROLE:CRIT_PAGER Draft a P1 executive alert for: {triage_note}",
)

warning_digest_agent = LlmAgent(
    name="warning_digest_agent",
    model=MODEL_ID,
    instruction="ROLE:WARN_DIGEST Draft a warning digest for: {triage_note}",
)

steady_state_agent = LlmAgent(
    name="steady_state_agent",
    model=MODEL_ID,
    instruction="ROLE:STEADY_STATE Confirm steady-state KPI health for: {triage_note}",
)

anomaly_routing_workflow = Workflow(
    name="thelook_anomaly_routing_workflow",
    edges=[
        (START, normalize_request, classify_kpi_anomaly),
        (
            classify_kpi_anomaly,
            {
                "critical": critical_pager_agent,
                "warning": warning_digest_agent,
                DEFAULT_ROUTE: steady_state_agent,
            },
        ),
    ],
)
```

### Lesson-by-Lesson Progression Map and 6-Stage `adk_lab.demo` Trace

Every lesson in `m01_workflow_graphs/` builds incrementally on the previous lesson's state and edge primitives, executed through `adk_lab.demo.run_lesson_demo()` (Stages 1–6: Preflight -> Build -> Run -> Inspect -> Break-It -> Cleanup):

| Lesson Folder | Migrated From | Core Edge / State Feature | Primary `offline_script.json` Assertions | Live Smoke |
| :--- | :--- | :--- | :--- | :---: |
| `l01_1_sequential_workflow` | `sequential_agent_00_workflow` | `(START, extract_thelook_kpis, narrate_kpi_brief)` | `state_keys=["top_categories_rows", "kpi_extract", "kpi_brief"]`, `min_events=2` | Yes |
| `l01_2_data_passing_and_state` | *(new)* | `node_input` + `output_key` + `@node(parameter_binding="state")` | `state_equals={"target_region": "US", "metric_window": "7d"}`, `final_contains=["[US \| 7d]"]` | Optional |
| `l01_3_parallel_fan_out_and_join` | `parallel_agent_01_workflow` | Tuple fan-out + `JoinNode` + `output_schema=BranchKpiMetric` | `JoinNode` emits exact 3-key dict; `state_keys` for all 3 branches; `min_events=5` | Yes |
| `l01_4_conditional_routing` | `workflow_00_conditional_branching` | `Event(route=...)` + `RoutingMap` + `DEFAULT_ROUTE` | `route_taken="critical"`, `state_equals={"anomaly_severity": "critical"}` | Optional |
| `l01_5_loops_and_self_correction` | `loop_agent_01_workflow` | Cyclic BigQuery dry-run critic + shared `output_key="current_sql"` | `route_taken="approved"`, `state_equals={"loop_attempts": 2, "critic_feedback": "PASS"}` | Yes |

## 7. Failure Modes, Break-It Forensics & Security Controls

The forensic table below consolidates every Module 01 Stage 5 break-it scenario and the security controls enforcing safe BigQuery access.

| Symptom / Exception | Root Cause in Code | Deterministic Verification (`break_it_fn`) | Remediation |
| :--- | :--- | :--- | :--- |
| `ModuleNotFoundError` on pluralized workflow import | Plural module name copied from stale cheatsheets | Import check in `l01_1` | Import from singular `google.adk.workflow`. |
| `WorkflowConfigurationError: Node name '<lambda>'...` | Anonymous lambda passed into `Workflow(edges=...)` | `l01_1` Stage 5 passes `("START", lambda x: x)` | Define a named function or `@node(name="valid_id")`. |
| `WorkflowConfigurationError` on fan-out | Python `list` `[a, b]` used instead of `tuple` `(a, b)` | `l01_3` Stage 5 constructs `("START", [a, b])` | Wrap parallel branches in a tuple: `(START, (a, b), join)`. |
| `KeyError` / `WorkflowDataError` at node entry | `@node(parameter_binding="state")` missing required key | `l01_2` Stage 5 requests `missing_currency_code` | Populate required keys upstream or use `{key?}` optional prompt placeholders. |
| `GraphValidationError` on `DEFAULT_ROUTE` | Combining `DEFAULT_ROUTE` in a route list `[DEFAULT_ROUTE, "warning"]` | `l01_4` Stage 5 builds invalid `Edge` | Isolate `DEFAULT_ROUTE` as its own dict key or standalone `Edge`. |
| Loop exhausts `max_attempts` without converging | `sql_refiner` omits `output_key="current_sql"` | `l01_5` Stage 5 runs refiner without `output_key` | Set identical `output_key="current_sql"` on drafter and refiner. |
| Missing route in test assertion (`None`) | Reading `event.route` instead of `event.actions.route` | `l01_4` / `l01_5` `runner_fn` extraction | Collect `[e.actions.route for e in events if e.actions and e.actions.route]`. |

### Security and Cost Controls for Module 01

- **Least-privilege IAM:** Runtime service account `adk-intermediate-rt` holds `roles/bigquery.jobUser` and `roles/aiplatform.user` with zero static JSON service account keys.
- **Query guardrails:** Every analytical query specifies `maximum_bytes_billed=100_000_000` (`>= 10 MB` floor) and `WriteMode.BLOCKED` on `BigQueryToolConfig`.
- **Trace privacy:** `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` keeps SQL results and analyst prompts out of OpenTelemetry spans by default.

## 8. Architectural Decision Matrix, Testing & Observability

### Choosing the Right Module 01 Graph Topology

| Scenario Requirement | Recommended Module 01 Pattern | Avoid | Why |
| :--- | :--- | :--- | :--- |
| Fixed multi-step transform + narration (`l01_1`) | Linear chain `(START, fn, llm)` | Prompt-only single agent | Enforces deterministic extract before LLM narration with zero extra turns. |
| Multiple independent KPI slices (`l01_3`) | Tuple fan-out `(START, (a, b, c), JoinNode, synth)` | Serial chain or deprecated `ParallelAgent` | Cuts wall-clock latency by `~2.4x` and supports typed persistent joins via `output_schema`. |
| Discrete severity routing (`l01_4`) | Router emitting `Event(route=...)` + `RoutingMap` + `DEFAULT_ROUTE` | Prompting one giant agent with `if/else` prose | Guarantees unmapped values hit a safe deterministic fallback branch. |
| Iterative validation with hard cap (`l01_5`) | Cyclic `Workflow` with deterministic critic + `max_attempts` | Unbounded agent self-retry or legacy `LoopAgent` | Dry-run critic verifies SQL cost at `\$0.00` and prevents infinite token spend. |
| Dynamic unknown slice count (`N` categories) | Defer to Module 02 (`ctx.run_node` + `@node(parallel_worker=True)`) | Hardcoding 20 static tuple branches | Static tuples cannot adapt when category cardinality changes per query. |

### Deterministic Offline Testing and Observability

Every Module 01 lesson runs cleanly in CI via `demo.py --offline` and `tests/test_offline_behaviors.py`:

- **Parallel determinism (`turns_by_agent`):** Because `l01_3` executes `revenue_branch`, `returns_branch`, and `channel_branch` concurrently, `ScriptedLlm` v2 matches scripted responses by unique role tags (`ROLE:REV_BRANCH`, `ROLE:RET_BRANCH`, `ROLE:CHAN_BRANCH`) rather than fragile global turn order, and reports `cached_content_token_count == 0`.
- **Live-mode fake refusal:** `FakeBigQueryClient` inside `adk_lab.fakes` raises an exception if instantiated when offline mode is inactive, guaranteeing live demos never fall back silently to synthetic rows.
- **Event & state inspection:** `adk_lab.events` extracts final text, tool calls, and `event.actions.route` cleanly, while `session_service.get_session()` verifies committed state keys (`loop_attempts`, `current_sql`, `revenue_metric`).

## 9. Self-Check Review Questions & Official References

### Review Questions

1. **Why does `Workflow(edges=[(START, [branch_a, branch_b], join_node)])` fail in ADK `2.15.0`, and what exact syntax succeeds?**
   <details><summary>Worked Answer</summary>
   `google.adk.workflow.utils._graph_parser` expects a nested Python **tuple** for static fan-out inside a chain (`ChainElement`), rejecting Python `list` objects with `WorkflowConfigurationError`. Use `(START, (branch_a, branch_b), join_node)` and omit any `END` sentinel.
   </details>

2. **In `l01_5_loops_and_self_correction`, what fails if `sql_refiner` omits `output_key="current_sql"`, and how does `dry_run_critic` behave across iterations?**
   <details><summary>Worked Answer</summary>
   Without `output_key="current_sql"`, `ctx.state["current_sql"]` remains stuck on Draft 1 (`CROSS JOIN`, `250 MB`). Every loop iteration re-runs the dry-run critic against Draft 1, emitting `route="revise"` until `loop_attempts` hits the hard cap (`3`) and exits without approving the refined query.
   </details>

3. **Why should every `LlmAgent` branch feeding a persistent `JoinNode` define a Pydantic `output_schema`?**
   <details><summary>Worked Answer</summary>
   When a workflow backed by persistent session storage pauses and rehydrates, `_rehydration_utils._process_rehydrated_output` uses the branch's `output_schema` to deserialize JSON cleanly into typed fields inside the `JoinNode` predecessor dictionary rather than returning raw unstructured text.
   </details>

4. **Where does `Event(route="critical")` store the route string, and why does `getattr(event, "route", None)` return `None`?**
   <details><summary>Worked Answer</summary>
   `route` on `Event(...)` is a constructor convenience parameter (`google/adk/events/event.py`) that populates `event.actions.route`. `Event` itself has no `.route` attribute, so runners and unit tests must always inspect `event.actions.route`.
   </details>

### Official Documentation

- [ADK Workflow Graphs Overview](https://adk.dev/graphs/)
- [Graph Data Handling Guide](https://adk.dev/graphs/data-handling/)
- [Graph Routing and Branching](https://adk.dev/graphs/routes/)
- [ADK Workflows Overview](https://adk.dev/workflows/)
- [Workflow Orchestration Patterns](https://adk.dev/workflows/patterns/)
- [Session State Management](https://adk.dev/sessions/state/)
- [Session Rewind Guide](https://adk.dev/sessions/session/rewind/)
- [BigQuery Cost Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
