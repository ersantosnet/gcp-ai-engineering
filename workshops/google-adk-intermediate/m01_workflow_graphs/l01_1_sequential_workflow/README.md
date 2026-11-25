# Lesson l01_1: Sequential Workflow Graphs

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Daily executive analytics pipelines in the **TheLook analyst Stage 2** scenario fail silently when an LLM is left to decide whether to query BigQuery before writing a summary. A single prompt might skip the SQL extract, hallucinate revenue figures, or run an unbounded scan against `bigquery-public-data.thelook_ecommerce.order_items` without a byte cap.

ADK `2.15` replaces prompt-only sequencing with declarative `Workflow` graphs (`google.adk.workflow`). By chaining a deterministic Python BigQuery extract node directly ahead of an `LlmAgent` narrator (`("START", extract_thelook_kpis, narrate_kpi_brief)`), the graph enforces exact execution order, bounds BigQuery scan cost to `100_000_000` bytes before the model runs, and persists extracted rows in session state.

## Learning Objectives

1. Build a linear multi-stage `Workflow` from `google.adk.workflow` (singular module) mixing a deterministic Python node with an `LlmAgent`.
2. Pass structured BigQuery extract outputs into downstream prompt instructions via `Event(state=...)` and `{kpi_extract}` state templating.
3. Enforce BigQuery cost ceilings (`maximum_bytes_billed=100_000_000`) and lazy client initialization so `adk web` and `NestedAgentLoader` load modules cleanly without import-time network calls.
4. Distinguish ADK `2.15` graph terminal inference (no `END` sentinel) and identifier naming rules from legacy `SequentialAgent` patterns.

## 🧠 Intuition First

### Sequential `Workflow` Chains

- **What it does:** Compiles an ordered edge tuple `("START", extract_thelook_kpis, narrate_kpi_brief)` into a directed acyclic graph where each node executes strictly after its predecessor completes.
- **Why you care:** Deterministic SQL extraction runs once with an enforced `maximum_bytes_billed` limit before any LLM token is spent, eliminating fabricated numbers and extra tool-calling round trips.
- **Knob to turn:** Split any deterministic I/O or validation step into a Python node and reserve `LlmAgent` nodes strictly for reasoning or synthesis; adjust `MAX_BYTES_BILLED` (`>= 10_485_760` B) for your table budget.
- **Python intuition:**

```python
stages = ["extract_thelook_kpis", "narrate_kpi_brief"]
llm_calls_per_run = sum(1 for s in stages if "narrate" in s)
bq_scan_cap_mb = 100_000_000 / 1_000_000
print(f"stages={len(stages)}, llm_calls={llm_calls_per_run}, scan_cap={bq_scan_cap_mb:.0f} MB")
```

- **Worked example:** Comparing a single tool-calling `LlmAgent` against a 2-stage sequential `Workflow` on TheLook daily KPI reporting (`gemini-3.8-flash` at \$0.75/1M input and \$3.75/1M output tokens):

| Architecture | LLM Calls | BigQuery Execution | Estimated Cost / Run | Failure Surface |
| :--- | :---: | :--- | :---: | :--- |
| Prompt-only `LlmAgent` + tool | 2+ | Model decides when/how to query | \$0.004–\$0.012 | Model can skip SQL or alter predicates |
| 2-stage `Workflow` (`extract -> narrate`) | 1 | Guaranteed deterministic SQL first | \$0.002–\$0.005 | Graph guarantees extract precedes summary |

- **Go deeper:** Review the foundational loop mechanics in [`01_agent_loop_from_scratch.ipynb`](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb).

## Architecture

```mermaid
flowchart LR
    S["START<br/>User KPI Request"] --> E["extract_thelook_kpis<br/>Deterministic Python + BigQuery"]
    E -->|"state: kpi_extract, top_categories_rows"| N["narrate_kpi_brief<br/>LlmAgent (output_key=kpi_brief)"]
    N --> Out["Terminal Node Output<br/>Executive 3-Bullet Briefing"]
```

