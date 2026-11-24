# Cheatsheet 02 — `Runner`, `Session`, `RunConfig`, and `Event` API

> [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 01](../lectures/01_agent_foundations_on_vertex_ai.md) | [Lecture 02](../lectures/02_structured_contracts_and_validation.md) | [Architecture 01](../architectures/01_agent_foundations_and_event_loop_topology.md)

Quick-reference card for driving the asynchronous ADK `2.15.0` execution loop, enforcing per-run guardrails, inspecting events safely, and reading updated session state (`l01_2`, `l01_4`, `l04_1`, `l04_3`).

## 1. `Runner` vs. `InMemoryRunner` (`google.adk.runners`)

| Parameter | `Runner(...)` | `InMemoryRunner(...)` | ADK `2.15.0` Rule |
| :--- | :--- | :--- | :--- |
| `app` | `App` or `None` | `App` or `None` | **Preferred in 2.15:** pass `app=App(name=..., root_agent=..., plugins=[...])`. |
| `agent` | `BaseAgent` or `None` | `BaseAgent` or `None` | Alternative when no plugins are needed; mutually exclusive with `app`. |
| `app_name` | `str` or `None` | `str` or `None` | Required when passing `agent=` directly; inferred automatically when passing `app=`. |
| `session_service` | `BaseSessionService` (required) | Built-in `InMemorySessionService` | Supply `FirestoreSessionService` or `DatabaseSessionService(db_url=...)` in production. |
| `artifact_service` | `BaseArtifactService` or `None` | Built-in `InMemoryArtifactService` | Supply `GcsArtifactService(bucket_name=...)` for durable binary/text artifacts. |
| `memory_service` | `BaseMemoryService` or `None` | Built-in `InMemoryMemoryService` | Supply `VertexAiMemoryBankService` in Advanced `l04_2`. |
| `auto_create_session` | `bool` (`False`) | `bool` (`False`) | Keep `False` in explicit scripts and call `await session_service.create_session(...)` first. |
| `plugins` | **Deprecated** | **Deprecated** | Do **not** pass `plugins=` to `Runner`; attach plugins on `App(plugins=[...])` instead. |

## 2. `RunConfig` Key Fields (`google.adk.agents.RunConfig`, `extra='forbid'`)

`RunConfig` rejects unknown keys (`extra='forbid'`). Always set a conservative `max_llm_calls` ceiling in workshops and production batch jobs.

| Field | Type | Default | Operational Purpose |
| :--- | :--- | :--- | :--- |
| `max_llm_calls` | `int` | `500` | Hard cap on model round-trips per invocation; set `<= 12` in lessons to halt infinite tool loops. |
| `streaming_mode` | `StreamingMode` (`NONE`, `SSE`, `BIDI`) | `StreamingMode.NONE` | Import from `google.adk.agents.run_config`; use `SSE` for token streaming, `BIDI` for Live API. |
| `labels` | `dict[str, str]` or `None` | `None` | Per-run Vertex AI billing labels merged onto requests. |
| `custom_metadata` | `dict[str, Any]` or `None` | `None` | Structured trace/telemetry tags attached to the invocation. |
| `http_options` | `types.HttpOptions` or `None` | `None` | Request timeouts and custom HTTP headers (such as Vertex PayGo routing headers in Advanced `l03_5`). |
| `telemetry` | `TelemetryConfig` or `None` | `None` | Fine-grained per-run OpenTelemetry capture override. |
| `service_tier` | `str` or `None` | `None` | Applies to the Interactions API; standard `generate_content` consumption tiers use HTTP headers. |
| `save_live_blob` | `bool` | `False` | Controls whether bidirectional audio/video blobs are saved as artifacts during `run_live()`. |

## 3. `Session` and `BaseSessionService` Async Lifecycle

Every `BaseSessionService` method is `async`. The `Session` returned by `create_session()` is an in-memory snapshot; it is **not** mutated automatically by remote backends (`FirestoreSessionService`, `DatabaseSessionService`, `VertexAiSessionService`) after `run_async()` completes.

| Method / Field | Signature / Type | Key Usage Rule |
| :--- | :--- | :--- |
| `create_session(...)` | `await svc.create_session(app_name=..., user_id=..., state=..., session_id=...)` | Creates a new session record and optionally seeds initial state keys. |
| `get_session(...)` | `await svc.get_session(app_name=..., user_id=..., session_id=...)` | **Mandatory after `run_async()`** to inspect committed `state` and `events`. |
| `list_sessions(...)` | `await svc.list_sessions(app_name=..., user_id=...)` | Returns lightweight session metadata for a user within `app_name`. |
| `delete_session(...)` | `await svc.delete_session(app_name=..., user_id=..., session_id=...)` | Deletes the session document and its event subcollection (call during cleanup). |
| `append_event(...)` | `await svc.append_event(session=..., event=...)` | Invoked automatically by `Runner` to commit `actions.state_delta` atomically. |
| `Session.id` | `str` | Unique session identifier (also read inside `InstructionProvider` via `context.session.id`). |
| `Session.state` | `dict[str, Any]` | Merged view of session, `user:`, and `app:` state (`temp:` keys are stripped after invocation). |
| `Session.events` | `list[Event]` | Ordered append-only log of user turns, model tool calls, tool responses, and final answers. |
| `Session.last_update_time` | `float` | POSIX timestamp updated on every committed event. |

## 4. `Event` and `EventActions` Anatomy (`google.adk.events`)

