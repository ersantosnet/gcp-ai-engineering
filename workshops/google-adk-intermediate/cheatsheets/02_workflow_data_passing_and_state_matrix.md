# Cheatsheet 02: Workflow Data Passing and State Matrix (ADK `2.15.0`)

Quick reference for choosing between `parameter_binding="state"`, `parameter_binding="node_input"`, `LlmAgent(output_key=...)`, `{key?}` optional prompt templating, `JoinNode` fan-in dictionaries, and scoped session state prefixes in Module M01.

- **Companion material:** [Lecture 01](../lectures/01_workflow_graphs_and_stateful_dag_execution.md) | [Architecture 01](../architectures/01_workflow_graphs_and_state_flow_topology.md) | [Cheatsheet 01](./01_workflow_edges_routes_and_node_types.md) | [Cheatsheets Index](./README.md)

## Four Data-Passing Channels Compared

| Channel | Producer Writes | Consumer Reads | Best Used For |
| :--- | :--- | :--- | :--- |
| **`node_input`** (`parameter_binding="node_input"`) | Returns value or `Event(output=payload)` | Function parameter receives edge output directly (or mapped dict fields) | Linear transforms, `START` prompt normalization, and pure functions independent of session keys |
| **`ctx.state` binding** (`parameter_binding="state"`, default) | Returns `Event(state={"target_region": "US"})` or `LlmAgent(output_key=...)` | `@node(parameter_binding="state")` binds matching function parameter names from `ctx.state` | Multi-step pipelines reading shared metadata across non-adjacent nodes |
| **`output_key` + `{key}` templating** | `LlmAgent(..., output_key="current_sql")` | Downstream `LlmAgent(instruction="... {current_sql} ...")` | Feeding an LLM node's output into a subsequent LLM prompt or cyclic critic |
| **`JoinNode` fan-in dict** | Parallel predecessor branches emit outputs (with `output_schema` for persistent joins) | Downstream node receives `node_input = {"branch_a": out_a, "branch_b": out_b}` | Synchronizing concurrent tuple fan-out branches before synthesis |

## `parameter_binding="state"` vs. `parameter_binding="node_input"`

In ADK `2.15.0`, `@node` defaults to `parameter_binding="state"` for plain Python functions whose parameters are not `(node_input, ctx)`. Missing required state keys raise a configuration or data error immediately instead of silently passing `None`.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import START, Workflow, node
from google.genai import types


def normalize_request(node_input: str, ctx: Context) -> Event:
    region = "EU" if "EU" in node_input.upper() else "US"
    window = "30d" if "30d" in node_input.lower() else "7d"
    return Event(
        output={"target_region": region, "metric_window": window},
        state={"target_region": region, "metric_window": window},
    )


draft_region_summary = LlmAgent(
    name="draft_region_summary",
    model="gemini-3.8-flash",
    instruction=(
        "Draft a 2-sentence TheLook KPI summary for region {target_region} "
        "over window {metric_window}. Optional notes: {analyst_notes?}"
    ),
    output_key="kpi_draft",
)


@node(parameter_binding="state")
def compose_region_brief(target_region: str, metric_window: str, kpi_draft: str) -> Event:
    brief = f"[{target_region} | {metric_window}] {kpi_draft}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=brief)]),
        output=brief,
        state={"final_brief": brief},
    )


