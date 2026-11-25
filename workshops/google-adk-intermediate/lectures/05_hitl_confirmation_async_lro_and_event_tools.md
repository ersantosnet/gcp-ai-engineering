# Lecture 05: HITL Confirmation, Async LRO, Parallel Tools, and Event Tools

- **Module Alignment:** `m05_hitl_and_async_tools/`
- **Lessons Covered:** `l05_1_tool_confirmation_with_resume`, `l05_2_long_running_bigquery_jobs`, `l05_3_parallel_tool_calling`, `l05_4_event_tools_pubsub_and_eventarc`
- **Google Cloud Services:** Vertex AI (`gemini-3.8-flash`), BigQuery (dry-run & async batch jobs), Cloud Storage, Cloud Monitoring REST API, Cloud Pub/Sub (`PubSubToolset`), Eventarc (`EventarcToolset`)
- **Companion Navigation:** [Workshop Home](../README.md) | [Architecture 05](../architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md) | [Cheatsheet 04](../cheatsheets/04_hitl_lro_resume_and_event_tools.md) | [Deck 03](../slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md)

## 1. Engineering Problem & Production Stakes

Modules 01–04 assumed that every tool finishes quickly in one synchronous request-response turn without requiring human sign-off or decoupled message queues. Production analytics agents encounter four high-stakes operational boundaries where that assumption breaks immediately:

1. **Irreversible or expensive tool actions (`l05_1`):** An executive wants the agent to run routine `10 MB` TheLook category queries automatically with zero friction, yet pause and require explicit operator approval before scanning a `250 MB` `CROSS JOIN` or publishing the daily KPI snapshot to company dashboards. Legacy samples checked a non-existent top-level confirmation attribute on `Event` and never sent a Turn 2 `FunctionResponse`, leaving paused calls permanently stuck.
2. **Long-running BigQuery jobs (`l05_2`):** A multi-year cohort aggregation in BigQuery can run for 45 seconds or 10 minutes. Blocking an HTTP request inside `job.result()` ties up worker threads and trips load-balancer timeouts. Instead, the tool must submit a non-blocking job handle (`LongRunningFunctionTool`), release the turn via `event.long_running_tool_ids`, and resume cleanly once external polling sees `status == "DONE"`.
3. **Serialized multi-service I/O (`l05_3`):** Compiling an operational readiness briefing requires three independent lookups in one turn: BigQuery category revenue (`420 ms`), Cloud Storage SLA policy text (`210 ms`), and Cloud Monitoring query-latency metadata (`310 ms`). Synchronous blocking tools execute serially (`940 ms`), whereas concurrent `async def` tools wrapped with `asyncio.to_thread(...)` finish in `~445 ms`.
4. **Event-driven pipeline triage without dropped alerts (`l05_4`):** Upstream ETL jobs emit anomaly alerts onto Cloud Pub/Sub (`adk-thelook-pipeline-alerts`). An agent that pulls a message and crashes before writing its triage decision to Eventarc (`adk-thelook-triage-bus`) loses alerts if it acknowledged too early, or lets prompt-injected alerts publish arbitrary events to the wrong bus if destination attributes are not locked in code.

Module 05 engineers all four capabilities cleanly on `google-adk==2.15.0` with zero deprecation warnings and deterministic offline test parity.

## 2. Core Mental Model & First Principles

Every pattern in Module 05 turns on **decoupling turn boundaries from external I/O or human authority**:

### Principle 1: Pre-Execution Pause vs. Post-Submission Suspension

Distinguish clearly between **Tool Confirmation (`l05_1`)** and **Long-Running Tools (`l05_2`)**:

- **`FunctionTool(require_confirmation=...)` pauses *before* the Python function executes.** Whether `require_confirmation` is `True` or a dynamic predicate `exceeds_byte_threshold(sql: str) -> bool`, ADK evaluates the gate first. When triggered, ADK emits `FunctionCall(name="adk_request_confirmation", id=confirm_call_id)` and populates `event.actions.requested_tool_confirmations` without calling the underlying function. Only Turn 2's `FunctionResponse(id=confirm_call_id, name="adk_request_confirmation", response={"confirmed": True})` triggers execution; `{"confirmed": False}` rejects the call with zero side effects.
- **`LongRunningFunctionTool` pauses *after* the Python function submits a background job.** The tool runs immediately to start a non-blocking BigQuery job and returns either a pending handle dict (`{"status": "PENDING", "job_id": "..."}`) or `None`. ADK emits `event.long_running_tool_ids` carrying the original tool call ID; once the external job finishes, the client sends `FunctionResponse(id=lro_call_id, name=tool_name, response={"status": "DONE", ...})` to resume synthesis.