| Attribute | Location | Meaning |
| :--- | :--- | :--- |
| `event.id` / `event.invocation_id` | `Event` | Unique event ID and shared invocation correlation ID for a single user turn. |
| `event.author` | `Event` | `"user"` or the `name` of the emitting `LlmAgent` / node. |
| `event.content` | `Event` | `types.Content` containing text parts, `function_call`, `function_response`, or executable code parts. |
| `event.partial` | `Event` | `True` for intermediate `SSE` chunks; `False` on committed complete events. |
| `event.turn_complete` | `Event` | Indicates whether the model finished its turn in streaming/live mode. |
| `event.finish_reason` | `Event` | Gemini stop reason (`STOP`, `MAX_TOKENS`, `SAFETY`, etc.). |
| `event.usage_metadata` | `Event` | Actual `prompt_token_count`, `candidates_token_count`, `cached_content_token_count`, `total_token_count`. |
| `event.long_running_tool_ids` | `Event` | Set of tool call IDs awaiting asynchronous completion (Intermediate `l05_2`). |
| `event.actions.state_delta` | `EventActions` | Key-value state mutations committed atomically when `append_event()` succeeds. |
| `event.actions.artifact_delta` | `EventActions` | Map of `filename -> new_version_int` recorded when tools save artifacts. |
| `event.actions.transfer_to_agent` | `EventActions` | Target agent name for LLM-driven delegation (Intermediate `l03_1`). |
| `event.actions.skip_summarization` | `EventActions` | When `True`, surfaces a tool response directly as the final user reply without a second LLM call. |
| `event.actions.requested_tool_confirmations` | `EventActions` | Pending HITL tool confirmation requests keyed by function call ID (Intermediate `l05_1`). |
| `event.actions.route` | `EventActions` | Conditional workflow branch key emitted by routing nodes (Intermediate `l01_4`). |

## 5. Correct `event.is_final_response()` Event Loop Pattern

`event.is_final_response()` is a **method**, not a boolean attribute. Referencing it without parentheses evaluates to a bound method object, which is always truthy in Python and silently breaks multi-step tool loops.

```python
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

async def run_turn(app, user_id: str, prompt: str) -> tuple[str, dict]:
    runner = InMemoryRunner(app=app)
    session = await runner.session_service.create_session(
        app_name=app.name,
        user_id=user_id,
    )
    final_text = ""
    run_cfg = RunConfig(max_llm_calls=8, labels={"workshop": "google-adk"})
    user_msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session.id,
        new_message=user_msg,
        run_config=run_cfg,
    ):
        # Always invoke as a method with parentheses!
        if event.is_final_response() and event.content and event.content.parts:
            final_text = "".join(p.text or "" for p in event.content.parts)

    # Always re-fetch session from the service to read committed state deltas
    fresh = await runner.session_service.get_session(
        app_name=app.name,
        user_id=user_id,
        session_id=session.id,
    )
    return final_text, dict(fresh.state if fresh else {})
```

## 6. Inspecting Tool Calls, Token Usage, and Cost with `adk_lab`

Use `adk_lab.events` and `adk_lab.usage` in lesson runners and pytest suites so every turn prints clean, sanitized telemetry without hand-rolling event parsers:

```python
from adk_lab.events import summarize_events
from adk_lab.usage import estimate_usage_cost

# Extract prompt/candidate/cached tokens safely from collected ADK Event objects
prompt_tokens = sum((e.usage_metadata.prompt_token_count or 0) for e in events if e.usage_metadata)
output_tokens = sum((e.usage_metadata.candidates_token_count or 0) for e in events if e.usage_metadata)
cached_tokens = sum((e.usage_metadata.cached_content_token_count or 0) for e in events if e.usage_metadata)

report = estimate_usage_cost(
    "gemini-3.8-flash",
    prompt_tokens=prompt_tokens,
    candidate_tokens=output_tokens,
    cached_tokens=cached_tokens,
)
print(report.format_summary())
```

## 7. Runner and Session Pitfalls Matrix

| Failure Mode | Why It Happens | Production Fix |
| :--- | :--- | :--- |
| Tool-call event treated as final text | Checking `event.is_final_response` without parentheses (`()`). | Always call `event.is_final_response()` as a method. |
| `state` dict looks empty after turn | Reading `session.state` from the stale object returned by `create_session()`. | Call `await session_service.get_session(...)` after `run_async()` exits. |
| Run stops with `LlmCallsLimitExceededError` | Unbounded retry loop hit `RunConfig(max_llm_calls=...)`. | Inspect Stage 4 tool error payloads; fix tool schema or raise `max_llm_calls` deliberately. |
| `SessionNotFoundError` on `run_async` | Forgot to call `await session_service.create_session(...)` with matching `app_name` and `user_id`. | Pass the exact `app.name`, `user_id`, and `session.id` returned by `create_session()`. |
| `ValidationError` on `RunConfig(...)` | Unknown keyword argument passed to `RunConfig` (`extra='forbid'`). | Verify field spelling against Section 2 (`streaming_mode`, `max_llm_calls`, `labels`). |
| Streaming chunks duplicated in final answer | Concatenating both `event.partial == True` chunks and the final committed event. | Accumulate text only when `not event.partial` (or only on `event.is_final_response()`). |

## Official References

- [ADK Runtime Overview](https://adk.dev/runtime/)
- [ADK Runtime Event Loop](https://adk.dev/runtime/event-loop/)
- [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)
- [ADK Events and EventActions Guide](https://adk.dev/events/)
- [ADK Session Lifecycle and Services](https://adk.dev/sessions/session/)
- [ADK App Container and Plugins Guide](https://adk.dev/apps/)
