# Lesson l01_3: Structured Payload Approvals with Full Turn 2 Resume

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

A binary yes/no confirmation prompt is rarely enough for regulated enterprise data exports. When a TheLook analyst asks to export more than `10,000` customer or order rows from `adk_workshop.thelook_orders_copy`, Finance and Data Governance require an auditable approval ticket (`approval_code`) and chargeback code (`cost_center`) bound directly to the resumed tool invocation.

ADK `2.15` supports dynamic structured-payload HITL inside any tool receiving `tool_context: ToolContext`. On Stage 1, the tool calls `tool_context.request_confirmation(hint=..., payload={"approval_code": "", "cost_center": ""})`, emitting an `adk_request_confirmation` function call and populating `event.actions.requested_tool_confirmations`. On Stage 2, the caller resumes `invocation_id` with a `FunctionResponse` carrying `{"confirmed": True, "payload": {"approval_code": "TL-4821", "cost_center": "FIN-09"}}`, and the tool validates every field on `tool_context.tool_confirmation.payload` before authorizing the export.

## Learning Objectives

1. Trigger conditional runtime confirmation inside a Python tool using `tool_context.request_confirmation(hint=..., payload={...})` only when `row_limit > 10_000`.
2. Inspect Turn 1 suspension accurately via `event.get_function_calls()` (`fc.name == "adk_request_confirmation"`) and `event.actions.requested_tool_confirmations`.
3. Execute a complete Stage 2 resume sending `FunctionResponse(id=conf_fc_id, name="adk_request_confirmation", response={"confirmed": True, "payload": ...})` with `invocation_id=paused_inv`.
4. Reject invalid or tampered Turn 2 approval payloads deterministically inside the resumed tool call without executing the export.

## 🧠 Intuition First

### Two-Phase Tool Execution with Payload Validation

- **What it does:** Splits sensitive tool calls into a pre-flight pause phase (`tool_confirmation is None`) that declares required operator metadata, and a post-approval execution phase (`tool_confirmation is not None`) that validates the submitted payload before mutating state or exporting rows.
- **Why you care:** Enforces separation of duties—the model supplies table and row count, while the out-of-band human approver supplies the ticket and cost center, preventing prompt injection from self-approving bulk extracts.
- **Knob to turn:** Adjust `BULK_EXPORT_THRESHOLD` (e.g., `10_000` rows) so small exploratory previews remain instant while bulk extracts require structured sign-off.
- **Python intuition:**

```python
# illustrative
def needs_approval(row_limit: int, threshold: int = 10_000) -> bool:
    return row_limit > threshold

for rows in (250, 10_000, 25_000):
    print(f"rows={rows:>6} -> structured_approval_required={needs_approval(rows)}")
```

- **Worked example:** Comparing binary confirmation (`google-adk-intermediate` `l05_1`) vs. dynamic structured payload confirmation (`l01_3`):

| HITL Mechanism | Trigger Location | Operator Input Collected | Audit Artifact Written |
| :--- | :--- | :--- | :--- |
| `FunctionTool(require_confirmation=...)` | Tool wrapper pre-call | Boolean (`confirmed: true/false`) | Approval boolean only |
| `tool_context.request_confirmation(payload=...)` | Inside tool logic (runtime data-aware) | Structured JSON (`approval_code`, `cost_center`) | Validated ticket + chargeback cost center in session state |

- **Go deeper:** Review human-in-the-loop permission boundaries in [`06_human_in_the_loop_and_permissions.ipynb`](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb) and delegated approval demos in [`demos/adk-subagent-permissions`](../../../../demos/adk-subagent-permissions/README.md).

## Architecture

