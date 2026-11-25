# Module 05: Human-in-the-Loop, Long-Running, Parallel, and Event Tools (`m05_hitl_and_async_tools`)

> **Stage 2 — TheLook E-Commerce Analyst** | **Lessons:** `l05_1`–`l05_4` | **Estimated time:** 2.0 h | **Google Cloud services:** Vertex AI, BigQuery, Cloud Storage, Cloud Monitoring, Pub/Sub, Eventarc

Module 05 teaches how ADK `2.15.0` handles tools that cannot safely run as fire-and-forget synchronous functions: high-cost queries that must pause for human approval, asynchronous BigQuery batch jobs that outlive a single HTTP request, multi-source I/O tools that should execute concurrently in one model turn, and enterprise event tools powered by ADK's built-in `PubSubToolset` and `EventarcToolset`.

## Pause-and-Resume Execution Sequence

```mermaid
sequenceDiagram
    participant U as Operator / Client
    participant R as InMemoryRunner (Resumable App)
    participant L as Gemini 3.8 Flash
    participant T as Guarded / Async Tool

    U->>R: Turn 1: Request expensive query or batch job
    R->>L: Send prompt + tool declarations
    L-->>R: FunctionCall (run_cost_guarded_query / start_bigquery_kpi_job)
    R-->>U: Pause Event (adk_request_confirmation or long_running_tool_ids)
    Note over U,T: Tool is paused or running asynchronously in BigQuery
    U->>R: Turn 2: FunctionResponse (confirmed=True or status=DONE)
    R->>T: Execute or deliver completed job payload
    T-->>R: Structured result dict
    R->>L: Synthesize executive response
    L-->>U: Final response
```

## Lesson Map

| Lesson | Folder | Core ADK 2.15 Concept | Google Cloud Services | Live Smoke |
| :-: | :--- | :--- | :--- | :-: |
| `l05_1` | [`l05_1_tool_confirmation_with_resume/`](l05_1_tool_confirmation_with_resume/README.md) | `FunctionTool(require_confirmation=bool \| callable)` + `adk_request_confirmation` two-turn resume | Vertex AI, BigQuery | Yes |
| `l05_2` | [`l05_2_long_running_bigquery_jobs/`](l05_2_long_running_bigquery_jobs/README.md) | `LongRunningFunctionTool`, `event.long_running_tool_ids`, 2-vs-3 LLM call split, `FunctionResponse` resume | Vertex AI, BigQuery | Optional |
| `l05_3` | [`l05_3_parallel_tool_calling/`](l05_3_parallel_tool_calling/README.md) | Concurrent `async def` tool execution (`asyncio.to_thread`) in a single model turn | Vertex AI, BigQuery, Cloud Storage, Cloud Monitoring | Optional |
| `l05_4` | [`l05_4_event_tools_pubsub_and_eventarc/`](l05_4_event_tools_pubsub_and_eventarc/README.md) | `PubSubToolset` (`pull_messages`, `acknowledge_messages`) + `EventarcToolset.create_publish_tool` | Vertex AI, Pub/Sub, Eventarc | Yes |

## Pause, Concurrency, and Event Contracts

| Pattern | ADK 2.15 Primitive | Critical Runtime Contract |
| :--- | :--- | :--- |
| Tool approval | `FunctionTool(..., require_confirmation=...)` + `ResumabilityConfig(is_resumable=True)` | Inspect `FunctionCall(name="adk_request_confirmation")` and `event.actions.requested_tool_confirmations` (never a top-level confirmation attribute on `Event`); resume with matching `id` and `invocation_id` |
| Long-running job | `LongRunningFunctionTool(func)` | Returning a `{"status": "pending", ...}` dict runs 2 LLM calls in Turn 1 + 1 in Turn 2 (`3` total); returning `None` pauses after `1` LLM call in Turn 1 (`2` total) |
| Parallel tools | Multiple `async def` tools in `LlmAgent.tools` | Wrap blocking GCP SDK calls in `asyncio.to_thread(...)` so wall-clock latency stays near `max(t_i)` rather than `sum(t_i)` |
| Event triage | `PubSubToolset` + `EventarcToolset.create_publish_tool(...)` | Never pass `tool_filter=[]` to `PubSubToolset` (selects `0` tools); bind `bus`, `CloudEventAttributesBinding`, and Pydantic `payload_schema` on Eventarc publish tools |

