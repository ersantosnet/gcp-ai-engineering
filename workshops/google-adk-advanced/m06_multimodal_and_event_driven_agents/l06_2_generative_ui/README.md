# Lesson l06_2: Generative UI Widgets with ADK 2.15 MCP AppBridge (`UiWidget`)

> **Estimated time:** 30 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01 (live) | **Google Cloud services:** Vertex AI Gemini

## Why This Matters

Returning dense markdown tables inside chat turns forces analysts to parse raw text instead of interacting with rich KPI cards. ADK `2.15.0` renders interactive widgets directly inside `adk web` using the **MCP Apps AppBridge** contract: tools emit a typed `UiWidget(id=..., provider="mcp", payload={"resource_uri": "ui://...", ...})` through `tool_context.render_ui_widget(widget)` (replacing older broken `provider="a2ui"` examples and direct `actions.render_ui_widgets` mutation).

## Learning Objectives

1. Emit ADK `2.15.0`-compliant `UiWidget` objects (`google.adk.events.ui_widget`) with `provider="mcp"` and a `ui://` resource URI through `tool_context.render_ui_widget(widget)`.
2. Understand how ADK's `McpTool` automatically attaches `UiWidget(provider="mcp")` whenever a remote MCP server declares `_meta.ui.resourceUri = "ui://..."` on a tool.
3. Inspect and JSON-serialize `event.actions.render_ui_widgets` cleanly via `widget.model_dump(by_alias=True)`.
4. Enforce `UiWidget` schema strictness (`extra="forbid"`) and duplicate widget ID protection (`ValueError`) in Stage 5 Break-It.

## 🧠 Intuition First

### `tool_context.render_ui_widget()` vs. Legacy Mutation

- **What it does:** Calling `tool_context.render_ui_widget(widget)` validates uniqueness of `widget.id` inside the current event's `EventActions.render_ui_widgets` list and attaches the serialized widget cleanly alongside the tool's dictionary response.
- **Why you care:** Directly appending to `actions.render_ui_widgets` bypasses ADK's duplicate-ID invariant, and passing legacy `provider="a2ui"` produces unrendered placeholders in ADK `2.15.0` `adk web`.
- **Knob to turn:** Use deterministic, slugified IDs (`thelook-kpi-<category-slug>`) and `ui://` URIs matching your MCP AppBridge host resources.
- **Python intuition:**

```python
# illustrative
widget = UiWidget(
    id="thelook-kpi-outerwear-coats",
    provider="mcp",
    payload={"resource_uri": "ui://thelook/kpi-card", "tool": {"name": "render_thelook_kpi_widget"}, "tool_args": {"category": "Outerwear & Coats"}},
)
tool_context.render_ui_widget(widget)
```

- **Worked example:** Comparing legacy vs. ADK `2.15.0` widget contracts:

| Aspect | Broken Legacy Pattern | ADK `2.15.0` Contract (`l06_2`) |
| :--- | :--- | :--- |
| `provider` field | `"a2ui"` (unrendered in `2.15.0`) | `"mcp"` (MCP Apps AppBridge) |
| Resource locator | Ad-hoc dict keys | `payload["resource_uri"] = "ui://thelook/kpi-card"` |
| Emission API | Mutating `actions.render_ui_widgets` directly | `tool_context.render_ui_widget(widget)` (dedup-checked) |
| Schema validation | Permissive dicts | `UiWidget` Pydantic `extra="forbid"` |

- **Go deeper:** Review [MCP and A2A Protocols](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) to see how MCP servers declare `_meta.ui.resourceUri` alongside tool schemas.

## Architecture

```mermaid
sequenceDiagram
    participant User as Analyst in adk web
    participant Agent as thelook_generative_ui_agent
    participant Tool as render_thelook_kpi_widget()
    participant Bridge as ADK Web MCP AppBridge
    User->>Agent: "Render KPI card for Outerwear & Coats"
    Agent->>Tool: Invoke with ToolContext
    Tool->>Tool: tool_context.render_ui_widget(UiWidget(provider="mcp", ui://...))
    Tool-->>Agent: Tool response + EventActions.render_ui_widgets
    Agent-->>Bridge: Stream Event with UiWidget JSON
    Bridge-->>User: Interactive TheLook KPI Card
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m06_multimodal_and_event_driven_agents/l06_1_live_voice_agent/agent.py
+++ m06_multimodal_and_event_driven_agents/l06_2_generative_ui/agent.py
@@ -1,16 +1,16 @@
-"""Lesson l06_1: Bidirectional Live Voice TheLook KPI agent (`gemini-3.8-live` in us-central1)."""
+"""Lesson l06_2: Generative UI rendering via ADK 2.15 UiWidget (`provider='mcp'`)."""
 
 from __future__ import annotations
 
 import os
+import re
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.models import Gemini
+from google.adk.events.ui_widget import UiWidget
+from google.adk.tools.tool_context import ToolContext
 
-LIVE_MODEL_ID = os.getenv("GEMINI_LIVE_MODEL", "").strip() or "gemini-3.8-live"
-LIVE_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
-
-THELOOK_LIVE_KPIS: dict[str, dict[str, Any]] = {
+MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
+KPI_DATA: dict[str, dict[str, Any]] = {
     "outerwear & coats": {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0, "margin_pct": 44.5},
     "jeans": {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5, "margin_pct": 41.2},
@@ -19,25 +19,37 @@
 
 
-def get_thelook_live_kpi(category: str = "Outerwear & Coats") -> dict[str, Any]:
-    """Return concise spoken-friendly TheLook KPI metrics for a product category."""
+def render_thelook_kpi_widget(category: str, tool_context: ToolContext) -> dict[str, Any]:
+    """Emit an ADK 2.15 MCP AppBridge UiWidget (`ui://thelook/kpi-card`) for a TheLook category."""
     key = category.strip().lower()
