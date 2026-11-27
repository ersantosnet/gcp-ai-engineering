# Lesson l01_5: Cyclic Loops and Self-Correction with a BigQuery Dry-Run Critic

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

LLM-generated SQL queries in the **TheLook analyst Stage 2** workflow frequently start with expensive antipatterns such as `SELECT *` or accidental `CROSS JOIN`s that blow past BigQuery scan budgets. Asking a second LLM to "review the SQL" is unreliable because models guess byte scan sizes, and forgetting `output_key="current_sql"` on a cyclic refiner agent causes the loop to re-critique Draft 1 forever until hitting its iteration limit.

ADK `2.15` turns self-correction into a deterministic, zero-cost-validation cycle inside `Workflow`: `sql_drafter` writes `output_key="current_sql"`, `dry_run_critic` runs a real BigQuery dry run (`dry_run=True`, \$0.00 billed) enforcing read-only safety and a `50_000_000`-byte cap, and `sql_refiner` writes its revised SQL back to **`output_key="current_sql"`** before looping back to `dry_run_critic`.

## Learning Objectives

1. Wire a cyclic `Workflow` graph (`(dry_run_critic, {"revise": sql_refiner, "approved": publish_approved_sql})` + `(sql_refiner, dry_run_critic)`) with an explicit `MAX_LOOP_ATTEMPTS = 3` safety cap.
2. Replace subjective LLM critics with a deterministic BigQuery dry-run validator (`dry_run=True`, \$0.00 query cost) that checks both read-only prefixes and byte scan ceilings.
3. Diagnose and fix the classic cyclic state bug where omitting `output_key="current_sql"` on `sql_refiner` leaves stale Draft 1 in `ctx.state`.
4. Contrast cyclic `Workflow` routing (`Event(route=...)`) against legacy `LoopAgent` (`EventActions(escalate=True)` is ignored inside `Workflow`).

## 🧠 Intuition First

### Deterministic Dry-Run Critics in Cyclic Graphs

- **What it does:** Routes `dry_run_critic` back to `sql_refiner` whenever BigQuery's dry-run byte estimate exceeds `MAX_DRY_RUN_BYTES`, updating `state["current_sql"]` each pass until the query passes or hits `MAX_LOOP_ATTEMPTS`.
- **Why you care:** BigQuery dry runs validate exact syntax and table bytes for \$0.00 before executing a single billed scan, catching runaway `CROSS JOIN` queries deterministically.
- **Knob to turn:** Tune `MAX_DRY_RUN_BYTES` (`50_000_000` B = 50 MB) and `MAX_LOOP_ATTEMPTS` (`3`) alongside `RunConfig(max_llm_calls=12)` to bound both SQL cost and LLM retry spend.
- **Python intuition:**

```python
cap_bytes = 50_000_000
for attempt, est_bytes in enumerate([250_000_000, 14_500_000], start=1):
    route = "approved" if est_bytes <= cap_bytes else "revise"
    print(f"attempt={attempt} est={est_bytes:,} B -> route={route}")
```

- **Worked example:** Two-pass SQL refinement on TheLook `order_items` + `products` (`gemini-3.8-flash` at \$0.75/1M input and \$3.75/1M output tokens; BigQuery dry runs cost \$0.00):

| Iteration | Node | SQL Pattern | Dry-Run Estimate | Route Emitted |
| :-: | :--- | :--- | :---: | :--- |
| 1 | `sql_drafter` -> `dry_run_critic` | `SELECT * ... CROSS JOIN products` | 250,000,000 B | `"revise"` |
| 2 | `sql_refiner` -> `dry_run_critic` | Explicit `JOIN ON product_id = id` + `LIMIT 5` | 14,500,000 B | `"approved"` |

- **Go deeper:** Review iterative agent loops and stopping criteria in [`01_agent_loop_from_scratch.ipynb`](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb).

## Architecture

