# Lesson l05_2: Long-Running BigQuery Jobs (`LongRunningFunctionTool`)

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Large BigQuery aggregations, batch ML scoring jobs, and warehouse exports often take tens of seconds or minutes—far longer than a synchronous HTTP tool timeout. Blocking inside `job.result()` ties up worker threads and causes client retries. Wrapping a non-blocking job starter in ADK `2.15.0`'s `LongRunningFunctionTool` lets the agent return a pending job ticket immediately, release the turn via `event.long_running_tool_ids`, and resume cleanly when the completed rows arrive in a Turn-2 `FunctionResponse`.

## Learning Objectives

1. Wrap a non-blocking BigQuery job launcher (`client.query(sql)` without calling `.result()`) in `LongRunningFunctionTool(func=start_bigquery_kpi_job)`.
2. Detect the paused long-running tool call ID via `event.long_running_tool_ids` and persist `active_bq_job_id` in `tool_context.state`.
3. Resume the session on Turn 2 by sending `FunctionResponse(id=<lro_call_id>, name="start_bigquery_kpi_job", response={"status": "DONE", ...})` and inspecting `session.events` (where ADK 2.15 appends the caller's `FunctionResponse`).
4. Master ADK `2.15.0`'s exact **2-LLM-call vs. 3-LLM-call split** between returning `None` vs. returning a `{"status": "pending", ...}` ticket dictionary.

## 🧠 Intuition First

### Pending-Dict (3 LLM Calls) vs. Return-None (2 LLM Calls)

- **What it does:** When a `LongRunningFunctionTool` returns a non-`None` dictionary (`{"status": "pending", "job_id": ...}`), ADK invokes the LLM a **second** time inside Turn 1 so the model can tell the user `"Job bqjob-... queued"`, then pauses. When the client delivers the completed `FunctionResponse` in Turn 2, ADK runs a **third** LLM call to summarize the final rows. Returning `None` from the tool skips Turn 1's acknowledgment call, pausing immediately after LLM call #1 (`2` calls total).
- **Why you care:** Knowing this 2-vs-3 split prevents off-by-one turn counts in tests, UI spinners, and token budgets. Also note an ADK `2.15.0` runner nuance: `runner.run_async(..., new_message=resume_msg)` appends the caller's Turn-2 `FunctionResponse` to `session.events` without yielding it directly from the async generator, so event-stream verifiers should inspect `session.events`.
- **Knob to turn:** Return `{"status": "pending", "job_id": ...}` when users need a conversational progress ticket, or return `None` for silent client-driven polling UIs.
- **Python intuition:**

```python
# illustrative
# Pending dict -> Turn 1 (call tool + ack text) + Turn 2 (final summary) = 3 LLM calls
# Return None  -> Turn 1 (call tool + pause)    + Turn 2 (final summary) = 2 LLM calls
```

- **Worked example:** Comparing both `LongRunningFunctionTool` return patterns across a two-turn BigQuery job:

| Tool Return Value on Turn 1 | Turn 1 LLM Calls | Turn 2 LLM Calls | Total LLM Calls | User Experience |
| :--- | :-: | :-: | :-: | :--- |
| `{"status": "pending", "job_id": ...}` | 2 | 1 | 3 | Agent replies with job ticket ID before pausing |
| `None` | 1 | 1 | 2 | Immediate silent pause; UI renders spinner from `long_running_tool_ids` |

- **Go deeper:** Review [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) and [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb).

## Architecture

```mermaid
sequenceDiagram
    participant C as Client / Worker
    participant A as Resumable App (l05_2)
    participant BQ as BigQuery Jobs API

    C->>A: Turn 1: Start async TheLook KPI aggregation
    A->>BQ: client.query(sql) (non-blocking submit)
    BQ-->>A: job_id (status=pending)
    A-->>C: event.long_running_tool_ids + pending ack (2 LLM calls)
    C->>BQ: Poll client.get_job(job_id).result()
    BQ-->>C: Completed KPI rows
    C->>A: Turn 2: FunctionResponse(id=lro_call_id, status=DONE, rows=...)
    A-->>C: Final executive summary (3rd LLM call)
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/agent.py
+++ m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l05_1: Dynamic and static HITL tool confirmation with two-turn resume."""
+"""Lesson l05_2: Asynchronous BigQuery batch jobs with LongRunningFunctionTool resume."""
 
 from __future__ import annotations
@@ -8,10 +8,9 @@
 from google.adk.agents import LlmAgent
 from google.adk.apps import App, ResumabilityConfig
-from google.adk.tools import FunctionTool
+from google.adk.tools import LongRunningFunctionTool
+from google.adk.tools.tool_context import ToolContext
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-BYTE_CONFIRM_THRESHOLD = 50_000_000
 _CLIENTS: dict[str, Any] = {}
-EXECUTION_LOG: list[str] = []
 
 
@@ -21,65 +20,46 @@
 
 
-def estimate_query_bytes(sql: str) -> int:
-    """Estimate bytes scanned via BigQuery dry run (0 bytes billed)."""
+def start_bigquery_kpi_job(sql: str, tool_context: ToolContext) -> dict[str, Any]:
+    """Start a non-blocking BigQuery KPI job and return a pending status ticket."""
     bq = _CLIENTS.get("bq_client")
     if bq is not None:
-        return int(bq.dry_run_bytes(sql))
+        est_bytes = int(bq.dry_run_bytes(sql))
+        job_id = "bqjob-thelook-offline-001"
+        tool_context.state["active_bq_job_id"] = job_id
+        tool_context.state["active_bq_sql"] = sql
+        return {
+            "status": "pending",
+            "job_id": job_id,
+            "estimated_bytes": est_bytes,
+        }
     from google.cloud import bigquery
 
-    cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
+    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
     client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-    return int(client.query(sql, job_config=cfg).total_bytes_processed or 0)
+    job = client.query(sql, job_config=cfg)
+    tool_context.state["active_bq_job_id"] = job.job_id
+    tool_context.state["active_bq_sql"] = sql
+    return {
+        "status": "pending",
+        "job_id": job.job_id,
+        "location": str(job.location or "US"),
+    }
 
 
-def exceeds_byte_threshold(sql: str) -> bool:
-    """Dynamic `require_confirmation` predicate firing when scan exceeds 50 MB."""
-    return estimate_query_bytes(sql) > BYTE_CONFIRM_THRESHOLD
-
-
-def run_cost_guarded_query(sql: str) -> dict[str, Any]:
-    """Execute a TheLook BigQuery query after passing the dry-run confirmation gate."""
-    est_bytes = estimate_query_bytes(sql)
-    EXECUTION_LOG.append(f"query:{est_bytes}")
-    bq = _CLIENTS.get("bq_client")
-    if bq is not None:
-        rows = bq.query(sql, maximum_bytes_billed=500_000_000)
-    else:
-        from google.cloud import bigquery
-
-        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=500_000_000)
-        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-        rows = [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]
-    return {"status": "EXECUTED", "estimated_bytes": est_bytes, "rows": rows[:3]}
-
-
-def publish_kpi_snapshot(report_title: str) -> dict[str, Any]:
-    """Publish a daily TheLook KPI snapshot (always requires human approval)."""
-    EXECUTION_LOG.append(f"publish:{report_title}")
-    return {"status": "PUBLISHED", "report_title": report_title}
-
-
-query_tool = FunctionTool(
-    func=run_cost_guarded_query,
-    require_confirmation=exceeds_byte_threshold,
-)
-publish_tool = FunctionTool(
-    func=publish_kpi_snapshot,
-    require_confirmation=True,
-)
+bq_lro_tool = LongRunningFunctionTool(func=start_bigquery_kpi_job)
 
 root_agent = LlmAgent(
-    name="thelook_hitl_analyst",
+    name="thelook_async_bq_agent",
     model=MODEL_ID,
-    description="TheLook analyst gating expensive queries and report publishes on human approval.",
+    description="TheLook analyst launching asynchronous BigQuery jobs via LongRunningFunctionTool.",
     instruction=(
-        "ROLE:HITL_ANALYST Use run_cost_guarded_query to answer BigQuery requests and "
-        "publish_kpi_snapshot when asked to publish a report. Respect operator confirmations."
+        "ROLE:ASYNC_BQ_ANALYST Use start_bigquery_kpi_job to queue BigQuery category aggregations. "
+        "When the job is pending, acknowledge the job ID concisely; when results arrive, summarize them."
     ),
-    tools=[query_tool, publish_tool],
+    tools=[bq_lro_tool],
 )
 
 app = App(
-    name="l05_1_tool_confirmation_with_resume",
+    name="l05_2_long_running_bigquery_jobs",
     root_agent=root_agent,
     resumability_config=ResumabilityConfig(is_resumable=True),
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`start_bigquery_kpi_job` starts the query job without blocking on `.result()`, saves `active_bq_job_id` into session state, and returns `{"status": "pending", ...}`:

```python
def start_bigquery_kpi_job(sql: str, tool_context: ToolContext) -> dict[str, Any]:
    """Start a non-blocking BigQuery KPI job and return a pending status ticket."""
    bq = _CLIENTS.get("bq_client")
    if bq is not None:
        est_bytes = int(bq.dry_run_bytes(sql))
        job_id = "bqjob-thelook-offline-001"
        tool_context.state["active_bq_job_id"] = job_id
        tool_context.state["active_bq_sql"] = sql
        return {
            "status": "pending",
            "job_id": job_id,
            "estimated_bytes": est_bytes,
        }
    from google.cloud import bigquery

    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
    job = client.query(sql, job_config=cfg)
    tool_context.state["active_bq_job_id"] = job.job_id
    tool_context.state["active_bq_sql"] = sql
    return {
        "status": "pending",
        "job_id": job.job_id,
        "location": str(job.location or "US"),
    }
```

Wrapping the function in `LongRunningFunctionTool` and attaching `ResumabilityConfig(is_resumable=True)` enables clean cross-turn resumption:

```python
bq_lro_tool = LongRunningFunctionTool(func=start_bigquery_kpi_job)
```

## Run It

```bash
# Live default on Google Cloud (submits a non-blocking BigQuery job, polls result, resumes)
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/demo.py

# Deterministic offline CI mode (verifies 3-call pending-dict path + 2-call return-None break-it)
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) builds a `LongRunningFunctionTool` whose handler returns `None`, runs Turn 1 pause and Turn 2 resume, and proves that `llm.turn_counter` advances `1 -> 2` (compared to `2 -> 3` for the pending-dict path). Knowing this split eliminates mysterious `ScriptedLlm` turn-alignment failures in automated tests.

