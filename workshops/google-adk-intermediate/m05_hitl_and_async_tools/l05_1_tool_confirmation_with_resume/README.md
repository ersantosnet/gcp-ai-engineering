# Lesson l05_1: Human-in-the-Loop Tool Confirmation with Resume

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Analytics agents frequently mix safe, cheap lookups (a 10 MB summary query) with high-impact actions (a 250 MB cross-join scan or publishing an executive KPI report). Asking a human to confirm every low-cost query creates alert fatigue, while skipping confirmation on expensive scans risks runaway BigQuery bills. ADK `2.15.0` solves both with `FunctionTool(require_confirmation=...)`: pass a boolean (`True`) for always-gated side effects or a Python callable (`exceeds_byte_threshold`) that dynamically evaluates BigQuery dry-run bytes before deciding whether to pause.

## Learning Objectives

1. Gate unconditional side effects with `FunctionTool(func=publish_kpi_snapshot, require_confirmation=True)` and cost-sensitive queries with a dynamic callable `require_confirmation=exceeds_byte_threshold`.
2. Wrap the agent in `App(..., resumability_config=ResumabilityConfig(is_resumable=True))` so paused invocations persist cleanly between turns.
3. Inspect the real ADK 2.15 pause signal—`FunctionCall(name="adk_request_confirmation", id=...)` and `event.actions.requested_tool_confirmations` (replacing legacy's non-existent top-level `Event` confirmation attribute).
4. Resume execution on Turn 2 with `FunctionResponse(id=<confirm_call_id>, name="adk_request_confirmation", response={"confirmed": True})` and verify rejection behavior (`{"confirmed": False}`).

## 🧠 Intuition First

### Dynamic Dry-Run Gate Before Pausing

- **What it does:** Before invoking `run_cost_guarded_query(sql)`, ADK passes the exact tool arguments (`sql`) into `exceeds_byte_threshold(sql)`. If BigQuery's free dry run (`dry_run=True`, \$0.00) estimates `<= 50 MB`, the tool executes immediately. If it exceeds `50 MB`, ADK halts *before* calling the tool and emits an `adk_request_confirmation` function call for the operator.
- **Why you care:** Operators only approve genuinely expensive scans or external publishes, and the tool body never runs until `{"confirmed": True}` arrives on the resumed invocation.
- **Knob to turn:** Adjust `BYTE_CONFIRM_THRESHOLD` (default `50_000_000` bytes = 50 MB) to match your team's FinOps policy.
- **Python intuition:**

```python
# illustrative
def exceeds_byte_threshold(sql: str) -> bool:
    return estimate_query_bytes(sql) > 50_000_000
```

- **Worked example:** Comparing three tool calls inside `thelook_hitl_analyst`:

| Action | `require_confirmation` | Dry-Run Estimate | Pause Triggered? | Behavior on `confirmed=False` |
| :--- | :--- | :-: | :-: | :--- |
| `orders` status count | `exceeds_byte_threshold` | 10.49 MB | No (runs immediately) | N/A |
| `order_items CROSS JOIN products` | `exceeds_byte_threshold` | 250.00 MB | Yes (`adk_request_confirmation`) | Tool skipped; ADK returns rejection error |
| `publish_kpi_snapshot` | `True` (static) | N/A | Always | Tool skipped; 0 publish side effects |

- **Go deeper:** Review [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb).

## Architecture

```mermaid
sequenceDiagram
    participant Op as Operator
    participant App as Resumable App (l05_1)
    participant BQ as BigQuery Dry Run / Query

    Op->>App: Turn 1: Run 250 MB CROSS JOIN query
    App->>BQ: dry_run=True (0 bytes billed)
    BQ-->>App: 250,000,000 bytes > 50 MB threshold
    App-->>Op: Pause: FunctionCall(adk_request_confirmation)
    Op->>App: Turn 2: FunctionResponse(confirmed=True, invocation_id)
    App->>BQ: Execute run_cost_guarded_query (cap 500 MB)
    BQ-->>App: Top 3 rows
    App-->>Op: Approved KPI summary
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/agent.py
+++ m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/agent.py
@@ -1,133 +1,86 @@
-"""Lesson l04_5: Metadata-first before_tool_callback using Knowledge Catalog aspects."""
+"""Lesson l05_1: Dynamic and static HITL tool confirmation with two-turn resume."""
 
 from __future__ import annotations
 
 import os
-import re
-from collections.abc import Mapping
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.tools.base_tool import BaseTool
-from google.adk.tools.tool_context import ToolContext
+from google.adk.apps import App, ResumabilityConfig
+from google.adk.tools import FunctionTool
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-APPROVED_LEVELS = frozenset({"PUBLIC", "INTERNAL"})
-TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")
+BYTE_CONFIRM_THRESHOLD = 50_000_000
 _CLIENTS: dict[str, Any] = {}
+EXECUTION_LOG: list[str] = []
 
 
-def configure_clients(*, catalog_client: Any = None, bq_client: Any = None) -> None:
-    """Inject optional Knowledge Catalog and BigQuery clients for demos and tests."""
-    _CLIENTS.update(catalog_client=catalog_client, bq_client=bq_client)
+def configure_clients(*, bq_client: Any = None) -> None:
+    """Inject an optional BigQuery client for demos and unit tests."""
+    _CLIENTS["bq_client"] = bq_client
 
 
-def _clean_table_fqn(table_fqn: str) -> str | None:
-    """Strip optional outer backticks only and validate strict BigQuery table FQN syntax."""
-    cleaned = re.sub(r"^`([^`]+)`$", r"\1", table_fqn.strip())
-    return cleaned if TABLE_FQN_RE.fullmatch(cleaned) else None
+def estimate_query_bytes(sql: str) -> int:
+    """Estimate bytes scanned via BigQuery dry run (0 bytes billed)."""
+    bq = _CLIENTS.get("bq_client")
+    if bq is not None:
+        return int(bq.dry_run_bytes(sql))
+    from google.cloud import bigquery
+
+    cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
+    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+    return int(client.query(sql, job_config=cfg).total_bytes_processed or 0)
 
 
-def is_table_sensitive(aspects: Mapping[str, Any]) -> bool:
-    """Evaluate sensitivity fields across both offline fake aspects and live Dataplex aspects."""
-    return (
-        not isinstance(aspects, Mapping)
-        or any(
-            v is not True and not (isinstance(v, str) and v.strip().lower() == "true")
-            for v in (aspects.get("data_governance.allowed_for_llm"),)
-            if v is not None
-        )
-        or bool(aspects.get("data_governance.pii_present"))
-        or not any(
-            v is not None
-            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
-        )
-        or any(
-            not isinstance(v, str) or v.strip().upper() not in APPROVED_LEVELS
-            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
-            if v is not None
-        )
-        or bool(str(aspects.get("pii_columns") or "").strip())
-    )
+def exceeds_byte_threshold(sql: str) -> bool:
+    """Dynamic `require_confirmation` predicate firing when scan exceeds 50 MB."""
+    return estimate_query_bytes(sql) > BYTE_CONFIRM_THRESHOLD
 
 
-def _fetch_table_aspects(table_fqn: str) -> dict[str, Any]:
-    """Read Knowledge Catalog sensitivity aspects for `table_fqn`."""
-    cleaned = _clean_table_fqn(table_fqn)
-    if cleaned is None:
-        return {"classification": "UNKNOWN", "pii_columns": ""}
-    catalog = _CLIENTS.get("catalog_client")
-    if catalog is not None:
-        return dict(catalog.get_entry_aspects(cleaned))
-    from google.cloud import dataplex_v1
-
-    parts = cleaned.split(".")
-    project = parts[0] if len(parts) == 3 else os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
-    entry_name = (
-        f"projects/{project}/locations/{os.getenv('BQ_LOCATION', 'us').lower()}/entryGroups/@bigquery/"
-        f"entries/bigquery.googleapis.com/projects/{project}/datasets/{parts[-2]}/tables/{parts[-1]}"
-    )
-    entry = dataplex_v1.CatalogServiceClient().get_entry(
-        request=dataplex_v1.GetEntryRequest(name=entry_name, view=dataplex_v1.EntryView.ALL)
-    )
-    aspect_id = os.getenv("ASPECT_TYPE_ID", "adk-data-sensitivity")
-    return next(
-        (dict(aspect.data) for key, aspect in (entry.aspects or {}).items() if aspect_id in key),
-        {"classification": "UNKNOWN", "pii_columns": ""},
-    )
-
-
-def enforce_catalog_sensitivity(
-    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
-) -> dict[str, Any] | None:
-    """Block invalid or sensitive BigQuery tables via Knowledge Catalog before BigQuery runs."""
-    table_fqn = str(args.get("table_fqn", "")).strip()
-    cleaned = _clean_table_fqn(table_fqn)
-    if cleaned is None:
-        tool_context.state["catalog_blocked"] = True
-        return {"blocked": True, "error": f"Knowledge Catalog blocked invalid table identifier '{table_fqn}'."}
-    aspects = _fetch_table_aspects(cleaned)
-    tool_context.state["last_catalog_aspects"] = aspects
-    if is_table_sensitive(aspects):
-        tool_context.state["catalog_blocked"] = True
-        return {
-            "blocked": True,
-            "error": f"Knowledge Catalog blocked access to sensitive table '{cleaned}'.",
-            "aspects": aspects,
-        }
-    return None
-
-
-def preview_workshop_table(table_fqn: str, limit: int = 5) -> dict[str, Any]:
-    """Read a bounded preview from a non-sensitive copied TheLook table in `adk_workshop`."""
-    cleaned = _clean_table_fqn(table_fqn)
-    if cleaned is None:
-        return {"blocked": True, "error": f"Invalid table identifier '{table_fqn}'."}
-    safe_limit = max(1, min(int(limit), 10))
-    sql = f"SELECT * FROM `{cleaned}` LIMIT {safe_limit}"
+def run_cost_guarded_query(sql: str) -> dict[str, Any]:
+    """Execute a TheLook BigQuery query after passing the dry-run confirmation gate."""
+    est_bytes = estimate_query_bytes(sql)
+    EXECUTION_LOG.append(f"query:{est_bytes}")
     bq = _CLIENTS.get("bq_client")
     if bq is not None:
-        rows = bq.query(sql, maximum_bytes_billed=20_000_000)
+        rows = bq.query(sql, maximum_bytes_billed=500_000_000)
     else:
         from google.cloud import bigquery
 
-        rows = [
-            dict(r.items())
-            for r in bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-            .query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=20_000_000))
-            .result()
-        ]
-    return {"table_fqn": cleaned, "rows": rows[:safe_limit]}
+        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=500_000_000)
+        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+        rows = [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]
+    return {"status": "EXECUTED", "estimated_bytes": est_bytes, "rows": rows[:3]}
 
 
+def publish_kpi_snapshot(report_title: str) -> dict[str, Any]:
+    """Publish a daily TheLook KPI snapshot (always requires human approval)."""
+    EXECUTION_LOG.append(f"publish:{report_title}")
+    return {"status": "PUBLISHED", "report_title": report_title}
+
+
+query_tool = FunctionTool(
+    func=run_cost_guarded_query,
+    require_confirmation=exceeds_byte_threshold,
+)
+publish_tool = FunctionTool(
+    func=publish_kpi_snapshot,
+    require_confirmation=True,
+)
+
 root_agent = LlmAgent(
-    name="thelook_catalog_guard_agent",
+    name="thelook_hitl_analyst",
     model=MODEL_ID,
-    description="TheLook analyst enforcing Knowledge Catalog sensitivity before BigQuery reads.",
+    description="TheLook analyst gating expensive queries and report publishes on human approval.",
     instruction=(
-        "ROLE:CATALOG_GUARD_ANALYST Use preview_workshop_table to inspect tables in adk_workshop. "
-        "Explain clearly when Knowledge Catalog blocks a sensitive table."
+        "ROLE:HITL_ANALYST Use run_cost_guarded_query to answer BigQuery requests and "
+        "publish_kpi_snapshot when asked to publish a report. Respect operator confirmations."
     ),
-    tools=[preview_workshop_table],
-    before_tool_callback=enforce_catalog_sensitivity,
+    tools=[query_tool, publish_tool],
 )