```mermaid
flowchart LR
    S["START<br/>SQL Request"] --> D["sql_drafter<br/>output_key=current_sql"]
    D --> C["dry_run_critic<br/>BigQuery dry_run=True"]
    C -->|"route: revise (over 50 MB)"| R["sql_refiner<br/>output_key=current_sql"]
    R -->|"updated current_sql"| C
    C -->|"route: approved (or cap=3)"| P["publish_approved_sql<br/>Terminal Output"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_workflow_graphs/l01_4_conditional_routing/agent.py
+++ m01_workflow_graphs/l01_5_loops_and_self_correction/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l01_4: Deterministic conditional routing with Event(route=...) and DEFAULT_ROUTE."""
+"""Lesson l01_5: Cyclic SQL self-correction loop with a deterministic BigQuery dry-run critic."""
 
 from __future__ import annotations
@@ -10,15 +10,12 @@
 from google.adk.agents.context import Context
 from google.adk.events import Event
-from google.adk.workflow import DEFAULT_ROUTE, Workflow
+from google.adk.workflow import Workflow
+from google.genai import types
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-MAX_BYTES_BILLED = 100_000_000
+MAX_DRY_RUN_BYTES = 50_000_000
+MAX_LOOP_ATTEMPTS = 3
 _CLIENTS: dict[str, Any] = {}
-_PCT_RE = re.compile(r"(?<!\d)(\d{1,6})[ \t]*%")
-
-_ORDER_STATUS_SQL = (
-    "SELECT status, COUNT(*) AS order_count FROM "
-    "`bigquery-public-data.thelook_ecommerce.orders` GROUP BY status LIMIT 5"
-)
+_MUTATING_SQL_RE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE|MERGE|CREATE|ALTER)\b", re.IGNORECASE)
 
 
@@ -31,84 +28,88 @@
 
 
-def _query_order_sample_count() -> int:
+def _strip_sql_fences(raw_sql: str) -> str:
+    cleaned = re.sub(r"^```(?:sql)?\s*|```$", "", raw_sql.strip(), flags=re.IGNORECASE)
+    return cleaned.strip()
+
+
+def _estimate_dry_run_bytes(sql: str) -> int:
     client = _CLIENTS.get("bq")
     if client is not None:
-        rows = client.query(_ORDER_STATUS_SQL, maximum_bytes_billed=MAX_BYTES_BILLED)
-        return len(rows)
+        return int(client.dry_run_bytes(sql))
     from google.cloud import bigquery
 
     bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
-    return len(list(bq.query(_ORDER_STATUS_SQL, job_config=cfg).result()))
+    cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
+    return int(bq.query(sql, job_config=cfg).total_bytes_processed or 0)
 
 
-def classify_kpi_anomaly(node_input: str, ctx: Context) -> Event:
-    """Classify TheLook KPI drop severity and emit an explicit ADK 2.15 route label."""
-    text = str(node_input)
-    lowered = text.lower()
-    pct_match = _PCT_RE.search(text)
-    drop_pct = int(pct_match.group(1)) if pct_match and "drop" in lowered else 0
-    if "critical" in lowered or drop_pct >= 30:
-        severity = "critical"
-    elif "warning" in lowered or drop_pct >= 10:
-        severity = "warning"
-    else:
-        severity = "normal"  # Intentionally unmapped -> handled by DEFAULT_ROUTE
-    sample_count = _query_order_sample_count()
+sql_drafter = LlmAgent(
+    name="sql_drafter",
+    model=MODEL_ID,
+    instruction=(
+        "ROLE:SQL_DRAFTER Output ONLY raw BigQuery Standard SQL (no markdown fences) computing "
+        "top 5 categories by revenue from `bigquery-public-data.thelook_ecommerce.order_items` "
+        "AS oi (product_id, sale_price, status) joined to "
+        "`bigquery-public-data.thelook_ecommerce.products` AS p (id, category) ON oi.product_id = p.id."
+    ),
+    output_key="current_sql",
+)
+
+sql_refiner = LlmAgent(
+    name="sql_refiner",
+    model=MODEL_ID,
+    instruction=(
+        "ROLE:SQL_REFINER Rewrite this SQL to satisfy the dry-run critic feedback. "
+        "Output ONLY raw BigQuery Standard SQL.\nCurrent SQL: {current_sql}\nFeedback: {critic_feedback}"
+    ),
+    output_key="current_sql",
+)
+
+
+def dry_run_critic(node_input: str, ctx: Context) -> Event:
+    """Validate read-only SQL and BigQuery dry-run byte cap; route 'revise' or 'approved'."""
+    attempts = int(ctx.state.get("loop_attempts", 0)) + 1
+    sql = _strip_sql_fences(str(ctx.state.get("current_sql", node_input)))
+    is_read_only = sql.upper().startswith(("SELECT", "WITH")) and not _MUTATING_SQL_RE.search(sql)
+    est_bytes = _estimate_dry_run_bytes(sql) if is_read_only else MAX_DRY_RUN_BYTES + 1
+    passed = is_read_only and est_bytes <= MAX_DRY_RUN_BYTES
+    route = "approved" if (passed or attempts >= MAX_LOOP_ATTEMPTS) else "revise"
+    feedback = (
+        "PASS"
+        if passed
+        else f"Dry-run {est_bytes:,} B exceeds {MAX_DRY_RUN_BYTES:,} B cap; remove CROSS JOIN and add JOIN + LIMIT."
+    )
     return Event(
-        output=f"severity={severity};drop_pct={drop_pct};sample_rows={sample_count}",
-        route=severity,
+        output=f"attempt={attempts};route={route};bytes={est_bytes}",
+        route=route,
         state={
-            "anomaly_severity": severity,
-            "drop_pct": drop_pct,
-            "order_sample_count": sample_count,
-            "raw_alert": text,
+            "current_sql": sql,
+            "loop_attempts": attempts,
+            "estimated_bytes": est_bytes,
+            "critic_feedback": feedback,
         },
     )
 
 
-critical_pager_agent = LlmAgent(
-    name="critical_pager_agent",
-    model=MODEL_ID,
-    instruction=(
-        "ROLE:CRIT_PAGER Write an urgent CRITICAL incident escalation for TheLook:\n"
-        "Alert: {raw_alert} (severity={anomaly_severity})."
-    ),
-    output_key="triage_response",
-)
+def publish_approved_sql(node_input: str, ctx: Context) -> Event:
+    """Emit the approved BigQuery Standard SQL and final dry-run byte summary."""
+    sql = str(ctx.state.get("current_sql", node_input))
+    attempts = int(ctx.state.get("loop_attempts", 1))
+    est_bytes = int(ctx.state.get("estimated_bytes", 0))
+    summary = f"SQL approved after {attempts} attempt(s) ({est_bytes:,} B dry-run):\n{sql}"
+    return Event(
+        content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
+        output=summary,
+        state={"approved_sql": sql},
+    )
 
-warning_digest_agent = LlmAgent(
-    name="warning_digest_agent",
-    model=MODEL_ID,
-    instruction=(
-        "ROLE:WARN_DIGEST Write a concise WARNING digest entry for TheLook:\n"
-        "Alert: {raw_alert} (severity={anomaly_severity})."
-    ),
-    output_key="triage_response",
-)
-
-steady_state_agent = LlmAgent(
-    name="steady_state_agent",
-    model=MODEL_ID,
-    instruction=(
-        "ROLE:STEADY_STATE Confirm steady-state TheLook KPI health for:\n"
-        "Alert: {raw_alert} (severity={anomaly_severity})."
-    ),
-    output_key="triage_response",
-)
 
 root_agent = Workflow(
-    name="thelook_anomaly_routing_workflow",
-    description="Routes TheLook KPI anomalies across critical, warning, and DEFAULT_ROUTE branches.",
+    name="thelook_sql_refinement_loop",
+    description="Cyclic BigQuery SQL draft -> dry-run critic -> refiner self-correction workflow.",
     edges=[
-        ("START", classify_kpi_anomaly),
-        (
-            classify_kpi_anomaly,
-            {
-                "critical": critical_pager_agent,
-                "warning": warning_digest_agent,
-                DEFAULT_ROUTE: steady_state_agent,
-            },
-        ),
+        ("START", sql_drafter, dry_run_critic),
+        (dry_run_critic, {"revise": sql_refiner, "approved": publish_approved_sql}),
+        (sql_refiner, dry_run_critic),
     ],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Both Drafter and Refiner Must Write `output_key="current_sql"` (`agent.py`):** This fixes the legacy `loop_agent_01_workflow` bug where the refiner omitted `output_key` and never overwrote the broken initial draft.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow

sql_refiner = LlmAgent(
    name="sql_refiner",
    model=MODEL_ID,
    instruction=(
        "ROLE:SQL_REFINER Rewrite this SQL to satisfy the dry-run critic feedback. "
        "Output ONLY raw BigQuery Standard SQL.\nCurrent SQL: {current_sql}\nFeedback: {critic_feedback}"
    ),
    output_key="current_sql",
)
```

