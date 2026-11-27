# Lesson l01_4: Conditional Routing and `DEFAULT_ROUTE`

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Alert triage pipelines in the **TheLook analyst Stage 2** workflow cannot rely on probabilistic LLM routing when a 42% revenue drop must page on-call engineering while a 2% daily variance belongs in a routine log. Worse, conditional graphs that omit a default fallback edge silently drop unexpected classification labels in production.

ADK `2.15` implements deterministic graph branching via `Event(route=...)` paired with a `RoutingMap` dict `{"critical": ..., "warning": ..., DEFAULT_ROUTE: ...}` inside `Workflow(edges=[...])`. Because `classify_kpi_anomaly` runs in plain Python and reads `e.actions.route`, routing decisions are auditable, zero-token, and resilient to unseen severity strings.

## Learning Objectives

1. Emit deterministic route labels from a Python workflow node using `Event(output=..., route=severity, state=...)`.
2. Wire a multi-branch `RoutingMap` dictionary with explicit branches (`"critical"`, `"warning"`) and a `DEFAULT_ROUTE` catch-all fallback.
3. Read emitted route labels from `event.actions.route` (understanding why `Event` has no top-level `.route` attribute).
4. Explain ADK `2.15` graph validation rules that prohibit 3-tuple predicate edges and prohibit mixing `DEFAULT_ROUTE` into a multi-route list.

## 🧠 Intuition First

### Deterministic `RoutingMap` vs. LLM Routing

- **What it does:** Evaluates a deterministic Python classifier once, attaches the chosen label to `event.actions.route`, and activates only the matching outgoing edge—or `DEFAULT_ROUTE` when no explicit key matches.
- **Why you care:** Zero LLM tokens are spent on threshold triage, unmapped route values never crash the graph, and only one downstream specialist executes per run.
- **Knob to turn:** Adjust threshold cutoffs (`drop_pct >= 30` for `"critical"`, `>= 10` for `"warning"`) in `classify_kpi_anomaly` and always include `DEFAULT_ROUTE` for safe degradation.
- **Python intuition:**

```python
routing_map = {"critical": "pager", "warning": "digest", "__DEFAULT__": "steady"}
for label in ("critical", "warning", "normal"):
    target = routing_map.get(label, routing_map["__DEFAULT__"])
    print(f"{label} -> {target}")
```

- **Worked example:** Comparing threshold routing across three TheLook alert tiers (`gemini-3.8-flash` at \$0.75/1M input and \$3.75/1M output tokens):

| Alert Input | Emitted `event.actions.route` | Edge Matched | Target Node | LLM Calls |
| :--- | :--- | :--- | :--- | :---: |
| `"CRITICAL: revenue dropped 42%"` | `"critical"` | Explicit key | `critical_pager_agent` | 1 |
| `"WARNING: revenue dropped 15%"` | `"warning"` | Explicit key | `warning_digest_agent` | 1 |
| `"Routine check: revenue +2%"` | `"normal"` | `DEFAULT_ROUTE` | `steady_state_agent` | 1 |

- **Go deeper:** Compare deterministic graph routing with agent handoffs in [`04_multi_agent_patterns.ipynb`](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb).

## Architecture