+
+app = App(
+    name="l05_1_tool_confirmation_with_resume",
+    root_agent=root_agent,
+    resumability_config=ResumabilityConfig(is_resumable=True),
+)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

Both the dynamic cost-threshold tool (`query_tool`) and the static publish gate (`publish_tool`) attach to `root_agent` inside a resumable `App`:

```python
def exceeds_byte_threshold(sql: str) -> bool:
    """Dynamic `require_confirmation` predicate firing when scan exceeds 50 MB."""
    return estimate_query_bytes(sql) > BYTE_CONFIRM_THRESHOLD


query_tool = FunctionTool(
    func=run_cost_guarded_query,
    require_confirmation=exceeds_byte_threshold,
)
publish_tool = FunctionTool(
    func=publish_kpi_snapshot,
    require_confirmation=True,
)
```

Enabling `ResumabilityConfig(is_resumable=True)` on `App` allows `demo.py` to supply `invocation_id=paused_inv` and resume cleanly:

```python
app = App(
    name="l05_1_tool_confirmation_with_resume",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

## Run It

```bash
# Live default on Google Cloud (Vertex AI + BigQuery dry-run & guarded query)
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/demo.py

# Deterministic offline CI mode (cheap pass + 250 MB pause/approve + rejection break-it)
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) invokes `publish_kpi_snapshot`, catches the `adk_request_confirmation` pause, and sends `response={"confirmed": False}`. It then asserts that `publish_kpi_snapshot` ran **0 times** and that ADK returned an explicit rejection tool response (`"This tool call is rejected."`).

