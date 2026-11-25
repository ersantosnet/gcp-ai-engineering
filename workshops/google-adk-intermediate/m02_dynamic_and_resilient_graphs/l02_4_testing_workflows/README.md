# Lesson l02_4: Testing Multi-Branch Workflows Deterministically

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Every conditional branch, converging audit node, and session-state invariant in a **TheLook analyst Stage 2** workflow represents a regression risk if changes are only checked by manually chatting with an agent. Relying exclusively on live LLM calls in CI introduces flakiness, latency, and unpredictable billing, while untested `DEFAULT_ROUTE` branches often break silently during refactors.

ADK `2.15` pairs `InMemoryRunner` cleanly with `adk_lab.offline.ScriptedLlm` (`turns_by_agent`) and `adk_lab.demo.evaluate_expectations()` so every branch of a multi-path `Workflow` runs deterministically in milliseconds with zero network traffic. This lesson also clarifies the real ADK `2.15` status of `adk conformance test --mode replay` (replay works on pre-recorded fixtures, while `adk conformance record` is still WIP and `--mode live` is unimplemented in ADK `2.15`), explaining why `ScriptedLlm` + `adk_lab.fakes` remains the primary CI testing pattern.

## Learning Objectives

1. Structure a multi-branch converging `Workflow` (`parse_kpi_delta -> {alert, DEFAULT_ROUTE} -> audit_record_node`) so every branch and state key is independently testable.
2. Isolate branch tests across separate `InMemoryRunner` sessions using `turns_by_agent` keyed on unique role tags (`ROLE:INCIDENT_BRIEF`, `ROLE:ROUTINE_BRIEF`).
3. Validate emitted routes (`e.actions.route`), state deltas, and negative regression failure cases with `adk_lab.demo.evaluate_expectations()`.
4. Explain when to use `InMemoryRunner` + `ScriptedLlm` versus `adk conformance test --mode replay` in ADK `2.15`.

## 🧠 Intuition First

### Branch Coverage and Negative Assertion Proof

- **What it does:** Executes every workflow path inside isolated in-memory sessions with scripted per-agent responses, verifying both positive contracts (`route == "alert"`, `audit_logged == True`) and negative checks (confirming a broken route actually fails CI).
- **Why you care:** A test harness that never fails on a wrong route provides false confidence; pairing branch coverage with negative verification catches routing regressions immediately on every pull request.
- **Knob to turn:** Use `turns_by_agent` (not positional `turns`) whenever a graph contains branches or parallel nodes so adding a test case for one branch never shifts turn indices for another.
- **Python intuition:**

```python
branches = [("ALERT: spike", "alert"), ("Routine check", "routine")]
for prompt, want in branches:
    got = "alert" if "alert" in prompt.lower() else "routine"
    assert got == want, f"Regression: {got} != {want}"
print(f"Verified {len(branches)}/{len(branches)} workflow branches deterministically.")
```

- **Worked example:** Comparing CI testing strategies for ADK `2.15` multi-branch workflows (`gemini-3.8-flash` live vs. offline CI):

| Strategy | Network / Cost | Branch Determinism | ADK `2.15` Status | Best Use |
| :--- | :---: | :---: | :--- | :--- |
| `InMemoryRunner` + `ScriptedLlm` + `adk_lab.fakes` | \$0.00 / offline | 100% deterministic | Primary GA CI harness | Per-PR unit & branch regression tests |
| `adk conformance test --mode replay` | \$0.00 / offline | Fixture replay | Replay ready (`record` WIP; `--mode live` unimplemented) | Replaying saved ADK session recordings |
| Curated live smoke (`--live-gcp`) | \$0.01–\$0.05 / run | Model-dependent | Live Vertex AI / BigQuery | Pre-release integration verification |

- **Go deeper:** Review CI regression evaluation gates in [`05_regression_evals_in_ci.ipynb`](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb).

## Architecture

