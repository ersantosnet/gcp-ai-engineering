# Lesson l02_3: Human-in-the-Loop Workflow Checkpoints with `RequestInput`

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.00 (live deterministic graph) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Some decisions in the **TheLook analyst Stage 2** workflow—such as authorizing a 120 MB historical BigQuery backfill scan over `order_items`—cannot be delegated to an autonomous node or left to a blocking `input()` call that holds an HTTP worker thread open for hours. Blocking threads fail across container restarts and break stateless Cloud Run or Agent Engine runtimes.

ADK `2.15` supports true mid-graph checkpointing via **`RequestInput`** (`google.adk.events.RequestInput`) inside a **`@node(rerun_on_resume=True)`** node wrapped in **`App(..., resumability_config=ResumabilityConfig(is_resumable=True))`**. Turn 1 yields an `adk_request_input` pause event and releases the process; Turn 2 resumes the exact `invocation_id` with a typed `FunctionResponse` matching `BackfillApproval`.

## Learning Objectives

1. Pause a running `Workflow` mid-graph by returning `RequestInput(interrupt_id=..., message=..., payload=..., response_schema=BackfillApproval)`.
2. Configure `@node(rerun_on_resume=True)` and `App(..., resumability_config=ResumabilityConfig(is_resumable=True))` so the node re-enters cleanly with `ctx.resume_inputs[INTERRUPT_ID]`.
3. Resume a paused invocation programmatically by passing `invocation_id=paused_inv_id` and `FunctionResponse(id=INTERRUPT_ID, name="adk_request_input", response={...})`.
4. Preserve ADK `2.15`'s internal `NodeInterruptedError` (`BaseException` subclass) by never catching bare `except BaseException:` inside resumable workflows.

## 🧠 Intuition First

### Two-Turn Pause and Resume Mechanics

- **What it does:** Checkpoints graph execution before any irreversible action, emits a structured `adk_request_input` pause event on Turn 1, and replays the checkpoint node with `ctx.resume_inputs` populated on Turn 2.
- **Why you care:** Human approvals can take seconds or days without holding open memory, and rejected requests route cleanly to a cancellation node before touching BigQuery.
- **Knob to turn:** Attach a Pydantic `response_schema` (`BackfillApproval`) to `RequestInput` so UIs and callers supply typed fields (`approved`, `max_mb`, `reviewer_note`), and validate policy ceilings in Python after resume.
- **Python intuition:**

```python
resume_inputs = {"thelook_backfill_budget_gate": {"approved": True, "max_mb": 150}}
ans = resume_inputs.get("thelook_backfill_budget_gate")
route = "pause" if ans is None else ("approved" if ans["approved"] else "rejected")
print(f"decision={ans} -> route={route}")
```

- **Worked example:** Comparing Turn 1 pause state vs. Turn 2 resume outcomes for the TheLook backfill gate (zero LLM calls needed for deterministic approval routing):

| Turn | Caller Action | Emitted Event / Route | `state["backfill_status"]` |
| :-: | :--- | :--- | :--- |
| Turn 1 | User requests 120 MB backfill | `FunctionCall(name="adk_request_input")` | *(absent — paused)* |
| Turn 2 (Approve) | `FunctionResponse({"approved": True, "max_mb": 150})` | `route="approved"` -> `execute_approved_backfill` | `"executed"` |
| Turn 2 (Reject) | `FunctionResponse({"approved": False, "max_mb": 0})` | `route="rejected"` -> `abort_rejected_backfill` | `"cancelled"` |

- **Go deeper:** Review human-in-the-loop permission boundaries in [`06_human_in_the_loop_and_permissions.ipynb`](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb).

## Architecture

