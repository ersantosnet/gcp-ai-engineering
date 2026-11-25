# Lesson l01_2: Durable Resumable Graphs Across Process Restarts

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI, Agent Runtime Sessions

## Why This Matters

An approval gate for a 90-day TheLook `order_items` partition backfill can wait minutes or hours for an on-call data engineer to sign off. Meanwhile, Cloud Run scales containers down to zero and Agent Runtime cycles workers—destroying any `InMemoryRunner` state held in RAM. If your workflow cannot checkpoint mid-graph to durable storage, every restart either loses the pending approval or re-runs expensive upstream LLM classification nodes.

ADK `2.15` pairs **`App(resumability_config=ResumabilityConfig(is_resumable=True))`** with `FunctionNode(func=..., rerun_on_resume=True)`, public **`RequestInput`** suspension events, and durable session backends (`DatabaseSessionService` locally or `VertexAiSessionService` in production). Process 1 classifies the request and suspends cleanly; Process 2 starts from a fresh `Runner` on the same database, resumes directly at the suspended node via `invocation_id`, and finishes without re-invoking the upstream classifier.

## Learning Objectives

1. Configure `App(resumability_config=ResumabilityConfig(is_resumable=True))` around a multi-branch `Workflow` using named nodes and `FunctionNode(func=..., rerun_on_resume=True)`.
2. Detect workflow suspension exclusively through public `event.get_function_calls()` (`fc.name == "adk_request_input"`) without importing private ADK helper modules.
3. Prove true cross-process durability by closing `Runner #1` + `DatabaseSessionService #1` and resuming `invocation_id` from a brand-new `DatabaseSessionService #2` + `Runner #2` against the same SQLite checkpoint store.
4. Confirm upstream LLM nodes (`thelook_ops_classifier`) do not re-execute when a checkpointed node resumes.

## 🧠 Intuition First

### Checkpointed State Machine vs. Ephemeral Memory

- **What it does:** Serializes the exact graph frontier, node outputs, and pending `adk_request_input` interrupt ID into the session event log so any new worker process can resume from the interrupted node.
- **Why you care:** Zero wasted LLM tokens on replay, zero duplicate side effects on upstream nodes, and full survivability across Cloud Run scale-to-zero or pod rescheduling.
- **Knob to turn:** Set `rerun_on_resume=True` on the suspending `FunctionNode` so ADK re-enters that node with `ctx.resume_inputs[interrupt_id]` populated, while upstream nodes stay skipped.
- **Python intuition:**

```python
# illustrative
upstream_cost_usd = 0.018
restarts_during_wait = 3
without_checkpoint = upstream_cost_usd * (1 + restarts_during_wait)
with_checkpoint = upstream_cost_usd
print(f"without_checkpoint=${without_checkpoint:.3f} vs with_checkpoint=${with_checkpoint:.3f}")
```

- **Worked example:** Comparing session persistence backends for a 4-hour backfill approval wait across 1,000 workflows/month (referencing `adk_lab/pricing.json` storage at \$0.30/GiB-month):

| Session Backend | Survives Process Restart? | Classifier Re-Runs on Resume? | Primary Deployment Target |
| :--- | :---: | :---: | :--- |
| `InMemorySessionService` | No | N/A (session lost) | Ephemeral unit tests only |
| `DatabaseSessionService` (`sqlite+aiosqlite` / Cloud SQL) | Yes | 0 | Local CI durability proof & Cloud Run + Cloud SQL |
| `VertexAiSessionService` (`agentengine://`) | Yes | 0 | Production Vertex AI Agent Runtime |

- **Go deeper:** Review session persistence mechanics in [`03_memory_and_state.ipynb`](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb) and HITL approval patterns in [`06_human_in_the_loop_and_permissions.ipynb`](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb).

## Architecture