### Principle 2: Cooperative Event-Loop Concurrency for Multi-Tool Turns

When Gemini emits multiple `FunctionCall` parts in a single model response (`fetch_bq_category_revenue`, `fetch_gcs_analytics_sla`, `fetch_monitoring_bq_latency`), ADK awaits `async def` tools concurrently. Because official Python Google Cloud SDK methods (`bigquery.Client().query().result()`, `storage.Client().bucket(...).blob(...).download_as_text()`) perform synchronous blocking network I/O, calling them directly inside an `async def` tool stalls the entire `asyncio` event loop and erases parallel speedup. Offloading each sync SDK call via `await asyncio.to_thread(...)` restores true `max(t_i)` concurrency.

### Principle 3: At-Least-Once Pull/Ack + Locked CloudEvent Contracts

Event-driven triage separates ingress (`PubSubToolset`) from egress (`EventarcToolset.create_publish_tool`). Pulling an alert without calling `acknowledge_messages` leaves it eligible for redelivery after `ack_deadline_seconds` (`30 s` in `infra/main.tf`). Acknowledging after triage and publishing through `create_publish_tool(..., bus=..., ce_attributes_binding=..., payload_schema=TriageDecision)` ensures every downstream event adheres to locked CloudEvent routing metadata and strict Pydantic validation.

## 3. Intuition & One Worked Example

Quantifying turn counts and async overlap prevents subtle `ScriptedLlm` bugs and latency regressions.

### Operational Math: LRO 2-vs-3 Call Split and Async Tool Speedup

For `LongRunningFunctionTool`, the total number of Gemini LLM calls across Turn 1 (submit) and Turn 2 (resume) depends strictly on the tool's return value:

- **Pending dict (`{"status": "PENDING", "job_id": "..."}`):** `3` LLM calls total (`LLM #1` calls tool -> `LLM #2` emits user-facing pending acknowledgement -> job completes -> `LLM #3` synthesizes final rows). At `1,800` input / `300` output tokens per call on `gemini-3.8-flash` (`\$0.75/1M` input, `\$3.75/1M` output from `adk_lab/pricing.json`), `3` calls cost `\$0.00743` vs. `\$0.00495` for the `2`-call `return None` path (`33%` lower token cost when the UI handles pending status directly).

For single-turn parallel tool calling (`l05_3`) over three services ($t_{\text{bq}} = 420\text{ ms}$, $t_{\text{gcs}} = 210\text{ ms}$, $t_{\text{mon}} = 310\text{ ms}$) with async gather overhead $t_{\text{oh}} = 25\text{ ms}$:

$$T_{\text{serial}} = t_{\text{bq}} + t_{\text{gcs}} + t_{\text{mon}} = 940\text{ ms}, \qquad T_{\text{async}} = \max(t_{\text{bq}}, t_{\text{gcs}}, t_{\text{mon}}) + t_{\text{oh}} = 445\text{ ms}$$

```python
tool_ms = [420, 210, 310]
t_serial, t_async = sum(tool_ms), max(tool_ms) + 25
speedup = t_serial / t_async  # 2.11x wall-clock speedup
lro_call_usd = (1_800 / 1e6) * 0.75 + (300 / 1e6) * 3.75  # $0.002475 per call
print(f"parallel_speedup={speedup:.2f}x, lro_2call=${2*lro_call_usd:.5f}, lro_3call=${3*lro_call_usd:.5f}")
```

### Concrete TheLook Worked Example Table

The table below traces all four Module 05 operational paths on the Stage 2 TheLook scenario:

| Lesson & Operation | Trigger / Condition | Turn Count / LLM Calls | Latency / Cost Impact | Verified ADK `2.15.0` Signal |
| :--- | :--- | :---: | :--- | :--- |
| `l05_1`: Cheap query (`10.4 MB <= 50 MB`) | `exceeds_byte_threshold(sql) == False` | `1` turn / `2` LLM calls | `0` human pause delay; `\$0.00` dry-run check | Executes directly; `confirmation_requested=False` |
| `l05_1`: Expensive query (`250 MB > 50 MB`) | `exceeds_byte_threshold(sql) == True` | `2` turns / `2` LLM calls | Blocks `250 MB` scan until operator approves | `FunctionCall(name="adk_request_confirmation")` + `requested_tool_confirmations` |
| `l05_2`: Async BigQuery job (`pending dict`) | `start_bigquery_kpi_job` returns pending dict | `2` turns / **`3`** LLM calls | Non-blocking worker thread; user gets immediate job ID | `event.long_running_tool_ids` + Turn 2 `FunctionResponse` |
| `l05_2`: Async BigQuery job (`return None`) | LRO returns `None` | `2` turns / **`2`** LLM calls | Saves `33%` LLM token cost vs. pending-dict ack | Immediate pause after LLM #1; resumes on LLM #2 |
| `l05_3`: 3-service operational brief | Single turn invokes BQ + GCS + Monitoring | `1` turn / `2` LLM calls | `445 ms` concurrent vs. `940 ms` serial (`2.11x` faster) | All `3` `async def` tools complete in one model turn |
| `l05_4`: Pipeline anomaly alert `ALT-402` | Pull -> Ack -> Eventarc publish | `1` turn / `4` tool/LLM steps | Zero dropped alerts; typed `TriageDecision` envelope | `pubsub_acked=True` and `eventarc_published=True` |