```mermaid
sequenceDiagram
    actor Reviewer as On-Call Lead
    participant Runner as InMemoryRunner (Resumable App)
    participant Gate as request_budget_approval
    participant Exec as execute_approved_backfill

    Reviewer->>Runner: Turn 1 - "Request 120 MB backfill"
    Runner->>Gate: Run (interrupt_id not in resume_inputs)
    Gate-->>Runner: RequestInput(interrupt_id, BackfillApproval)
    Runner-->>Reviewer: Pause Event (adk_request_input, invocation_id)
    Reviewer->>Runner: Turn 2 - FunctionResponse(approved=True, max_mb=150) + invocation_id
    Runner->>Gate: Re-enter with ctx.resume_inputs populated
    Gate->>Exec: route="approved"
    Exec-->>Reviewer: "Backfill executed with cap of 150 MB"
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m02_dynamic_and_resilient_graphs/l02_2_retries_timeouts_and_errors/agent.py
+++ m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/agent.py
@@ -1,22 +1,25 @@
-"""Lesson l02_2: Node RetryConfig, timeout, error routing, and ReflectAndRetryToolPlugin."""
+"""Lesson l02_3: Mid-workflow human checkpoint using RequestInput and ResumabilityConfig."""
 
 from __future__ import annotations
 
-import os
 from typing import Any
 
-from google.adk.agents import LlmAgent
 from google.adk.agents.context import Context
-from google.adk.apps import App
-from google.adk.events import Event
-from google.adk.plugins import ReflectAndRetryToolPlugin
-from google.adk.workflow import RetryConfig, Workflow, node
+from google.adk.apps import App, ResumabilityConfig
+from google.adk.events import Event, RequestInput
+from google.adk.workflow import Workflow, node
 from google.genai import types
+from pydantic import BaseModel, Field
 
-MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-MAX_BYTES_BILLED = 100_000_000
-VALID_CATEGORIES = ("Outerwear & Coats", "Jeans", "Sweaters")
+INTERRUPT_ID = "thelook_backfill_budget_gate"
 _CLIENTS: dict[str, Any] = {}
-_RETRY_STATE: dict[str, Any] = {"node_attempts": 0, "tool_attempts": 0, "fail_first_node": True}
+
+
+class BackfillApproval(BaseModel):
+    """Typed human approval response contract for TheLook BigQuery backfill scans."""
+
+    approved: bool = Field(description="True to proceed with the BigQuery backfill scan.")
+    max_mb: int = Field(default=100, description="Approved BigQuery scan ceiling in MB.")
+    reviewer_note: str = Field(default="approved", description="Short justification from reviewer.")
 
 
@@ -29,82 +32,74 @@
 
 
-def reset_retry_state(*, fail_first_node: bool = True) -> None:
-    """Reset deterministic transient fault counters before each run."""
-    _RETRY_STATE.update({"node_attempts": 0, "tool_attempts": 0, "fail_first_node": fail_first_node})
-
-
-def fetch_category_kpi(category: str) -> dict[str, Any]:
-    """Fetch read-only TheLook category revenue; rejects unknown aliases for tool reflection retry."""
-    _RETRY_STATE["tool_attempts"] += 1
-    if category not in VALID_CATEGORIES:
-        raise ValueError(f"Invalid category alias '{category}'; valid values: {', '.join(VALID_CATEGORIES)}")
-    sql = (
-        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
-        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
-        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
-        f"WHERE oi.status = 'Complete' AND p.category = '{category}' GROUP BY p.category LIMIT 1"
-    )
-    client = _CLIENTS.get("bq")
-    if client is not None:
-        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
-    else:
-        from google.cloud import bigquery
-
-        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
-        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
-    return {"category": category, "rows": rows[:3]}
-
-
-@node(
-    retry_config=RetryConfig(max_attempts=3, initial_delay=0.02, backoff_factor=1.5, jitter=0.0),
-    timeout=5.0,
-)
-async def extract_with_retry(node_input: str, ctx: Context) -> Event:
-    """Recover from a transient backend fault via RetryConfig and route corrupt inputs cleanly."""
-    _RETRY_STATE["node_attempts"] += 1
-    if _RETRY_STATE["fail_first_node"] and _RETRY_STATE["node_attempts"] == 1:
-        raise RuntimeError("Transient BigQuery 503 backend error")
-    route = "error" if "corrupt" in str(node_input).lower() else "ok"
+@node(rerun_on_resume=True)
+def request_budget_approval(node_input: str, ctx: Context) -> Event | RequestInput:
+    """Pause Turn 1 with RequestInput; resume Turn 2 and route approved vs rejected."""
+    if INTERRUPT_ID not in ctx.resume_inputs:
+        return RequestInput(
+            interrupt_id=INTERRUPT_ID,
+            message="Approve 120 MB BigQuery backfill scan for TheLook order_items?",
+            payload={
+                "requested_mb": 120,
+                "table": "bigquery-public-data.thelook_ecommerce.order_items",
+            },
+            response_schema=BackfillApproval,
+        )
+    decision = ctx.resume_inputs[INTERRUPT_ID]
+    is_dict = isinstance(decision, dict)
+    approved = bool(decision["approved"] if is_dict else decision.approved)
+    max_mb = int(decision.get("max_mb", 100) if is_dict else decision.max_mb)
+    note = str(decision.get("reviewer_note", "") if is_dict else decision.reviewer_note)
     return Event(
-        output=f"extract_route={route};attempts={_RETRY_STATE['node_attempts']}",
-        route=route,
-        state={"extract_attempts": int(_RETRY_STATE["node_attempts"])},
+        output={"approved": approved, "max_mb": max_mb, "note": note},
+        route="approved" if approved else "rejected",
+        state={
+            "backfill_approved": approved,
+            "approved_max_mb": max_mb,
+            "reviewer_note": note,
+        },
     )
 
 
-resilient_analyst = LlmAgent(
-    name="resilient_analyst",
-    model=MODEL_ID,
-    instruction=(
-        "ROLE:RESILIENT_ANALYST Call fetch_category_kpi for the requested TheLook category "
-        "(valid values: Outerwear & Coats, Jeans, Sweaters) and report revenue concisely."
-    ),
-    tools=[fetch_category_kpi],
-)
-
-
-def degrade_to_cached_kpi(node_input: str) -> Event:
-    """Serve a degraded static KPI notice whenever upstream validation emits route='error'."""
-    msg = "Degraded KPI notice: corrupt input bypassed live query; serving last verified snapshot."
+def execute_approved_backfill(node_input: dict[str, Any]) -> Event:
+    """Record execution after an approved human budget checkpoint."""
+    max_mb = int(node_input.get("max_mb", 100))
+    note = str(node_input.get("note", "approved"))
+    msg = f"Backfill executed with human-approved cap of {max_mb} MB (note: {note})."
     return Event(
         content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
         output=msg,
-        state={"degraded_fallback": True},
+        state={"backfill_status": "executed"},
+    )
+
+
+def abort_rejected_backfill(node_input: dict[str, Any]) -> Event:
+    """Cancel backfill cleanly when the human reviewer rejects the request."""
+    note = str(node_input.get("note", "rejected"))
+    msg = f"Backfill cancelled by human reviewer (note: {note})."
+    return Event(
+        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
+        output=msg,
+        state={"backfill_status": "cancelled"},
     )
 
 
 root_agent = Workflow(
-    name="thelook_resilient_kpi_workflow",
-    description="Multi-layer resilient Workflow with RetryConfig, error route, and tool reflection.",
+    name="thelook_request_input_workflow",
+    description="Resumable Workflow pausing mid-graph via RequestInput for BigQuery budget approval.",
     edges=[
-        ("START", extract_with_retry),
-        (extract_with_retry, {"ok": resilient_analyst, "error": degrade_to_cached_kpi}),
+        ("START", request_budget_approval),
+        (
+            request_budget_approval,
+            {
+                "approved": execute_approved_backfill,
+                "rejected": abort_rejected_backfill,
+            },
+        ),
     ],
 )
 
 app = App(
-    name="l02_2_retries_timeouts_and_errors",
+    name="l02_3_human_input_with_request_input",
     root_agent=root_agent,
-    plugins=[ReflectAndRetryToolPlugin(max_retries=2, throw_exception_if_retry_exceeded=False)],
+    resumability_config=ResumabilityConfig(is_resumable=True),
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Typed Approval Schema & Resumable Gate (`agent.py`):** Checking `INTERRUPT_ID not in ctx.resume_inputs` separates Turn 1 (return `RequestInput`) from Turn 2 (read reviewer payload and emit `route="approved"` or `route="rejected"`).

```python
from google.adk.apps import App, ResumabilityConfig
from google.adk.events import Event, RequestInput
from google.adk.workflow import Workflow, node


