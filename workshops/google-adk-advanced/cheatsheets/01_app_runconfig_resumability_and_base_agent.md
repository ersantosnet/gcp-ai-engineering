# Cheatsheet 01 — `App`, `RunConfig`, Resumability, and Custom `BaseAgent`

- **Module Alignment:** `m01_advanced_agents_and_durable_orchestration` (`l01_1`–`l01_3`)
- **Companions:** [Lecture 01](../lectures/01_custom_base_agents_durable_resumability_and_hitl.md) | [ADR 01](../architectures/01_custom_base_agent_and_durable_resumability_topology.md) | [Cheatsheets Index](./README.md)

## 1. `App` Container Fields (`google.adk.apps.App`)

Always register plugins, context caching, event compaction, and resumability on `App(...)` — **never** on deprecated `Runner(plugins=...)`.

| Field | Type | Default | Production Guidance |
| :--- | :--- | :--- | :--- |
| `name` | `str` | Required | Valid Python/URL identifier (`thelook_governed_agent`); scopes sessions, artifacts, and trigger routes |
| `root_agent` | `BaseAgent \| Workflow` | Required | Top-level `BaseAgent`, `LlmAgent`, or `Workflow` entry point |
| `plugins` | `list[BasePlugin]` | `[]` | App-wide interceptors (`BigQueryAgentAnalyticsPlugin`, `ToolCallIntegrityPlugin`, `ModelArmorPlugin`) |
| `context_cache_config` | `ContextCacheConfig \| None` | `None` | Enables explicit Vertex AI context caching across repeated static prefixes (`min_tokens >= 4096`) |
| `events_compaction_config` | `EventsCompactionConfig \| None` | `None` | Import from `google.adk.apps.app` (NOT `google.adk.apps`); summarizes old turns to bound token growth |
| `resumability_config` | `ResumabilityConfig \| None` | `None` | Set `ResumabilityConfig(is_resumable=True)` to checkpoint state across process restarts and HITL pauses |

## 2. `RunConfig` Reference (`google.adk.agents.RunConfig`, `extra='forbid'`)

`RunConfig` enforces `extra='forbid'` — any typo or invented field raises Pydantic `ValidationError` immediately.

| Parameter | Type / Values | Default | Critical ADK `2.15.0` Rule |
| :--- | :--- | :--- | :--- |
| `max_llm_calls` | `int` | `500` | Set `>= 20` on multi-branch cascades, loops, and tool+schema flows (`L4`) while capping runaway spend |
| `streaming_mode` | `StreamingMode.NONE \| SSE \| BIDI` | `NONE` | Import `StreamingMode` from `google.adk.agents.run_config`; use `BIDI` exclusively with `run_live()` |
| `service_tier` | `'standard' \| 'flex' \| 'priority' \| 'deferred' \| None` | `None` | **Interactions API ONLY — ignored by `generate_content`!** Use `http_options` headers for Vertex PayGo |
| `http_options` | `types.HttpOptions \| None` | `None` | Inject `X-Vertex-AI-LLM-Shared-Request-Type` (`flex`/`priority`) and `X-Vertex-AI-LLM-Request-Type: shared` |
| `labels` | `dict[str, str] \| None` | `None` | Attach FinOps billing labels (`{"workshop": "google-adk-advanced", "stage": "s3"}`) |
| `custom_metadata` | `dict[str, Any] \| None` | `None` | Arbitrary run metadata propagated to callbacks, plugins, and `agent_events` |
| `telemetry` | `TelemetryConfig \| None` | `None` | Controls per-run `capture_message_content` and OTel GenAI semantic conventions (NOT PII span redaction) |
| `speech_config` / `response_modalities` | Live API audio configs | `None` | Paired with `gemini-3.8-live` on regional `GOOGLE_CLOUD_REGION=us-central1` |
| `input_audio_transcription` / `output_audio_transcription` | `AudioTranscriptionConfig \| None` | `None` | Emits text transcripts alongside bidirectional PCM audio streams |
| `context_window_compression` / `session_resumption` | Live API stream controls | `None` | Keeps long voice briefings within token limits and reconnects dropped WebSockets |
| `tool_thread_pool_config` | `ToolThreadPoolConfig \| None` | `None` | Bounds thread pool concurrency for synchronous blocking tools |
| `get_session_config` / `model_input_context` | Session fetch & context overrides | `None` | Fine-tunes session history loading and per-run model input context window |

