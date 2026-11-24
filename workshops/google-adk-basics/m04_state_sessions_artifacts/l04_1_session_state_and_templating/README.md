# Lesson `l04_1`: Session State and Templating

> **Estimated time:** 25 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

A retail analytics agent that asks Elena for her preferred category and reporting currency on every new session forces repetitive prompting and risks leaking temporary turn scratchpads into long-lived memory. Worse, embedding `{user_name}` directly into an `LlmAgent` instruction without the optional `?` marker crashes cold `adk web` sessions with a `KeyError` before the first model turn even starts.

This lesson equips the **TheLook e-commerce analyst** (`bigquery-public-data.thelook_ecommerce`) with ADK 2.15's four-scope state model (`session`, `user:`, `app:`, `temp:`), optional `{key?}` template rendering, and the mandatory `await session_service.get_session(...)` re-fetch habit.

## Learning Objectives

1. Mutate session state safely inside a Python function tool through `tool_context.state` (reading the active session ID from `tool_context.session.id`) rather than global variables.
2. Distinguish the lifetime and visibility of unprefixed session keys, `user:` cross-session keys, `app:` global keys, and `temp:` single-invocation keys.
3. Guard every optional prompt placeholder with `{key?}` (such as `{user_name?}`, `{preferred_category?}`, and `{user:currency?}`) so cold sessions render without `KeyError`.
4. Re-fetch persisted session snapshots with `await session_service.get_session(...)` instead of reading the stale `Session` object returned by `create_session()`.

## Intuition First

- **What it does:** ADK attaches a typed `State` delta dictionary to every `Event`. Prefixes on key names tell the `SessionService` which storage bucket owns each key when `append_event()` commits the turn.
- **Why you care:** Storing `preferred_category` with `user:` lets Elena open a second session tomorrow and immediately retain `"Outerwear & Coats"`, while storing an intermediate filter under `temp:` guarantees throwaway scratch state never bloats Firestore or SQLite.
- **Knob to turn:** Prefix each state key by its intended lifetime (`""`, `"user:"`, `"app:"`, `"temp:"`) and append `?` inside instruction templates (`{user_name?}`) whenever a key might be absent at turn zero.
- **Python intuition:**
  ```python
  # illustrative
  scope_lifetimes = {"": "1 session", "user:": "all sessions for user", "app:": "all users", "temp:": "current turn only"}
  ```
