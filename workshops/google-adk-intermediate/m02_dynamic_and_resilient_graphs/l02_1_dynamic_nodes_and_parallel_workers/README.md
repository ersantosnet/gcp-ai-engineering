# Lesson l02_1: Dynamic Nodes (`ctx.run_node`) and Bounded Parallel Workers

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.00–\$0.01 (live) | **Google Cloud services:** BigQuery

## Why This Matters

Static tuple fan-out from Module 01 (`(branch_a, branch_b, branch_c)`) only works when the branch count is fixed at authoring time. In the **TheLook analyst Stage 2** pipeline, the number of product categories needing deep-dive queries varies at runtime—and launching an unbounded `asyncio.gather()` over 40 categories can saturate BigQuery concurrent query quotas or Vertex AI RPM limits immediately.

ADK `2.15` introduces runtime dynamic scheduling via **`await ctx.run_node(...)`** paired with **`@node(parallel_worker=True, max_parallel_workers=2)`**. A parent orchestrator node decorated with **`@node(rerun_on_resume=True)`** dispatches any runtime list to the parallel worker, while ADK enforces the concurrency ceiling and preserves exact input ordering in the returned list.

## Learning Objectives

1. Dispatch a runtime-determined list of TheLook categories using `await ctx.run_node(analyze_category_worker, node_input=categories)`.
2. Bound concurrent item execution with `@node(parallel_worker=True, max_parallel_workers=2)` and verify `1 <= peak <= 2` empirically.
3. Apply ADK `2.15`'s mandatory `@node(rerun_on_resume=True)` rule on every parent node that invokes `ctx.run_node(...)`.
4. Contrast `await ctx.run_node(...)` against raw `asyncio.create_task()` (which bypasses ADK branch isolation, event history, and resumability).

## 🧠 Intuition First

### Dynamic Map Fan-Out with Concurrency Caps

- **What it does:** Wraps an item processor in ADK's bounded parallel worker so passing a Python `list` as `node_input` fans out items on isolated sub-branches up to `max_parallel_workers` and returns results in original list order.
- **Why you care:** You gain dynamic runtime scaling without rewriting static graph edges and without risking quota exhaustion during traffic spikes.
- **Knob to turn:** Set `max_parallel_workers` to match downstream API concurrency budgets (e.g., `2` for conservative local/BigQuery testing, `4`–`8` for production batches).
- **Python intuition:**

```python
items = ["Outerwear & Coats", "Jeans", "Sweaters", "Accessories"]
cap = 2
batches = (len(items) + cap - 1) // cap
print(f"items={len(items)}, cap={cap} -> waves={batches}, max_inflight={min(len(items), cap)}")
```

- **Worked example:** Executing 4 TheLook category BigQuery lookups (`0.5 s` each) under different concurrency caps (pure Python + BigQuery nodes; LLM cost \$0.00):

| Concurrency Setting | Max In-Flight Workers | Estimated Wall Time | Output Ordering |
| :--- | :---: | :---: | :--- |
| Sequential loop (`cap=1`) | 1 | 2.0 s | Preserved |
| `@node(parallel_worker=True, max_parallel_workers=2)` | 2 | 1.0 s | Preserved (`[0..3]`) |
| Unbounded fan-out (`cap=None`) | 4 (or N) | 0.5 s | Preserved (risks quota 429) |

- **Go deeper:** Review runtime orchestration and permission scoping in [`06_human_in_the_loop_and_permissions.ipynb`](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb).

## Architecture