Explore foundational human-in-the-loop permission patterns and tool orchestration demos in [`../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb`](../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb) and [`../../../demos/adk-tools-showcase/README.md`](../../../demos/adk-tools-showcase/README.md).

## 4. ADK `2.15.0` Internals & Source Contract

Every signature and edge case below was empirically verified against installed `google-adk==2.15.0`.

### Tool Confirmation Internals (`google/adk/tools/function_tool.py`)

- **Constructor:** `FunctionTool(func, *, require_confirmation: bool | Callable[..., bool] = False)`.
- **Dynamic predicate invocation:** `FunctionTool.check_require_confirmation()` passes the tool's validated arguments directly to your callable (`exceeds_byte_threshold(sql: str) -> bool`), enabling data-driven gates such as BigQuery dry-run byte checks (`> 50_000_000` bytes).
- **Mandatory `App` wrapper:** Wrap `root_agent` inside `App(name=..., root_agent=root_agent, resumability_config=ResumabilityConfig(is_resumable=True))` and execute through `InMemoryRunner(app=app)`.
- **Removed legacy bug:** ADK `2.15.0` `Event` has **NO** top-level confirmation attribute. Always detect confirmation pauses via `fc.name == "adk_request_confirmation"` in `event.get_function_calls()` and inspect `event.actions.requested_tool_confirmations`.
- **Rejection response:** Sending `response={"confirmed": False}` in Turn 2's `FunctionResponse` prevents tool execution and returns `{"error": "This tool call is rejected."}` to the LLM.

### `LongRunningFunctionTool` Internals (`google/adk/tools/long_running_tool.py`)

- **Two-vs-Three LLM Call Split (Phase 0 Probe 4 verified):**
  - Returning a non-`None` dict (for example `{"status": "PENDING", "job_id": job.job_id}`) yields `event.long_running_tool_ids` **and** invokes LLM #2 inside Turn 1 so the agent can communicate the queued `job_id` to the user; Turn 2's `FunctionResponse` invokes LLM #3 (`3` calls total).
  - Returning `None` yields `event.long_running_tool_ids` and pauses immediately after LLM #1 (`2` calls total across Turn 1 and Turn 2).
- **Non-blocking BigQuery submission:** Call `job = bigquery.Client().query(sql, job_config=QueryJobConfig(maximum_bytes_billed=100_000_000))` and store `job.job_id` in `tool_context.state["active_bq_job_id"]` — do **not** call `job.result()` inside the LRO tool function.

### `PubSubToolset` and `EventarcToolset` Internals

| Toolset | Verified Import Path | Stability & Warnings | Key Constructor Contract |
| :--- | :--- | :--- | :--- |
| **`PubSubToolset`** | `from google.adk.tools.pubsub import PubSubToolConfig, PubSubToolset` | `FeatureStage.STABLE` (`0` warnings) | Keyword-only `(tool_filter, credentials_config, pubsub_tool_config)`. Exposes `publish_message`, `pull_messages`, `acknowledge_messages`. **Trap (`pubsub_toolset.py:61`):** `tool_filter=[]` selects **zero** tools (`None` selects all three). |
| **`EventarcToolset`** | `from google.adk.integrations.eventarc import CloudEventAttributesBinding, EventarcCredentialsConfig, EventarcToolConfig, EventarcToolset` | `@experimental(FeatureName.EVENTARC_TOOLSET)`, `default_on=True` (`UserWarning` only; `0` `DeprecationWarning`s) | Requires `credentials_config=EventarcCredentialsConfig(...)`. Exposes `publish_message` and `create_publish_tool(name=..., description=..., bus=..., ce_attributes_binding=CloudEventAttributesBinding(...), payload_schema=...)` locking destination bus, CloudEvent `type`/`source`/`subject`, and Pydantic schema. |