```mermaid
sequenceDiagram
    participant U as Analyst / Approval UI
    participant R as ADK Runner (Resumable App)
    participant T as export_thelook_cohort

    U->>R: Turn 1 — Export 25,000 rows from thelook_orders_copy
    R->>T: Invoke tool (tool_confirmation = None)
    T->>R: tool_context.request_confirmation(payload={approval_code, cost_center})
    R-->>U: Event(adk_request_confirmation + actions.requested_tool_confirmations)
    Note over U,R: Operator reviews request & enters TL-4821 / FIN-09
    U->>R: Turn 2 — FunctionResponse(adk_request_confirmation, confirmed=True, payload)
    R->>T: Re-enter tool with tool_confirmation populated
    T->>T: Validate approval_code & cost_center
    T-->>R: status="EXPORTED" + state["last_export_status"]="EXPORTED"
    R-->>U: Final confirmation receipt (25,000 rows, FIN-09)
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_advanced_agents_and_durable_orchestration/l01_2_durable_resumable_graphs/agent.py
+++ m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/agent.py
@@ -1,101 +1,76 @@
-"""Lesson l01_2: Durable resumable Workflow surviving full Runner/process restarts."""
+"""Lesson l01_3: Dynamic structured-payload HITL confirmation with full Turn 2 resume."""
 
 from __future__ import annotations
 
 import os
+from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.context import Context
 from google.adk.apps import App, ResumabilityConfig
-from google.adk.events import Event, EventActions, RequestInput
-from google.adk.workflow import FunctionNode, Workflow
-from google.genai import types
+from google.adk.tools import ToolContext
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-INTERRUPT_ID = "backfill_approval"
-
-classifier = LlmAgent(
-    name="thelook_ops_classifier",
-    model=MODEL_ID,
-    instruction=(
-        'Classify the TheLook data-ops request into exactly one label: '
-        '"SCHEMA_BACKFILL", "POLICY_AUDIT", or "STANDARD_KPI". Output only the label.'
-    ),
-    output_key="ops_route",
-)
+BULK_EXPORT_THRESHOLD = 10_000
+VALID_APPROVAL_CODE = "TL-4821"
 
 
-def route_ops(node_input: str) -> Event:
-    """Deterministically route classifier output into one of three named ops handlers."""
-    upper = str(node_input).upper()
-    route = (
-        "SCHEMA_BACKFILL"
-        if "SCHEMA_BACKFILL" in upper
-        else ("POLICY_AUDIT" if "POLICY_AUDIT" in upper else "STANDARD_KPI")
-    )
-    return Event(output=route, route=route, state={"ops_route": route})
+def export_thelook_cohort(
+    dataset_table: str,
+    row_limit: int,
+    tool_context: ToolContext,
+) -> dict[str, Any]:
+    """Export a TheLook BigQuery cohort, requiring a structured approval payload above 10,000 rows."""
+    if row_limit <= BULK_EXPORT_THRESHOLD:
+        tool_context.state["last_export_status"] = "EXPORTED"
+        return {
+            "status": "EXPORTED",
+            "dataset_table": dataset_table,
+            "row_limit": row_limit,
+            "approval_required": False,
+        }
+
+    conf = tool_context.tool_confirmation
+    if conf is None:
+        tool_context.request_confirmation(
+            hint=(
+                f"Approve bulk export of {row_limit:,} rows from `{dataset_table}` "
+                "by supplying `approval_code` and `cost_center`."
+            ),
+            payload={"approval_code": "", "cost_center": ""},
+        )
+        return {
+            "status": "PENDING_CONFIRMATION",
+            "required_fields": ["approval_code", "cost_center"],
+        }
+
+    payload = conf.payload if isinstance(conf.payload, dict) else {}
+    approval_code = str(payload.get("approval_code", "")).strip()
+    cost_center = str(payload.get("cost_center", "")).strip()
+    is_approved = bool(conf.confirmed) and approval_code == VALID_APPROVAL_CODE and bool(cost_center)
+    status = "EXPORTED" if is_approved else "REJECTED"
+    tool_context.state["last_export_status"] = status
+    tool_context.state["last_cost_center"] = cost_center if is_approved else ""
+    return {
+        "status": status,
+        "dataset_table": dataset_table,
+        "row_limit": row_limit,
+        "cost_center": cost_center,
+        "reason": "approved" if is_approved else "invalid_or_rejected_approval_payload",
+    }
 
 
-def standard_kpi_handler(node_input: str) -> Event:
-    """Execute lightweight TheLook KPI refresh without human suspension."""
-    msg = f"Completed STANDARD_KPI refresh for TheLook ({node_input})."
-    return Event(
-        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
-        output=msg,
-        actions=EventActions(state_delta={"ops_status": "completed"}),
-    )
-
-
-def policy_audit_handler(node_input: str) -> Event:
-    """Record TheLook governance policy audit completion."""
-    msg = f"Completed POLICY_AUDIT inspection for TheLook ({node_input})."
-    return Event(
-        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
-        output=msg,
-        actions=EventActions(state_delta={"ops_status": "audited"}),
-    )
-
-
-def backfill_approval_gate(node_input: str, ctx: Context) -> Event | RequestInput:
-    """Suspend Turn 1 via RequestInput; resume in a fresh process via ctx.resume_inputs."""
-    resume_val = ctx.resume_inputs.get(INTERRUPT_ID)
-    if resume_val is None:
-        return RequestInput(
-            interrupt_id=INTERRUPT_ID,
-            message="Approve 90-day TheLook order_items partition backfill?",
-            payload={"route": str(node_input), "partitions_days": 90},
-        )
-    raw = resume_val.get("result", resume_val) if isinstance(resume_val, dict) else resume_val
-    decision = str(raw).strip().upper()
-    outcome = "executed" if decision == "APPROVE" else "blocked"
-    msg = f"Durable backfill decision={decision}: 90-day TheLook order_items backfill {outcome}."
-    return Event(
-        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
-        output=msg,
-        actions=EventActions(state_delta={"backfill_decision": decision, "ops_status": outcome}),
-    )
-
-
-root_agent = Workflow(
-    name="thelook_durable_ops_workflow",
-    description="Resumable multi-branch TheLook data-ops graph surviving process restarts.",
-    edges=[
-        ("START", classifier, route_ops),
-        (
-            route_ops,
-            {
-                "SCHEMA_BACKFILL": FunctionNode(
-                    func=backfill_approval_gate,
-                    rerun_on_resume=True,
-                ),
-                "POLICY_AUDIT": policy_audit_handler,
-                "STANDARD_KPI": standard_kpi_handler,
-            },
-        ),
-    ],
+root_agent = LlmAgent(
+    name="thelook_export_approver",
+    model=MODEL_ID,
+    description="Exports TheLook cohorts with structured operator payload confirmation above 10,000 rows.",
+    instruction=(
+        "Call `export_thelook_cohort` with the requested `dataset_table` and `row_limit`. "
+        "Report the final status, row count, and cost_center concisely."
+    ),
+    tools=[export_thelook_cohort],
 )
 
 app = App(
-    name="thelook_durable_ops_app",
+    name="thelook_payload_approval_app",
     root_agent=root_agent,
     resumability_config=ResumabilityConfig(is_resumable=True),
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Dynamic Threshold & Two-Stage Tool Logic (`agent.py`):** Exports at or below `10,000` rows complete immediately. Larger requests pause via `tool_context.request_confirmation(...)` and re-enter on Turn 2 with `tool_context.tool_confirmation` populated.

```python
from google.adk.tools import ToolContext