root_agent = Workflow(
    name="thelook_data_passing_workflow",
    edges=[(START, normalize_request, draft_region_summary, compose_region_brief)],
)
```

## Optional Prompt Templating: `{key}` vs. `{key?}`

| Template Syntax | Behavior When Key Exists | Behavior When Key Is Missing | Use Case |
| :--- | :--- | :--- | :--- |
| `{target_region}` | Substitutes string value from `session.state` | Raises `KeyError` before calling the model | Mandatory upstream inputs guaranteed by a preceding node |
| `{analyst_notes?}` | Substitutes string value from `session.state` | Substitutes empty string `""` cleanly | Optional context, first-turn cyclic feedback, or user overrides |
| `{user:default_currency?}` | Reads cross-session user preference | Substitutes empty string `""` | Persistent user defaults across sessions |

## `JoinNode` Dictionary Contract and Persistent Rehydration Rule

`JoinNode` sets `_requires_all_predecessors = True`, waits for every incoming edge to complete, and emits `Event(output=node_input, branch=...)` where keys equal predecessor node names.

| Rule | ADK `2.15.0` Detail |
| :--- | :--- |
| **Keying invariant** | Keys in the `JoinNode` output dict are the exact `name` strings of each predecessor node (`{"revenue_branch": ..., "returns_branch": ..., "channel_branch": ...}`). |
| **Persistent / resumable join rule** | Any `LlmAgent` feeding a persistent or database-backed `JoinNode` MUST define a Pydantic `output_schema` so rehydration deserializes structured JSON reliably instead of returning raw unstructured text. |
| **Cyclic join semantics** | When a `JoinNode` sits inside a cyclic loop, each iteration waits for predecessors reachable inside the cycle while preserving values from pre-loop setup predecessors. |

```python
from pydantic import BaseModel
from google.adk.workflow import JoinNode, START, Workflow


class BranchKpiMetric(BaseModel):
    slice_name: str
    headline_metric: str
    status: str


join_kpi_branches = JoinNode(
    name="join_kpi_branches",
    description="Barrier collecting structured KPI outputs from all 3 parallel branches.",
)

kpi_fanout_workflow = Workflow(
    name="thelook_parallel_kpi_workflow",
    max_concurrency=3,
    edges=[
        (START, (revenue_branch, returns_branch, channel_branch), join_kpi_branches, synth_agent)
    ],
)
```

## Session State Scope Prefixes

| Prefix | Lifetime & Visibility | Persisted in DB SessionService? | Typical Stage 2 TheLook Usage |
| :--- | :--- | :---: | :--- |
| *(no prefix)* | Current session only | Yes | `current_sql`, `loop_attempts`, `kpi_draft`, `catalog_blocked`, `dlp_masked` |
| `user:` | Shared across all sessions for the same `user_id` | Yes | `user:preferred_region`, `user:default_scan_cap_mb` |
| `app:` | Shared across all users and sessions of the app | Yes | `app:allowed_datasets`, `app:kpi_formula_version` |
| `temp:` | Current invocation only (discarded after turn completes) | No | `temp:raw_bq_job_id`, `temp:turn_start_epoch` |

## Fixing the Cyclic `output_key` Bug (`l01_5`)

In legacy cyclic loops, omitting `output_key="current_sql"` on the refiner agent causes the critic node to inspect stale Draft 1 on every iteration until `max_attempts` expires. Always write back to the same state key on both drafter and refiner.

```python
sql_drafter = LlmAgent(
    name="sql_drafter",
    model="gemini-3.8-flash",
    instruction="Output ONLY raw BigQuery Standard SQL for top 5 TheLook categories.",
    output_key="current_sql",
)

sql_refiner = LlmAgent(
    name="sql_refiner",
    model="gemini-3.8-flash",
    instruction="Rewrite this SQL to fix feedback.\nSQL: {current_sql}\nFeedback: {critic_feedback}",
    output_key="current_sql",  # Overwrites Draft 1 so the critic evaluates Draft 2.
)
```

## Reading Fresh Session State After a Run

Never rely on a cached `Session` object created before `runner.run_async()` completed. Always re-fetch the committed session state from `session_service.get_session(...)`.

```python
fresh_session = await runner.session_service.get_session(
    app_name=app_name, user_id=user_id, session_id=session_id
)
assert fresh_session is not None
assert fresh_session.state["loop_attempts"] == 2
```

## Official Documentation

- [Graph Data Handling Guide](https://adk.dev/graphs/data-handling/)
- [Session State Management](https://adk.dev/sessions/state/)
- [ADK Context Guide](https://adk.dev/context/)
- [ADK Events Guide](https://adk.dev/events/)
- [Session Rewind Guide](https://adk.dev/sessions/session/rewind/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