```mermaid
flowchart LR
    S["START<br/>TheLook KPI Alert"] --> C["classify_kpi_anomaly<br/>Python + BigQuery Sample"]
    C -->|"route: critical"| P["critical_pager_agent<br/>On-Call Escalation"]
    C -->|"route: warning"| W["warning_digest_agent<br/>Morning Digest"]
    C -->|"DEFAULT_ROUTE (unmapped)"| ST["steady_state_agent<br/>Health Confirmation"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_workflow_graphs/l01_3_parallel_fan_out_and_join/agent.py
+++ m01_workflow_graphs/l01_4_conditional_routing/agent.py
@@ -1,41 +1,24 @@
-"""Lesson l01_3: Static tuple fan-out, JoinNode barrier, and output_schema predecessors."""
+"""Lesson l01_4: Deterministic conditional routing with Event(route=...) and DEFAULT_ROUTE."""
 
 from __future__ import annotations
 
 import os
+import re
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.workflow import JoinNode, Workflow
-from pydantic import BaseModel
+from google.adk.agents.context import Context
+from google.adk.events import Event
+from google.adk.workflow import DEFAULT_ROUTE, Workflow
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 MAX_BYTES_BILLED = 100_000_000
 _CLIENTS: dict[str, Any] = {}
+_PCT_RE = re.compile(r"(?<!\d)(\d{1,6})[ \t]*%")
 
-_SLICE_SQL: dict[str, str] = {
-    "revenue": (
-        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
-        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
-        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
-        "WHERE oi.status = 'Complete' GROUP BY p.category ORDER BY revenue_usd DESC LIMIT 3"
-    ),
-    "returns": (
-        "SELECT status, COUNT(*) AS order_count FROM "
-        "`bigquery-public-data.thelook_ecommerce.orders` GROUP BY status LIMIT 5"
-    ),
-    "channels": (
-        "SELECT traffic_source, COUNT(*) AS users FROM "
-        "`bigquery-public-data.thelook_ecommerce.users` GROUP BY traffic_source LIMIT 5"
-    ),
-}
-
-
-class BranchKpiMetric(BaseModel):
-    """Structured KPI contract required for persistent JoinNode rehydration."""
-
-    slice_name: str
-    headline_metric: str
-    status: str
+_ORDER_STATUS_SQL = (
+    "SELECT status, COUNT(*) AS order_count FROM "
+    "`bigquery-public-data.thelook_ecommerce.orders` GROUP BY status LIMIT 5"
+)
 
 
@@ -48,71 +31,84 @@
 
 
-def query_thelook_slice(slice_name: str) -> dict[str, Any]:
-    """Query a read-only TheLook BigQuery KPI slice (`revenue`, `returns`, or `channels`)."""
-    sql = _SLICE_SQL.get(slice_name, _SLICE_SQL["revenue"])
+def _query_order_sample_count() -> int:
     client = _CLIENTS.get("bq")
     if client is not None:
-        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
-    else:
-        from google.cloud import bigquery
+        rows = client.query(_ORDER_STATUS_SQL, maximum_bytes_billed=MAX_BYTES_BILLED)
+        return len(rows)
+    from google.cloud import bigquery
 
-        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
-        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
-    return {"slice_name": slice_name, "rows": rows[:3]}
+    bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
+    return len(list(bq.query(_ORDER_STATUS_SQL, job_config=cfg).result()))
 
 
-revenue_branch = LlmAgent(
-    name="revenue_branch",
+def classify_kpi_anomaly(node_input: str, ctx: Context) -> Event:
+    """Classify TheLook KPI drop severity and emit an explicit ADK 2.15 route label."""
+    text = str(node_input)
+    lowered = text.lower()
+    pct_match = _PCT_RE.search(text)
+    drop_pct = int(pct_match.group(1)) if pct_match and "drop" in lowered else 0
+    if "critical" in lowered or drop_pct >= 30:
+        severity = "critical"
+    elif "warning" in lowered or drop_pct >= 10:
+        severity = "warning"
+    else:
+        severity = "normal"  # Intentionally unmapped -> handled by DEFAULT_ROUTE
+    sample_count = _query_order_sample_count()
+    return Event(
+        output=f"severity={severity};drop_pct={drop_pct};sample_rows={sample_count}",
+        route=severity,
+        state={
+            "anomaly_severity": severity,
+            "drop_pct": drop_pct,
+            "order_sample_count": sample_count,
+            "raw_alert": text,
+        },
+    )
+
+
+critical_pager_agent = LlmAgent(
+    name="critical_pager_agent",
     model=MODEL_ID,
-    instruction="ROLE:REV_BRANCH Call query_thelook_slice('revenue') and return BranchKpiMetric JSON.",
-    tools=[query_thelook_slice],
-    output_schema=BranchKpiMetric,
-    output_key="revenue_metric",
+    instruction=(
+        "ROLE:CRIT_PAGER Write an urgent CRITICAL incident escalation for TheLook:\n"
+        "Alert: {raw_alert} (severity={anomaly_severity})."
+    ),
+    output_key="triage_response",
 )
 
-returns_branch = LlmAgent(
-    name="returns_branch",
+warning_digest_agent = LlmAgent(
+    name="warning_digest_agent",
     model=MODEL_ID,
-    instruction="ROLE:RET_BRANCH Call query_thelook_slice('returns') and return BranchKpiMetric JSON.",
-    tools=[query_thelook_slice],
-    output_schema=BranchKpiMetric,
-    output_key="returns_metric",
+    instruction=(
+        "ROLE:WARN_DIGEST Write a concise WARNING digest entry for TheLook:\n"
+        "Alert: {raw_alert} (severity={anomaly_severity})."
+    ),
+    output_key="triage_response",
 )
 
-channel_branch = LlmAgent(
-    name="channel_branch",
-    model=MODEL_ID,
-    instruction="ROLE:CHAN_BRANCH Call query_thelook_slice('channels') and return BranchKpiMetric JSON.",
-    tools=[query_thelook_slice],
-    output_schema=BranchKpiMetric,
-    output_key="channel_metric",
-)
-
-join_kpi_branches = JoinNode(
-    name="join_kpi_branches",
-    description="Barrier collecting all 3 structured branch KPI dicts.",
-)
-
-synthesize_kpi_report = LlmAgent(
-    name="synthesize_kpi_report",
+steady_state_agent = LlmAgent(
+    name="steady_state_agent",
     model=MODEL_ID,
     instruction=(
-        "ROLE:KPI_SYNTH Synthesize the 3 joined TheLook KPIs into a 3-line executive report:\n"
-        "- Revenue: {revenue_metric}\n- Returns: {returns_metric}\n- Channels: {channel_metric}"
+        "ROLE:STEADY_STATE Confirm steady-state TheLook KPI health for:\n"
+        "Alert: {raw_alert} (severity={anomaly_severity})."
     ),
+    output_key="triage_response",
 )
 
 root_agent = Workflow(
-    name="thelook_parallel_kpi_workflow",
-    description="Parallel 3-branch TheLook KPI fan-out synchronized through JoinNode.",
-    max_concurrency=3,
+    name="thelook_anomaly_routing_workflow",
+    description="Routes TheLook KPI anomalies across critical, warning, and DEFAULT_ROUTE branches.",
     edges=[
+        ("START", classify_kpi_anomaly),
         (
-            "START",
-            (revenue_branch, returns_branch, channel_branch),
-            join_kpi_branches,
-            synthesize_kpi_report,
-        )
+            classify_kpi_anomaly,
+            {
+                "critical": critical_pager_agent,
+                "warning": warning_digest_agent,
+                DEFAULT_ROUTE: steady_state_agent,
+            },
+        ),
     ],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Emitting `Event(route=...)` (`agent.py`):** `classify_kpi_anomaly` evaluates numeric drop percentages and severity tags, executes a bounded BigQuery order-status sample, and emits `route=severity` (which ADK stores at `event.actions.route`). When neither critical nor warning triggers, it emits `"normal"` so `DEFAULT_ROUTE` handles the fallback.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import DEFAULT_ROUTE, Workflow


def classify_kpi_anomaly(node_input: str, ctx: Context) -> Event:
    text = str(node_input)
    lowered = text.lower()
    pct_match = _PCT_RE.search(text)
    drop_pct = int(pct_match.group(1)) if pct_match and "drop" in lowered else 0
    if "critical" in lowered or drop_pct >= 30:
        severity = "critical"
    elif "warning" in lowered or drop_pct >= 10:
        severity = "warning"
    else:
        severity = "normal"
    sample_count = _query_order_sample_count()
    return Event(
        output=f"severity={severity};drop_pct={drop_pct};sample_rows={sample_count}",
        route=severity,
        state={
            "anomaly_severity": severity,
            "drop_pct": drop_pct,
            "order_sample_count": sample_count,
            "raw_alert": text,
        },
    )
```