## Cost and Cleanup

- **Free dry-run estimation:** `QueryJobConfig(dry_run=True, use_query_cache=False)` estimates bytes scanned at \$0.00 before confirmation.
- **Query ceiling:** Even after human approval, `run_cost_guarded_query` enforces `maximum_bytes_billed=500_000_000` (500 MB) alongside `RunConfig(max_llm_calls=12)`.
- **Cleanup check:** Confirm zero active ledger entries:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_cost_gate_predicate(dry_run_fn, threshold_bytes=50_000_000)` and `build_confirmation_resume_content(confirm_call_id, confirmed=...)`. Verify your solution against:

```bash
uv run --directory workshops/google-adk-intermediate python m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l04_5_metadata_first_guardrails_with_knowledge_catalog`](../../m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/README.md)
- **Next lesson:** [`l05_2_long_running_bigquery_jobs`](../l05_2_long_running_bigquery_jobs/README.md)
- **Companion hubs:** [Lecture 05](../../lectures/05_hitl_confirmation_async_lro_and_event_tools.md) · [Architecture 05](../../architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md) · [Cheatsheet 04](../../cheatsheets/04_hitl_lro_resume_and_event_tools.md)

## Official Documentation

- [ADK Tool Confirmation (Human-in-the-Loop)](https://adk.dev/tools-custom/confirmation/)
- [ADK Runtime Resume](https://adk.dev/runtime/resume/)
- [BigQuery Cost Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)

## Go Deeper

- [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)
- [ADK Sub-Agent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