2. **Deterministic Dry-Run Critic & Cyclic Edges (`agent.py`):** `dry_run_critic` reads `ctx.state["current_sql"]`, estimates scan size via BigQuery `dry_run=True`, enforces `MAX_LOOP_ATTEMPTS = 3`, and emits `route="revise"` or `route="approved"`.

```python
root_agent = Workflow(
    name="thelook_sql_refinement_loop",
    description="Cyclic BigQuery SQL draft -> dry-run critic -> refiner self-correction workflow.",
    edges=[
        ("START", sql_drafter, dry_run_critic),
        (dry_run_critic, {"revise": sql_refiner, "approved": publish_approved_sql}),
        (sql_refiner, dry_run_critic),
    ],
)
```

3. **Route Trajectory Verification (`demo.py`):** `run_cyclic_workflow` inspects every `ev.actions.route` in sequence and asserts the offline trajectory equals `["revise", "approved"]` with `loop_attempts == 2`.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_5_loops_and_self_correction/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_5_loops_and_self_correction/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) builds an identical cyclic workflow where `broken_sql_refiner` intentionally omits `output_key="current_sql"`. Even though the refiner outputs clean SQL, `ctx.state["current_sql"]` stays frozen on Draft 1's `CROSS JOIN`, forcing `dry_run_critic` to burn all `3` iterations (`loop_attempts == 3`) before exiting at the safety cap.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` paired with `MAX_LOOP_ATTEMPTS = 3` (`2` LLM calls in the 2-pass offline script).
- **BigQuery guardrail:** `dry_run=True` with `use_query_cache=False` bills \$0.00 in BigQuery regardless of estimated bytes. Measured live LLM cost is \$0.01–\$0.03; offline CI costs \$0.00.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_tight_budget_loop(max_bytes=20_000_000)` to enforce a stricter 20 MB dry-run cap and verify the 2-pass `revise -> approved` transition against `solution.py`:

```bash
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_5_loops_and_self_correction/exercise.py
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_5_loops_and_self_correction/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l01_4_conditional_routing`](../l01_4_conditional_routing/README.md) (`Event(route=...)` and `RoutingMap`).
- **Next lesson:** [`l02_1_dynamic_nodes_and_parallel_workers`](../../m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers/README.md) (runtime `ctx.run_node` fan-out with bounded `@node(parallel_worker=True, max_parallel_workers=2)`).
- **Companion Reference Hubs:** [Module 01 Overview](../README.md) | [Lecture 01](../../lectures/01_workflow_graphs_and_stateful_dag_execution.md) | [Architecture 01](../../architectures/01_workflow_graphs_and_state_flow_topology.md) | [Cheatsheet 01](../../cheatsheets/01_workflow_edges_routes_and_node_types.md).

## Official Documentation

- [ADK Graph Routes](https://adk.dev/graphs/routes/)
- [ADK Graphs Overview](https://adk.dev/graphs/)
- [Loop Workflow Agents Migration Reference](https://adk.dev/agents/workflow-agents/loop-agents/)
- [BigQuery Cost Optimization Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)

## Go Deeper

- [Agent Loop From Scratch](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb)
- [Memory and Session State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [See Also: ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