- **Worked example:** Suppose Elena runs 40 TheLook analyst turns across 5 sessions in a week. Keeping a 1 KB query filter scratchpad in `temp:last_filter_category` instead of session state avoids persisting 40 KB of stale metadata, while saving `user:preferred_category = "Outerwear & Coats"` once eliminates 4 redundant setup turns (saving ~\$0.004 in Gemini Flash input tokens per analyst per week).
- **Go deeper:** Review memory and state fundamentals in [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Analyst Turn<br/>(Elena)"] --> R["ADK Runner"]
    R --> T["Instruction Template<br/>{user_name?} / {preferred_category?} / {user:currency?}"]
    T --> A["thelook_stateful_analyst<br/>(gemini-3.8-flash)"]
    A --> FN["set_analyst_preferences<br/>(ToolContext.state)"]
    FN --> S1["session key<br/>preferred_category"]
    FN --> S2["user: keys<br/>user:preferred_category, user:currency"]
    FN --> S3["app: key<br/>app:thelook_dataset"]
    FN --> S4["temp: key (evicted)<br/>temp:last_filter_category"]
    S2 --> SESS2["Session 2 (same user_id)<br/>Inherits user: and app:"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_tools_on_google_cloud/l03_5_code_execution/agent.py
+++ m04_state_sessions_artifacts/l04_1_session_state_and_templating/agent.py
@@ -1,3 +1,3 @@
-"""Exact TheLook e-commerce unit-economics calculations via BuiltInCodeExecutor."""
+"""TheLook analyst demonstrating session, user:, app:, and temp: state scopes with {key?}."""
 
 from __future__ import annotations
@@ -6,24 +6,40 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.code_executors import BuiltInCodeExecutor
-from google.genai import types
+from google.adk.tools import ToolContext
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"
+
+
+def set_analyst_preferences(
+    category: str,
+    currency: str,
+    tool_context: ToolContext,
+) -> dict[str, str]:
+    """Persist TheLook focus category and currency across ADK state scopes."""
+    tool_context.state["preferred_category"] = category
+    tool_context.state["user:preferred_category"] = category
+    tool_context.state["user:currency"] = currency
+    tool_context.state["app:thelook_dataset"] = THELOOK_DATASET
+    tool_context.state["temp:last_filter_category"] = category
+    return {
+        "status": "updated",
+        "category": category,
+        "currency": currency,
+        "scopes": "session,user,app,temp",
+    }
+
 
 root_agent = LlmAgent(
-    name="thelook_code_execution_analyst",
+    name="thelook_stateful_analyst",
     model=DEFAULT_MODEL,
-    description="Computes exact TheLook revenue, return-adjusted margin, and AOV using Python execution.",
+    description="TheLook analyst tracking preferences across session, user:, app:, and temp: scopes.",
     instruction=(
-        "You are a quantitative TheLook e-commerce analyst. For every arithmetic, "
-        "margin, or cohort calculation, ALWAYS write and execute Python code with "
-        "BuiltInCodeExecutor instead of estimating mentally. Report exact values to "
-        "two decimal places."
+        "You are the TheLook e-commerce analyst assisting {user_name?}.\n"
+        "Active category focus: {preferred_category?}.\n"
+        "Preferred currency: {user:currency?}.\n"
+        "When the analyst updates their focus category or currency, call "
+        "`set_analyst_preferences` and confirm the updated scopes concisely."
     ),
-    code_executor=BuiltInCodeExecutor(),
-    generate_content_config=types.GenerateContentConfig(
-        temperature=0.1,
-        max_output_tokens=512,
-        labels={"workshop": "google-adk", "module": "m03", "lesson": "l03_5"},
-    ),
+    tools=[set_analyst_preferences],
 )
```
<!-- adk-lesson-diff:end -->

- Transitions the TheLook analyst from Module 03's stateless `BuiltInCodeExecutor` into Module 04's stateful `ToolContext` design.
- Introduces `set_analyst_preferences` writing across all four ADK state scopes (`session`, `user:`, `app:`, and `temp:`).
- Adds optional `{user_name?}`, `{preferred_category?}`, and `{user:currency?}` placeholders so cold sessions never fail during instruction injection.

## Code Walkthrough

In `agent.py`, `set_analyst_preferences` receives `tool_context: ToolContext` automatically from ADK (hidden from the model's function-call schema) and records state mutations that ADK commits via `event.actions.state_delta`:

```python
def set_analyst_preferences(
    category: str,
    currency: str,
    tool_context: ToolContext,
) -> dict[str, str]:
    """Persist TheLook focus category and currency across ADK state scopes."""
    tool_context.state["preferred_category"] = category
    tool_context.state["user:preferred_category"] = category
    tool_context.state["user:currency"] = currency
    tool_context.state["app:thelook_dataset"] = THELOOK_DATASET
    tool_context.state["temp:last_filter_category"] = category
    return {
        "status": "updated",
        "category": category,
        "currency": currency,
        "scopes": "session,user,app,temp",
    }
```

`root_agent` wires `{user_name?}`, `{preferred_category?}`, and `{user:currency?}` into its instruction template:

```python
root_agent = LlmAgent(
    name="thelook_stateful_analyst",
    model=DEFAULT_MODEL,
    description="TheLook analyst tracking preferences across session, user:, app:, and temp: scopes.",
    instruction=(
        "You are the TheLook e-commerce analyst assisting {user_name?}.\n"
        "Active category focus: {preferred_category?}.\n"
        "Preferred currency: {user:currency?}.\n"
        "When the analyst updates their focus category or currency, call "
        "`set_analyst_preferences` and confirm the updated scopes concisely."
    ),
    tools=[set_analyst_preferences],
)
```

In `demo.py`, `run_scoped_state_turns` explicitly compares the stale snapshot `s1_initial` returned by `create_session()` against `s1_fresh` returned by `await session_service.get_session(...)`, verifies `"temp:last_filter_category"` is evicted, and creates `session_2` to verify `user:` and `app:` inheritance while confirming session-only `preferred_category` stays isolated.

## Run It

```bash
# Live default (Vertex AI + ADC; exits code 2 if credentials are missing)
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_1_session_state_and_templating/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_1_session_state_and_templating/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it` in `demo.py`) creates a cold session with empty state and invokes ADK's `inject_session_state()` twice:

1. `"Hello {user_name?} ({preferred_category?})"` resolves cleanly to `"Hello  ()"`.
2. `"Hello {user_name}"` (without `?`) immediately raises `KeyError: "Context variable not found: `user_name`."`.

**Remediation:** Always append `?` to optional template placeholders whenever an agent can be opened cold in `adk web` or `adk api_server`.

## Cost and Cleanup

- **Guardrails:** `demo.py` bounds turns with `RunConfig(max_llm_calls=12)` using `gemini-3.8-flash` (\$0.75 / 1M input tokens, \$3.75 / 1M output tokens per `adk_lab/pricing.json`).
- **Cloud footprint:** Uses `InMemorySessionService` with zero persistent cloud resources created.
- **Ledger check:** Confirm zero active resources with `python3 workshops/google-adk-basics/infra/teardown.py --dry-run`.

## Exercise

Open `exercise.py` and implement `update_kpi_watchlist(metric, tool_context)` and `verify_cross_session_persistence()` so `user:watchlist_metric` and `app:kpi_catalog` survive into Session 2 while `temp:last_metric_check` is evicted.

```bash
# Starter stub exits non-zero with NotImplementedError until completed
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_1_session_state_and_templating/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_1_session_state_and_templating/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l03_5`: Code Execution with BuiltInCodeExecutor](../../m03_tools_on_google_cloud/l03_5_code_execution/README.md)
- **Next:** [Lesson `l04_2`: Dynamic Instructions from Cloud Storage](../l04_2_dynamic_instructions/README.md)
- **Module Home:** [Module 04 — State, Sessions, and Artifacts](../README.md)

## Official Documentation

- [ADK Session State and Scope Prefixes](https://adk.dev/sessions/state/)
- [ADK Session Lifecycle and Services](https://adk.dev/sessions/session/)
- [ADK Sessions Overview](https://adk.dev/sessions/)

## Go Deeper

- [Memory and State Notebook](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Agents and Tool Use Curriculum](../../../../learning/16-agents-and-tool-use/README.md)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
