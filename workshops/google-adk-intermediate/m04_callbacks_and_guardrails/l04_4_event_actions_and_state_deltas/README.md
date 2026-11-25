# Lesson l04_4: EventActions (`skip_summarization`, `escalate`) and State Deltas

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

When an analytics tool already returns exact JSON metrics (`{"category": "Outerwear & Coats", "revenue_usd": 184250.0}`), paying a second Gemini round-trip just to paraphrase numbers adds latency, doubles token cost, and risks hallucinated rounding errors. ADK's `EventActions` object lets tools steer the runtime directly—setting `skip_summarization=True` to terminate a turn right after tool execution, writing atomic `state_delta` patches through `tool_context.state`, and emitting `escalate=True` when an anomaly requires parent-level intervention.

## Learning Objectives

1. Set `tool_context.actions.skip_summarization = True` inside a tool so ADK stops after the `FunctionResponse` event without invoking the LLM a second time.
2. Mutate `tool_context.state` and verify that ADK commits those mutations atomically inside `event.actions.state_delta`.
3. Understand why `extract_final_text(events)` returns `""` on a `skip_summarization=True` turn (the final event holds a `function_response` part rather than a `text` part) and how to inspect both structured responses and follow-up turns cleanly.
4. Distinguish `tool_context.actions.escalate = True` (honored by legacy `LoopAgent` in `m90_`) from `Event(route=...)` (used for routing inside ADK 2.15 `Workflow` graphs).

## 🧠 Intuition First

### Steering the Runtime Without Extra LLM Turns

- **What it does:** Every ADK `Event` carries an `EventActions` payload (`state_delta`, `skip_summarization`, `escalate`, `transfer_to_agent`, `route`). Mutating `tool_context.state[...]` queues keys in `event.actions.state_delta`, which the session service commits transactionally when the event appends.
- **Why you care:** Skipping redundant post-tool summarization cuts latency by ~50% on deterministic JSON endpoints while preventing LLMs from misquoting exact figures.
- **Knob to turn:** Toggle `tool_context.actions.skip_summarization = True` for machine-readable endpoints and leave it `False` when narrative prose is desired.
- **Python intuition:**

```python
# illustrative
tool_context.actions.skip_summarization = True  # 1 LLM turn instead of 2
tool_context.state["last_kpi_category"] = "Outerwear & Coats"
```

- **Worked example:** Comparing normal tool execution vs. `skip_summarization=True` on `gemini-3.8-flash`:

| Mode | LLM Calls per Tool Turn | Final Event Part Type | `extract_final_text()` on That Turn | Best Use Case |
| :--- | :-: | :--- | :--- | :--- |
| Standard tool call (`skip_summarization=False`) | 2 | `text` | Narrative summary | Human chat responses |
| `skip_summarization=True` | 1 | `function_response` | `""` (read `function_response.response`) | Structured JSON widgets, API hooks, raw exports |

