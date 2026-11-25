# Cheatsheet 04: HITL, LRO Resume, Async Parallel Tools, and Event Tools (ADK `2.15.0`)

Verified ADK `2.15.0` pause-and-resume protocols for tool confirmations (`adk_request_confirmation`), mid-graph `RequestInput`, `LongRunningFunctionTool` 2-vs-3 LLM call timing, concurrent `async def` tool execution, `PubSubToolset`, and `EventarcToolset`.

- **Companion material:** [Lecture 02](../lectures/02_dynamic_resilient_and_human_interruptible_graphs.md) | [Lecture 05](../lectures/05_hitl_confirmation_async_lro_and_event_tools.md) | [Architecture 05](../architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md) | [Cheatsheets Index](./README.md)

## Pattern 1: Tool Confirmation (`require_confirmation` Bool or Dry-Run Callable)

Wrap the agent in `App(..., resumability_config=ResumabilityConfig(is_resumable=True))`. Legacy scripts that look for a top-level confirmation attribute on `Event` fail because ADK `2.15.0` emits `FunctionCall(name="adk_request_confirmation")` and populates `event.actions.requested_tool_confirmations`.

```python
from google.adk.apps import App, ResumabilityConfig
from google.adk.tools import FunctionTool
from google.genai import types

BYTE_CONFIRM_THRESHOLD = 50_000_000  # 50 MB dry-run threshold


def exceeds_byte_threshold(sql: str) -> bool:
    return estimate_query_bytes(sql) > BYTE_CONFIRM_THRESHOLD


query_tool = FunctionTool(func=run_cost_guarded_query, require_confirmation=exceeds_byte_threshold)
publish_tool = FunctionTool(func=publish_kpi_snapshot, require_confirmation=True)
app = App(
    name="l05_1_tool_confirmation_with_resume",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

### Two-Turn Confirmation Resume Loop

```python
# Turn 1: detect pause call ID from FunctionCall(name="adk_request_confirmation")
confirm_call_id = None
paused_invocation_id = None
async for event in runner.run_async(user_id=uid, session_id=sid, new_message=turn1_msg):
    for fc in event.get_function_calls():
        if fc.name == "adk_request_confirmation":
            confirm_call_id = fc.id
            paused_invocation_id = event.invocation_id

# Turn 2: send operator approval (or {"confirmed": False} to reject cleanly)
resume_msg = types.Content(
    role="user",
    parts=[
        types.Part(
            function_response=types.FunctionResponse(
                id=confirm_call_id,
                name="adk_request_confirmation",
                response={"confirmed": True},
            )
        )
    ],
)
async for event in runner.run_async(
    user_id=uid, session_id=sid, invocation_id=paused_invocation_id, new_message=resume_msg
):
    if event.is_final_response():
        print(event.content.parts[0].text)
```

## Pattern 2: Mid-Graph `RequestInput` (`l02_3`)

Use `RequestInput` inside a `@node(rerun_on_resume=True)` workflow node when approval happens between graph nodes rather than on a single tool call. Turn 1 emits `FunctionCall(name="adk_request_input", id=interrupt_id)`; Turn 2 resumes with `FunctionResponse(id=interrupt_id, name="adk_request_input", response={...})`.

```python
from pydantic import BaseModel
from google.adk.agents.context import Context
from google.adk.events import Event, RequestInput
from google.adk.workflow import node


class BackfillApproval(BaseModel):
    approved: bool
    max_mb: int = 100
    reviewer_note: str = "approved"


INTERRUPT_ID = "thelook_backfill_budget_gate"


@node(rerun_on_resume=True)
def request_budget_approval(node_input: str, ctx: Context) -> Event | RequestInput:
    if INTERRUPT_ID not in ctx.resume_inputs:
        return RequestInput(
            interrupt_id=INTERRUPT_ID,
            message="Approve 120 MB BigQuery backfill scan?",
            payload={"requested_mb": 120},
            response_schema=BackfillApproval,
        )
    reply = ctx.resume_inputs[INTERRUPT_ID]
    approved = bool(reply["approved"] if isinstance(reply, dict) else reply.approved)
    return Event(output=reply, route="approved" if approved else "rejected")
