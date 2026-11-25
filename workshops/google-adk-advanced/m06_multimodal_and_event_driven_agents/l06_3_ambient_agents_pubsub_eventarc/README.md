# Lesson l06_3: Ambient Agents with ADK 2.15 Pub/Sub and Eventarc Triggers

> **Estimated time:** 40 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01 (live ephemeral Pub/Sub topic, auto-deleted) | **Google Cloud services:** Cloud Pub/Sub, Eventarc, Cloud Run, Vertex AI

## Why This Matters

Hand-rolling custom Flask or FastAPI webhook decoders for Pub/Sub base64 messages and Eventarc CloudEvents duplicates concurrency throttling, 429 retry-with-backoff, OIDC token verification, and redelivery deduplication. ADK `2.15.0` ships a built-in **`TriggerRouter`** wired directly into `get_fast_api_app(..., trigger_sources=["pubsub", "eventarc"], trigger_oidc_audience=...)` and `adk deploy cloud_run --trigger_sources pubsub,eventarc --trigger_oidc_audience ...`, automatically populating `session.state["trigger_delivery"]` (`TRIGGER_DELIVERY_STATE_KEY`) so your tools stay idempotent across at-least-once retries.

## Learning Objectives

1. Mount real ADK `2.15.0` ambient trigger endpoints (`POST /apps/{app_name}/trigger/pubsub` and `POST /apps/{app_name}/trigger/eventarc`) through `get_fast_api_app(trigger_sources=["pubsub", "eventarc"], ...)`.
2. Enforce OIDC authentication fail-closed: verify unauthenticated requests receive HTTP `401`, authenticated Pub/Sub and Eventarc pushes return HTTP `200 {"status": "success"}`, and omitting both `trigger_oidc_audience` and `trigger_auth_verifier` raises `ValueError`.
3. Read `tool_context.state[TRIGGER_DELIVERY_STATE_KEY]` (`"trigger_delivery"`) inside tools to derive deterministic idempotency keys (`subscription + id` for Pub/Sub; `event_source + id` for Eventarc) resilient to at-least-once redeliveries.
4. Exercise real live Pub/Sub publish/pull/ack with ledger-tracked ephemeral topics and subscriptions cleanly deleted in Stage 6.

## 🧠 Intuition First

### Why At-Least-Once Delivery Demands `trigger_delivery` Idempotency

- **What it does:** Both Cloud Pub/Sub push subscriptions and Eventarc guarantee *at-least-once* delivery—the same event can arrive twice if a transient timeout occurs after your tool mutates external state. ADK's `TriggerRouter` injects `session.state["trigger_delivery"]` containing `{source, id, subscription | event_source}` before the first LLM turn starts.
- **Why you care:** Keying your audit table or ticket creation on `f"{source}:{scope}:{id}"` guarantees redeliveries are recognized as duplicates instead of firing duplicate alerts or duplicate refunds.
- **Knob to turn:** Always pass `--trigger_oidc_audience` and `--trigger_oidc_service_accounts` when deploying ambient agents with `adk deploy cloud_run` so only your Pub/Sub / Eventarc push service account can invoke `/trigger/*`.
- **Python intuition:**

```python
# illustrative
app = get_fast_api_app(
    agents_dir=".",
    web=False,
    trigger_sources=["pubsub", "eventarc"],
    trigger_oidc_audience="https://thelook-ambient-agent.example.com",
)
```

- **Worked example:** Comparing Pub/Sub vs. Eventarc delivery envelopes handled natively by `TriggerRouter`:

| Trigger Source | Route | `trigger_delivery` Keys Set by ADK `2.15.0` | Idempotency Tuple |
| :--- | :--- | :--- | :--- |
| Cloud Pub/Sub Push | `POST /apps/{app}/trigger/pubsub` | `source="pubsub"`, `id=messageId`, `subscription`, `publish_time` | `(subscription, id)` |
| Eventarc CloudEvent | `POST /apps/{app}/trigger/eventarc` | `source="eventarc"`, `id=ce-id`, `event_source=ce-source`, `type=ce-type` | `(event_source, id)` |

- **Go deeper:** Review [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) for production Cloud Run concurrency and OIDC push configuration.

## Architecture