Both toolsets perform lazy client setup (zero network calls in `__init__`), allowing `NestedAgentLoader` to load `l05_4` cleanly without credentials; in live runs, always close toolsets cleanly inside a `finally:` block.

## 5. Google Cloud Reference Architecture & Dataflow

The architecture diagram below connects Module 05's resumable confirmation and LRO layers, concurrent multi-service tools, and Pub/Sub-to-Eventarc event bus.

```mermaid
flowchart TB
    subgraph RESUME["Resumable App (l05_1 & l05_2)"]
        OP["Operator / Caller"] <-->|"Turn 1 pause / Turn 2 FunctionResponse"| APP["App(ResumabilityConfig is_resumable=True)"]
        APP --> QG["FunctionTool(run_cost_guarded_query)<br/>require_confirmation=exceeds_byte_threshold"]
        APP --> LRO["LongRunningFunctionTool<br/>start_bigquery_kpi_job"]
    end

    subgraph CONC["Single-Turn Async Parallel Tools (l05_3)"]
        PAR_AG["thelook_parallel_brief_agent"] --> T1["BigQuery KPI Slice<br/>asyncio.to_thread"]
        PAR_AG --> T2["Cloud Storage SLA Doc<br/>asyncio.to_thread"]
        PAR_AG --> T3["Cloud Monitoring REST<br/>asyncio.to_thread"]
    end

    subgraph BUS["Event-Driven Triage Bus (l05_4)"]
        TOPIC["Pub/Sub Topic<br/>adk-thelook-pipeline-alerts"] --> SUB["Subscription<br/>adk-thelook-pipeline-alerts-sub"]
        SUB -->|"PubSubToolset pull + ack"| TRIAGE["thelook_event_triage_agent"]
        TRIAGE -->|"EventarcToolset.create_publish_tool<br/>TriageDecision CloudEvent"| EBUS["Eventarc Message Bus<br/>adk-thelook-triage-bus"]
    end
```

### Empirical Pause/Resume Timeline and Async Speedup Visualization

The dual-panel chart below (`assets/generate_charts.py`) compares the exact logical LLM call topologies for HITL Confirmation, LRO `return None` (2 calls), and LRO pending dict (3 calls) on the left, alongside sequential vs. concurrent async tool latency (`940 ms` vs. `445 ms`, `2.11x` faster) on the right:

![Module 05 HITL LRO Timeline and Parallel Async Tool Speedup](../assets/05_hitl_lro_and_parallel_tools_timeline.png)

### Provisioned Event Infrastructure (`infra/main.tf`)

- **Cloud Pub/Sub (`pubsub.googleapis.com`):** Topic `adk-thelook-pipeline-alerts` and subscription `adk-thelook-pipeline-alerts-sub` (`message_retention_duration = "86400s"`, `ack_deadline_seconds = 30`); runtime SA holds `roles/pubsub.subscriber` and `roles/pubsub.publisher`.
- **Eventarc (`eventarc.googleapis.com`):** Regional message bus `adk-thelook-triage-bus`; runtime SA holds `roles/eventarc.publisher`.
- **BigQuery & GCS (`module.base`):** Keyless `adk-intermediate-rt` holds `roles/bigquery.jobUser` and `roles/storage.objectAdmin` on UBLA/PAP 7-day bucket `<project>-adk-intermediate`.

## 6. Annotated Production Code Walkthrough

### Snippet A: Dynamic Dry-Run Confirmation and Two-Turn Resume (`l05_1`)

```python
import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.tools import FunctionTool
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
BYTE_CONFIRM_THRESHOLD = 50_000_000  # 50 MB dry-run threshold


def exceeds_byte_threshold(sql: str) -> bool:
    """Dynamic confirmation predicate evaluated by ADK BEFORE tool execution."""
    return estimate_bq_dry_run_bytes(sql) > BYTE_CONFIRM_THRESHOLD


def run_cost_guarded_query(sql: str) -> dict[str, Any]:
    """Runs only after dry-run passes threshold or operator confirms Turn 2."""
    est_bytes = estimate_bq_dry_run_bytes(sql)
    rows = execute_readonly_bq(sql, maximum_bytes_billed=500_000_000)
    return {"status": "EXECUTED", "estimated_bytes": est_bytes, "rows": rows[:3]}


def publish_kpi_snapshot(report_title: str) -> dict[str, Any]:
    """Always gated by require_confirmation=True."""
    return {"status": "PUBLISHED", "report_title": report_title}


hitl_agent = LlmAgent(
    name="thelook_hitl_analyst",
    model=MODEL_ID,
    instruction="Use run_cost_guarded_query for SQL and publish_kpi_snapshot when asked to publish.",
    tools=[
        FunctionTool(func=run_cost_guarded_query, require_confirmation=exceeds_byte_threshold),
        FunctionTool(func=publish_kpi_snapshot, require_confirmation=True),
    ],
)

hitl_app = App(
    name="l05_1_tool_confirmation_with_resume",
    root_agent=hitl_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)


async def resume_confirmation(runner, uid: str, sid: str, paused_inv_id: str, confirm_id: str, approved: bool) -> str:
    """Turn 2 resume helper sending explicit operator decision via FunctionResponse."""
    resume_msg = types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=confirm_id,
                    name="adk_request_confirmation",
                    response={"confirmed": approved},
                )
            )
        ],
    )
    final_text = ""
    async for ev in runner.run_async(
        user_id=uid, session_id=sid, invocation_id=paused_inv_id, new_message=resume_msg
    ):
        if ev.is_final_response() and ev.content and ev.content.parts:
            final_text = "".join(p.text or "" for p in ev.content.parts)
    return final_text
```

