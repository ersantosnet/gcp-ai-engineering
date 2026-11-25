# Architecture 05: HITL Resume, Async LRO, Parallel Tools, and Event Bus (`m05_hitl_and_async_tools`)

Architecture Decision Record (ADR) for Module 05 (`l05_1`–`l05_4`), defining two-turn Human-in-the-Loop confirmation resume (`adk_request_confirmation`), asynchronous `LongRunningFunctionTool` job orchestration (2-call vs. 3-call LLM split), single-turn concurrent `async def` tool calling, and Pub/Sub-to-Eventarc event triage.

- **Module covered:** `m05_hitl_and_async_tools/` (`l05_1`–`l05_4`)
- **Companion material:** [Lecture 05](../lectures/05_hitl_confirmation_async_lro_and_event_tools.md) | [Cheatsheet 04](../cheatsheets/04_hitl_lro_resume_and_event_tools.md) | [Architectures Index](./README.md)

## 1. Context and Scope

Production analytics agents interact with actions that cannot safely run in a single synchronous turn: publishing executive KPI snapshots, running scans exceeding `50 MB`, waiting for long-running BigQuery batch jobs, querying multiple GCP services concurrently, and triaging asynchronous pipeline alerts without dropping unacknowledged messages.

Module 05 builds four decoupled execution patterns on `google-adk==2.15.0`:

1. **Dynamic & Static Tool Confirmation (`l05_1`):** `FunctionTool(require_confirmation=exceeds_byte_threshold)` pauses only when BigQuery dry-run scan exceeds `50 MB`, while `FunctionTool(require_confirmation=True)` unconditionally gates executive brief publishing.
2. **Asynchronous Long-Running Jobs (`l05_2`):** `LongRunningFunctionTool` submits a non-blocking BigQuery job, returns a pending handle (`event.long_running_tool_ids`), and resumes when the caller delivers the completed rows via `FunctionResponse`.
3. **Concurrent Multi-Source Tool Calling (`l05_3`):** Single-turn `async def` tools query BigQuery, Cloud Storage, and Cloud Monitoring in parallel using `asyncio.to_thread(...)`, cutting wall-clock time from `sum(t_i)` to `max(t_i)`.
4. **Event-Driven Alert Triage (`l05_4`):** `PubSubToolset` pulls and acknowledges messages on `adk-thelook-pipeline-alerts-sub`, while `EventarcToolset.create_publish_tool(...)` emits a Pydantic-validated `TriageDecision` CloudEvent onto `adk-thelook-triage-bus`.

## 2. System Topology

```mermaid
flowchart TB
    subgraph HITL["Two-Turn Pause & Resume (ResumabilityConfig)"]
        Q_TOOL["FunctionTool(run_cost_guarded_query)<br/>require_confirmation=exceeds_byte_threshold"]
        P_TOOL["FunctionTool(publish_kpi_snapshot)<br/>require_confirmation=True"]
        LRO["LongRunningFunctionTool<br/>start_bigquery_kpi_job"]
    end

    subgraph PARALLEL["Single-Turn Async Parallel Tools (l05_3)"]
        T_BQ["fetch_bq_category_revenue<br/>asyncio.to_thread(BigQuery)"]
        T_GCS["fetch_gcs_analytics_sla<br/>asyncio.to_thread(GCS)"]
        T_MON["fetch_monitoring_bq_latency<br/>asyncio.to_thread(Monitoring REST)"]
    end

    subgraph EVENTBUS["Event-Driven Alert Triage (l05_4)"]
        TOPIC["Pub/Sub Topic<br/>adk-thelook-pipeline-alerts"]
        SUB["Pub/Sub Subscription<br/>adk-thelook-pipeline-alerts-sub"]
        PS_TOOL["PubSubToolset<br/>pull_messages + acknowledge_messages"]
        AGENT["thelook_event_triage_agent"]
        EA_TOOL["EventarcToolset.create_publish_tool<br/>payload_schema=TriageDecision"]
        BUS["Eventarc Message Bus<br/>adk-thelook-triage-bus"]
    end

    TOPIC --> SUB
    SUB -->|"pull + ack"| PS_TOOL
    PS_TOOL --> AGENT
    AGENT --> EA_TOOL
    EA_TOOL -->|"CloudEvent com.thelook.alert.triaged"| BUS
```

## 3. Runtime Sequence (HITL Confirmation & LRO Two-Turn Resume)

