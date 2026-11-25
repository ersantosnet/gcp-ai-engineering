# Lesson l01_2: Workflow Data Passing and State Channels

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

When multi-step analytics pipelines pass everything by concatenating raw text into one giant prompt, downstream formatters break on phrasing drift and cannot inspect structured metadata like region or lookback window deterministically. In the **TheLook analyst Stage 2** pipeline, mixing untyped prompt payloads with hidden global variables makes workflow nodes brittle and difficult to unit-test.

ADK `2.15` gives you three explicit data-passing channels inside a `Workflow`: direct edge payloads (`node_input`), LLM state writing (`output_key`) paired with `{key}` prompt interpolation, and declarative `@node(parameter_binding="state")` injection. Knowing which channel fits each node eliminates string parsing bugs and keeps every node contract typed and inspectable.

## Learning Objectives

1. Contrast ADK `2.15`'s three workflow data-passing channels (`node_input`, `output_key` + `{key}`, and `@node(parameter_binding="state")`) in a single 3-node pipeline.
2. Emit structured state deltas from Python workflow nodes via `Event(output=..., state={...})`.
3. Inject session state keys directly into Python function signatures with `@node(parameter_binding="state")` without manually indexing `ctx.state`.
4. Diagnose missing state-key errors raised by strict state binding versus optional `{key?}` instruction templates.

## 🧠 Intuition First

### Choosing the Right Data-Passing Channel