-    row = THELOOK_LIVE_KPIS.get(key, THELOOK_LIVE_KPIS["outerwear & coats"])
-    return {
-        "category": row["category"],
-        "orders": row["orders"],
-        "revenue_usd": row["revenue_usd"],
-        "margin_pct": row["margin_pct"],
-        "voice_summary": f"{row['category']} reached ${row['revenue_usd']:,.2f} across {row['orders']} orders.",
-    }
+    metrics = KPI_DATA.get(key, KPI_DATA["outerwear & coats"])
+    slug = re.sub(r"[^a-z0-9]+", "-", metrics["category"].lower()).strip("-")
+    widget = UiWidget(
+        id=f"thelook-kpi-{slug}",
+        provider="mcp",
+        payload={
+            "resource_uri": "ui://thelook/kpi-card",
+            "tool": {
+                "name": "render_thelook_kpi_widget",
+                "description": "Render interactive TheLook category KPI card in ADK Web AppBridge.",
+            },
+            "tool_args": {"category": metrics["category"]},
+            "metrics": metrics,
+        },
+    )
+    tool_context.render_ui_widget(widget)
+    tool_context.state["last_rendered_widget_id"] = widget.id
+    return {"widget_id": widget.id, "provider": widget.provider, "metrics": metrics}
 
 
+# Note: When an external MCP server declares `_meta.ui.resourceUri = "ui://..."` on a tool,
+# ADK 2.15 `McpTool` automatically attaches the matching `UiWidget(provider="mcp")` to the event.
 root_agent = LlmAgent(
-    name="thelook_live_voice_agent",
-    model=Gemini(model=LIVE_MODEL_ID, client_kwargs={"location": LIVE_REGION}),
-    description="TheLook real-time voice operations assistant streaming 16 kHz PCM audio via Gemini Live API.",
+    name="thelook_generative_ui_agent",
+    model=MODEL_ID,
+    description="TheLook analytics agent emitting MCP AppBridge UiWidget cards rendered in adk web.",
     instruction=(
-        "ROLE:THELOOK_LIVE_VOICE_AGENT Respond concisely in spoken-friendly sentences. "
-        "Call get_thelook_live_kpi when an operations leader asks about category revenue or order counts."
+        "ROLE:THELOOK_GENERATIVE_UI_AGENT Call render_thelook_kpi_widget when asked to visualize "
+        "category KPIs, then summarize the key revenue and margin metrics concisely."
     ),
-    tools=[get_thelook_live_kpi],
+    tools=[render_thelook_kpi_widget],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` builds the `UiWidget` declaratively (`<= 55` logical lines) and emits it through `tool_context.render_ui_widget(widget)`:

```python
from google.adk.events.ui_widget import UiWidget
from google.adk.tools.tool_context import ToolContext


def render_thelook_kpi_widget(category: str, tool_context: ToolContext) -> dict[str, Any]:
    key = category.strip().lower()
    metrics = KPI_DATA.get(key, KPI_DATA["outerwear & coats"])
    slug = re.sub(r"[^a-z0-9]+", "-", metrics["category"].lower()).strip("-")
    widget = UiWidget(
        id=f"thelook-kpi-{slug}",
        provider="mcp",
        payload={"resource_uri": "ui://thelook/kpi-card", "tool": {"name": "render_thelook_kpi_widget"}, "tool_args": {"category": metrics["category"]}, "metrics": metrics},
    )
    tool_context.render_ui_widget(widget)
    return {"widget_id": widget.id, "provider": widget.provider, "metrics": metrics}
```

`demo.py` captures `event.actions.render_ui_widgets`, verifies `provider == "mcp"` and `ui://` URI prefix, and prints `widget.model_dump(by_alias=True)`.

## Run It

### Deterministic Offline Mode

```bash
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_2_generative_ui/demo.py --offline
```

### Live Vertex AI Mode

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_2_generative_ui/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) proves two ADK `2.15.0` contracts:

1. Calling `tool_context.render_ui_widget(widget)` twice with the same `id` raises `ValueError("UI widget with ID '...' already exists")`.
2. Constructing `UiWidget(..., extra_field=1)` raises Pydantic `ValidationError` because `UiWidget` sets `extra="forbid"`.

## Cost and Cleanup

- **Offline cost:** `\$0.00`.
- **Live cost:** Nominal single-turn Gemini Flash tokens (`< \$0.01`).
- **Cleanup:** Zero cloud resources are provisioned by this lesson.

## Exercise

Open `exercise.py` and implement `build_mcp_ui_widget(widget_id, resource_uri, tool_name, tool_args)` enforcing `provider="mcp"` and `resource_uri.startswith("ui://")`.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_2_generative_ui/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l06_1 — Live Voice Agent](../l06_1_live_voice_agent/README.md).
- **Next:** [Lesson l06_3 — Ambient Agents with Pub/Sub and Eventarc Triggers](../l06_3_ambient_agents_pubsub_eventarc/README.md).

## Official Documentation

- [ADK Generative UI / A2UI Integration](https://adk.dev/integrations/a2ui/)

## Go Deeper

- [MCP and A2A Protocols](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- [Multimodal AI Track](../../../../learning/20-multimodal-ai/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