**Precedence Rule:** Per-call `RunConfig` overrides agent-level `GenerateContentConfig` defaults for labels and HTTP options, while model sampling parameters (`temperature`, `max_output_tokens`, `thinking_config`) live on `LlmAgent(generate_content_config=types.GenerateContentConfig(...))`.

## 3. Custom `BaseAgent` Model Cascade Recipe (`l01_1`)

```python
from collections.abc import AsyncGenerator
from typing import ClassVar
from google.adk.agents import BaseAgent, LlmAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event

class TheLookCascadeAgent(BaseAgent):
    """Routes simple lookups to Flash-Lite, SQL to Flash, and deep audits to Argon."""

    lite_agent: LlmAgent
    flash_agent: LlmAgent
    argon_agent: LlmAgent
    COMPLEX_KEYWORDS: ClassVar[tuple[str, ...]] = ("cohort", "attribution", "elasticity", "forecast")

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        user_text = (ctx.user_content.parts[0].text or "").lower() if ctx.user_content else ""
        if any(k in user_text for k in self.COMPLEX_KEYWORDS):
            target = self.argon_agent
        elif "join" in user_text or "margin" in user_text:
            target = self.flash_agent
        else:
            target = self.lite_agent

        async for event in target.run_async(ctx):
            yield event
```

**Checklist for `BaseAgent` subclasses:**
- Pass child agents into `sub_agents=[lite_agent, flash_agent, argon_agent]` when instantiating so ADK wires `parent_agent` and displays the full tree in `adk web`.
- Inspect `BaseAgent` fields: `name`, `description`, `rerun_on_resume`, `wait_for_output`, `retry_config`, `timeout`, `input_schema`, `output_schema`, `state_schema`, `parent_agent`, `sub_agents`, `before_agent_callback`, `after_agent_callback`.
- Always check terminal events with **`event.is_final_response()`** (method call, NEVER bare attribute).

## 4. Cross-Restart Resumability & Structured Payload HITL (`l01_2`–`l01_3`)

```python
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import Runner
from google.adk.tools import FunctionTool
from google.genai import types

export_tool = FunctionTool(func=run_bounded_bq_export, require_confirmation=True)

app = App(
    name="thelook_hitl_app",
    root_agent=analyst_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)

# Turn 1: Detect pause & extract confirmation FunctionCall ID
confirmation_call_id = None
async for event in runner_p1.run_async(user_id=uid, session_id=sid, new_message=turn1_msg):
    for fc in event.get_function_calls():
        if fc.name == "adk_request_confirmation":
            confirmation_call_id = fc.id

# Turn 2 (in a fresh Runner / restarted process sharing the same persistent SessionService):
turn2_msg = types.Content(
    role="user",
    parts=[
        types.Part.from_function_response(
            id=confirmation_call_id,
            name="adk_request_confirmation",
            response={
                "confirmed": True,
                "payload": {"approver": "vp_analytics", "ticket_id": "JIRA-8821", "max_mb": 50},
            },
        )
    ],
)
async for event in runner_p2.run_async(user_id=uid, session_id=sid, new_message=turn2_msg):
    if event.is_final_response():
        print(event.content.parts[0].text)
```

## 5. Common Pitfalls

| Mistake | Result | Fix |
| :--- | :--- | :--- |
| `Runner(plugins=[...])` | `DeprecationWarning` in ADK `2.15.0` (`CL-173`) | Move `plugins=[...]` onto `App(...)` |
| `if event.is_final_response:` | Always truthy (bound method); fails Gate 4 AST | Call `if event.is_final_response():` |
| `except BaseException:` around `run_async` | Swallows `NodeInterruptedError` pause signal | Catch `Exception` only |
| Resuming without `ResumabilityConfig(is_resumable=True)` | Re-runs Turn 1 from scratch after restart | Enable `ResumabilityConfig(is_resumable=True)` + persistent session store |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