### Snippet B: Async BigQuery `LongRunningFunctionTool` (`l05_2`) and Concurrent Tools (`l05_3`)

```python
import asyncio
from typing import Any

from google.adk.tools import LongRunningFunctionTool
from google.adk.tools.tool_context import ToolContext


def start_bigquery_kpi_job(sql: str, tool_context: ToolContext) -> dict[str, Any]:
    """Starts a non-blocking BigQuery job and returns a PENDING handle (3-LLM-call path)."""
    job_id, location = submit_nonblocking_bq_job(sql, maximum_bytes_billed=100_000_000)
    tool_context.state["active_bq_job_id"] = job_id
    return {"status": "PENDING", "job_id": job_id, "location": location}


bq_lro_tool = LongRunningFunctionTool(func=start_bigquery_kpi_job)


# Single-turn concurrent async tools (l05_3) offloading blocking GCP SDK calls to threads:
async def fetch_bq_category_revenue(category: str) -> dict[str, Any]:
    return await asyncio.to_thread(execute_category_revenue_sync, category)


async def fetch_gcs_analytics_sla(blob_name: str = "policies/thelook_analytics_sla.md") -> dict[str, Any]:
    return await asyncio.to_thread(download_gcs_text_sync, blob_name)


async def fetch_monitoring_bq_latency(
    metric_type: str = "bigquery.googleapis.com/query/execution_times",
) -> dict[str, Any]:
    return await asyncio.to_thread(fetch_monitoring_descriptor_sync, metric_type)
```

### Snippet C: `PubSubToolset` + `EventarcToolset.create_publish_tool` (`l05_4`)

```python
import os

from google.adk.agents import LlmAgent
from google.adk.integrations.eventarc import (
    CloudEventAttributesBinding,
    EventarcCredentialsConfig,
    EventarcToolConfig,
    EventarcToolset,
)
from google.adk.tools.pubsub import PubSubToolConfig, PubSubToolset
from pydantic import BaseModel

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
LOCATION = os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "us-central1"
BUS_ID = os.getenv("EVENTARC_BUS_ID", "adk-thelook-triage-bus")


class TriageDecision(BaseModel):
    alert_id: str
    severity: str
    action: str
    summary: str


# Never pass tool_filter=[] (selects zero tools); list exact allowed tools explicitly.
pubsub_toolset = PubSubToolset(
    tool_filter=["pull_messages", "acknowledge_messages"],
    pubsub_tool_config=PubSubToolConfig(project_id=PROJECT_ID),
)

eventarc_toolset = EventarcToolset(
    tool_config=EventarcToolConfig(project_id=PROJECT_ID),
    credentials_config=EventarcCredentialsConfig(
        external_access_token_key="eventarc_access_token",
    ),
)

publish_triage_decision = eventarc_toolset.create_publish_tool(
    name="publish_triage_decision",
    description="Publish a structured TheLook alert triage decision CloudEvent to Eventarc.",
    bus=f"projects/{PROJECT_ID}/locations/{LOCATION}/messageBuses/{BUS_ID}",
    ce_attributes_binding=CloudEventAttributesBinding(
        type="com.thelook.alert.triaged",
        source="//thelook-analyst/triage-agent",
        subject="pipeline-alert",
    ),
    payload_schema=TriageDecision,
)

event_triage_agent = LlmAgent(
    name="thelook_event_triage_agent",
    model=MODEL_ID,
    instruction=(
        "Pull pending alerts from adk-thelook-pipeline-alerts-sub, evaluate severity, "
        "acknowledge processed ack_ids, and publish TriageDecision via publish_triage_decision."
    ),
    tools=[pubsub_toolset, publish_triage_decision],
)
```