- **Go deeper:** Review [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb) and [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Turn 1: Fetch raw KPI snapshot"] --> LLM1["LLM Call 1<br/>FunctionCall: fetch_raw_kpi_snapshot"]
    LLM1 --> TOOL["fetch_raw_kpi_snapshot<br/>skip_summarization = True<br/>state_delta committed"]
    TOOL --> STOP["Turn 1 Stops Immediately<br/>No LLM Call 2"]
    STOP --> U2["Turn 2: Confirm state"]
    U2 --> LLM2["LLM Call 2<br/>Reads Session State"]
    LLM2 --> OUT["Text Confirmation"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/agent.py
+++ m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l04_3: Model callbacks with client-side response cache, prompt cap, and usage telemetry."""
+"""Lesson l04_4: EventActions (skip_summarization, escalate) and atomic state_delta commits."""
 
 from __future__ import annotations
@@ -7,90 +7,52 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.callback_context import CallbackContext
-from google.adk.models.llm_request import LlmRequest
-from google.adk.models.llm_response import LlmResponse
-from google.genai import types
+from google.adk.tools.tool_context import ToolContext
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-MAX_PROMPT_CHARS = 2000
-LOCAL_RESPONSE_CACHE: dict[str, str] = {
-    "thelook sla": (
-        "TheLook Analytics SLA: maximum_bytes_billed <= 100 MB per query and zero raw PII."
-    ),
-    "health check": (
-        "TheLook analyst model callback layer is healthy (local cache hit, 0 tokens billed)."
-    ),
+_CATEGORY_METRICS: dict[str, dict[str, Any]] = {
+    "Outerwear & Coats": {"orders": 1420, "revenue_usd": 184250.0, "return_rate_pct": 8.4},
+    "Jeans": {"orders": 1190, "revenue_usd": 128410.5, "return_rate_pct": 6.1},
+    "Sweaters": {"orders": 980, "revenue_usd": 94120.25, "return_rate_pct": 7.2},
 }
 
 
-def _latest_user_text(llm_request: LlmRequest) -> str:
-    """Extract the most recent user text message from `llm_request.contents`."""
-    for content in reversed(llm_request.contents or []):
-        if content.role != "user":
-            continue
-        chunks = [str(p.text) for p in (content.parts or []) if getattr(p, "text", None)]
-        if chunks:
-            return " ".join(chunks).strip()
-    return ""
+def fetch_raw_kpi_snapshot(category: str, tool_context: ToolContext) -> dict[str, Any]:
+    """Return raw structured KPI JSON and skip the second summarization LLM call."""
+    metrics = _CATEGORY_METRICS.get(category, _CATEGORY_METRICS["Outerwear & Coats"])
+    tool_context.actions.skip_summarization = True
+    tool_context.state["last_kpi_category"] = category
+    tool_context.state["raw_snapshot_delivered"] = True
+    return {
+        "category": category,
+        "orders": metrics["orders"],
+        "revenue_usd": metrics["revenue_usd"],
+        "return_rate_pct": metrics["return_rate_pct"],
+        "skip_summarization": True,
+    }
 
 
-def cache_and_guard_before_model(
-    callback_context: CallbackContext, llm_request: LlmRequest
-) -> LlmResponse | None:
-    """Block oversized prompts and serve exact local cache hits before calling Gemini."""
-    prompt_text = _latest_user_text(llm_request)
-    if len(prompt_text) > MAX_PROMPT_CHARS:
-        callback_context.state["prompt_blocked"] = True
-        return LlmResponse(
-            content=types.Content(
-                role="model",
-                parts=[
-                    types.Part.from_text(
-                        text=(
-                            f"Prompt blocked locally: {len(prompt_text)} chars exceeds "
-                            f"MAX_PROMPT_CHARS ({MAX_PROMPT_CHARS})."
-                        )
-                    )
-                ],
-            )
-        )
-    normalized = prompt_text.lower()
-    if normalized in LOCAL_RESPONSE_CACHE:
-        callback_context.state["local_cache_hits"] = (
-            int(callback_context.state.get("local_cache_hits", 0)) + 1
-        )
-        return LlmResponse(
-            content=types.Content(
-                role="model",
-                parts=[types.Part.from_text(text=LOCAL_RESPONSE_CACHE[normalized])],
-            )
-        )
-    callback_context.state["local_cache_misses"] = (
-        int(callback_context.state.get("local_cache_misses", 0)) + 1
-    )
-    return None
-
-
-def record_usage_after_model(
-    callback_context: CallbackContext, llm_response: LlmResponse
-) -> LlmResponse | None:
-    """Record real token counts from `llm_response.usage_metadata` into session state."""
-    usage: Any = getattr(llm_response, "usage_metadata", None)
-    callback_context.state["last_token_metrics"] = {
-        "prompt_token_count": int(getattr(usage, "prompt_token_count", 0) or 0),
-        "candidates_token_count": int(getattr(usage, "candidates_token_count", 0) or 0),
-        "cached_content_token_count": int(getattr(usage, "cached_content_token_count", 0) or 0),
+def escalate_kpi_anomaly(
+    metric_name: str, drop_pct: float, tool_context: ToolContext
+) -> dict[str, Any]:
+    """Emit EventActions.escalate=True and persist anomaly details in session state."""
+    tool_context.actions.escalate = True
+    tool_context.state["anomaly_escalated"] = True
+    tool_context.state["escalated_metric"] = metric_name
+    return {
+        "status": "ESCALATED",
+        "metric": metric_name,
+        "drop_pct": float(drop_pct),
     }
-    return None
 
 
 root_agent = LlmAgent(
-    name="thelook_model_callback_agent",
+    name="thelook_event_actions_agent",
     model=MODEL_ID,
-    description="TheLook analyst with local response cache, prompt cap, and token telemetry.",
+    description="TheLook KPI agent demonstrating EventActions and state_delta propagation.",
     instruction=(
-        "ROLE:MODEL_CB_ANALYST Answer TheLook e-commerce KPI questions concisely in two sentences."
+        "ROLE:EVENT_ACTIONS_ANALYST Use fetch_raw_kpi_snapshot when asked for raw KPI JSON "
+        "and escalate_kpi_anomaly when a severe KPI drop is reported. When asked to confirm "
+        "state, summarize the category stored in session state."
     ),
-    before_model_callback=cache_and_guard_before_model,
-    after_model_callback=record_usage_after_model,
+    tools=[fetch_raw_kpi_snapshot, escalate_kpi_anomaly],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`fetch_raw_kpi_snapshot` sets `tool_context.actions.skip_summarization = True` and updates two session state keys that ADK records inside `event.actions.state_delta`:

```python
def fetch_raw_kpi_snapshot(category: str, tool_context: ToolContext) -> dict[str, Any]:
    """Return raw structured KPI JSON and skip the second summarization LLM call."""
    metrics = _CATEGORY_METRICS.get(category, _CATEGORY_METRICS["Outerwear & Coats"])
    tool_context.actions.skip_summarization = True
    tool_context.state["last_kpi_category"] = category
    tool_context.state["raw_snapshot_delivered"] = True
    return {
        "category": category,
        "orders": metrics["orders"],
        "revenue_usd": metrics["revenue_usd"],
        "return_rate_pct": metrics["return_rate_pct"],
        "skip_summarization": True,
    }
```

`escalate_kpi_anomaly` sets `tool_context.actions.escalate = True` and records escalation metadata in session state:

```python
def escalate_kpi_anomaly(
    metric_name: str, drop_pct: float, tool_context: ToolContext
) -> dict[str, Any]:
    """Emit EventActions.escalate=True and persist anomaly details in session state."""
    tool_context.actions.escalate = True
    tool_context.state["anomaly_escalated"] = True
    tool_context.state["escalated_metric"] = metric_name
    return {
        "status": "ESCALATED",
        "metric": metric_name,
        "drop_pct": float(drop_pct),
    }
```

## Run It

```bash
# Live default on Google Cloud (Turn 1 skip_summarization + Turn 2 confirmation)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas/demo.py

# Deterministic offline CI mode
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) triggers `escalate_kpi_anomaly("daily_revenue", 42.5)` and verifies that `event.actions.escalate` is `True` and `state["anomaly_escalated"]` is committed. Remember: ADK 2.15 `Workflow` graphs ignore `EventActions.escalate` and rely on `Event(route=...)` instead—only legacy `LoopAgent` (covered in `m90_`) stops loops on `escalate=True`.

## Cost and Cleanup

- **50% turn-cost reduction:** Turn 1 executes with a single LLM call thanks to `skip_summarization=True`.
- **Execution guardrail:** `RunConfig(max_llm_calls=12)` caps total calls; offline runs cost \$0.00.
- **Cleanup check:** Confirm zero active ledger entries:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `export_category_json(category, tool_context)` setting `skip_summarization=True` and incrementing `export_count` in `tool_context.state`. Verify against:

```bash
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l04_3_model_callbacks_and_response_cache`](../l04_3_model_callbacks_and_response_cache/README.md)
- **Next lesson:** [`l04_5_metadata_first_guardrails_with_knowledge_catalog`](../l04_5_metadata_first_guardrails_with_knowledge_catalog/README.md)
- **Companion hubs:** [Lecture 04](../../lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md) · [Architecture 04](../../architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) · [Cheatsheet 03](../../cheatsheets/03_callbacks_return_semantics_and_guardrails.md)

## Official Documentation

- [ADK Events Reference](https://adk.dev/events/)
- [ADK Session State](https://adk.dev/sessions/state/)
- [ADK Session Rewind](https://adk.dev/sessions/session/rewind/)
- [ADK Context Reference](https://adk.dev/context/)

## Go Deeper

- [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