def export_thelook_cohort(
    dataset_table: str,
    row_limit: int,
    tool_context: ToolContext,
) -> dict[str, Any]:
    if row_limit <= BULK_EXPORT_THRESHOLD:
        tool_context.state["last_export_status"] = "EXPORTED"
        return {
            "status": "EXPORTED",
            "dataset_table": dataset_table,
            "row_limit": row_limit,
            "approval_required": False,
        }
    conf = tool_context.tool_confirmation
    if conf is None:
        tool_context.request_confirmation(
            hint=(
                f"Approve bulk export of {row_limit:,} rows from `{dataset_table}` "
                "by supplying `approval_code` and `cost_center`."
            ),
            payload={"approval_code": "", "cost_center": ""},
        )
        return {
            "status": "PENDING_CONFIRMATION",
            "required_fields": ["approval_code", "cost_center"],
        }
```

2. **Resumable `App` Wrapper (`agent.py`):** Wrapping `root_agent` in `App(resumability_config=ResumabilityConfig(is_resumable=True))` enables ADK `2.15` to suspend and resume `invocation_id` across Turn 1 and Turn 2.

```python
from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig

root_agent = LlmAgent(
    name="thelook_export_approver",
    model=MODEL_ID,
    description="Exports TheLook cohorts with structured operator payload confirmation above 10,000 rows.",
    instruction=(
        "Call `export_thelook_cohort` with the requested `dataset_table` and `row_limit`. "
        "Report the final status, row count, and cost_center concisely."
    ),
    tools=[export_thelook_cohort],
)

app = App(
    name="thelook_payload_approval_app",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

3. **Full Turn 2 Resume Verification (`demo.py`):** `_find_confirmation_call` extracts `adk_request_confirmation` and `paused_inv`, asserts `event.actions.requested_tool_confirmations` is populated, sends the approved payload (`TL-4821` / `FIN-09`), and verifies both the tool receipt (`status == "EXPORTED"`) and final `event.is_final_response()`.

## Run It

```bash
# Live default on Google Cloud Vertex AI (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/demo.py --offline

# Inspect the approval agent interactively in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) runs a full two-turn probe sending a forged Turn 2 resume payload (`{"confirmed": True, "payload": {"approval_code": "BAD-0000", "cost_center": "FIN-09"}}`). Even though `confirmed=True`, `export_thelook_cohort` validates the structured fields server-side, sets `last_export_status="REJECTED"`, and blocks the export cleanly.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=20)` (Turn 1 tool call + Turn 2 summary use 2 LLM turns).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.02 live on Vertex AI.
- **Cleanup check:** No persistent cloud resources are provisioned; confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `validate_approval_payload(payload)` enforcing regex `^TL-\d{4}$` on `approval_code` and allowlisting `cost_center` in `{"FIN-09", "MKT-02", "OPS-04"}`. Test your work and compare with `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/exercise.py
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l01_2_durable_resumable_graphs`](../l01_2_durable_resumable_graphs/README.md) (durable `App` resumability across process restarts).
- **Next lesson:** [`l02_1_openapi_toolset_for_cloud_run_apis`](../../m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/README.md) (`OpenAPIToolset`, OIDC `header_provider`, and SSRF private-network guards).
- **Companion Reference Hubs:** [Module 01 Overview](../README.md) | [Lecture 01](../../lectures/01_custom_base_agents_durable_resumability_and_hitl.md) | [Architecture 01](../../architectures/01_custom_base_agent_and_durable_resumability_topology.md) | [Cheatsheet 01](../../cheatsheets/01_app_runconfig_resumability_and_base_agent.md).

## Official Documentation

- [ADK Runtime Resumability](https://adk.dev/runtime/resume/)
- [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)

## Go Deeper

- [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)
- [See Also: ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