### Snippet D: Complete Two-Turn `LongRunningFunctionTool` Polling and Resume Loop (`l05_2`)

This asynchronous runner helper illustrates both halves of the LRO lifecycle: capturing `lro_call_id` from `event.long_running_tool_ids` on Turn 1, waiting for BigQuery job completion externally (zero blocked HTTP workers), and delivering `FunctionResponse(id=lro_call_id, name="start_bigquery_kpi_job", response=...)` on Turn 2:

```python
from typing import Any

from google.adk.runners import InMemoryRunner, RunConfig
from google.genai import types


async def run_lro_two_turn_cycle(
    runner: InMemoryRunner,
    *,
    user_id: str,
    session_id: str,
    prompt: str,
    poll_job_fn: Any,
) -> tuple[str, list[Any]]:
    """Executes Turn 1 LRO submission, external BigQuery polling, and Turn 2 resume."""
    turn1_msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
    lro_call_id: str | None = None
    paused_inv_id: str | None = None
    events: list[Any] = []

    async for ev in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=turn1_msg,
        run_config=RunConfig(max_llm_calls=12),
    ):
        events.append(ev)
        if getattr(ev, "long_running_tool_ids", None):
            lro_call_id = next(iter(ev.long_running_tool_ids))
            paused_inv_id = ev.invocation_id

    if not lro_call_id:
        raise RuntimeError("Expected Turn 1 to emit event.long_running_tool_ids.")

    fresh_session = await runner.session_service.get_session(
        app_name=runner.app_name, user_id=user_id, session_id=session_id
    )
    job_id = fresh_session.state["active_bq_job_id"]
    rows = await poll_job_fn(job_id)

    resume_msg = types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=lro_call_id,
                    name="start_bigquery_kpi_job",
                    response={"status": "DONE", "job_id": job_id, "rows": rows[:3]},
                )
            )
        ],
    )
    final_text = ""
    async for ev in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        invocation_id=paused_inv_id,
        new_message=resume_msg,
        run_config=RunConfig(max_llm_calls=12),
    ):
        events.append(ev)
        if ev.is_final_response() and ev.content and ev.content.parts:
            final_text = "".join(p.text or "" for p in ev.content.parts)

    return final_text, events
```

### Pub/Sub Message Lifecycle and Eventarc CloudEvent Wire Anatomy (`l05_4`)

Tracing the exact wire payloads between `PubSubToolset` and `EventarcToolset.create_publish_tool(...)` eliminates integration errors when moving from offline `FakePubSubClient` / `FakeEventarcClient` to live Google Cloud:

| Pipeline Stage | Wire Payload / Envelope Field | Production Reliability Rule |
| :--- | :--- | :--- |
| **1. Alert publish (upstream ETL)** | JSON payload `{"alert_id": "ALT-402", "table": "thelook_orders_copy", "drop_pct": 28.5}` on `adk-thelook-pipeline-alerts` | Include a globally unique `alert_id` so downstream triage consumers remain idempotent under at-least-once redelivery. |
| **2. Pull (`pull_messages`)** | Returns `ack_id` plus decoded message bytes from `adk-thelook-pipeline-alerts-sub` | Message lease starts ticking against `ack_deadline_seconds = 30`; do not stall inside long blocking work before acking. |
| **3. Triage & Eventarc publish** | CloudEvent `type="com.thelook.alert.triaged"`, `source="//thelook-analyst/triage-agent"`, `data=TriageDecision.model_dump()` | Locked by `CloudEventAttributesBinding` + `payload_schema=TriageDecision` on `adk-thelook-triage-bus`. |
| **4. Acknowledge (`acknowledge_messages`)** | Sends exact `ack_ids=[...]` back to Pub/Sub | Call **after** triage completes cleanly; leaving unacked on failure triggers safe automatic redelivery. |

### Module 05 Lesson-by-Lesson Progression Map

