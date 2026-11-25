# Lesson l05_4: Event Tools — `PubSubToolset` and `EventarcToolset`

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, Pub/Sub, Eventarc

## Why This Matters

Enterprise TheLook data pipelines do not wait for a human to type into a chat box—an upstream ETL failure publishes an anomaly message to **Cloud Pub/Sub**, and downstream incident systems expect a typed **CloudEvent** on an **Eventarc** message bus. ADK `2.15.0` ships first-party `PubSubToolset` and `EventarcToolset` integrations so your agent pulls alerts, explicitly acknowledges processed deliveries, and publishes schema-validated CloudEvents without hand-rolling REST wrappers.

## Learning Objectives

1. Configure `PubSubToolset` (`google.adk.tools.pubsub`) with `tool_filter=["pull_messages", "acknowledge_messages"]` and `PubSubToolConfig(project_id=...)` while avoiding the `tool_filter=[]` zero-tools pitfall.
2. Build a domain-locked CloudEvent publish tool via `EventarcToolset.create_publish_tool(...)` (`google.adk.integrations.eventarc`) binding a fixed message `bus`, `CloudEventAttributesBinding`, and Pydantic `payload_schema=TriageDecision`.
3. Understand why `EventarcToolset` emits an experimental `UserWarning` (not a `DeprecationWarning`) and requires zero credentials at `__init__` time so `NestedAgentLoader` loads cleanly.
4. Verify Pub/Sub at-least-once delivery semantics: omitting `acknowledge_messages` causes message redelivery after the ack deadline.

## 🧠 Intuition First

### Locked Bus + Typed Schema Prevents Event Spoofing

- **What it does:** `PubSubToolset` exposes pull and acknowledge tools scoped to your project. `EventarcToolset.create_publish_tool(...)` locks the destination Eventarc message bus (`adk-thelook-triage-bus`) and CloudEvent `type`/`source`/`subject` in Python code, letting the LLM supply only the validated `TriageDecision` fields.
- **Why you care:** Letting an LLM pick arbitrary Pub/Sub topics or CloudEvent types risks publishing spoofed production events. Binding routing metadata in `CloudEventAttributesBinding` restricts the model strictly to the structured business decision.
- **Knob to turn:** Narrow `PubSubToolset(tool_filter=...)` to the minimal subset of tools (`["pull_messages", "acknowledge_messages"]` rather than exposing `publish_message` unnecessarily). Remember: passing `tool_filter=[]` selects **zero** tools (`None` selects all three).
- **Python intuition:**

```python
# illustrative
# Good: explicit least-privilege filter -> 2 tools
PubSubToolset(tool_filter=["pull_messages", "acknowledge_messages"])
# Trap: empty list -> 0 tools exposed!
```

- **Worked example:** End-to-end event hops for alert `ALT-402` (`drop_pct=28.5%` on `thelook_orders_copy`):

| Step | ADK Tool | Infrastructure Resource (`infra/main.tf`) | Verification Signal |
| :-: | :--- | :--- | :--- |
| 1 | `pull_messages` | Subscription `adk-thelook-pipeline-alerts-sub` | Receives `ALT-402` + `ack_id` |
| 2 | `acknowledge_messages` | Subscription `adk-thelook-pipeline-alerts-sub` | `pubsub_acked=True`; queue drains to `0` |
| 3 | `publish_triage_decision` | Eventarc bus `adk-thelook-triage-bus` | `eventarc_published=True`; CloudEvent validated by `TriageDecision` |

- **Go deeper:** Review [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) and [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb).

## Architecture