Notice that `Workflow` infers terminal nodes automatically as any node with zero outgoing edges—`google.adk.workflow` intentionally has no `END` constant.

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- /dev/null
+++ m01_workflow_graphs/l01_1_sequential_workflow/agent.py
@@ -0,0 +1,80 @@
+"""Lesson l01_1: Two-stage sequential Workflow extracting TheLook KPIs and narrating a brief."""
+
+from __future__ import annotations
+
+import os
+from typing import Any
+
+from google.adk.agents import LlmAgent
+from google.adk.agents.context import Context
+from google.adk.events import Event
+from google.adk.workflow import Workflow
+
+MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+MAX_BYTES_BILLED = 100_000_000
+_CLIENTS: dict[str, Any] = {}
+
+_THELOOK_TOP_CATEGORIES_SQL = """
+SELECT
+  p.category,
+  COUNT(DISTINCT oi.order_id) AS orders,
+  ROUND(SUM(oi.sale_price), 2) AS revenue_usd
+FROM `bigquery-public-data.thelook_ecommerce.order_items` AS oi
+JOIN `bigquery-public-data.thelook_ecommerce.products` AS p
+  ON oi.product_id = p.id
+WHERE oi.status = 'Complete'
+GROUP BY p.category
+ORDER BY revenue_usd DESC
+LIMIT 3
+""".strip()
+
+
+def configure_clients(*, bq_client: Any = None) -> None:
+    """Inject or reset optional BigQuery client for deterministic testing."""
+    if bq_client is None:
+        _CLIENTS.pop("bq", None)
+    else:
+        _CLIENTS["bq"] = bq_client
+
+
+def _run_bq_query(sql: str, max_bytes: int = MAX_BYTES_BILLED) -> list[dict[str, Any]]:
+    client = _CLIENTS.get("bq")
+    if client is not None:
+        return [dict(row) for row in client.query(sql, maximum_bytes_billed=max_bytes)]
+    from google.cloud import bigquery
+
+    bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=max_bytes)
+    return [dict(row) for row in bq.query(sql, job_config=cfg).result()]
+
+
+def extract_thelook_kpis(node_input: str, ctx: Context) -> Event:
+    """Query top completed TheLook categories and store compact KPI rows in session state."""
+    rows = _run_bq_query(_THELOOK_TOP_CATEGORIES_SQL)
+    lines = [
+        f"- {r['category']}: ${float(r['revenue_usd']):,.2f} ({int(r['orders'])} orders)"
+        for r in rows
+    ]
+    summary = "Top TheLook Categories:\n" + "\n".join(lines)
+    return Event(
+        output=summary,
+        state={"top_categories_rows": rows, "kpi_extract": summary, "request_note": node_input},
+    )
+
+
+narrate_kpi_brief = LlmAgent(
+    name="narrate_kpi_brief",
+    model=MODEL_ID,
+    description="Writes a concise executive KPI briefing from extracted TheLook revenue rows.",
+    instruction=(
+        "ROLE:KPI_NARRATOR Summarize the BigQuery revenue extract below into 3 concise executive "
+        "bullets highlighting top categories and revenue:\n{kpi_extract}"
+    ),
+    output_key="kpi_brief",
+)
+
+root_agent = Workflow(
+    name="thelook_sequential_kpi_workflow",
+    description="Two-stage sequential BigQuery KPI extract and executive narration workflow.",
+    edges=[("START", extract_thelook_kpis, narrate_kpi_brief)],
+)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Lazy BigQuery Client Injection (`agent.py`):** Rather than constructing `bigquery.Client()` at module import time, `_run_bq_query` checks `_CLIENTS.get("bq")` first and imports `google.cloud.bigquery` lazily in live mode. This keeps `agent.py` declarative, free of offline branching, and immediately discoverable by `adk web`.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow


def extract_thelook_kpis(node_input: str, ctx: Context) -> Event:
    rows = _run_bq_query(_THELOOK_TOP_CATEGORIES_SQL)
    lines = [
        f"- {r['category']}: ${float(r['revenue_usd']):,.2f} ({int(r['orders'])} orders)"
        for r in rows
    ]
    summary = "Top TheLook Categories:\n" + "\n".join(lines)
    return Event(
        output=summary,
        state={"top_categories_rows": rows, "kpi_extract": summary, "request_note": node_input},
    )
```

2. **Declarative Graph Wiring (`agent.py`):** `narrate_kpi_brief` interpolates `{kpi_extract}` directly from session state and persists its response under `output_key="kpi_brief"`.

```python
root_agent = Workflow(
    name="thelook_sequential_kpi_workflow",
    description="Two-stage sequential BigQuery KPI extract and executive narration workflow.",
    edges=[("START", extract_thelook_kpis, narrate_kpi_brief)],
)
```

3. **6-Stage Demo Lifecycle (`demo.py`):** `build_target` calls `cfg.apply_warning_free_env()` so `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` stay aligned with zero deprecation warnings, and injects `FakeBigQueryClient` strictly when `--offline` is active.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_1_sequential_workflow/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_1_sequential_workflow/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) validates two common ADK `2.15` migration mistakes:

1. **Non-identifier lambda nodes:** Passing `edges=[("START", lambda x: x)]` raises `WorkflowConfigurationError` (`ValueError` subclass) because ADK requires every node name to be a valid Python identifier (`<lambda>` is rejected).
2. **Fabricated `END` sentinel:** `hasattr(google.adk.workflow, "END")` evaluates to `False`. Never import or wire `END`; simply stop adding outgoing edges from your final node.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` by default (this lesson uses exactly `1` LLM call per run).
- **BigQuery guardrail:** `_run_bq_query` sets `maximum_bytes_billed=100_000_000` (100 MB, above BigQuery's `10_485_760` B / 10 MB minimum billing unit). Measured live cost is \$0.01–\$0.02; offline CI mode costs \$0.00.
- **Usage & teardown:** Stage 4 prints token and USD estimates via `adk_lab.usage`. Because this lesson runs read-only queries against `bigquery-public-data.thelook_ecommerce`, no cloud resources remain; verify zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and complete `format_markdown_header` and `build_three_stage_workflow` to append a third deterministic node that prepends `# TheLook Daily KPI Brief` to `ctx.state["kpi_brief"]` and writes `state["formatted_brief"]`. Run your solution and compare against the reference implementation:

```bash
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_1_sequential_workflow/exercise.py
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_1_sequential_workflow/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`workshops/google-adk-basics/`](../../../google-adk-basics/README.md) (Stage 1 TheLook single-agent foundations).
- **Next lesson:** [`l01_2_data_passing_and_state`](../l01_2_data_passing_and_state/README.md) (comparing `node_input`, `output_key`, and `@node(parameter_binding="state")`).
- **Companion Reference Hubs:** [Module 01 Overview](../README.md) | [Lecture 01](../../lectures/01_workflow_graphs_and_stateful_dag_execution.md) | [Architecture 01](../../architectures/01_workflow_graphs_and_state_flow_topology.md) | [Cheatsheet 01](../../cheatsheets/01_workflow_edges_routes_and_node_types.md).

## Official Documentation

- [ADK Graphs Overview](https://adk.dev/graphs/)
- [ADK Workflows Guide](https://adk.dev/workflows/)
- [ADK Workflow Patterns](https://adk.dev/workflows/patterns/)
- [BigQuery Cost Optimization Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)

## Go Deeper

- [Agent Loop From Scratch](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb)
- [Memory and Session State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [See Also: ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
