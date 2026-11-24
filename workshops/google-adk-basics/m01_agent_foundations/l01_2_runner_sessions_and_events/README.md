# Lesson `l01_2`: Runner, Sessions, and Event Streams

> **Estimated time:** 20–25 min | **Level:** Beginner (L100) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

An `LlmAgent` by itself is stateless—it does not remember Turn 1 when Turn 2 arrives, nor does it manage streaming outputs or tool-call round-trips. In production, analysts ask follow-up questions (*"Now compare that same category against returns"*), and two silent bugs routinely break naive integrations:

1. Reading `event.is_final_response` as a boolean attribute instead of invoking the method `event.is_final_response()`—a bound Python method is always truthy, causing callers to treat intermediate tool calls or partial chunks as final user answers.
2. Inspecting the stale `Session` object returned by `create_session()` instead of calling `await session_service.get_session(...)` after `runner.run_async()` finishes, which makes persisted events and state updates look empty.

This lesson wires `Runner` and `InMemorySessionService` explicitly so you see every `Event` flowing through the ADK event loop across a 3-turn TheLook scoping conversation.

## Learning Objectives

1. Orchestrate multi-turn conversations with `Runner` and `InMemorySessionService` sharing a single `(app_name, user_id, session_id)` tuple.
2. Filter final assistant messages accurately by calling `event.is_final_response()` as a method.
3. Inspect core `Event` fields (`author`, `invocation_id`, `content`, `actions`, `usage_metadata`).
4. Re-fetch mutated session history and state via `await session_service.get_session(...)` rather than reusing the initial `create_session()` snapshot.

## 🧠 Intuition First

- **What it does:** `Runner` drives the async event loop between your user messages, `SessionService`, and `LlmAgent`. On every turn, `Runner.run_async()` loads prior session events into the model prompt, streams new `Event` objects back to your caller, and commits each completed event through `session_service.append_event()`.
- **Why you care:** Every downstream ADK feature—session state deltas, tool calls, artifact versions, human-in-the-loop pauses, and multi-agent transfers—travels as structured `Event` objects through this exact loop.
- **Knob to turn:** `RunConfig(max_llm_calls=12)` caps the maximum number of model invocations per turn so runaway tool loops cannot generate unbounded Vertex AI spend; `session_id` isolates independent analyst conversations.
- **Python intuition:**
  ```python
  # illustrative
  # Each turn appends at least 2 events (1 user prompt + 1 final model reply)
  min_persisted_events = num_turns * 2
  ```