```mermaid
sequenceDiagram
    participant U as DataOps Engineer
    participant R1 as Process 1 (Runner #1)
    participant DB as Durable Session DB
    participant R2 as Process 2 (Runner #2)

    U->>R1: Backfill 90 days of order_items
    R1->>R1: thelook_ops_classifier -> SCHEMA_BACKFILL
    R1->>R1: route_ops -> backfill_approval_gate
    R1->>DB: Persist checkpoint + adk_request_input(backfill_approval)
    R1-->>U: Suspended (invocation_id, interrupt_id)
    Note over R1,R2: Process 1 exits and DB connection is disposed
    U->>R2: FunctionResponse(adk_request_input, result="APPROVE") + invocation_id
    R2->>DB: Reload checkpointed session & frontier
    R2->>R2: Re-enter backfill_approval_gate ONLY (classifier skipped)
    R2-->>U: Durable backfill decision=APPROVE (executed)
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/agent.py
+++ m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/agent.py
@@ -1,90 +1,102 @@
-"""Lesson l01_1: Custom BaseAgent implementing a 3-tier Vertex AI model cascade."""
+"""Lesson l01_2: Durable resumable Workflow surviving full Runner/process restarts."""
 
 from __future__ import annotations
 
 import os
-from collections.abc import AsyncGenerator
 
-from google.adk.agents import BaseAgent, InvocationContext, LlmAgent
-from google.adk.events import Event, EventActions
+from google.adk.agents import LlmAgent
+from google.adk.agents.context import Context
+from google.adk.apps import App, ResumabilityConfig
+from google.adk.events import Event, EventActions, RequestInput
+from google.adk.workflow import FunctionNode, Workflow
+from google.genai import types
 
-LITE_MODEL = os.getenv("GEMINI_LITE_MODEL", "").strip() or "gemini-3.5-flash-lite"
-FLASH_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-PRO_MODEL = os.getenv("GEMINI_PRO_MODEL", "").strip() or "gemini-4-argon"
+MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
+INTERRUPT_ID = "backfill_approval"
 
-lite_analyst = LlmAgent(
-    name="thelook_lite_analyst",
-    model=LITE_MODEL,
+classifier = LlmAgent(
+    name="thelook_ops_classifier",
+    model=MODEL_ID,
     instruction=(
-        "[TIER:LITE] Answer simple TheLook catalog lookups concisely. "
-        "If the request asks for multi-step KPI reasoning or cohort elasticity, reply strictly with ESCALATE_FLASH."
+        'Classify the TheLook data-ops request into exactly one label: '
+        '"SCHEMA_BACKFILL", "POLICY_AUDIT", or "STANDARD_KPI". Output only the label.'
     ),
-)
-
-flash_analyst = LlmAgent(
-    name="thelook_flash_analyst",
-    model=FLASH_MODEL,
-    instruction=(
-        "[TIER:FLASH] Answer standard TheLook SQL and category KPI synthesis queries. "
-        "If the request asks for multi-quarter cohort LTV elasticity or executive anomaly attribution, reply strictly with ESCALATE_PRO."
-    ),
-)
-
-pro_analyst = LlmAgent(
-    name="thelook_pro_analyst",
-    model=PRO_MODEL,
-    instruction=(
-        "[TIER:PRO] Provide a rigorous executive TheLook cohort LTV elasticity breakdown "
-        "comparing Outerwear & Coats versus Jeans with concrete actionable recommendations."
-    ),
+    output_key="ops_route",
 )
 
 
-class TheLookCascadeAgent(BaseAgent):
-    """Deterministic 3-tier model cascade (Flash-Lite -> Flash -> Argon) with persisted state_delta."""
-
-    lite_agent: LlmAgent
-    flash_agent: LlmAgent
-    pro_agent: LlmAgent
-
-    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
-        trace: list[str] = []
-        tiers = (
-            ("lite", self.lite_agent, "ESCALATE_FLASH"),
-            ("flash", self.flash_agent, "ESCALATE_PRO"),
-        )
-        for stage, tier_agent, marker in tiers:
-            trace.append(stage)
-            buffered = [ev async for ev in tier_agent.run_async(ctx)]
-            text = "".join(
-                part.text
-                for ev in buffered
-                if ev.content and ev.content.parts
-                for part in ev.content.parts
-                if getattr(part, "text", None)
-            )
-            if marker not in text:
-                yield Event(
-                    author=self.name,
-                    actions=EventActions(state_delta={"selected_tier": stage, "cascade_trace": list(trace)}),
-                )
-                for ev in buffered:
-                    yield ev
-                return
-        trace.append("pro")
-        yield Event(
-            author=self.name,
-            actions=EventActions(state_delta={"selected_tier": "pro", "cascade_trace": list(trace)}),
-        )
-        async for ev in self.pro_agent.run_async(ctx):
-            yield ev
+def route_ops(node_input: str) -> Event:
+    """Deterministically route classifier output into one of three named ops handlers."""
+    upper = str(node_input).upper()
+    route = (
+        "SCHEMA_BACKFILL"
+        if "SCHEMA_BACKFILL" in upper
+        else ("POLICY_AUDIT" if "POLICY_AUDIT" in upper else "STANDARD_KPI")
+    )
+    return Event(output=route, route=route, state={"ops_route": route})
 
 
-root_agent = TheLookCascadeAgent(
-    name="thelook_model_cascade",
-    description="Deterministic 3-tier Vertex AI model cascade for TheLook Stage 3 analytics.",
-    lite_agent=lite_analyst,
-    flash_agent=flash_analyst,
-    pro_agent=pro_analyst,
-    sub_agents=[lite_analyst, flash_analyst, pro_analyst],
+def standard_kpi_handler(node_input: str) -> Event:
+    """Execute lightweight TheLook KPI refresh without human suspension."""
+    msg = f"Completed STANDARD_KPI refresh for TheLook ({node_input})."
+    return Event(
+        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
+        output=msg,
+        actions=EventActions(state_delta={"ops_status": "completed"}),
+    )
+
+
+def policy_audit_handler(node_input: str) -> Event:
+    """Record TheLook governance policy audit completion."""
+    msg = f"Completed POLICY_AUDIT inspection for TheLook ({node_input})."
+    return Event(
+        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
+        output=msg,
+        actions=EventActions(state_delta={"ops_status": "audited"}),
+    )
+
+
+def backfill_approval_gate(node_input: str, ctx: Context) -> Event | RequestInput:
+    """Suspend Turn 1 via RequestInput; resume in a fresh process via ctx.resume_inputs."""
+    resume_val = ctx.resume_inputs.get(INTERRUPT_ID)
+    if resume_val is None:
+        return RequestInput(
+            interrupt_id=INTERRUPT_ID,
+            message="Approve 90-day TheLook order_items partition backfill?",
+            payload={"route": str(node_input), "partitions_days": 90},
+        )
+    raw = resume_val.get("result", resume_val) if isinstance(resume_val, dict) else resume_val
+    decision = str(raw).strip().upper()
+    outcome = "executed" if decision == "APPROVE" else "blocked"
+    msg = f"Durable backfill decision={decision}: 90-day TheLook order_items backfill {outcome}."
+    return Event(
+        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
+        output=msg,
+        actions=EventActions(state_delta={"backfill_decision": decision, "ops_status": outcome}),
+    )
+
+
+root_agent = Workflow(
+    name="thelook_durable_ops_workflow",
+    description="Resumable multi-branch TheLook data-ops graph surviving process restarts.",
+    edges=[
+        ("START", classifier, route_ops),
+        (
+            route_ops,
+            {
+                "SCHEMA_BACKFILL": FunctionNode(
+                    func=backfill_approval_gate,
+                    rerun_on_resume=True,
+                ),
+                "POLICY_AUDIT": policy_audit_handler,
+                "STANDARD_KPI": standard_kpi_handler,
+            },
+        ),
+    ],
 )
+
+app = App(
+    name="thelook_durable_ops_app",
+    root_agent=root_agent,
+    resumability_config=ResumabilityConfig(is_resumable=True),
+)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Named Routing & Resumable Gate Node (`agent.py`):** Every node in `Workflow` is a named Python function (never a `lambda`), and `backfill_approval_gate` checks `ctx.resume_inputs.get(INTERRUPT_ID)` to decide whether to suspend via `RequestInput` or complete the backfill.

```python
from google.adk.agents.context import Context
from google.adk.events import Event, EventActions, RequestInput