```mermaid
flowchart LR
    PS["Cloud Pub/Sub Subscription<br/>adk-thelook-pipeline-alerts-sub"] -->|"pull_messages"| AG["thelook_event_triage_agent<br/>Gemini 3.8 Flash"]
    AG -->|"acknowledge_messages"| PS
    AG -->|"publish_triage_decision<br/>TriageDecision Pydantic"| EA["Eventarc Message Bus<br/>adk-thelook-triage-bus"]
    EA --> SUB["Downstream Incident<br/>Subscribers"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_hitl_and_async_tools/l05_3_parallel_tool_calling/agent.py
+++ m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/agent.py
@@ -1,110 +1,66 @@
-"""Lesson l05_3: Concurrent async tool execution across BigQuery, GCS, and Cloud Monitoring."""
+"""Lesson l05_4: Event-driven alert triage with PubSubToolset and EventarcToolset."""
 
 from __future__ import annotations
 
-import asyncio
 import os
-from typing import Any
 
 from google.adk.agents import LlmAgent
+from google.adk.integrations.eventarc import (
+    CloudEventAttributesBinding,
+    EventarcCredentialsConfig,
+    EventarcToolConfig,
+    EventarcToolset,
+)
+from google.adk.tools.pubsub import PubSubToolConfig, PubSubToolset
+from pydantic import BaseModel, Field
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-_CLIENTS: dict[str, Any] = {"delay_sec": 0.0}
+PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
+LOCATION = os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "us-central1"
+BUS_ID = os.getenv("EVENTARC_BUS_ID", "adk-thelook-triage-bus")
 
 
-def configure_clients(
-    *,
-    bq_client: Any = None,
-    gcs_client: Any = None,
-    mon_fn: Any = None,
-    delay_sec: float = 0.0,
-) -> None:
-    """Inject optional clients and benchmark delay for demos and unit tests."""
-    _CLIENTS["bq_client"] = bq_client
-    _CLIENTS["gcs_client"] = gcs_client
-    _CLIENTS["mon_fn"] = mon_fn
-    _CLIENTS["delay_sec"] = float(delay_sec)
+class TriageDecision(BaseModel):
+    """Structured CloudEvent payload published to the Eventarc triage bus."""
+
+    alert_id: str = Field(description="Alert identifier extracted from Pub/Sub message.")
+    severity: str = Field(description="Triage severity: CRITICAL, WARNING, or INFO.")
+    action: str = Field(description="Recommended remediation action.")
+    summary: str = Field(description="One-sentence triage summary for downstream subscribers.")
 
 
-async def _maybe_delay() -> None:
-    delay = float(_CLIENTS.get("delay_sec", 0.0))
-    if delay > 0:
-        await asyncio.sleep(delay)
+pubsub_toolset = PubSubToolset(
+    tool_filter=["pull_messages", "acknowledge_messages"],
+    pubsub_tool_config=PubSubToolConfig(project_id=PROJECT_ID),
+)
 
+eventarc_toolset = EventarcToolset(
+    tool_config=EventarcToolConfig(project_id=PROJECT_ID),
+    credentials_config=EventarcCredentialsConfig(
+        external_access_token_key="eventarc_access_token",
+    ),
+)
 
-async def fetch_bq_category_revenue(category: str) -> dict[str, Any]:
-    """Query top TheLook category revenue asynchronously via asyncio.to_thread."""
-    await _maybe_delay()
-    sql = (
-        "SELECT p.category, SUM(oi.sale_price) AS revenue_usd "
-        "FROM `bigquery-public-data.thelook_ecommerce.order_items` oi "
-        "JOIN `bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
-        "GROUP BY p.category ORDER BY revenue_usd DESC LIMIT 3"
-    )
-    bq = _CLIENTS.get("bq_client")
-    if bq is not None:
-        rows = await asyncio.to_thread(bq.query, sql, maximum_bytes_billed=100_000_000)
-        return {"source": "bigquery", "category": category, "rows": rows[:3]}
-
-    def _run_live_bq() -> list[dict[str, Any]]:
-        from google.cloud import bigquery
-
-        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
-        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-        return [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]
-
-    return {"source": "bigquery", "category": category, "rows": await asyncio.to_thread(_run_live_bq)}
-
-
-async def fetch_gcs_analytics_sla(
-    blob_name: str = "policies/thelook_analytics_sla.md",
-) -> dict[str, Any]:
-    """Read TheLook analytics SLA policy document from Cloud Storage asynchronously."""
-    await _maybe_delay()
-    gcs = _CLIENTS.get("gcs_client")
-    if gcs is not None:
-        text = await asyncio.to_thread(gcs.download_text, gcs.default_bucket, blob_name)
-        return {"source": "gcs", "blob_name": blob_name, "policy_excerpt": text[:200]}
-
-    def _run_live_gcs() -> str:
-        from google.cloud import storage
-
-        project = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
-        bucket_name = os.getenv("ADK_ARTIFACTS_BUCKET", f"{project}-adk-intermediate")
-        return storage.Client(project=project).bucket(bucket_name).blob(blob_name).download_as_text()
-
-    return {"source": "gcs", "blob_name": blob_name, "policy_excerpt": (await asyncio.to_thread(_run_live_gcs))[:200]}
-
-
-async def fetch_monitoring_bq_latency(
-    metric_type: str = "bigquery.googleapis.com/query/execution_times",
-) -> dict[str, Any]:
-    """Fetch Cloud Monitoring BigQuery latency descriptor asynchronously."""
-    await _maybe_delay()
-    mon_fn = _CLIENTS.get("mon_fn")
-    if mon_fn is not None:
-        return dict(await asyncio.to_thread(mon_fn, metric_type))
-
-    def _run_live_monitoring() -> dict[str, Any]:
-        import google.auth
-        from google.auth.transport.requests import AuthorizedSession
-
-        creds, default_proj = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
-        project = os.getenv("GOOGLE_CLOUD_PROJECT") or default_proj or "my-project-id"
-        url = f"https://monitoring.googleapis.com/v3/projects/{project}/metricDescriptors/{metric_type}"
-        resp = AuthorizedSession(creds).get(url, timeout=15)
-        return {"source": "cloud_monitoring", "metric_type": metric_type, "http_status": resp.status_code}
-
-    return await asyncio.to_thread(_run_live_monitoring)
-
+publish_triage_decision = eventarc_toolset.create_publish_tool(
+    name="publish_triage_decision",
+    description="Publish a structured TheLook alert triage decision CloudEvent to Eventarc.",
+    bus=f"projects/{PROJECT_ID}/locations/{LOCATION}/messageBuses/{BUS_ID}",
+    ce_attributes_binding=CloudEventAttributesBinding(
+        type="com.thelook.alert.triaged",
+        source="//thelook-analyst/triage-agent",
+        subject="pipeline-alert",
+    ),
+    payload_schema=TriageDecision,
+)
 
 root_agent = LlmAgent(
-    name="thelook_parallel_brief_agent",
+    name="thelook_event_triage_agent",
     model=MODEL_ID,
-    description="TheLook analyst gathering BigQuery, GCS, and Cloud Monitoring data concurrently.",
+    description="TheLook event triage agent pulling Pub/Sub alerts and publishing Eventarc CloudEvents.",
     instruction=(
-        "ROLE:PARALLEL_BRIEF_ANALYST Invoke fetch_bq_category_revenue, fetch_gcs_analytics_sla, "
-        "and fetch_monitoring_bq_latency together in a single turn, then synthesize one concise brief."
+        "ROLE:EVENT_TRIAGE_AGENT Pull pending pipeline alerts from subscription "
+        "adk-thelook-pipeline-alerts-sub using pull_messages, acknowledge processed messages "
+        "with acknowledge_messages, and publish a typed TriageDecision via publish_triage_decision."
     ),
-    tools=[fetch_bq_category_revenue, fetch_gcs_analytics_sla, fetch_monitoring_bq_latency],
+    tools=[pubsub_toolset, publish_triage_decision],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` declares the typed `TriageDecision` schema, configures `PubSubToolset` with least-privilege `tool_filter`, and binds `EventarcToolset.create_publish_tool(...)`:

```python
from google.adk.integrations.eventarc import (
    CloudEventAttributesBinding,
    EventarcCredentialsConfig,
    EventarcToolConfig,
    EventarcToolset,
)
from google.adk.tools.pubsub import PubSubToolConfig, PubSubToolset
```

```python
class TriageDecision(BaseModel):
    """Structured CloudEvent payload published to the Eventarc triage bus."""

    alert_id: str = Field(description="Alert identifier extracted from Pub/Sub message.")
    severity: str = Field(description="Triage severity: CRITICAL, WARNING, or INFO.")
    action: str = Field(description="Recommended remediation action.")
    summary: str = Field(description="One-sentence triage summary for downstream subscribers.")
```

`publish_triage_decision` locks the bus path and CloudEvent envelope while validating model arguments against `TriageDecision`:

```python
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
```

## Run It

```bash
# Live default on Google Cloud (requires infra/bootstrap.py --apply for Pub/Sub + Eventarc bus)
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/demo.py

# Deterministic offline CI mode (FakePubSubClient + FakeEventarcClient)
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) publishes `ALT-999` to `adk-thelook-pipeline-alerts-sub` and calls `pull()` twice without calling `acknowledge()`. Both pulls return the unacknowledged message, demonstrating at-least-once redelivery; calling `acknowledge()` immediately drains the queue to zero.