```mermaid
sequenceDiagram
    participant Client as Caller / Operator UI
    participant Runner as InMemoryRunner(Resumable App)
    participant LLM as Vertex AI Gemini
    participant Tool as Guarded Tool / BQ Job

    Client->>Runner: Turn 1: Run 250 MB CROSS JOIN query
    Runner->>LLM: LLM Call #1
    LLM-->>Runner: FunctionCall(run_cost_guarded_query, sql=...)
    Note over Runner: exceeds_byte_threshold(sql) -> 250 MB > 50 MB (True)
    Runner-->>Client: Event(FunctionCall name='adk_request_confirmation', id=confirm_id)
    Note over Client: Tool NOT executed yet while actions.requested_tool_confirmations holds pending call

    Client->>Runner: Turn 2: FunctionResponse(id=confirm_id, name='adk_request_confirmation', response={'confirmed': True})
    Runner->>Tool: Execute run_cost_guarded_query(sql)
    Tool-->>Runner: rows + estimated_bytes
    Runner->>LLM: LLM Call #2 (synthesize approved query result)
    LLM-->>Client: Final executive summary

    Note over Client,Tool: LongRunningFunctionTool Split: pending dict -> 3 LLM calls, return None -> 2 LLM calls
    Client->>Runner: LRO Turn 1: Start async BigQuery job
    Runner->>LLM: LLM Call #1 -> FunctionCall(start_bigquery_kpi_job)
    Runner->>Tool: Submit non-blocking BQ job -> {'status': 'PENDING', 'job_id': id}
    Runner->>LLM: LLM Call #2 (pending acknowledgement emitted because dict != None)
    Runner-->>Client: Event(long_running_tool_ids={lro_id})
    Client->>Tool: Poll bq_client.get_job(job_id).result()
    Client->>Runner: LRO Turn 2: FunctionResponse(id=lro_id, response={'status': 'DONE', 'rows': [...]})
    Runner->>LLM: LLM Call #3 (final KPI synthesis)
    LLM-->>Client: Final job report
```

## 4. Control-Plane, Data-Plane, and IAM Mapping

| Layer | Component | Provisioned Resource (`infra/main.tf`) | Least-Privilege IAM Role |
| :--- | :--- | :--- | :--- |
| **Control Plane** | `App(..., resumability_config=ResumabilityConfig(is_resumable=True))` | Session / invocation checkpoint state | Local runtime or DB session service |
| **Data Plane** | BigQuery & Cloud Storage (`l05_1`–`l05_3`) | `bigquery-public-data.thelook_ecommerce` + `<project>-adk-intermediate` GCS bucket | `roles/bigquery.jobUser`, `roles/storage.objectAdmin` |
| **Telemetry Plane** | Cloud Monitoring REST API (`l05_3`) | `bigquery.googleapis.com/query/execution_times` descriptor lookup via `AuthorizedSession` | `roles/monitoring.viewer` (or ADC project reader) |
| **Event Ingress** | Cloud Pub/Sub (`l05_4`) | `adk-thelook-pipeline-alerts` topic + `adk-thelook-pipeline-alerts-sub` (24h retention, 30s ack) | `roles/pubsub.subscriber`, `roles/pubsub.publisher` |
| **Event Egress** | Eventarc (`l05_4`) | `adk-thelook-triage-bus` regional message bus | `roles/eventarc.publisher` |

## 5. Architectural Trade-Offs and Anti-Patterns

| Decision | Chosen Pattern (ADK `2.15.0`) | Rejected Anti-Pattern | Rationale |
| :--- | :--- | :--- | :--- |
| **Inspecting confirmation pauses** | Read `FunctionCall(name="adk_request_confirmation")` and `event.actions.requested_tool_confirmations` | Checking a non-existent top-level confirmation attribute on `Event` | ADK `2.15.0` `Event` exposes confirmation metadata only via `adk_request_confirmation` function calls and `event.actions.requested_tool_confirmations`. |
| **LRO return value contract** | Document and script both 3-call (`pending dict`) and 2-call (`return None`) paths | Assuming every `LongRunningFunctionTool` consumes 2 LLM calls | Returning a non-`None` pending dict runs an extra Turn 1 acknowledgement call (3 calls total); missing that causes off-by-one `ScriptedLlm` failures. |
| **Async tool I/O wrapping** | Declare `async def` tools and offload sync SDK calls with `asyncio.to_thread(...)` | Calling `time.sleep()` or sync `bigquery.Client().query().result()` directly in `async def` | Blocking the asyncio loop serializes parallel tool calls back to `sum(t_i)`. |
| **Eventarc schema binding** | Use `EventarcToolset.create_publish_tool(..., bus=..., ce_attributes_binding=..., payload_schema=TriageDecision)` | Letting the LLM choose arbitrary Eventarc bus paths and untyped JSON strings | Locking `bus`, `type`, `source`, and Pydantic schema prevents hallucinated destinations and malformed CloudEvents. |
| **Pub/Sub tool filtering** | Pass `tool_filter=["pull_messages", "acknowledge_messages"]` (or `None` for all 3) | Passing `tool_filter=[]` | `PubSubToolset` treats `[]` as an empty allowlist selecting zero tools. |

