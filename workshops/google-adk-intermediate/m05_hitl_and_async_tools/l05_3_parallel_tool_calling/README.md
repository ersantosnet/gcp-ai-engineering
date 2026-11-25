# Lesson l05_3: Parallel Async Tool Calling Across Google Cloud Services

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI, BigQuery, Cloud Storage, Cloud Monitoring

## Why This Matters

An executive operational brief for TheLook needs three independent data sources at once: category revenue from **BigQuery**, the analytics SLA policy document from **Cloud Storage**, and query-latency telemetry from **Cloud Monitoring**. Gemini 3.8 Flash naturally emits all three `FunctionCall` parts in a single model response—but if your Python tool handlers are synchronous (`def`) or block the asyncio event loop with synchronous HTTP clients, ADK executes them one by one (`sum(t_i)`). Writing `async def` tools that offload blocking SDK I/O via `asyncio.to_thread(...)` lets ADK dispatch all three concurrently so wall-clock latency tracks `max(t_i)`.

## Learning Objectives

1. Define multiple `async def` ADK tools (`fetch_bq_category_revenue`, `fetch_gcs_analytics_sla`, `fetch_monitoring_bq_latency`) that run concurrently within a single Gemini turn.
2. Wrap blocking Google Cloud Python SDK calls (`bigquery.Client`, `storage.Client`, `AuthorizedSession`) in `asyncio.to_thread(...)` so they never starve the event loop.
3. Measure wall-clock speedup empirically and prove concurrent latency stays well below the serial sum of per-tool delays.
4. Contrast parallel tool calling inside a single `LlmAgent` turn with multi-agent graph fan-out (`Workflow` tuple fan-out + `JoinNode` in `l01_3`).

## 🧠 Intuition First

### Single-Turn Parallelism Without Extra Agent Hop Overhead

- **What it does:** When the LLM returns `[FunctionCall(A), FunctionCall(B), FunctionCall(C)]` in one `Content.parts` list, ADK's tool executor schedules all `async def` tools concurrently on the event loop, gathers their `FunctionResponse` dicts into a single follow-up turn, and invokes the LLM once to synthesize the final brief.
- **Why you care:** You get `~3x` faster tool I/O with only **2 total LLM calls** (1 fan-out turn + 1 synthesis turn), avoiding the extra token cost of spawning separate sub-agents when the operations are pure I/O lookups.
- **Knob to turn:** Offload any synchronous library call with `await asyncio.to_thread(blocking_fn, ...)`—never call `time.sleep()` or blocking sockets directly inside an `async def` tool.
- **Python intuition:**

```python
# illustrative
serial_sec = sum([0.12, 0.12, 0.12])      # 0.36 s
parallel_sec = max([0.12, 0.12, 0.12])    # ~0.12 s (+ tiny event-loop overhead)
```

- **Worked example:** Benchmarking 3 tools with a 120 ms I/O wait each:

| Implementation Style | Event-Loop Behavior | Total Tool Latency (3 x 120 ms) | LLM Calls |
| :--- | :--- | :-: | :-: |
| Blocking sync `def` / raw `time.sleep` | Blocks loop; serial execution | `~360 ms` | 2 |
| `async def` + `asyncio.to_thread(...)` | Concurrent thread-pool execution | `~125–180 ms` | 2 |