## Cost and Cleanup

- **Provisioned infra:** `infra/main.tf` configures `message_retention_duration = "86400s"` (24 h) and `ack_deadline_seconds = 30` on `adk-thelook-pipeline-alerts-sub` plus Eventarc bus `adk-thelook-triage-bus`. Single smoke messages cost `< \$0.001` (\$0.00 offline).
- **Clean session shutdown:** `demo.py` always awaits `pubsub_toolset.close()` and `eventarc_toolset.close()` in a `finally:` block on live runs.
- **Cleanup check:** Confirm zero active ledger entries:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `triage_and_publish_alerts(pubsub_client, eventarc_client, subscription=..., bus=...)` to classify alerts (`drop_pct >= 25` -> `CRITICAL`, else `WARNING`), publish to Eventarc, and acknowledge processed IDs. Validate with:

```bash
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l05_3_parallel_tool_calling`](../l05_3_parallel_tool_calling/README.md)
- **Next lesson:** [`l06_1_daily_kpi_workflow`](../../m06_capstone/l06_1_daily_kpi_workflow/README.md)
- **Companion hubs:** [Lecture 05](../../lectures/05_hitl_confirmation_async_lro_and_event_tools.md) · [Architecture 05](../../architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md) · [Cheatsheet 04](../../cheatsheets/04_hitl_lro_resume_and_event_tools.md)

## Official Documentation

- [ADK Pub/Sub Integration](https://adk.dev/integrations/pubsub/)
- [ADK Eventarc Integration](https://adk.dev/integrations/eventarc/)
- [Cloud Pub/Sub Overview](https://docs.cloud.google.com/pubsub/docs/overview)
- [Cloud Pub/Sub Pull Subscriptions](https://docs.cloud.google.com/pubsub/docs/pull)
- [Cloud Pub/Sub Pull Messages](https://docs.cloud.google.com/pubsub/docs/pull-messages)

## Go Deeper

- [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