```mermaid
flowchart LR
    S["START<br/>Runtime Request"] --> D["dispatch_category_fanout<br/>@node(rerun_on_resume=True)"]
    D -->|"ctx.run_node(list of 4)"| W["analyze_category_worker<br/>parallel_worker=True, cap=2"]
    W -->|"Wave 1 (2 concurrent)"| B1["Outerwear & Coats + Jeans"]
    W -->|"Wave 2 (2 concurrent)"| B2["Sweaters + Accessories"]
    B1 --> O["Ordered Results List<br/>state: category_results, peak_parallel_workers"]
    B2 --> O
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_workflow_graphs/l01_5_loops_and_self_correction/agent.py
+++ m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/agent.py
@@ -1,21 +1,19 @@
-"""Lesson l01_5: Cyclic SQL self-correction loop with a deterministic BigQuery dry-run critic."""
+"""Lesson l02_1: Dynamic ctx.run_node fan-out into bounded parallel_worker nodes."""
 
 from __future__ import annotations
 
+import asyncio
 import os
-import re
 from typing import Any
 
-from google.adk.agents import LlmAgent
 from google.adk.agents.context import Context
 from google.adk.events import Event
-from google.adk.workflow import Workflow
+from google.adk.workflow import Workflow, node
 from google.genai import types
 
-MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-MAX_DRY_RUN_BYTES = 50_000_000
-MAX_LOOP_ATTEMPTS = 3
+MAX_BYTES_BILLED = 100_000_000
+DEFAULT_CATEGORIES = ["Outerwear & Coats", "Jeans", "Sweaters", "Accessories"]
 _CLIENTS: dict[str, Any] = {}
-_MUTATING_SQL_RE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE|MERGE|CREATE|ALTER)\b", re.IGNORECASE)
+_CONCURRENCY: dict[str, int] = {"active": 0, "peak": 0}
 
 
@@ -28,88 +26,69 @@
 
 
-def _strip_sql_fences(raw_sql: str) -> str:
-    cleaned = re.sub(r"^```(?:sql)?\s*|```$", "", raw_sql.strip(), flags=re.IGNORECASE)
-    return cleaned.strip()
+def reset_concurrency_meter() -> None:
+    """Reset the in-process active/peak parallel worker counter."""
+    _CONCURRENCY["active"] = 0
+    _CONCURRENCY["peak"] = 0
 
 
-def _estimate_dry_run_bytes(sql: str) -> int:
+def _query_category_rows(category: str) -> list[dict[str, Any]]:
+    sql = (
+        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, "
+        "ROUND(SUM(oi.sale_price), 2) AS revenue_usd "
+        "FROM `bigquery-public-data.thelook_ecommerce.order_items` oi "
+        "JOIN `bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
+        "WHERE oi.status = 'Complete' AND p.category = @category "
+        "GROUP BY p.category LIMIT 1"
+    )
     client = _CLIENTS.get("bq")
     if client is not None:
-        return int(client.dry_run_bytes(sql))
+        return [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
     from google.cloud import bigquery
 
     bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-    cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
-    return int(bq.query(sql, job_config=cfg).total_bytes_processed or 0)
+    cfg = bigquery.QueryJobConfig(
+        maximum_bytes_billed=MAX_BYTES_BILLED,
+        query_parameters=[bigquery.ScalarQueryParameter("category", "STRING", category)],
+    )
+    return [dict(r) for r in bq.query(sql, job_config=cfg).result()]
 
 
-sql_drafter = LlmAgent(
-    name="sql_drafter",
-    model=MODEL_ID,
-    instruction=(
-        "ROLE:SQL_DRAFTER Output ONLY raw BigQuery Standard SQL (no markdown fences) computing "
-        "top 5 categories by revenue from `bigquery-public-data.thelook_ecommerce.order_items` "
-        "AS oi (product_id, sale_price, status) joined to "
-        "`bigquery-public-data.thelook_ecommerce.products` AS p (id, category) ON oi.product_id = p.id."
-    ),
-    output_key="current_sql",
-)
-
-sql_refiner = LlmAgent(
-    name="sql_refiner",
-    model=MODEL_ID,
-    instruction=(
-        "ROLE:SQL_REFINER Rewrite this SQL to satisfy the dry-run critic feedback. "
-        "Output ONLY raw BigQuery Standard SQL.\nCurrent SQL: {current_sql}\nFeedback: {critic_feedback}"
-    ),
-    output_key="current_sql",
-)
+@node(parallel_worker=True, max_parallel_workers=2)
+async def analyze_category_worker(node_input: str) -> dict[str, Any]:
+    """Process one TheLook category under a strict 2-worker concurrency cap."""
+    _CONCURRENCY["active"] += 1
+    _CONCURRENCY["peak"] = max(_CONCURRENCY["peak"], _CONCURRENCY["active"])
+    await asyncio.sleep(0.02)
+    rows = _query_category_rows(node_input)
+    _CONCURRENCY["active"] -= 1
+    matched = next((r for r in rows if r.get("category") == node_input), rows[0] if rows else {})
+    return {
+        "category": node_input,
+        "rows": len(rows),
+        "revenue_usd": float(matched.get("revenue_usd", 0.0)),
+    }
 
 
-def dry_run_critic(node_input: str, ctx: Context) -> Event:
-    """Validate read-only SQL and BigQuery dry-run byte cap; route 'revise' or 'approved'."""
-    attempts = int(ctx.state.get("loop_attempts", 0)) + 1
-    sql = _strip_sql_fences(str(ctx.state.get("current_sql", node_input)))
-    is_read_only = sql.upper().startswith(("SELECT", "WITH")) and not _MUTATING_SQL_RE.search(sql)
-    est_bytes = _estimate_dry_run_bytes(sql) if is_read_only else MAX_DRY_RUN_BYTES + 1
-    passed = is_read_only and est_bytes <= MAX_DRY_RUN_BYTES
-    route = "approved" if (passed or attempts >= MAX_LOOP_ATTEMPTS) else "revise"
-    feedback = (
-        "PASS"
-        if passed
-        else f"Dry-run {est_bytes:,} B exceeds {MAX_DRY_RUN_BYTES:,} B cap; remove CROSS JOIN and add JOIN + LIMIT."
-    )
-    return Event(
-        output=f"attempt={attempts};route={route};bytes={est_bytes}",
-        route=route,
-        state={
-            "current_sql": sql,
-            "loop_attempts": attempts,
-            "estimated_bytes": est_bytes,
-            "critic_feedback": feedback,
-        },
-    )
-
-
-def publish_approved_sql(node_input: str, ctx: Context) -> Event:
-    """Emit the approved BigQuery Standard SQL and final dry-run byte summary."""
-    sql = str(ctx.state.get("current_sql", node_input))
-    attempts = int(ctx.state.get("loop_attempts", 1))
-    est_bytes = int(ctx.state.get("estimated_bytes", 0))
-    summary = f"SQL approved after {attempts} attempt(s) ({est_bytes:,} B dry-run):\n{sql}"
+@node(rerun_on_resume=True)
+async def dispatch_category_fanout(node_input: str, ctx: Context) -> Event:
+    """Dynamically fan out a runtime category list via ctx.run_node with bounded workers."""
+    categories = list(DEFAULT_CATEGORIES)
+    results = await ctx.run_node(analyze_category_worker, node_input=categories)
+    peak = int(_CONCURRENCY["peak"])
+    lines = [
+        f"- {item['category']}: ${float(item['revenue_usd']):,.2f} ({item['rows']} rows)"
+        for item in results
+    ]
+    summary = f"Dynamic fan-out processed {len(results)} categories (peak={peak}):\n" + "\n".join(lines)
     return Event(
         content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
         output=summary,
-        state={"approved_sql": sql},
+        state={"category_results": results, "peak_parallel_workers": peak},
     )
 
 
 root_agent = Workflow(
-    name="thelook_sql_refinement_loop",
-    description="Cyclic BigQuery SQL draft -> dry-run critic -> refiner self-correction workflow.",
-    edges=[
-        ("START", sql_drafter, dry_run_critic),
-        (dry_run_critic, {"revise": sql_refiner, "approved": publish_approved_sql}),
-        (sql_refiner, dry_run_critic),
-    ],
+    name="thelook_dynamic_worker_workflow",
+    description="Dynamic runtime category fan-out via ctx.run_node and bounded parallel workers.",
+    edges=[("START", dispatch_category_fanout)],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Bounded Parallel Worker (`agent.py`):** Decorating `analyze_category_worker` with `@node(parallel_worker=True, max_parallel_workers=2)` turns a single-item function into a bounded list-mapping node. Measuring active workers around `await asyncio.sleep(0.02)` lets tests prove `peak <= 2`.

```python
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow, node


@node(parallel_worker=True, max_parallel_workers=2)
async def analyze_category_worker(node_input: str) -> dict[str, Any]:
    _CONCURRENCY["active"] += 1
    _CONCURRENCY["peak"] = max(_CONCURRENCY["peak"], _CONCURRENCY["active"])
    await asyncio.sleep(0.02)
    rows = _query_category_rows(node_input)
    _CONCURRENCY["active"] -= 1
    matched = next((r for r in rows if r.get("category") == node_input), rows[0] if rows else {})
    return {
        "category": node_input,
        "rows": len(rows),
        "revenue_usd": float(matched.get("revenue_usd", 0.0)),
    }
```

2. **Mandatory `@node(rerun_on_resume=True)` Parent (`agent.py`):** ADK `2.15` requires any node invoking `await ctx.run_node(...)` to enable `rerun_on_resume=True` so interrupted dynamic sub-graphs can replay deterministically upon resume.

```python
@node(rerun_on_resume=True)
async def dispatch_category_fanout(node_input: str, ctx: Context) -> Event:
    categories = list(DEFAULT_CATEGORIES)
    results = await ctx.run_node(analyze_category_worker, node_input=categories)
    peak = int(_CONCURRENCY["peak"])
    lines = [
        f"- {item['category']}: ${float(item['revenue_usd']):,.2f} ({item['rows']} rows)"
        for item in results
    ]
    summary = f"Dynamic fan-out processed {len(results)} categories (peak={peak}):\n" + "\n".join(lines)
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
        output=summary,
        state={"category_results": results, "peak_parallel_workers": peak},
    )
```

3. **Always `await ctx.run_node(...)` Directly:** Never spawn `asyncio.create_task(ctx.run_node(...))`—ADK's dynamic scheduler tracks sub-branches and cancellation tokens on the direct awaited call.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) verifies two built-in ADK `2.15` safety guards:

1. **Missing `rerun_on_resume=True`:** Calling `await ctx.run_node(...)` from a `@node(rerun_on_resume=False)` parent immediately raises `ValueError` inside ADK's dynamic node scheduler.
2. **Orphan `max_parallel_workers`:** Setting `@node(max_parallel_workers=2)` without `parallel_worker=True` raises `WorkflowConfigurationError` at decoration time.

## Cost and Cleanup

- **LLM guardrail:** This lesson uses `0` LLM calls (pure deterministic Python + BigQuery nodes) while still keeping `RunConfig(max_llm_calls=12)` active in `demo.py`.
- **BigQuery guardrail:** Each worker query caps `maximum_bytes_billed=100_000_000` (100 MB). Measured live cost is \$0.00–\$0.01; offline CI mode costs \$0.00.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_six_item_worker_workflow` using `@node(parallel_worker=True, max_parallel_workers=3)` over 6 categories dispatched from a `@node(rerun_on_resume=True)` parent. Confirm `1 <= peak <= 3` and exact order preservation against `solution.py`:

```bash
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/exercise.py
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l01_5_loops_and_self_correction`](../../m01_workflow_graphs/l01_5_loops_and_self_correction/README.md) (cyclic workflow control flow).
- **Next lesson:** [`l02_2_retries_timeouts_and_errors`](../l02_2_retries_timeouts_and_errors/README.md) (`RetryConfig`, `NodeTimeoutError`, error routes, and `ReflectAndRetryToolPlugin`).
- **Companion Reference Hubs:** [Module 02 Overview](../README.md) | [Lecture 02](../../lectures/02_dynamic_resilient_and_human_interruptible_graphs.md) | [Architecture 02](../../architectures/02_dynamic_resilient_and_resumable_graph_topology.md) | [Cheatsheet 01](../../cheatsheets/01_workflow_edges_routes_and_node_types.md).

## Official Documentation

- [ADK Dynamic Workflow Nodes](https://adk.dev/graphs/dynamic/)
- [ADK Graphs Overview](https://adk.dev/graphs/)
- [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)

## Go Deeper

- [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)
- [See Also: ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