```mermaid
flowchart LR
    S["START<br/>KPI Delta Input"] --> P["parse_kpi_delta<br/>route: alert or routine"]
    P -->|"route: alert"| I["incident_brief_agent<br/>ROLE:INCIDENT_BRIEF"]
    P -->|"DEFAULT_ROUTE"| R["routine_brief_agent<br/>ROLE:ROUTINE_BRIEF"]
    I --> A["audit_record_node<br/>audit_logged=True, final_route"]
    R --> A
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/agent.py
+++ m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/agent.py
@@ -1,25 +1,17 @@
-"""Lesson l02_3: Mid-workflow human checkpoint using RequestInput and ResumabilityConfig."""
+"""Lesson l02_4: Testable multi-branch TheLook KPI triage Workflow for CI regression testing."""
 
 from __future__ import annotations
 
+import os
 from typing import Any
 
+from google.adk.agents import LlmAgent
 from google.adk.agents.context import Context
-from google.adk.apps import App, ResumabilityConfig
-from google.adk.events import Event, RequestInput
-from google.adk.workflow import Workflow, node
+from google.adk.events import Event
+from google.adk.workflow import DEFAULT_ROUTE, Workflow
 from google.genai import types
-from pydantic import BaseModel, Field
 
-INTERRUPT_ID = "thelook_backfill_budget_gate"
+MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 _CLIENTS: dict[str, Any] = {}
-
-
-class BackfillApproval(BaseModel):
-    """Typed human approval response contract for TheLook BigQuery backfill scans."""
-
-    approved: bool = Field(description="True to proceed with the BigQuery backfill scan.")
-    max_mb: int = Field(default=100, description="Approved BigQuery scan ceiling in MB.")
-    reviewer_note: str = Field(default="approved", description="Short justification from reviewer.")
 
 
@@ -32,74 +24,57 @@
 
 
-@node(rerun_on_resume=True)
-def request_budget_approval(node_input: str, ctx: Context) -> Event | RequestInput:
-    """Pause Turn 1 with RequestInput; resume Turn 2 and route approved vs rejected."""
-    if INTERRUPT_ID not in ctx.resume_inputs:
-        return RequestInput(
-            interrupt_id=INTERRUPT_ID,
-            message="Approve 120 MB BigQuery backfill scan for TheLook order_items?",
-            payload={
-                "requested_mb": 120,
-                "table": "bigquery-public-data.thelook_ecommerce.order_items",
-            },
-            response_schema=BackfillApproval,
-        )
-    decision = ctx.resume_inputs[INTERRUPT_ID]
-    is_dict = isinstance(decision, dict)
-    approved = bool(decision["approved"] if is_dict else decision.approved)
-    max_mb = int(decision.get("max_mb", 100) if is_dict else decision.max_mb)
-    note = str(decision.get("reviewer_note", "") if is_dict else decision.reviewer_note)
+def parse_kpi_delta(node_input: str, ctx: Context) -> Event:
+    """Classify a TheLook KPI delta into explicit 'alert' or unmapped 'routine' route."""
+    text = str(node_input)
+    lowered = text.lower()
+    route = "alert" if any(tok in lowered for tok in ("alert", "spike", "drop")) else "routine"
     return Event(
-        output={"approved": approved, "max_mb": max_mb, "note": note},
-        route="approved" if approved else "rejected",
-        state={
-            "backfill_approved": approved,
-            "approved_max_mb": max_mb,
-            "reviewer_note": note,
-        },
+        output=f"triage_route={route}",
+        route=route,
+        state={"triage_route": route, "raw_metric": text},
     )
 
 
-def execute_approved_backfill(node_input: dict[str, Any]) -> Event:
-    """Record execution after an approved human budget checkpoint."""
-    max_mb = int(node_input.get("max_mb", 100))
-    note = str(node_input.get("note", "approved"))
-    msg = f"Backfill executed with human-approved cap of {max_mb} MB (note: {note})."
-    return Event(
-        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
-        output=msg,
-        state={"backfill_status": "executed"},
-    )
+incident_brief_agent = LlmAgent(
+    name="incident_brief_agent",
+    model=MODEL_ID,
+    instruction="ROLE:INCIDENT_BRIEF Write a 1-sentence ALERT brief for TheLook:\n{raw_metric}",
+    output_key="triage_brief",
+)
+
+routine_brief_agent = LlmAgent(
+    name="routine_brief_agent",
+    model=MODEL_ID,
+    instruction="ROLE:ROUTINE_BRIEF Write a 1-sentence ROUTINE brief for TheLook:\n{raw_metric}",
+    output_key="triage_brief",
+)
 
 
-def abort_rejected_backfill(node_input: dict[str, Any]) -> Event:
-    """Cancel backfill cleanly when the human reviewer rejects the request."""
-    note = str(node_input.get("note", "rejected"))
-    msg = f"Backfill cancelled by human reviewer (note: {note})."
+def audit_record_node(node_input: str, ctx: Context) -> Event:
+    """Converging terminal audit node stamping audit_logged and final_route into state."""
+    route = str(ctx.state.get("triage_route", "unknown"))
+    brief = str(ctx.state.get("triage_brief", node_input))
+    final_msg = f"[audit:{route}] {brief}"
     return Event(
-        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
-        output=msg,
-        state={"backfill_status": "cancelled"},
+        content=types.Content(role="model", parts=[types.Part.from_text(text=final_msg)]),
+        output=final_msg,
+        state={"audit_logged": True, "final_route": route},
     )
 
 
 root_agent = Workflow(
-    name="thelook_request_input_workflow",
-    description="Resumable Workflow pausing mid-graph via RequestInput for BigQuery budget approval.",
+    name="thelook_testable_kpi_workflow",
+    description="Multi-branch KPI triage workflow designed for deterministic branch regression tests.",
     edges=[
-        ("START", request_budget_approval),
+        ("START", parse_kpi_delta),
         (
-            request_budget_approval,
+            parse_kpi_delta,
             {
-                "approved": execute_approved_backfill,
-                "rejected": abort_rejected_backfill,
+                "alert": incident_brief_agent,
+                DEFAULT_ROUTE: routine_brief_agent,
             },
         ),
+        (incident_brief_agent, audit_record_node),
+        (routine_brief_agent, audit_record_node),
     ],
 )
-
-app = App(
-    name="l02_3_human_input_with_request_input",
-    root_agent=root_agent,
-    resumability_config=ResumabilityConfig(is_resumable=True),
-)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Converging Testable Graph (`agent.py`):** Both `"alert"` (`incident_brief_agent`) and `DEFAULT_ROUTE` (`routine_brief_agent`) converge onto `audit_record_node`, which stamps `audit_logged=True` and `final_route` into session state so tests can verify end-to-end graph completion on every branch.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import DEFAULT_ROUTE, Workflow

root_agent = Workflow(
    name="thelook_testable_kpi_workflow",
    description="Multi-branch KPI triage workflow designed for deterministic branch regression tests.",
    edges=[
        ("START", parse_kpi_delta),
        (
            parse_kpi_delta,
            {
                "alert": incident_brief_agent,
                DEFAULT_ROUTE: routine_brief_agent,
            },
        ),
        (incident_brief_agent, audit_record_node),
        (routine_brief_agent, audit_record_node),
    ],
)
```