2. **`RoutingMap` with `DEFAULT_ROUTE` (`agent.py`):** Instead of the broken 3-tuple `(node_a, node_b, predicate)` syntax, ADK `2.15` maps route keys directly to target nodes inside a dictionary edge.

```python
root_agent = Workflow(
    name="thelook_anomaly_routing_workflow",
    description="Routes TheLook KPI anomalies across critical, warning, and DEFAULT_ROUTE branches.",
    edges=[
        ("START", classify_kpi_anomaly),
        (
            classify_kpi_anomaly,
            {
                "critical": critical_pager_agent,
                "warning": warning_digest_agent,
                DEFAULT_ROUTE: steady_state_agent,
            },
        ),
    ],
)
```

3. **Reading `e.actions.route` (`demo.py`):** Because ADK `2.15` `Event` objects expose route metadata at `event.actions.route` (not `event.route`), `run_routed_workflow` extracts `ev.actions.route` and passes `route_taken` to `adk_lab.demo.evaluate_expectations()`.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_4_conditional_routing/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_4_conditional_routing/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) proves two routing guarantees:

1. **Fallback proof:** Feeding `"Routine daily check: revenue steady +2%"` emits unmapped `route="normal"`, which `DEFAULT_ROUTE` catches and routes cleanly to `steady_state_agent`.
2. **Graph validation proof:** Constructing `Edge(from_node=classify_kpi_anomaly, to_node=warning_digest_agent, route=[DEFAULT_ROUTE, "warning"])` raises `GraphValidationError` because `DEFAULT_ROUTE` cannot be combined with explicit route names on the same edge.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` sets `RunConfig(max_llm_calls=12)` (`1` LLM call runs per routed branch; routing itself costs \$0.00).
- **BigQuery guardrail:** `_query_order_sample_count` enforces `maximum_bytes_billed=100_000_000`. Measured live cost is \$0.01–\$0.02; offline CI mode costs \$0.00.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `route_return_rate` and `build_return_routing_workflow` with `"critical"`, `"warning"`, and `DEFAULT_ROUTE` handlers. Verify both explicit (`"warning"`) and fallback (`"info"`) routes against `solution.py`:

```bash
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_4_conditional_routing/exercise.py
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_4_conditional_routing/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l01_3_parallel_fan_out_and_join`](../l01_3_parallel_fan_out_and_join/README.md) (parallel tuple fan-out and `JoinNode`).
- **Next lesson:** [`l01_5_loops_and_self_correction`](../l01_5_loops_and_self_correction/README.md) (cyclic SQL refinement loop with a deterministic BigQuery dry-run critic).
- **Companion Reference Hubs:** [Module 01 Overview](../README.md) | [Lecture 01](../../lectures/01_workflow_graphs_and_stateful_dag_execution.md) | [Architecture 01](../../architectures/01_workflow_graphs_and_state_flow_topology.md) | [Cheatsheet 01](../../cheatsheets/01_workflow_edges_routes_and_node_types.md).

## Official Documentation

- [ADK Graph Routes](https://adk.dev/graphs/routes/)
- [ADK Graphs Overview](https://adk.dev/graphs/)
- [ADK Events Model](https://adk.dev/events/)

## Go Deeper

- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [Agent Loop From Scratch](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb)
- [See Also: ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