```mermaid
flowchart LR
    PS["Cloud Pub/Sub Push<br/>(OIDC Bearer Token)"] -->|"POST /apps/.../trigger/pubsub"| Auth["OIDC Verifier<br/>(401 if Missing)"]
    EA["Eventarc CloudEvent<br/>(OIDC Bearer Token)"] -->|"POST /apps/.../trigger/eventarc"| Auth
    Auth -->|"200 Authorized"| TR["ADK 2.15 TriggerRouter<br/>Semaphore + 429 Backoff"]
    TR -->|"Sets session.state['trigger_delivery']"| Agent["thelook_ambient_triage_agent"]
    Agent --> Tool["record_thelook_event_audit()<br/>Idempotent Deduplication"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m06_multimodal_and_event_driven_agents/l06_2_generative_ui/agent.py
+++ m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc/agent.py
@@ -1,55 +1,57 @@
-"""Lesson l06_2: Generative UI rendering via ADK 2.15 UiWidget (`provider='mcp'`)."""
+"""Lesson l06_3: Ambient event-driven TheLook triage agent with idempotent trigger_delivery audit."""
 
 from __future__ import annotations
 
 import os
-import re
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.events.ui_widget import UiWidget
+from google.adk.cli.trigger_routes import TRIGGER_DELIVERY_STATE_KEY
 from google.adk.tools.tool_context import ToolContext
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-KPI_DATA: dict[str, dict[str, Any]] = {
-    "outerwear & coats": {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0, "margin_pct": 44.5},
-    "jeans": {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5, "margin_pct": 41.2},
-    "sweaters": {"category": "Sweaters", "orders": 980, "revenue_usd": 94120.25, "margin_pct": 39.8},
-}
 
 
-def render_thelook_kpi_widget(category: str, tool_context: ToolContext) -> dict[str, Any]:
-    """Emit an ADK 2.15 MCP AppBridge UiWidget (`ui://thelook/kpi-card`) for a TheLook category."""
-    key = category.strip().lower()
-    metrics = KPI_DATA.get(key, KPI_DATA["outerwear & coats"])
-    slug = re.sub(r"[^a-z0-9]+", "-", metrics["category"].lower()).strip("-")
-    widget = UiWidget(
-        id=f"thelook-kpi-{slug}",
-        provider="mcp",
-        payload={
-            "resource_uri": "ui://thelook/kpi-card",
-            "tool": {
-                "name": "render_thelook_kpi_widget",
-                "description": "Render interactive TheLook category KPI card in ADK Web AppBridge.",
-            },
-            "tool_args": {"category": metrics["category"]},
-            "metrics": metrics,
-        },
-    )
-    tool_context.render_ui_widget(widget)
-    tool_context.state["last_rendered_widget_id"] = widget.id
-    return {"widget_id": widget.id, "provider": widget.provider, "metrics": metrics}
+def record_thelook_event_audit(
+    event_type: str,
+    resource_uri: str,
+    summary: str,
+    tool_context: ToolContext,
+) -> dict[str, Any]:
+    """Record an idempotent audit entry keyed by ADK's `session.state['trigger_delivery']` metadata."""
+    delivery = dict(tool_context.state.get(TRIGGER_DELIVERY_STATE_KEY) or {})
+    source = str(delivery.get("source") or "direct")
+    delivery_id = str(delivery.get("id") or "local-0")
+    scope = str(delivery.get("subscription") or delivery.get("event_source") or "default")
+    idempotency_key = f"{source}:{scope}:{delivery_id}"
+
+    audit_log = dict(tool_context.state.get("ambient_audit") or {})
+    duplicate = idempotency_key in audit_log
+    if not duplicate:
+        audit_log[idempotency_key] = {
+            "event_type": event_type,
+            "resource_uri": resource_uri,
+            "summary": summary,
+            "source": source,
+            "delivery_id": delivery_id,
+        }
+        tool_context.state["ambient_audit"] = audit_log
+    return {
+        "idempotency_key": idempotency_key,
+        "duplicate": duplicate,
+        "recorded_count": len(audit_log),
+        "source": source,
+    }
 
 
-# Note: When an external MCP server declares `_meta.ui.resourceUri = "ui://..."` on a tool,
-# ADK 2.15 `McpTool` automatically attaches the matching `UiWidget(provider="mcp")` to the event.
 root_agent = LlmAgent(
-    name="thelook_generative_ui_agent",
+    name="thelook_ambient_triage_agent",
     model=MODEL_ID,
-    description="TheLook analytics agent emitting MCP AppBridge UiWidget cards rendered in adk web.",
+    description="TheLook unattended ambient agent triaging Pub/Sub and Eventarc push triggers idempotently.",
     instruction=(
-        "ROLE:THELOOK_GENERATIVE_UI_AGENT Call render_thelook_kpi_widget when asked to visualize "
-        "category KPIs, then summarize the key revenue and margin metrics concisely."
+        "ROLE:THELOOK_AMBIENT_TRIAGE Process incoming JSON Pub/Sub or Eventarc push notifications "
+        "about TheLook inventory spikes or GCS batch arrivals. Always call record_thelook_event_audit "
+        "to record an idempotent audit entry keyed by trigger_delivery metadata."
     ),
-    tools=[render_thelook_kpi_widget],
+    tools=[record_thelook_event_audit],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` reads `TRIGGER_DELIVERY_STATE_KEY` (`"trigger_delivery"`) directly from `tool_context.state` to guard against redelivery duplicates:

```python
from google.adk.cli.trigger_routes import TRIGGER_DELIVERY_STATE_KEY
from google.adk.tools.tool_context import ToolContext


def record_thelook_event_audit(
    event_type: str,
    resource_uri: str,
    summary: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
    delivery = dict(tool_context.state.get(TRIGGER_DELIVERY_STATE_KEY) or {})
    source = str(delivery.get("source") or "direct")
    delivery_id = str(delivery.get("id") or "local-0")
```

`demo.py` constructs a real ADK FastAPI server via `get_fast_api_app(..., trigger_sources=["pubsub", "eventarc"], trigger_auth_verifier=...)` and drives it in-process through `httpx.ASGITransport` to prove `401` on unauthenticated calls and `200 {"status": "success"}` on authorized Pub/Sub and Eventarc envelopes.

## Run It

### Deterministic Offline Mode (Real ADK `TriggerRouter` + `FakePubSubClient` + `FakeEventarcClient`)

```bash
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc/demo.py --offline
```

### Live Google Cloud Mode (Creates & Deletes Ephemeral Pub/Sub Topic + Runs Real TriggerRouter)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc/demo.py
```

### Cloud Run Deployment Flag Reference

```bash
# Deploy ambient agent with native OIDC-protected Pub/Sub & Eventarc trigger routes
adk deploy cloud_run \
  --project "$GOOGLE_CLOUD_PROJECT" \
  --region us-central1 \
  --trigger_sources pubsub,eventarc \
  --trigger_oidc_audience "$TRIGGER_OIDC_AUDIENCE" \
  m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc
```

## Break-It

Stage 5 (`run_break_it`) calls `get_fast_api_app(agents_dir=..., web=False, trigger_sources=["pubsub"])` **without** `trigger_oidc_audience` or `trigger_auth_verifier` and asserts ADK `2.15.0` raises `ValueError`—proving trigger endpoints fail closed rather than exposing unauthenticated webhook URLs.

## Cost and Cleanup

- **Offline cost:** `\$0.00`.
- **Live cost:** Single ephemeral Pub/Sub publish/pull (`< \$0.001`) plus nominal Gemini Flash tokens (`< \$0.01`).
- **Automatic cleanup:** Live mode records both temporary Pub/Sub topic and subscription under `owner_tag="l06_3_ambient"` in `.adk_lab_state.json`, and Stage 6 deletes both automatically unless `--keep` is passed.

## Exercise

Open `exercise.py` and implement `build_delivery_idempotency_key(trigger_delivery)` handling both `pubsub` (`subscription + id`) and `eventarc` (`event_source + id`) contracts while rejecting incomplete payloads with `ValueError`.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l06_2 — Generative UI with MCP AppBridge Widgets](../l06_2_generative_ui/README.md).
- **Next:** [Module 07 — Agent Evaluation, Stage 3 Capstone, and Governance Studio](../../m07_quality_and_capstone/README.md).

## Official Documentation

- [ADK Ambient Agents and Event Triggers](https://adk.dev/runtime/ambient-agents/)

## Go Deeper

- [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Guardrails, Security, and LLMOps Track](../../../../learning/18-guardrails-security-and-llmops/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