- **Go deeper:** Review [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) and [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Operational Brief Prompt"] --> LLM1["Gemini 3.8 Flash<br/>Emits 3 FunctionCalls"]
    LLM1 --> T1["fetch_bq_category_revenue<br/>asyncio.to_thread -> BigQuery"]
    LLM1 --> T2["fetch_gcs_analytics_sla<br/>asyncio.to_thread -> Cloud Storage"]
    LLM1 --> T3["fetch_monitoring_bq_latency<br/>asyncio.to_thread -> Cloud Monitoring"]
    T1 --> G["ADK Async Gather"]
    T2 --> G
    T3 --> G
    G --> LLM2["Gemini 3.8 Flash<br/>Single Synthesis Turn"]
    LLM2 --> OUT["Unified Operational Brief"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/agent.py
+++ m05_hitl_and_async_tools/l05_3_parallel_tool_calling/agent.py
@@ -1,66 +1,110 @@
-"""Lesson l05_2: Asynchronous BigQuery batch jobs with LongRunningFunctionTool resume."""
+"""Lesson l05_3: Concurrent async tool execution across BigQuery, GCS, and Cloud Monitoring."""
 
 from __future__ import annotations
 
+import asyncio
 import os
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.apps import App, ResumabilityConfig
-from google.adk.tools import LongRunningFunctionTool
-from google.adk.tools.tool_context import ToolContext
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-_CLIENTS: dict[str, Any] = {}
+_CLIENTS: dict[str, Any] = {"delay_sec": 0.0}
 
 
-def configure_clients(*, bq_client: Any = None) -> None:
-    """Inject an optional BigQuery client for demos and unit tests."""
+def configure_clients(
+    *,
+    bq_client: Any = None,
+    gcs_client: Any = None,
+    mon_fn: Any = None,
+    delay_sec: float = 0.0,
+) -> None:
+    """Inject optional clients and benchmark delay for demos and unit tests."""
     _CLIENTS["bq_client"] = bq_client
+    _CLIENTS["gcs_client"] = gcs_client
+    _CLIENTS["mon_fn"] = mon_fn
+    _CLIENTS["delay_sec"] = float(delay_sec)
 
 
-def start_bigquery_kpi_job(sql: str, tool_context: ToolContext) -> dict[str, Any]:
-    """Start a non-blocking BigQuery KPI job and return a pending status ticket."""
+async def _maybe_delay() -> None:
+    delay = float(_CLIENTS.get("delay_sec", 0.0))
+    if delay > 0:
+        await asyncio.sleep(delay)
+
+
+async def fetch_bq_category_revenue(category: str) -> dict[str, Any]:
+    """Query top TheLook category revenue asynchronously via asyncio.to_thread."""
+    await _maybe_delay()
+    sql = (
+        "SELECT p.category, SUM(oi.sale_price) AS revenue_usd "
+        "FROM `bigquery-public-data.thelook_ecommerce.order_items` oi "
+        "JOIN `bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
+        "GROUP BY p.category ORDER BY revenue_usd DESC LIMIT 3"
+    )
     bq = _CLIENTS.get("bq_client")
     if bq is not None:
-        est_bytes = int(bq.dry_run_bytes(sql))
-        job_id = "bqjob-thelook-offline-001"
-        tool_context.state["active_bq_job_id"] = job_id
-        tool_context.state["active_bq_sql"] = sql
-        return {
-            "status": "pending",
-            "job_id": job_id,
-            "estimated_bytes": est_bytes,
-        }
-    from google.cloud import bigquery
+        rows = await asyncio.to_thread(bq.query, sql, maximum_bytes_billed=100_000_000)
+        return {"source": "bigquery", "category": category, "rows": rows[:3]}
 
-    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
-    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-    job = client.query(sql, job_config=cfg)
-    tool_context.state["active_bq_job_id"] = job.job_id
-    tool_context.state["active_bq_sql"] = sql
-    return {
-        "status": "pending",
-        "job_id": job.job_id,
-        "location": str(job.location or "US"),
-    }
+    def _run_live_bq() -> list[dict[str, Any]]:
+        from google.cloud import bigquery
+
+        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
+        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+        return [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]
+
+    return {"source": "bigquery", "category": category, "rows": await asyncio.to_thread(_run_live_bq)}
 
 
-bq_lro_tool = LongRunningFunctionTool(func=start_bigquery_kpi_job)
+async def fetch_gcs_analytics_sla(
+    blob_name: str = "policies/thelook_analytics_sla.md",
+) -> dict[str, Any]:
+    """Read TheLook analytics SLA policy document from Cloud Storage asynchronously."""
+    await _maybe_delay()
+    gcs = _CLIENTS.get("gcs_client")
+    if gcs is not None:
+        text = await asyncio.to_thread(gcs.download_text, gcs.default_bucket, blob_name)
+        return {"source": "gcs", "blob_name": blob_name, "policy_excerpt": text[:200]}
+
+    def _run_live_gcs() -> str:
+        from google.cloud import storage
+
+        project = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
+        bucket_name = os.getenv("ADK_ARTIFACTS_BUCKET", f"{project}-adk-intermediate")
+        return storage.Client(project=project).bucket(bucket_name).blob(blob_name).download_as_text()
+
+    return {"source": "gcs", "blob_name": blob_name, "policy_excerpt": (await asyncio.to_thread(_run_live_gcs))[:200]}
+
+
+async def fetch_monitoring_bq_latency(
+    metric_type: str = "bigquery.googleapis.com/query/execution_times",
+) -> dict[str, Any]:
+    """Fetch Cloud Monitoring BigQuery latency descriptor asynchronously."""
+    await _maybe_delay()
+    mon_fn = _CLIENTS.get("mon_fn")
+    if mon_fn is not None:
+        return dict(await asyncio.to_thread(mon_fn, metric_type))
+
+    def _run_live_monitoring() -> dict[str, Any]:
+        import google.auth
+        from google.auth.transport.requests import AuthorizedSession
+
+        creds, default_proj = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
+        project = os.getenv("GOOGLE_CLOUD_PROJECT") or default_proj or "my-project-id"
+        url = f"https://monitoring.googleapis.com/v3/projects/{project}/metricDescriptors/{metric_type}"
+        resp = AuthorizedSession(creds).get(url, timeout=15)
+        return {"source": "cloud_monitoring", "metric_type": metric_type, "http_status": resp.status_code}
+
+    return await asyncio.to_thread(_run_live_monitoring)
+
 
 root_agent = LlmAgent(
-    name="thelook_async_bq_agent",
+    name="thelook_parallel_brief_agent",
     model=MODEL_ID,
-    description="TheLook analyst launching asynchronous BigQuery jobs via LongRunningFunctionTool.",
+    description="TheLook analyst gathering BigQuery, GCS, and Cloud Monitoring data concurrently.",
     instruction=(
-        "ROLE:ASYNC_BQ_ANALYST Use start_bigquery_kpi_job to queue BigQuery category aggregations. "
-        "When the job is pending, acknowledge the job ID concisely; when results arrive, summarize them."
+        "ROLE:PARALLEL_BRIEF_ANALYST Invoke fetch_bq_category_revenue, fetch_gcs_analytics_sla, "
+        "and fetch_monitoring_bq_latency together in a single turn, then synthesize one concise brief."
     ),
-    tools=[bq_lro_tool],
+    tools=[fetch_bq_category_revenue, fetch_gcs_analytics_sla, fetch_monitoring_bq_latency],
 )
-
-app = App(
-    name="l05_2_long_running_bigquery_jobs",
-    root_agent=root_agent,
-    resumability_config=ResumabilityConfig(is_resumable=True),
-)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

Each tool in `agent.py` is an `async def` function that delegates blocking Google Cloud SDK I/O to a worker thread via `asyncio.to_thread(...)`:

```python
async def fetch_bq_category_revenue(category: str) -> dict[str, Any]:
    """Query top TheLook category revenue asynchronously via asyncio.to_thread."""
    await _maybe_delay()
    sql = (
        "SELECT p.category, SUM(oi.sale_price) AS revenue_usd "
        "FROM `bigquery-public-data.thelook_ecommerce.order_items` oi "
        "JOIN `bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
        "GROUP BY p.category ORDER BY revenue_usd DESC LIMIT 3"
    )
    bq = _CLIENTS.get("bq_client")
    if bq is not None:
        rows = await asyncio.to_thread(bq.query, sql, maximum_bytes_billed=100_000_000)
        return {"source": "bigquery", "category": category, "rows": rows[:3]}

    def _run_live_bq() -> list[dict[str, Any]]:
        from google.cloud import bigquery

        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        return [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]

    return {"source": "bigquery", "category": category, "rows": await asyncio.to_thread(_run_live_bq)}
```

All three async tools register on a single `LlmAgent`:

```python
root_agent = LlmAgent(
    name="thelook_parallel_brief_agent",
    model=MODEL_ID,
    description="TheLook analyst gathering BigQuery, GCS, and Cloud Monitoring data concurrently.",
    instruction=(
        "ROLE:PARALLEL_BRIEF_ANALYST Invoke fetch_bq_category_revenue, fetch_gcs_analytics_sla, "
        "and fetch_monitoring_bq_latency together in a single turn, then synthesize one concise brief."
    ),
    tools=[fetch_bq_category_revenue, fetch_gcs_analytics_sla, fetch_monitoring_bq_latency],
)
```

## Run It

```bash
# Live default on Google Cloud (BigQuery + GCS + Cloud Monitoring in parallel)
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_3_parallel_tool_calling/demo.py

# Deterministic offline CI mode (proves 3 x 0.12s tools finish < 0.34s concurrently)
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_3_parallel_tool_calling/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) directly times 3 blocking `time.sleep(0.06)` calls (`~0.18s`) against the exact same function dispatched concurrently via `asyncio.gather(asyncio.to_thread(...))` (`~0.06s`), proving why synchronous blocking calls inside async handlers eliminate parallelism.