def backfill_approval_gate(node_input: str, ctx: Context) -> Event | RequestInput:
    resume_val = ctx.resume_inputs.get(INTERRUPT_ID)
    if resume_val is None:
        return RequestInput(
            interrupt_id=INTERRUPT_ID,
            message="Approve 90-day TheLook order_items partition backfill?",
            payload={"route": str(node_input), "partitions_days": 90},
        )
    raw = resume_val.get("result", resume_val) if isinstance(resume_val, dict) else resume_val
    decision = str(raw).strip().upper()
    outcome = "executed" if decision == "APPROVE" else "blocked"
    msg = f"Durable backfill decision={decision}: 90-day TheLook order_items backfill {outcome}."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
        actions=EventActions(state_delta={"backfill_decision": decision, "ops_status": outcome}),
    )
```

2. **`FunctionNode` + Resumable `App` Wrapper (`agent.py`):** Wrapping `backfill_approval_gate` in `FunctionNode(func=backfill_approval_gate, rerun_on_resume=True)` and enabling `ResumabilityConfig(is_resumable=True)` activates durable checkpointing.

```python
from google.adk.apps import App, ResumabilityConfig
from google.adk.workflow import FunctionNode, Workflow

root_agent = Workflow(
    name="thelook_durable_ops_workflow",
    description="Resumable multi-branch TheLook data-ops graph surviving process restarts.",
    edges=[
        ("START", classifier, route_ops),
        (
            route_ops,
            {
                "SCHEMA_BACKFILL": FunctionNode(
                    func=backfill_approval_gate,
                    rerun_on_resume=True,
                ),
                "POLICY_AUDIT": policy_audit_handler,
                "STANDARD_KPI": standard_kpi_handler,
            },
        ),
    ],
)