```

## Pattern 3: `LongRunningFunctionTool` — 2-Call vs. 3-Call LLM Split (`l05_2`)

| Return Value from LRO Function | Turn 1 Behavior | Turn 2 Resume Behavior | Total LLM Calls |
| :--- | :--- | :--- | :---: |
| **`dict` (e.g., `{"status": "PENDING", "job_id": "..."}`)** | LLM #1 calls tool -> ADK emits `event.long_running_tool_ids` -> LLM #2 acknowledges pending job to user | Client polls BigQuery job -> sends `FunctionResponse(id=lro_id, ...)` -> LLM #3 summarizes rows | **3** |
| **`None`** | LLM #1 calls tool -> ADK pauses immediately with `event.long_running_tool_ids` (no Turn 1 ack) | Client sends `FunctionResponse(id=lro_id, ...)` -> LLM #2 summarizes rows | **2** |

```python
from google.adk.tools import LongRunningFunctionTool
from google.genai import types

bq_lro_tool = LongRunningFunctionTool(func=start_bigquery_kpi_job)

# Capture lro_call_id from event.long_running_tool_ids on Turn 1, then resume on Turn 2:
lro_resume = types.Content(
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
```

## Pattern 4: Concurrent Async Parallel Tool Calling (`l05_3`)

When a Gemini turn emits multiple `FunctionCall` parts in a single response, ADK executes `async def` tools concurrently. Wrap synchronous Google Cloud SDK calls (`bigquery.Client`, `storage.Client`) inside `asyncio.to_thread(...)` so blocking I/O does not serialize the event loop.

```python
import asyncio
from typing import Any


async def fetch_bq_category_revenue(category: str) -> dict[str, Any]:
    return await asyncio.to_thread(run_sync_bq_query, category)


async def fetch_gcs_analytics_sla(blob_name: str = "policies/thelook_analytics_sla.md") -> dict[str, Any]:
    return await asyncio.to_thread(read_sync_gcs_blob, blob_name)
```

## Pattern 5: `PubSubToolset` and `EventarcToolset` (`l05_4`)

| Toolset | Verified Import Path | Key Configuration Gotcha |
| :--- | :--- | :--- |
| **`PubSubToolset`** | `from google.adk.tools.pubsub import PubSubToolConfig, PubSubToolset` | Keyword-only constructor `(tool_filter, credentials_config, pubsub_tool_config)`. Passing `tool_filter=[]` exposes **zero** tools; omit or pass `None` for all three (`publish_message`, `pull_messages`, `acknowledge_messages`), or pass an explicit list. |
| **`EventarcToolset`** | `from google.adk.integrations.eventarc import CloudEventAttributesBinding, EventarcCredentialsConfig, EventarcToolConfig, EventarcToolset` | `@experimental` (`UserWarning` only, zero `DeprecationWarning`s). Requires `credentials_config=EventarcCredentialsConfig(...)`; prefer `create_publish_tool(...)` to lock `bus`, CloudEvent `type`/`source`, and Pydantic `payload_schema`. |

```python
import os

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
    description="Publish a typed TheLook alert triage CloudEvent.",
    bus=f"projects/{PROJECT_ID}/locations/{LOCATION}/messageBuses/{BUS_ID}",
    ce_attributes_binding=CloudEventAttributesBinding(
        type="com.thelook.alert.triaged",
        source="//thelook-analyst/triage-agent",
        subject="pipeline-alert",
    ),
    payload_schema=TriageDecision,
)
```

## Official Documentation

- [Tool Confirmation Guide](https://adk.dev/tools-custom/confirmation/)
- [Graph Human Input (`RequestInput`)](https://adk.dev/graphs/human-input/)
- [Custom Function Tools and LROs](https://adk.dev/tools-custom/function-tools/)
- [Tool Calling Performance Guide](https://adk.dev/tools-custom/performance/)
- [ADK Pub/Sub Integration](https://adk.dev/integrations/pubsub/)
- [ADK Eventarc Integration](https://adk.dev/integrations/eventarc/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