- **What it does:** Routes data between `Workflow` nodes through either transient edge outputs (`node_input`) or persistent session state (`ctx.state`), binding keys automatically into prompts or Python parameters.
- **Why you care:** Keeping structured parameters (`target_region`, `metric_window`) in session state lets both LLM instructions and downstream Python formatters read canonical values without regex-scraping model prose.
- **Knob to turn:** Use `parameter_binding="state"` (ADK's default on `@node`) when a Python node depends on named session keys, or `parameter_binding="node_input"` when it consumes only its immediate predecessor's output.
- **Python intuition:**

```python
state = {"target_region": "US", "metric_window": "7d", "kpi_draft": "Coats led revenue."}
prompt_view = f"Region={state['target_region']} Window={state['metric_window']}"
bound_brief = f"[{state['target_region']} | {state['metric_window']}] {state['kpi_draft']}"
print(prompt_view, "->", bound_brief)
```

- **Worked example:** Comparing all three channels across the 3-node TheLook regional KPI pipeline (`gemini-3.8-flash` at \$0.75/1M input and \$3.75/1M output tokens):

| Channel | Producer -> Consumer | Scope & Persistence | Best Fit |
| :--- | :--- | :--- | :--- |
| `node_input` | `"START"` -> `normalize_request` | Single edge hop (transient) | Raw user prompt or immediate transform output |
| `output_key` + `{key}` | `normalize_request` -> `draft_region_summary` | Session state (`ctx.state`) | Injecting validated parameters into LLM prompts |
| `@node(parameter_binding="state")` | `draft_region_summary` -> `compose_region_brief` | Session state (`ctx.state`) | Typed Python formatters, validators, and audit sinks |

- **Go deeper:** Explore session state lifecycles and persistence trade-offs in [`03_memory_and_state.ipynb`](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## Architecture

```mermaid
flowchart LR
    S["START<br/>User Prompt"] -->|"node_input (Channel 1)"| N["normalize_request<br/>Writes target_region, metric_window"]
    N -->|"state + {key} template (Channel 2)"| D["draft_region_summary<br/>LlmAgent (output_key=kpi_draft)"]
    D -->|"parameter_binding=state (Channel 3)"| C["compose_region_brief<br/>Reads target_region, metric_window, kpi_draft"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_workflow_graphs/l01_1_sequential_workflow/agent.py
+++ m01_workflow_graphs/l01_2_data_passing_and_state/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l01_1: Two-stage sequential Workflow extracting TheLook KPIs and narrating a brief."""
+"""Lesson l01_2: Comparing node_input, output_key templating, and state parameter_binding."""
 
 from __future__ import annotations
@@ -9,23 +9,9 @@
 from google.adk.agents.context import Context
 from google.adk.events import Event
-from google.adk.workflow import Workflow
+from google.adk.workflow import Workflow, node
+from google.genai import types
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-MAX_BYTES_BILLED = 100_000_000
 _CLIENTS: dict[str, Any] = {}
-
-_THELOOK_TOP_CATEGORIES_SQL = """
-SELECT
-  p.category,
-  COUNT(DISTINCT oi.order_id) AS orders,
-  ROUND(SUM(oi.sale_price), 2) AS revenue_usd
-FROM `bigquery-public-data.thelook_ecommerce.order_items` AS oi
-JOIN `bigquery-public-data.thelook_ecommerce.products` AS p
-  ON oi.product_id = p.id
-WHERE oi.status = 'Complete'
-GROUP BY p.category
-ORDER BY revenue_usd DESC
-LIMIT 3
-""".strip()
 
 
@@ -38,43 +24,42 @@
 
 
-def _run_bq_query(sql: str, max_bytes: int = MAX_BYTES_BILLED) -> list[dict[str, Any]]:
-    client = _CLIENTS.get("bq")
-    if client is not None:
-        return [dict(row) for row in client.query(sql, maximum_bytes_billed=max_bytes)]
-    from google.cloud import bigquery
-
-    bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=max_bytes)
-    return [dict(row) for row in bq.query(sql, job_config=cfg).result()]
-
-
-def extract_thelook_kpis(node_input: str, ctx: Context) -> Event:
-    """Query top completed TheLook categories and store compact KPI rows in session state."""
-    rows = _run_bq_query(_THELOOK_TOP_CATEGORIES_SQL)
-    lines = [
-        f"- {r['category']}: ${float(r['revenue_usd']):,.2f} ({int(r['orders'])} orders)"
-        for r in rows
-    ]
-    summary = "Top TheLook Categories:\n" + "\n".join(lines)
+def normalize_request(node_input: str, ctx: Context) -> Event:
+    """Channel 1 (`node_input`): Parse region and window from the raw user request."""
+    upper = str(node_input).upper()
+    region = "US" if "US" in upper else ("EU" if "EU" in upper else "GLOBAL")
+    window = "7d" if "7D" in upper else "30d"
+    normalized = f"region={region};window={window}"
     return Event(
-        output=summary,
-        state={"top_categories_rows": rows, "kpi_extract": summary, "request_note": node_input},
+        output=normalized,
+        state={"target_region": region, "metric_window": window},
     )
 
 
-narrate_kpi_brief = LlmAgent(
-    name="narrate_kpi_brief",
+draft_region_summary = LlmAgent(
+    name="draft_region_summary",
     model=MODEL_ID,
-    description="Writes a concise executive KPI briefing from extracted TheLook revenue rows.",
+    description="Channel 2 (output_key + {key} templating): Drafts a regional TheLook summary.",
     instruction=(
-        "ROLE:KPI_NARRATOR Summarize the BigQuery revenue extract below into 3 concise executive "
-        "bullets highlighting top categories and revenue:\n{kpi_extract}"
+        "ROLE:REGION_DRAFTER Draft a 2-sentence TheLook KPI summary for region "
+        "{target_region} over window {metric_window}, highlighting Outerwear & Coats."
     ),
-    output_key="kpi_brief",
+    output_key="kpi_draft",
 )
 
+
+@node(parameter_binding="state")
+def compose_region_brief(target_region: str, metric_window: str, kpi_draft: str) -> Event:
+    """Channel 3 (`@node(parameter_binding='state')`): Bind arguments directly from ctx.state."""
+    brief = f"[{target_region} | {metric_window}] {kpi_draft}"
+    return Event(
+        content=types.Content(role="model", parts=[types.Part.from_text(text=brief)]),
+        output=brief,
+        state={"final_brief": brief},
+    )
+
+
 root_agent = Workflow(
-    name="thelook_sequential_kpi_workflow",
-    description="Two-stage sequential BigQuery KPI extract and executive narration workflow.",
-    edges=[("START", extract_thelook_kpis, narrate_kpi_brief)],
+    name="thelook_data_passing_workflow",
+    description="Demonstrates node_input, output_key templating, and state parameter_binding.",
+    edges=[("START", normalize_request, draft_region_summary, compose_region_brief)],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Channel 1 — `node_input` & State Delta (`agent.py`):** `normalize_request` receives the user's raw string via `node_input` and persists canonical `target_region` and `metric_window` fields via `Event(state=...)`.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow, node


def normalize_request(node_input: str, ctx: Context) -> Event:
    upper = str(node_input).upper()
    region = "US" if "US" in upper else ("EU" if "EU" in upper else "GLOBAL")
    window = "7d" if "7D" in upper else "30d"
    normalized = f"region={region};window={window}"
    return Event(
        output=normalized,
        state={"target_region": region, "metric_window": window},
    )
```

2. **Channel 2 & Channel 3 (`agent.py`):** `draft_region_summary` reads `{target_region}` and `{metric_window}` and writes `output_key="kpi_draft"`. Then `@node(parameter_binding="state")` binds all three state keys straight into `compose_region_brief`.

```python
@node(parameter_binding="state")
def compose_region_brief(target_region: str, metric_window: str, kpi_draft: str) -> Event:
    brief = f"[{target_region} | {metric_window}] {kpi_draft}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=brief)]),
        output=brief,
        state={"final_brief": brief},
    )
```

3. **Terminal Python Node Content (`agent.py`):** Because `compose_region_brief` is the terminal node, populating both `content` (`types.Content`) and `output` guarantees that both `adk_lab.events.extract_final_text()` and downstream `Workflow` consumers read the formatted brief consistently.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_2_data_passing_and_state/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_2_data_passing_and_state/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) builds a single-node workflow decorated with `@node(parameter_binding="state")` whose parameter `missing_currency_code: str` has no default and is never written to `ctx.state`. Running it raises an explicit state-binding error (`KeyError` / `ValueError`), proving ADK fails fast instead of silently passing `None`. Compare that with optional `{key?}` syntax inside `LlmAgent` instructions when a field is genuinely optional.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` caps execution at `RunConfig(max_llm_calls=12)` (`1` LLM call is used for `draft_region_summary`).
- **Measured cost:** \$0.00 in `--offline` mode; \$0.01–\$0.02 in live Vertex AI mode. No BigQuery or persistent cloud resources are provisioned.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `normalize_with_currency`, `format_currency_brief`, and `build_currency_workflow` so `"currency"` (`"USD"` for US/GLOBAL, `"EUR"` for EU) propagates into `state` and binds cleanly into the terminal formatter. Verify against the reference solution:

```bash
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_2_data_passing_and_state/exercise.py
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_2_data_passing_and_state/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l01_1_sequential_workflow`](../l01_1_sequential_workflow/README.md) (2-stage sequential BigQuery extract and narration).
- **Next lesson:** [`l01_3_parallel_fan_out_and_join`](../l01_3_parallel_fan_out_and_join/README.md) (tuple fan-out, `JoinNode`, and Pydantic `output_schema`).
- **Companion Reference Hubs:** [Module 01 Overview](../README.md) | [Lecture 01](../../lectures/01_workflow_graphs_and_stateful_dag_execution.md) | [Architecture 01](../../architectures/01_workflow_graphs_and_state_flow_topology.md) | [Cheatsheet 02](../../cheatsheets/02_workflow_data_passing_and_state_matrix.md).

## Official Documentation

- [ADK Graph Data Handling](https://adk.dev/graphs/data-handling/)
- [ADK Session State](https://adk.dev/sessions/state/)
- [ADK Context Reference](https://adk.dev/context/)
- [ADK Events Model](https://adk.dev/events/)

## Go Deeper

- [Memory and Session State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Agent Loop From Scratch](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb)
- [See Also: ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
