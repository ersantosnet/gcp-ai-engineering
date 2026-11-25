# Lesson l01_3: Parallel Fan-Out and `JoinNode` Synchronization

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.02–\$0.04 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Running three independent TheLook analytics queries—completed revenue, return rates, and user acquisition channels—sequentially multiplies end-to-end latency by `3x` even though none of the slices depend on each other. Worse, naive fan-out without a synchronization barrier lets the synthesis LLM execute before slower branches finish, producing partial executive reports.

ADK `2.15` solves static fan-out cleanly inside `Workflow` using **tuple fan-out syntax** `("START", (revenue_branch, returns_branch, channel_branch), join_kpi_branches, synthesize_kpi_report)` coupled with `JoinNode` and `max_concurrency=3`. Assigning a Pydantic `output_schema` (`BranchKpiMetric`) to every LLM predecessor ensures reliable JSON rehydration when joins are backed by persistent session storage.

## Learning Objectives

1. Wire static concurrent branches using ADK `2.15` tuple fan-out syntax `(branch_a, branch_b, branch_c)` and bound parallelism with `Workflow(max_concurrency=3)`.
2. Synchronize concurrent predecessors using `JoinNode` and inspect its `{predecessor_name: latest_output}` barrier payload.
3. Combine function tools (`tools=[query_thelook_slice]`) with Pydantic `output_schema=BranchKpiMetric` on parallel LLM predecessors for structured join rehydration.
4. Write deterministic parallel offline tests using `turns_by_agent` keyed on unique role tags rather than brittle sequential turn indices.

## 🧠 Intuition First

### Tuple Fan-Out and Barrier Joins

- **What it does:** Schedules every node inside a tuple `(a, b, c)` concurrently up to `max_concurrency`, holds execution at `JoinNode` until all incoming edges report, and passes the merged dict downstream.
- **Why you care:** Wall-clock latency drops from the sum of branch runtimes to the slowest single branch plus synthesis, while `JoinNode` guarantees complete inputs before synthesis starts.
- **Knob to turn:** Set `max_concurrency` on `Workflow` to stay inside Vertex AI RPM quotas and BigQuery slot concurrency limits, and attach `output_schema` to LLM predecessors feeding persistent joins.
- **Python intuition:**

```python
branch_latencies_s = {"revenue": 1.4, "returns": 1.1, "channels": 1.2}
seq_s = sum(branch_latencies_s.values()) + 0.8
par_s = max(branch_latencies_s.values()) + 0.8
print(f"sequential={seq_s:.1f}s vs parallel={par_s:.1f}s ({seq_s / par_s:.2f}x faster)")
```

- **Worked example:** Comparing sequential vs. 3-branch tuple fan-out for the TheLook morning briefing (`gemini-3.8-flash` at \$0.75/1M input and \$3.75/1M output tokens):

| Execution Mode | Branch Wall Time | Synthesis Wait | Total Latency | Token Cost / Run |
| :--- | :---: | :---: | :---: | :---: |
| Sequential 3 branches + synth | 3.7 s | 0.8 s | 4.5 s | \$0.008–\$0.014 |
| Tuple fan-out (`max_concurrency=3`) + `JoinNode` | 1.4 s | 0.8 s | 2.2 s | \$0.008–\$0.014 |

- **Go deeper:** Review multi-agent coordination trade-offs in [`04_multi_agent_patterns.ipynb`](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb).

## Architecture