| Lesson Folder | Migrated From | Key ADK `2.15.0` Primitive | Key Offline Assertions | Live Smoke |
| :--- | :--- | :--- | :--- | :---: |
| `l05_1_tool_confirmation_with_resume` | `hitl_00_tool_confirmation` | `FunctionTool(require_confirmation=...)` bool & dry-run callable + `adk_request_confirmation` | Cheap query `0` pauses; `250 MB` query pauses & resumes (`confirmation_requested=True`, `confirmation_resumed=True`) | Yes |
| `l05_2_long_running_bigquery_jobs` | `tools_04_long_running_async` | `LongRunningFunctionTool` + `event.long_running_tool_ids` + `FunctionResponse` resume | `long_running_resumed=True`; `3` turns (pending dict) vs. `2` turns (`return None`) | Optional |
| `l05_3_parallel_tool_calling` | `tools_05_parallel_tool_calling` | Concurrent `async def` tools + `asyncio.to_thread` over BQ, GCS, Monitoring | All `3` tools invoked in one turn; `elapsed_sec < 0.32s` vs. `0.36s` serial baseline | Optional |
| `l05_4_event_tools_pubsub_and_eventarc` | *(new)* | `PubSubToolset` (`pull_messages`, `acknowledge_messages`) + `EventarcToolset.create_publish_tool` | `pubsub_acked=True`, `eventarc_published=True`, typed `TriageDecision` verified | Yes |

## 7. Failure Modes, Break-It Forensics & Security Controls

| Symptom / Failure Mode | Root Cause | Break-It Verification (`Stage 5`) | Remediation |
| :--- | :--- | :--- | :--- |
| Confirmation never prompts operator | Checked a non-existent top-level confirmation attribute on `Event` | `l05_1` verifies `adk_request_confirmation` & `requested_tool_confirmations` | Read `FunctionCall(name="adk_request_confirmation")` and `event.actions.requested_tool_confirmations`. |
| Rejected tool still executes | Custom runner forgot to check `confirmed=False` or ran tool directly | `l05_1` Stage 5 rejects `publish_kpi_snapshot` with `{"confirmed": False}` | Let ADK's resumable runner enforce confirmation; rejected tools return error dict with zero side effects. |
| `ScriptedLlm` exhausts turns on `LongRunningFunctionTool` | Scripted `2` turns when tool returned a non-`None` pending dict | `l05_2` Stage 5 contrasts `return None` (`2` calls) vs. pending dict (`3` calls) | Provide `3` scripted turns for pending-dict LROs or return `None` for `2`-call pauses. |
| Parallel tools execute sequentially (`>= sum(t_i)`) | Called `time.sleep` or sync `bigquery.Client().query().result()` inside `async def` | `l05_3` Stage 5 demonstrates event-loop starvation | Offload sync SDK calls via `await asyncio.to_thread(...)`. |
| `PubSubToolset` exposes zero tools to LLM | Passed `tool_filter=[]` | Checked in `l05_4` & `Cheatsheet 04` | Pass explicit tool names `["pull_messages", "acknowledge_messages"]` or `None`. |
| Alert silently lost on crash | Called `acknowledge_messages` before triage completed | `l05_4` Stage 5 proves unacked message stays queued for redelivery | Acknowledge only after triage / Eventarc publish succeeds; use idempotency keys downstream. |

### Security and Cost Controls for Module 05

- **Locked Eventarc CloudEvent attributes:** `create_publish_tool(...)` fixes `bus`, `type`, `source`, and `payload_schema` in code so prompt injection inside a Pub/Sub message cannot reroute published events.
- **Zero-cost dry-run gating:** `exceeds_byte_threshold` runs `dry_run=True` (`\$0.00`) before risking a `250 MB` query, and `RunConfig(max_llm_calls=12)` caps multi-turn retries.
- **Trace privacy & keyless IAM:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, zero static JSON keys, and clean `finally:` toolset closure in live runners.

## 8. Architectural Decision Matrix, Testing & Observability

### Choosing Between Pause/Resume, Async, and Event Primitives

| Operational Scenario | Best Module 05 Pattern | Why Not Another Pattern? |
| :--- | :--- | :--- |
| Approve or reject a specific tool call (`> 50 MB` SQL, dashboard publish) | `FunctionTool(require_confirmation=...)` (`l05_1`) | Halts before execution with zero wasted side effects; supports dynamic predicates. |
| Collect multi-field structured human input between graph nodes | `RequestInput(response_schema=...)` (`l02_3`) | Supports typed multi-field Pydantic forms (`max_mb`, `reviewer_note`) rather than boolean approval. |
| Submit a multi-minute BigQuery or ML job without blocking | `LongRunningFunctionTool` (`l05_2`) | Decouples job submission from external polling and resumes cleanly via `FunctionResponse`. |
| Fetch 3 independent low-latency GCP sources in one turn | Concurrent `async def` tools + `asyncio.to_thread` (`l05_3`) | Cuts latency by `~2.1x` without adding `Workflow` boilerplate when the LLM picks tools dynamically. |
| Consume pipeline alerts and publish typed downstream decisions | `PubSubToolset` + `EventarcToolset.create_publish_tool` (`l05_4`) | Preserves at-least-once delivery semantics and strict CloudEvent schema contracts. |

