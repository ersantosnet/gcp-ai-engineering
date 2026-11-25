# Lesson l04_1: Durable Agent Runtime Sessions (`VertexAiSessionService`)

> **Estimated time:** 30 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live + \$0.30/GiB-month storage until purged) | **Google Cloud services:** Vertex AI, Agent Runtime Sessions

## Why This Matters

Local SQLite files (`sessions.db`) and `InMemorySessionService` break the moment a container scales horizontally, restarts after a deployment, or moves across replicas. On Google Cloud, `VertexAiSessionService` stores conversation events and scoped state (`user:`, `app:`, and session keys) inside a managed regional Agent Engine accessed through `agentengine://` service URIs, keeping user preferences intact across stateless process restarts.

## Learning Objectives

1. Configure `VertexAiSessionService` with a regional Agent Engine (`GOOGLE_CLOUD_REGION=us-central1`) and understand the `agentengine://` service URI scheme.
2. Persist user-scoped analyst preferences (`user:filter_region`, `user:filter_category`) through `ToolContext.state` so state mutations propagate through ADK event `state_delta` commits.
3. Rehydrate durable state across brand-new `Runner` instances by calling `await session_service.get_session(...)` instead of reading a stale object returned by `create_session()`.
4. Prevent lingering session storage charges (`\$0.30/GiB-month`) by tracking ephemeral engines in `adk_lab.ledger` and purging sessions during Stage 6 cleanup.

## 🧠 Intuition First

### Why Re-Fetching via `get_session()` Matters

- **What it does:** `Runner.run_async()` appends each tool call's `state_delta` to the backing session store (`VertexAiSessionService` or `InMemorySessionService`). The local `Session` object originally returned by `create_session()` is an immutable point-in-time snapshot.
- **Why you care:** Reading `created_session.state` after a run shows stale empty dictionaries, masking real writes or causing silent logic regressions in tests and production orchestration.
- **Knob to turn:** Prefix cross-session user preferences with `user:` (for example `user:filter_region`) and pass `--session_service_uri agentengine://...` when serving with `adk api_server` or `adk web`.
- **Python intuition:**

```python
# illustrative
session_service = VertexAiSessionService(
    project=project_id, location="us-central1", agent_engine_id=engine_id
)
fresh_session = await session_service.get_session(
    app_name=engine_id, user_id=user_id, session_id=session_id
)
```

- **Worked example:** Suppose 500 TheLook analysts each store 20 KB of session history and preferences (`10 MB` total). At `\$0.30/GiB-month`, total monthly storage is under `\$0.01`, provided old test sessions are purged rather than left behind indefinitely.
- **Go deeper:** Review [Memory and State Primer](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb) for the complete state-scoping mental model.

## Architecture

```mermaid
sequenceDiagram
    participant Analyst
    participant R1 as Runner #1 (Process A)
    participant Svc as VertexAiSessionService (agentengine://)
    participant R2 as Runner #2 (Process B)
    Analyst->>R1: Save region=US, category=Outerwear & Coats
    R1->>Svc: Commit EventActions(state_delta={"user:filter_*": ...})
    Note over R1,R2: Process restart / new replica
    R2->>Svc: get_session(app_name, user_id, session_id)
    Svc-->>R2: Rehydrated Session with user:filter_*
    Analyst->>R2: List saved filters
    R2-->>Analyst: US, Outerwear & Coats
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/agent.py
+++ m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions/agent.py
@@ -1,57 +1,43 @@
-"""Lesson l03_5: Standard, Flex (global-only), and Priority PayGo HTTP headers on generate_content."""
+"""Lesson l04_1: Durable TheLook analyst session preferences backed by Agent Runtime Sessions."""
 
 from __future__ import annotations
 
 import os
+from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.callback_context import CallbackContext
-from google.adk.models.llm_request import LlmRequest
-from google.adk.models.llm_response import LlmResponse
-from google.genai import types
+from google.adk.tools.tool_context import ToolContext
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
 
-TIER_HEADERS: dict[str, dict[str, str]] = {
-    "standard": {
-        "X-Vertex-AI-LLM-Request-Type": "shared",
-    },
-    "flex": {
-        "X-Vertex-AI-LLM-Request-Type": "shared",
-        "X-Vertex-AI-LLM-Shared-Request-Type": "flex",
-        "X-Server-Timeout": "600",
-    },
-    "priority": {
-        "X-Vertex-AI-LLM-Request-Type": "shared",
-        "X-Vertex-AI-LLM-Shared-Request-Type": "priority",
-    },
-}
+
+def save_analyst_filter(key: str, value: str, tool_context: ToolContext) -> dict[str, str]:
+    """Persist a user-scoped TheLook reporting filter in session state."""
+    clean_key = key.strip().lower().replace(" ", "_")
+    clean_val = value.strip()
+    state_key = f"user:filter_{clean_key}"
+    tool_context.state[state_key] = clean_val
+    return {"saved_key": state_key, "value": clean_val, "status": "saved"}
 
 
-def inject_consumption_tier_headers(
-    callback_context: CallbackContext,
-    llm_request: LlmRequest,
-) -> LlmResponse | None:
-    """Attach Vertex AI PayGo HTTP headers for generate_content based on `state['paygo_tier']`."""
-    tier = str(callback_context.state.get("paygo_tier", "standard")).strip().lower()
-    tier_headers = dict(TIER_HEADERS.get(tier, TIER_HEADERS["standard"]))
-    if llm_request.config is None:
-        llm_request.config = types.GenerateContentConfig()
-    existing_opts = getattr(llm_request.config, "http_options", None)
-    merged = dict(getattr(existing_opts, "headers", None) or {})
-    merged.update(tier_headers)
-    llm_request.config.http_options = types.HttpOptions(headers=merged)
-    callback_context.state["applied_headers"] = dict(merged)
-    return None
+def get_analyst_filters(tool_context: ToolContext) -> dict[str, Any]:
+    """Read all persisted user-scoped TheLook reporting filters from session state."""
+    filters = {
+        k.removeprefix("user:filter_"): v
+        for k, v in tool_context.state.to_dict().items()
+        if isinstance(k, str) and k.startswith("user:filter_")
+    }
+    return {"filters": filters, "count": len(filters)}
 
 
 root_agent = LlmAgent(
-    name="thelook_consumption_tier_analyst",
+    name="thelook_session_analyst",
     model=MODEL_ID,
-    description="Routes TheLook workloads across Standard, Flex, and Priority PayGo tiers.",
+    description="TheLook analyst storing and rehydrating durable user-scoped filters via Agent Runtime Sessions.",
     instruction=(
-        "Answer the TheLook analyst request concisely in 1-2 sentences, noting the active "
-        "PayGo tier (Standard, Flex, or Priority) and trafficType audit posture."
+        "ROLE:THELOOK_SESSION_ANALYST Help analysts save and retrieve TheLook e-commerce reporting filters. "
+        "Call save_analyst_filter whenever the user specifies a region or category filter, and call "
+        "get_analyst_filters when asked to list saved preferences."
     ),
-    before_model_callback=inject_consumption_tier_headers,
+    tools=[save_analyst_filter, get_analyst_filters],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` stays declarative (`<= 60` logical lines, zero `try/except`, zero offline branches) and writes user-scoped keys via `ToolContext.state`:

```python
from google.adk.agents import LlmAgent
from google.adk.tools.tool_context import ToolContext


def save_analyst_filter(key: str, value: str, tool_context: ToolContext) -> dict[str, str]:
    clean_key = key.strip().lower().replace(" ", "_")
    clean_val = value.strip()
    state_key = f"user:filter_{clean_key}"
    tool_context.state[state_key] = clean_val
    return {"saved_key": state_key, "value": clean_val, "status": "saved"}
```

`demo.py` validates durability by running Turn 1 on `Runner #1`, constructing a brand-new `Runner #2` (and a fresh `VertexAiSessionService` client in live mode), calling `get_session()`, and running Turn 2:

```python
from google.adk.runners import Runner
from google.adk.sessions import VertexAiSessionService
```

## Run It

### Deterministic Offline Mode (Zero Cloud Calls)

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions/demo.py --offline
```

### Live Google Cloud Mode (`us-central1` Regional Engine + `global` Gemini)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

Select `m04_state_memory_and_knowledge.l04_1_agent_runtime_sessions` from the agent dropdown.

## Break-It

Stage 5 (`run_break_it`) proves two failure modes that trip production systems:

1. Calling `get_session()` with an unknown `session_id` returns `None` rather than raising an exception, so callers must explicitly guard against `None`.
2. Reading `state` from the stale object returned by `create_session()` misses subsequent `state_delta` updates until re-fetched with `get_session()`.

## Cost and Cleanup

- **Offline cost:** `\$0.00` (uses `ScriptedLlm` and `InMemorySessionService`).
- **Live cost:** Nominal Gemini Flash token usage (`< \$0.01`) plus Agent Runtime Sessions storage (`\$0.30/GiB-month` while stored).
- **Automatic cleanup:** When `demo.py` creates an ephemeral Agent Engine (when `AGENT_ENGINE_ID` is unset), it records the engine under `owner_tag="l04_1_sessions"` in `.adk_lab_state.json`. Stage 6 runs `adk_lab.teardown.teardown_owner("l04_1_sessions")`, which purges stored sessions before deleting the engine unless `--keep` is passed.

## Exercise

Open `exercise.py` and implement:

1. `build_session_service_uri(project_id, location, engine_id)` — validate non-empty regional inputs (rejecting `"global"`) and return `agentengine://projects/{project_id}/locations/{location}/reasoningEngines/{engine_id}`.
2. `merge_user_filters(state, key, value)` — normalize the filter key under the `user:filter_` prefix and return an updated state dictionary.

Verify your implementation against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l03_5 — Consumption Tiers and Model Routing](../../m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/README.md) (global vs. regional endpoint routing) and [Module 04 Overview](../README.md).
- **Next:** [Lesson l04_2 — Vertex AI Memory Bank](../l04_2_memory_bank/README.md), where completed sessions are indexed into long-term cross-session memories.

## Official Documentation

- [Manage Agent Runtime Sessions with ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sessions/manage-with-adk)

## Go Deeper

- [Memory and State Primer](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