```mermaid
flowchart LR
    S["START<br/>Briefing Request"] --> R["revenue_branch<br/>BigQuery order_items + products"]
    S --> T["returns_branch<br/>BigQuery orders"]
    S --> C["channel_branch<br/>BigQuery users"]
    R -->|"BranchKpiMetric"| J["join_kpi_branches<br/>JoinNode Barrier"]
    T -->|"BranchKpiMetric"| J
    C -->|"BranchKpiMetric"| J
    J -->|"3-key joined dict"| Y["synthesize_kpi_report<br/>Executive Synthesis LlmAgent"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_workflow_graphs/l01_2_data_passing_and_state/agent.py
+++ m01_workflow_graphs/l01_3_parallel_fan_out_and_join/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l01_2: Comparing node_input, output_key templating, and state parameter_binding."""
+"""Lesson l01_3: Static tuple fan-out, JoinNode barrier, and output_schema predecessors."""
 
 from __future__ import annotations
@@ -7,11 +7,35 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.context import Context
-from google.adk.events import Event
-from google.adk.workflow import Workflow, node
-from google.genai import types
+from google.adk.workflow import JoinNode, Workflow
+from pydantic import BaseModel
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+MAX_BYTES_BILLED = 100_000_000
 _CLIENTS: dict[str, Any] = {}
+
+_SLICE_SQL: dict[str, str] = {
+    "revenue": (
+        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
+        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
+        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
+        "WHERE oi.status = 'Complete' GROUP BY p.category ORDER BY revenue_usd DESC LIMIT 3"
+    ),
+    "returns": (
+        "SELECT status, COUNT(*) AS order_count FROM "
+        "`bigquery-public-data.thelook_ecommerce.orders` GROUP BY status LIMIT 5"
+    ),
+    "channels": (
+        "SELECT traffic_source, COUNT(*) AS users FROM "
+        "`bigquery-public-data.thelook_ecommerce.users` GROUP BY traffic_source LIMIT 5"
+    ),
+}
+
+
+class BranchKpiMetric(BaseModel):
+    """Structured KPI contract required for persistent JoinNode rehydration."""
+
+    slice_name: str
+    headline_metric: str
+    status: str
 
 
@@ -24,42 +48,71 @@
 
 
-def normalize_request(node_input: str, ctx: Context) -> Event:
-    """Channel 1 (`node_input`): Parse region and window from the raw user request."""
-    upper = str(node_input).upper()
-    region = "US" if "US" in upper else ("EU" if "EU" in upper else "GLOBAL")
-    window = "7d" if "7D" in upper else "30d"
-    normalized = f"region={region};window={window}"
-    return Event(
-        output=normalized,
-        state={"target_region": region, "metric_window": window},
-    )
+def query_thelook_slice(slice_name: str) -> dict[str, Any]:
+    """Query a read-only TheLook BigQuery KPI slice (`revenue`, `returns`, or `channels`)."""
+    sql = _SLICE_SQL.get(slice_name, _SLICE_SQL["revenue"])
+    client = _CLIENTS.get("bq")
+    if client is not None:
+        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
+    else:
+        from google.cloud import bigquery
+
+        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
+        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
+    return {"slice_name": slice_name, "rows": rows[:3]}
 
 
-draft_region_summary = LlmAgent(
-    name="draft_region_summary",
+revenue_branch = LlmAgent(
+    name="revenue_branch",
     model=MODEL_ID,
-    description="Channel 2 (output_key + {key} templating): Drafts a regional TheLook summary.",
-    instruction=(
-        "ROLE:REGION_DRAFTER Draft a 2-sentence TheLook KPI summary for region "
-        "{target_region} over window {metric_window}, highlighting Outerwear & Coats."
-    ),
-    output_key="kpi_draft",
+    instruction="ROLE:REV_BRANCH Call query_thelook_slice('revenue') and return BranchKpiMetric JSON.",
+    tools=[query_thelook_slice],
+    output_schema=BranchKpiMetric,
+    output_key="revenue_metric",
 )
 
+returns_branch = LlmAgent(
+    name="returns_branch",
+    model=MODEL_ID,
+    instruction="ROLE:RET_BRANCH Call query_thelook_slice('returns') and return BranchKpiMetric JSON.",
+    tools=[query_thelook_slice],
+    output_schema=BranchKpiMetric,
+    output_key="returns_metric",
+)
 
-@node(parameter_binding="state")
-def compose_region_brief(target_region: str, metric_window: str, kpi_draft: str) -> Event:
-    """Channel 3 (`@node(parameter_binding='state')`): Bind arguments directly from ctx.state."""
-    brief = f"[{target_region} | {metric_window}] {kpi_draft}"
-    return Event(
-        content=types.Content(role="model", parts=[types.Part.from_text(text=brief)]),
-        output=brief,
-        state={"final_brief": brief},
-    )
+channel_branch = LlmAgent(
+    name="channel_branch",
+    model=MODEL_ID,
+    instruction="ROLE:CHAN_BRANCH Call query_thelook_slice('channels') and return BranchKpiMetric JSON.",
+    tools=[query_thelook_slice],
+    output_schema=BranchKpiMetric,
+    output_key="channel_metric",
+)
 
+join_kpi_branches = JoinNode(
+    name="join_kpi_branches",
+    description="Barrier collecting all 3 structured branch KPI dicts.",
+)
+
+synthesize_kpi_report = LlmAgent(
+    name="synthesize_kpi_report",
+    model=MODEL_ID,
+    instruction=(
+        "ROLE:KPI_SYNTH Synthesize the 3 joined TheLook KPIs into a 3-line executive report:\n"
+        "- Revenue: {revenue_metric}\n- Returns: {returns_metric}\n- Channels: {channel_metric}"
+    ),
+)
 
 root_agent = Workflow(
-    name="thelook_data_passing_workflow",
-    description="Demonstrates node_input, output_key templating, and state parameter_binding.",
-    edges=[("START", normalize_request, draft_region_summary, compose_region_brief)],
+    name="thelook_parallel_kpi_workflow",
+    description="Parallel 3-branch TheLook KPI fan-out synchronized through JoinNode.",
+    max_concurrency=3,
+    edges=[
+        (
+            "START",
+            (revenue_branch, returns_branch, channel_branch),
+            join_kpi_branches,
+            synthesize_kpi_report,
+        )
+    ],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Structured Predecessor Schema & Shared Tool (`agent.py`):** All three branches share one read-only BigQuery slice tool (`query_thelook_slice`) capped at `MAX_BYTES_BILLED = 100_000_000` and return `BranchKpiMetric` so persistent joins rehydrate JSON cleanly.

```python
from google.adk.agents import LlmAgent
from google.adk.workflow import JoinNode, Workflow
from pydantic import BaseModel