## Cost and Cleanup

- **Fewer LLM turns:** Parallel tool calling keeps a 3-source lookup at just 2 Gemini turns (`RunConfig(max_llm_calls=12)`).
- **BigQuery cap:** `fetch_bq_category_revenue` enforces `maximum_bytes_billed=100_000_000` (100 MB).
- **Cleanup check:** Confirm zero active ledger entries:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `run_parallel_brief_calls(callables)` using `asyncio.gather` so total elapsed time is strictly less than the serial sum of delays. Compare with:

```bash
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_3_parallel_tool_calling/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l05_2_long_running_bigquery_jobs`](../l05_2_long_running_bigquery_jobs/README.md)
- **Next lesson:** [`l05_4_event_tools_pubsub_and_eventarc`](../l05_4_event_tools_pubsub_and_eventarc/README.md)
- **Companion hubs:** [Lecture 05](../../lectures/05_hitl_confirmation_async_lro_and_event_tools.md) · [Architecture 05](../../architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md) · [Cheatsheet 04](../../cheatsheets/04_hitl_lro_resume_and_event_tools.md)

## Official Documentation

- [ADK Tool Performance and Concurrency](https://adk.dev/tools-custom/performance/)
- [ADK Function Tools](https://adk.dev/tools-custom/function-tools/)
- [ADK Multi-Tool Agent Tutorial](https://adk.dev/tutorials/multi-tool-agent/)

## Go Deeper

- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