## Companion Reference Hubs

- **Deep-Dive Textbook Lecture:** [`../lectures/05_hitl_confirmation_async_lro_and_event_tools.md`](../lectures/05_hitl_confirmation_async_lro_and_event_tools.md)
- **Architecture ADR:** [`../architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md`](../architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md)
- **Quick Reference Cheatsheet:** [`../cheatsheets/04_hitl_lro_resume_and_event_tools.md`](../cheatsheets/04_hitl_lro_resume_and_event_tools.md)
- **Instructor Slide Deck:** [`../slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md`](../slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md)

## Quickstart Commands

```bash
# Run all Module 05 demos offline (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_3_parallel_tool_calling/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/demo.py --offline

# Launch interactive ADK web UI on loopback only
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Module Completion Checklist

- [ ] Dynamic `require_confirmation=exceeds_byte_threshold` runs cheap queries (`<= 50 MB`) immediately and pauses expensive queries (`> 50 MB`) until `adk_request_confirmation` is approved or rejected (`l05_1`).
- [ ] `LongRunningFunctionTool` pauses with `event.long_running_tool_ids`, resumes via `FunctionResponse` in `session.events`, and demonstrates the 2-call vs 3-call LLM split (`l05_2`).
- [ ] Parallel async tool execution finishes 3 concurrent tools faster than the serial sum of their latencies (`l05_3`).
- [ ] `PubSubToolset` pulls and acknowledges a TheLook alert and `EventarcToolset.create_publish_tool` publishes a typed `TriageDecision` CloudEvent (`l05_4`).

## Common HITL, LRO, and Event Pitfalls

| Pitfall | Failure Mode | Verified ADK 2.15 Fix |
| :--- | :--- | :--- |
| Reading a top-level confirmation attribute on `Event` | Raises `AttributeError` because ADK 2.15 does not expose that attribute | Inspect `FunctionCall(name="adk_request_confirmation")` and `event.actions.requested_tool_confirmations` (`l05_1`) |
| Resuming `adk_request_confirmation` without `invocation_id` | Starts a brand-new invocation instead of continuing the paused tool call | Capture `ev.invocation_id` from Turn 1 and pass `invocation_id=paused_inv` on Turn 2 (`l05_1`) |
| Off-by-one LLM turn count on `LongRunningFunctionTool` | Returning `{"status": "pending"}` triggers 3 LLM calls total; returning `None` triggers 2 | Match test scripts and UI spinners to the chosen return convention, and inspect `session.events` for Turn-2 `FunctionResponse` (`l05_2`) |
| Calling blocking SDKs inside `async def` tools | Starves the asyncio event loop and serializes parallel tool calls | Offload blocking BigQuery, GCS, and HTTP SDK calls with `await asyncio.to_thread(...)` (`l05_3`) |
| Passing `tool_filter=[]` to `PubSubToolset` | Exposes zero tools to the model (`None` exposes all three) | Explicitly pass `tool_filter=["pull_messages", "acknowledge_messages"]` (`l05_4`) |

## Regional Resource Location vs. Vertex AI Global Endpoint

Gemini 3.x and 4 series models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) are served on Vertex AI `GOOGLE_CLOUD_LOCATION=global`, whereas regional Google Cloud resources (Cloud DLP templates, Eventarc message buses, Pub/Sub subscriptions) reside in a concrete region such as `GOOGLE_CLOUD_REGION=us-central1`. Keep both variables set in `.env` so model inference targets `global` while regional tools target `us-central1`.

## Official Documentation

- [ADK Tool Confirmation (Human-in-the-Loop)](https://adk.dev/tools-custom/confirmation/)
- [ADK Function Tools and Long-Running Tools](https://adk.dev/tools-custom/function-tools/)
- [ADK Tool Performance and Concurrency](https://adk.dev/tools-custom/performance/)
- [ADK Runtime Resume](https://adk.dev/runtime/resume/)
- [ADK Runtime Cancel](https://adk.dev/runtime/cancel/)
- [ADK Pub/Sub Integration](https://adk.dev/integrations/pubsub/)
- [ADK Eventarc Integration](https://adk.dev/integrations/eventarc/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