app = App(
    name="thelook_durable_ops_app",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

3. **Public Suspension Detection & Two-Process Resume (`demo.py`):** `_find_request_input_call` scans `ev.get_function_calls()` for `adk_request_input`, disposes `DatabaseSessionService #1`, constructs `DatabaseSessionService #2` on the same SQLite path, and asserts `"thelook_ops_classifier"` never appears in Process 2 event authors.

## Run It

```bash
# Live default on Google Cloud Vertex AI (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/demo.py

# Deterministic offline CI mode (zero cloud calls; full two-process SQLite restart proof)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/demo.py --offline

# Inspect the durable Workflow in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) builds a probe `App` with `ResumabilityConfig(is_resumable=False)` and then creates a fresh `InMemoryRunner` simulating a container restart. It demonstrates both failure modes directly: non-resumable apps cannot checkpoint `RequestInput` interrupts, and a fresh `InMemorySessionService` returns `None` for the prior session—proving why both `is_resumable=True` and durable session storage are mandatory.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` sets `RunConfig(max_llm_calls=20)` (only 1 classifier LLM call runs in Process 1; Process 2 uses 0 LLM calls on resume).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.02 live on Vertex AI. Local SQLite DB files live inside `tempfile.TemporaryDirectory()` and are automatically deleted on exit.
- **Cleanup check:** Confirm zero active cloud ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `resume_durable_workflow(db_url, invocation_id, interrupt_id, decision)` so a fresh `DatabaseSessionService` + `Runner` handles both `"APPROVE"` and `"REJECT"` outcomes cleanly without re-running the upstream classifier. Verify against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/exercise.py
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l01_1_custom_base_agent_model_cascade`](../l01_1_custom_base_agent_model_cascade/README.md) (custom `BaseAgent` control flow and persisted `state_delta`).
- **Next lesson:** [`l01_3_structured_payload_approvals`](../l01_3_structured_payload_approvals/README.md) (dynamic tool-level confirmation carrying validated structured approval payloads).
- **Companion Reference Hubs:** [Module 01 Overview](../README.md) | [Lecture 01](../../lectures/01_custom_base_agents_durable_resumability_and_hitl.md) | [Architecture 01](../../architectures/01_custom_base_agent_and_durable_resumability_topology.md) | [Cheatsheet 01](../../cheatsheets/01_app_runconfig_resumability_and_base_agent.md).

## Official Documentation

- [ADK Runtime Resumability](https://adk.dev/runtime/resume/)
- [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)
- [Managing Sessions with ADK on Agent Runtime](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sessions/manage-with-adk)

## Go Deeper

- [Memory and Session State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