## 6. Verification and Break-It Contract

1. **`l05_1`:** Verifies cheap query (`10.4 MB <= 50 MB`) runs with zero pauses, expensive query (`250 MB > 50 MB`) pauses without executing and resumes cleanly on `confirmed=True`, and Stage 5 confirms `confirmed=False` rejects `publish_kpi_snapshot` with zero side effects.
2. **`l05_2`:** Verifies Turn 1 emits `long_running_tool_ids`, Turn 2 resumes via `FunctionResponse` (`long_running_resumed=True`, 3 LLM turns for pending dict), and Stage 5 proves a `return None` LRO executes in 2 LLM turns.
3. **`l05_3`:** Injects `0.12s` per-tool delay across 3 async tools (`0.36s` serialized) and asserts concurrent wall-clock latency `< 0.32s`; Stage 5 contrasts blocking `time.sleep` serialization.
4. **`l05_4`:** Verifies full `pull_messages` -> `acknowledge_messages` (`pubsub_acked=True`) -> `publish_triage_decision` (`eventarc_published=True`) lifecycle; Stage 5 proves unacknowledged pulls remain queued for redelivery.

## 7. Delivery Semantics, Ack Deadlines, and Resource Lifecycle

Production deployments of Module 05 patterns must match timeout, acknowledgement, and session persistence parameters to downstream SLA boundaries:

| Operational Mechanism | Stage 2 Workshop Configuration | Production Hardening Guideline |
| :--- | :--- | :--- |
| **Pub/Sub acknowledgement order** | Pull -> triage -> `acknowledge_messages` -> publish Eventarc decision | Acknowledge only after triage state or Eventarc publish is durably recorded (at-least-once delivery); pair downstream consumers with idempotency keys on `alert_id`. |
| **Pub/Sub ack deadline & retention** | `ack_deadline_seconds = 30`, `message_retention_duration = "86400s"` | Size `ack_deadline_seconds` above `p99` agent triage latency (typically `60s`–`120s`) and attach a dead-letter topic after `5` failed deliveries. |
| **Toolset cleanup** | Close `PubSubToolset` and `EventarcToolset` inside `finally:` in live runs | Prevents leaked gRPC channels and `ResourceWarning`s in long-running worker processes. |
| **HITL / LRO session durability** | `InMemoryRunner` in local demos; `DatabaseSessionService` / Vertex Sessions in prod | Store `paused_invocation_id` and `confirm_call_id` / `lro_call_id` in durable session storage so Turn 2 can resume on a different container replica. |
| **Async thread-pool sizing** | `asyncio.to_thread(...)` over `BigQuery`, `GCS`, and `Monitoring REST` | Bound concurrent SDK threads per replica when serving high QPS so BigQuery and GCS connection pools stay healthy. |

### Security Boundaries and Module 05 Verification Commands

- **Zero unauthorized tool execution during pauses:** Both `adk_request_confirmation` (`l05_1`) and `RequestInput` (`l02_3`) halt before side effects execute; operator rejection (`{"confirmed": False}`) returns a structured rejection dict so the LLM informs the user without mutating downstream systems.
- **Locked CloudEvent metadata:** `EventarcToolset.create_publish_tool(...)` fixes `bus`, `type="com.thelook.alert.triaged"`, `source="//thelook-analyst/triage-agent"`, and `payload_schema=TriageDecision` in code so prompt injection in a Pub/Sub alert payload cannot redirect triage events to another bus.
- **Zero-deprecation toolset posture:** `PubSubToolset` (`google.adk.tools.pubsub`) is `STABLE`, and `EventarcToolset` (`google.adk.integrations.eventarc`) emits only an `@experimental` `UserWarning` (`default_on=True`), preserving `0` `DeprecationWarning`s across Module 05.

```bash
# Run all four Module 05 HITL, LRO, async parallel, and Pub/Sub/Eventarc demos offline
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_3_parallel_tool_calling/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/demo.py --offline
```

## Official Documentation

- [Tool Confirmation Guide](https://adk.dev/tools-custom/confirmation/)
- [Custom Function Tools and LROs](https://adk.dev/tools-custom/function-tools/)
- [Tool Calling Performance Guide](https://adk.dev/tools-custom/performance/)
- [ADK Pub/Sub Integration](https://adk.dev/integrations/pubsub/)
- [ADK Eventarc Integration](https://adk.dev/integrations/eventarc/)
- [Cloud Pub/Sub Pull Messages Guide](https://docs.cloud.google.com/pubsub/docs/pull-messages)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