- **Worked example:** In this 3-turn TheLook session (`Q4`, `Outerwear & Coats`, `United States`), `create_session()` starts with `0` events. After 3 turns complete, `await session_service.get_session(...)` returns `6` persisted events (`3` user messages + `3` model replies), while the stale initial snapshot still shows `0` events (`InMemorySessionService` returns deep copies).
- **Go deeper:** Review loop architecture in [`learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb`](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb) and state persistence fundamentals in [`learning/16-agents-and-tool-use/03_memory_and_state.ipynb`](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## Architecture

```mermaid
sequenceDiagram
    participant Caller as Analyst Caller
    participant Runner as ADK Runner
    participant Store as InMemorySessionService
    participant Agent as LlmAgent (thelook_analyst)

    Caller->>Store: create_session(app_name, user_id, session_id)
    loop Turns 1 to 3
        Caller->>Runner: run_async(session_id, user_message, run_config)
        Runner->>Store: load prior events
        Runner->>Agent: invoke with conversation history
        Agent-->>Runner: yield Event (author, invocation_id, content)
        Runner->>Store: append_event(session, event)
        Runner-->>Caller: yield Event -> check event.is_final_response()
    end
    Caller->>Store: get_session(app_name, user_id, session_id)
    Store-->>Caller: fresh Session with >= 6 events
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/agent.py
+++ m01_agent_foundations/l01_2_runner_sessions_and_events/agent.py
@@ -1,3 +1,3 @@
-"""Minimal TheLook e-commerce analyst LlmAgent on Vertex AI."""
+"""Multi-turn TheLook analyst demonstrating Runner sessions and event streams."""
 
 from __future__ import annotations
@@ -13,17 +13,13 @@
     model=DEFAULT_MODEL,
     description=(
-        "Foundational TheLook e-commerce analyst that explains KPI concepts, "
-        "dataset tables, and Vertex AI agent fundamentals."
+        "Multi-turn TheLook e-commerce analyst that tracks active category, "
+        "quarter, and region context across turns in a single ADK session."
     ),
     instruction=(
-        "You are the TheLook e-commerce analyst working over the "
-        "bigquery-public-data.thelook_ecommerce catalog (orders, order_items, "
-        "products, users). Answer questions concisely with clear retail KPI "
-        "definitions, and never fabricate live query results when no database "
-        "tool is attached."
+        "You are the TheLook e-commerce analyst working over "
+        "bigquery-public-data.thelook_ecommerce (orders, order_items, products, "
+        "users). Remember the analyst's active product category, reporting "
+        "quarter, and country across turns within the same session, reference "
+        "that scope in follow-up answers, and never fabricate live database rows."
     ),
-    # Delegation `mode` (default None -> 'chat' for sub-agents, 'single_turn' in workflows):
-    #   'chat'        -> conversational transfer via transfer_to_agent
-    #   'task'        -> multi-turn task completion ending in finish_task
-    #   'single_turn' -> one-shot inline sub-agent invocation without user chat
 )
```
<!-- adk-lesson-diff:end -->

- Evolves `root_agent`'s `description` and `instruction` from single-turn definitions to multi-turn session-context tracking (category, quarter, and country).
- Introduces an explicit `Runner` + `InMemorySessionService` execution loop in `demo.py` (`run_multi_turn_session`) demonstrating 3 sequential turns on `session_01`.
- Proves the difference between the stale `create_session()` return value (`0` events) and the freshly fetched `await session_service.get_session(...)` record (`>= 6` events).

## Code Walkthrough

### 1. Explicit Multi-Turn `Runner` Loop (`demo.py`)

`run_multi_turn_session` creates one session, sends three consecutive prompts, checks `event.is_final_response()` with parentheses, and re-fetches the session afterward:

```python
from google.adk.agents import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService


async def run_multi_turn_session(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    session_service = InMemorySessionService()
    runner = Runner(
        app_name=APP_NAME,
        agent=target,
        session_service=session_service,
    )
    stale_snapshot = await session_service.create_session(
        app_name=APP_NAME,
        user_id="learner_01",
        session_id="session_01",
    )
    # ... loop over prompts calling runner.run_async() and event.is_final_response() ...
    fresh_session = await session_service.get_session(
        app_name=APP_NAME,
        user_id="learner_01",
        session_id="session_01",
    )
```

Notice two subtle ADK 2.15 details:

- `InMemorySessionService.create_session()` returns a deep copy of the newly created session. Always call `await session_service.get_session(...)` after a turn finishes to observe appended events or updated state.
- Checking `if event.is_final_response():` invokes the method on `Event`, returning `True` only when the event carries a completed non-partial final reply.

## Run It

```bash
# Live default (3 turns on Vertex AI + ADC; exits code 2 if credentials are missing)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_2_runner_sessions_and_events/demo.py

# Deterministic offline CI mode (3 scripted turns, zero cloud calls)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_2_runner_sessions_and_events/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) demonstrates two frequent runtime mistakes:

1. **Calling `runner.run_async()` on an uncreated `session_id`:** Raises `ValueError` (`Session not found`) unless the session was created first (or `auto_create_session=True` was opted in explicitly).
2. **Checking `callable(event.is_final_response)` vs `event.is_final_response()`:** Prints that `is_final_response` is a bound method (`callable(...) == True`) whose uncalled truthiness would always evaluate to `True` even when `event.is_final_response()` returns `False`.

## Cost and Cleanup

- **LLM Call Guardrail:** `RunConfig(max_llm_calls=12)` caps calls across the run. Three conversational turns invoke `3` LLM calls on `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output; estimated \$0.01–\$0.03 live, \$0.00 offline).
- **Context Growth Note:** Because `Runner` replays prior session events on every turn, prompt tokens grow linearly with turn count; Module 04 shows persistent session backends and later workshops cover event compaction.
- **Cleanup:** `InMemorySessionService` stores all session state strictly in process RAM—zero cloud resources are created. Audit any prior ledger entries with `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement `run_multi_turn_conversation(agent, prompts) -> tuple[list[str], int]`:

1. Create an `InMemorySessionService` and `Runner`, create a session, and send every prompt in `prompts` using `RunConfig(max_llm_calls=6)`.
2. Extract text strictly when `event.is_final_response()` is `True`.
3. Re-fetch the session with `await session_service.get_session(...)` and return `(final_responses, len(fresh_session.events))`.

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_2_runner_sessions_and_events/exercise.py

# Reference solution verification (deterministic offline check)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_2_runner_sessions_and_events/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l01_1`: Hello Agent on Vertex AI](../l01_1_hello_agent_on_vertex_ai/README.md)
- **Next Lesson:** [Lesson `l01_3`: Generation Config, Thinking, Safety, and Billing Labels](../l01_3_generation_config_and_labels/README.md)
- **Module Overview:** [Module 01 — Agent Foundations on Vertex AI](../README.md)

## Official Documentation

- [ADK Runtime Overview](https://adk.dev/runtime/)
- [ADK Event Loop](https://adk.dev/runtime/event-loop/)
- [ADK Events](https://adk.dev/events/)
- [ADK Sessions](https://adk.dev/sessions/session/)

## Go Deeper

- [Agent Loop From Scratch (`learning/16`)](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb)
- [Memory and State (`learning/16`)](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