@node(rerun_on_resume=True)
def request_budget_approval(node_input: str, ctx: Context) -> Event | RequestInput:
    if INTERRUPT_ID not in ctx.resume_inputs:
        return RequestInput(
            interrupt_id=INTERRUPT_ID,
            message="Approve 120 MB BigQuery backfill scan for TheLook order_items?",
            payload={
                "requested_mb": 120,
                "table": "bigquery-public-data.thelook_ecommerce.order_items",
            },
            response_schema=BackfillApproval,
        )
    decision = ctx.resume_inputs[INTERRUPT_ID]
    is_dict = isinstance(decision, dict)
    approved = bool(decision["approved"] if is_dict else decision.approved)
    max_mb = int(decision.get("max_mb", 100) if is_dict else decision.max_mb)
    note = str(decision.get("reviewer_note", "") if is_dict else decision.reviewer_note)
    return Event(
        output={"approved": approved, "max_mb": max_mb, "note": note},
        route="approved" if approved else "rejected",
        state={
            "backfill_approved": approved,
            "approved_max_mb": max_mb,
            "reviewer_note": note,
        },
    )
```

2. **Resumable `App` Envelope (`agent.py`):** Wrapping `root_agent` in `App(name=..., root_agent=root_agent, resumability_config=ResumabilityConfig(is_resumable=True))` enables ADK's checkpoint persistence across turns.

```python
app = App(
    name="l02_3_human_input_with_request_input",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

3. **Programmatic Two-Turn Resume (`demo.py`):** `run_pause_and_resume` captures `paused_inv_id` from Turn 1's `adk_request_input` call, asserts `"backfill_status"` is still absent while paused, then resumes the exact `invocation_id` with a `FunctionResponse`.

## Run It

```bash
# Live default (deterministic resumable graph)
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) runs a full Turn 1 -> Turn 2 rejection cycle (`{"approved": False, "max_mb": 0, "reviewer_note": "Over daily budget"}`), verifying `route == "rejected"` and `backfill_status == "cancelled"`. It also inspects `NodeInterruptedError` to confirm it inherits from `BaseException` rather than `Exception`—meaning a bare `except BaseException:` block would swallow ADK's internal pause signal.

## Cost and Cleanup

- **LLM guardrail:** This checkpoint workflow uses `0` LLM calls (\$0.00 live and offline) while keeping `RunConfig(max_llm_calls=12)` active in `demo.py`.
- **Cloud resources:** Zero mutable GCP resources are provisioned; confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_capped_approval_app(max_allowed_mb=500)` so even an `approved=True` response is routed to `"rejected"` if `max_mb > 500`. Verify both `150 MB` (approved) and `900 MB` (rejected) paths against `solution.py`:

```bash
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/exercise.py
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l02_2_retries_timeouts_and_errors`](../l02_2_retries_timeouts_and_errors/README.md) (`RetryConfig`, `NodeTimeoutError`, and `App` plugins).
- **Next lesson:** [`l02_4_testing_workflows`](../l02_4_testing_workflows/README.md) (systematic workflow regression testing with `InMemoryRunner`, `ScriptedLlm`, and ADK conformance status).
- **Companion Reference Hubs:** [Module 02 Overview](../README.md) | [Lecture 02](../../lectures/02_dynamic_resilient_and_human_interruptible_graphs.md) | [Architecture 02](../../architectures/02_dynamic_resilient_and_resumable_graph_topology.md) | [Cheatsheet 04](../../cheatsheets/04_hitl_lro_resume_and_event_tools.md).

## Official Documentation

- [ADK Workflow Human Input](https://adk.dev/graphs/human-input/)
- [ADK Runtime Resume](https://adk.dev/runtime/resume/)
- [ADK Session Rewind](https://adk.dev/sessions/session/rewind/)
- [ADK Tool Confirmation](https://adk.dev/tools-custom/confirmation/)

## Go Deeper

- [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)
- [See Also: ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