## Cost and Cleanup

- **Query cap:** `start_bigquery_kpi_job` sets `maximum_bytes_billed=100_000_000` (100 MB) on live BigQuery jobs.
- **LLM guardrail:** `RunConfig(max_llm_calls=12)` bounds retries; offline runs cost \$0.00.
- **Cleanup check:** Confirm zero active ledger entries:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_lro_resume_content(lro_call_id, tool_name, job_id, rows)` returning the Turn-2 `types.Content` carrying `status="DONE"`. Validate with:

```bash
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l05_1_tool_confirmation_with_resume`](../l05_1_tool_confirmation_with_resume/README.md)
- **Next lesson:** [`l05_3_parallel_tool_calling`](../l05_3_parallel_tool_calling/README.md)
- **Companion hubs:** [Lecture 05](../../lectures/05_hitl_confirmation_async_lro_and_event_tools.md) · [Architecture 05](../../architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md) · [Cheatsheet 04](../../cheatsheets/04_hitl_lro_resume_and_event_tools.md)

## Official Documentation

- [ADK Function Tools and Long-Running Tools](https://adk.dev/tools-custom/function-tools/)
- [ADK Runtime Resume](https://adk.dev/runtime/resume/)
- [ADK Runtime Cancel](https://adk.dev/runtime/cancel/)

## Go Deeper

- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)
- [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