### Deterministic Offline Testing and Observability

- **Strict fake-client isolation:** `FakeBigQueryClient`, `FakeGcsClient`, `FakePubSubClient`, and `FakeEventarcClient` (`adk_lab.fakes`) raise immediately if constructed outside `--offline`, preventing silent fallback on live GCP smoke runs (`l05_1` and `l05_4` run live against real BigQuery, Pub/Sub, and Eventarc!).
- **Real concurrency measurement:** `l05_3` injects a deterministic `0.12 s` per-tool delay offline (`0.36 s` serial) and asserts `elapsed_sec < 0.32 s`, proving genuine concurrent execution inside ADK rather than mocked timing numbers.
- **Structured event auditing:** Verify `event.actions.requested_tool_confirmations`, `event.long_running_tool_ids`, `pubsub_fake.acked_ids`, and `eventarc_fake.published_events` alongside `event.is_final_response()`.

## 9. Self-Check Review Questions & Official References

### Review Questions

1. **Why did legacy HITL scripts fail to pause properly on ADK `2.15.0`, and what exact event fields must your Turn 1 and Turn 2 code use?**
   <details><summary>Worked Answer</summary>
   Legacy scripts checked a non-existent top-level confirmation attribute on `Event` and never returned a Turn 2 `FunctionResponse`. In ADK `2.15.0`, wrap the agent in `App(..., resumability_config=ResumabilityConfig(is_resumable=True))`, detect Turn 1 pauses via `FunctionCall(name="adk_request_confirmation", id=confirm_call_id)` and `event.actions.requested_tool_confirmations`, and resume on Turn 2 with `FunctionResponse(id=confirm_call_id, name="adk_request_confirmation", response={"confirmed": True})`.
   </details>

2. **Why does a `LongRunningFunctionTool` returning `{"status": "PENDING", "job_id": "123"}` trigger 3 total LLM calls across two client turns, while returning `None` triggers only 2?**
   <details><summary>Worked Answer</summary>
   When an LRO tool returns a non-`None` pending dict, ADK runs LLM #2 inside Turn 1 so the model can relay the queued job status and `job_id` to the user before pausing, then runs LLM #3 when Turn 2 delivers the completed `FunctionResponse`. Returning `None` skips the Turn 1 pending acknowledgement and pauses immediately after LLM #1, running only LLM #2 upon Turn 2 resume.
   </details>

3. **Why must synchronous `bigquery.Client` and `storage.Client` calls be wrapped in `await asyncio.to_thread(...)` inside `async def` parallel tools?**
   <details><summary>Worked Answer</summary>
   Calling blocking network I/O directly inside an `async def` function stalls Python's single-threaded `asyncio` event loop, forcing all three tool calls to run sequentially (`940 ms`). Wrapping each blocking SDK call in `await asyncio.to_thread(...)` frees the event loop so ADK runs all three calls concurrently (`~445 ms`).
   </details>

4. **What happens if you instantiate `PubSubToolset(tool_filter=[])`, and why is `EventarcToolset.create_publish_tool(...)` preferred over generic `publish_message`?**
   <details><summary>Worked Answer</summary>
   `PubSubToolset` interprets an empty list `tool_filter=[]` as allowing zero tools (pass `None` for all three tools or list exact names such as `["pull_messages", "acknowledge_messages"]`). `EventarcToolset.create_publish_tool(...)` locks the target message `bus`, CloudEvent `type`/`source`/`subject` via `CloudEventAttributesBinding`, and Pydantic `payload_schema` in code so the LLM cannot publish malformed events to an unintended bus.
   </details>

### Official Documentation

- [Tool Confirmation Guide](https://adk.dev/tools-custom/confirmation/)
- [Custom Function Tools and LROs](https://adk.dev/tools-custom/function-tools/)
- [Tool Calling Performance Guide](https://adk.dev/tools-custom/performance/)
- [ADK Pub/Sub Integration](https://adk.dev/integrations/pubsub/)
- [ADK Eventarc Integration](https://adk.dev/integrations/eventarc/)
- [Runtime Invocation Resume](https://adk.dev/runtime/resume/)
- [Runtime Cancellation Semantics](https://adk.dev/runtime/cancel/)
- [Cloud Pub/Sub Overview](https://docs.cloud.google.com/pubsub/docs/overview)
- [Cloud Pub/Sub Pull Subscriptions](https://docs.cloud.google.com/pubsub/docs/pull)
- [Cloud Pub/Sub Pull Messages Guide](https://docs.cloud.google.com/pubsub/docs/pull-messages)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