class BranchKpiMetric(BaseModel):
    slice_name: str
    headline_metric: str
    status: str
```

2. **Tuple Fan-Out + `JoinNode` Wiring (`agent.py`):** Notice the inner parentheses `(revenue_branch, returns_branch, channel_branch)`—a tuple signals parallel fan-out in ADK `2.15`, followed immediately by `join_kpi_branches` and `synthesize_kpi_report`.

```python
join_kpi_branches = JoinNode(
    name="join_kpi_branches",
    description="Barrier collecting all 3 structured branch KPI dicts.",
)

root_agent = Workflow(
    name="thelook_parallel_kpi_workflow",
    description="Parallel 3-branch TheLook KPI fan-out synchronized through JoinNode.",
    max_concurrency=3,
    edges=[
        (
            "START",
            (revenue_branch, returns_branch, channel_branch),
            join_kpi_branches,
            synthesize_kpi_report,
        )
    ],
)
```

3. **Deterministic Parallel Testing (`offline_script.json` & `demo.py`):** Because concurrent branches complete in arbitrary scheduling order, `offline_script.json` uses `turns_by_agent` keyed on `ROLE:REV_BRANCH`, `ROLE:RET_BRANCH`, `ROLE:CHAN_BRANCH`, and `ROLE:KPI_SYNTH`, while `demo.py` asserts `JoinNode` emits a dict containing all three branch keys.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_3_parallel_fan_out_and_join/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_3_parallel_fan_out_and_join/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) reproduces a common legacy syntax bug: passing a Python `list` `[revenue_branch, returns_branch]` instead of a `tuple` `(revenue_branch, returns_branch)` inside `Workflow(edges=[...])`. ADK `2.15`'s graph parser rejects list fan-out with a configuration error because `ChainElement` exclusively recognizes tuples for parallel fan-out.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` sets `RunConfig(max_llm_calls=12)` (this lesson consumes `7` LLM turns across 3 tool-calling branches plus 1 synthesis turn).
- **BigQuery guardrail:** Each `query_thelook_slice` call enforces `maximum_bytes_billed=100_000_000` (100 MB). Measured live cost is \$0.02–\$0.04; offline CI mode costs \$0.00.
- **Cleanup check:** No mutable cloud resources are created; confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_two_branch_join_workflow` using two `LlmAgent` branches with `output_schema=TwoBranchMetric`, tuple fan-out, and `JoinNode(name="join_two_branches")`. Test your work and compare with `solution.py`:

```bash
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_3_parallel_fan_out_and_join/exercise.py
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_3_parallel_fan_out_and_join/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l01_2_data_passing_and_state`](../l01_2_data_passing_and_state/README.md) (state keys and templating).
- **Next lesson:** [`l01_4_conditional_routing`](../l01_4_conditional_routing/README.md) (deterministic `Event(route=...)`, `RoutingMap`, and `DEFAULT_ROUTE`).
- **Companion Reference Hubs:** [Module 01 Overview](../README.md) | [Lecture 01](../../lectures/01_workflow_graphs_and_stateful_dag_execution.md) | [Architecture 01](../../architectures/01_workflow_graphs_and_state_flow_topology.md) | [Cheatsheet 01](../../cheatsheets/01_workflow_edges_routes_and_node_types.md).

## Official Documentation

- [ADK Graphs Overview](https://adk.dev/graphs/)
- [ADK Graph Data Handling](https://adk.dev/graphs/data-handling/)
- [ADK Workflow Patterns](https://adk.dev/workflows/patterns/)
- [Parallel Workflow Agents Migration Reference](https://adk.dev/agents/workflow-agents/parallel-agents/)

## Go Deeper

- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [Memory and Session State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [See Also: ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