2. **Per-Agent Scripted Fixtures (`offline_script.json`):** `turns_by_agent` defines isolated scripts for `ROLE:INCIDENT_BRIEF` and `ROLE:ROUTINE_BRIEF` so running the `"alert"` test and the `"routine"` test in sequence never collides.
3. **Negative Regression Verification (`demo.py`):** Stage 5 invokes `adk_lab.demo.evaluate_expectations()` with an intentionally mismatched `route_taken="alert"` contract on a `"routine"` run and asserts it returns `2` failure messages.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) runs the `"routine"` (`DEFAULT_ROUTE`) path in an isolated session (`routine_case`) and feeds the resulting events and state into `evaluate_expectations({"route_taken": "alert", "state_equals": {"final_route": "alert"}}, ...)`. Asserting `len(failures) == 2` proves the verification harness genuinely fails when a workflow routes to the wrong branch.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (`1` LLM call per branch).
- **Measured cost:** \$0.00 in `--offline` CI mode; \$0.01–\$0.02 in live Vertex AI mode. Zero persistent cloud resources are created.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `assert_workflow_route` and `assert_state_contract`. Then compare against `solution.py`, which runs parameterized `"alert"` and `"routine"` test cases in isolated sessions and verifies zero state bleed between them:

```bash
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/exercise.py
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l02_3_human_input_with_request_input`](../l02_3_human_input_with_request_input/README.md) (resumable checkpoints and two-turn execution).
- **Next lesson:** [`l03_1_llm_routing_with_transfer`](../../m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/README.md) (LLM-driven conversational delegation with `transfer_to_agent`).
- **Companion Reference Hubs:** [Module 02 Overview](../README.md) | [Lecture 02](../../lectures/02_dynamic_resilient_and_human_interruptible_graphs.md) | [Architecture 02](../../architectures/02_dynamic_resilient_and_resumable_graph_topology.md) | [Cheatsheet 01](../../cheatsheets/01_workflow_edges_routes_and_node_types.md).

## Official Documentation

- [ADK Agent Evaluation Overview](https://adk.dev/evaluate/)
- [ADK Evaluation Criteria](https://adk.dev/evaluate/criteria/)
- [ADK Graph Routes](https://adk.dev/graphs/routes/)
- [ADK Graphs Overview](https://adk.dev/graphs/)

## Go Deeper

- [Regression Evals in CI](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb)
- [Agent and Trajectory Evals](../../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb)
- [See Also: ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
