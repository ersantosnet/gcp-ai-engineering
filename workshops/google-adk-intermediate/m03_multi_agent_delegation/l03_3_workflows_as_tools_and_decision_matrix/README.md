# Lesson l03_3: Workflows as Tools (`NodeTool`), `AgentTool`, and the Coordination Decision Matrix

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.02–\$0.04 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Real **TheLook analyst Stage 2** assistants rarely fit neatly into "pure workflow" or "pure chat agent." A single executive question—*"Run the deterministic KPI report for Outerwear & Coats and define return rate"*—requires invoking a strict, cost-bounded BigQuery `Workflow` alongside a lightweight conversational glossary specialist, then merging both answers under one orchestrator.

Many teams mistakenly try `LlmAgent(sub_agents=[kpi_workflow])` or `AgentTool(kpi_workflow)`, which fails because ADK `2.15`'s `Workflow` subclasses `BaseNode` rather than `BaseAgent`. Passing `kpi_workflow` directly inside **`LlmAgent(tools=[kpi_workflow, AgentTool(agent=glossary_agent, include_plugins=False)])`** automatically wraps the workflow as a **`NodeTool`** with its Pydantic `input_schema`, while `include_plugins=False` keeps `AgentTool` completely free of ADK `2.15` deprecation warnings.

## Learning Objectives

1. Pass a typed `Workflow(input_schema=KpiWorkflowInput)` directly inside `LlmAgent(tools=[kpi_workflow])` so ADK `2.15` wraps it natively as a `NodeTool`.
2. Combine `NodeTool` with `AgentTool(agent=glossary_agent, include_plugins=False)` so an orchestrator invokes deterministic pipelines and specialist LLM tools in a single turn.
3. Explain why `Workflow` (`BaseNode`) cannot be placed in `LlmAgent.sub_agents` (`BaseAgent` only) and why `include_plugins=False` avoids ADK `2.15`'s internal `Runner(plugins=...)` deprecation warning.
4. Select the right coordination primitive from the 5-pattern ADK `2.15` decision matrix (`Workflow`, `transfer_to_agent`, `mode="task"`, `NodeTool`, `AgentTool`).

## 🧠 Intuition First

### The 5-Pattern ADK `2.15` Coordination Decision Matrix

- **What it does:** Combines deterministic graph guarantees (`NodeTool` wrapping `Workflow`) with flexible tool-style sub-agent delegation (`AgentTool`) while keeping the root orchestrator in charge of synthesis.
- **Why you care:** The LLM decides *when* to call the BigQuery KPI workflow, while the `Workflow` guarantees *how* SQL extraction and narration execute once invoked.
- **Knob to turn:** Always define `input_schema` on any `Workflow` passed into `tools=[...]` so the orchestrator receives an explicit JSON argument schema; pass `include_plugins=False` on `AgentTool` for warning-free execution.
- **Python intuition:**

```python
orchestrator_tools = ["NodeTool(thelook_kpi_workflow)", "AgentTool(kpi_glossary_specialist)"]
print(f"Hybrid orchestrator coordinates {len(orchestrator_tools)} tools: {orchestrator_tools}")
```

- **Worked example:** Complete 5-pattern ADK `2.15` multi-agent coordination matrix for TheLook Stage 2 (`gemini-3.8-flash` at \$0.75/1M input and \$3.75/1M output tokens):

| Primitive | Control Owner | Schema Strictness | Best Fit in TheLook Stage 2 |
| :--- | :--- | :--- | :--- |
| `Workflow` (`m01`–`m02`) | Graph engine (deterministic) | Edge + Pydantic `output_schema` | Scheduled ETL, parallel joins, dry-run SQL loops |
| `transfer_to_agent` (`l03_1`) | Specialist takes conversation | Natural language | Multi-turn domain triage (KPI vs. Policy chat) |
| `mode="task"` (`l03_2`) | Manager invokes `sub_agent.name` | Strict `input_schema` + `finish_task` | Audited worker verdicts (SQL cost & safety audit) |
| `NodeTool` (`tools=[wf]`) | Orchestrator calls graph as tool | `Workflow.input_schema` | Triggering deterministic multi-step pipelines from chat |
| `AgentTool(..., include_plugins=False)` | Orchestrator calls `BaseAgent` tool | Request string / schema | Stateless helper specialists (KPI glossary, formatter) |

- **Go deeper:** Compare multi-agent scaling patterns in [`04_multi_agent_patterns.ipynb`](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb) and [`07_scale_on_gcp_adk_and_agent_runtime.ipynb`](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Executive Question"] --> O["thelook_hybrid_orchestrator<br/>LlmAgent"]
    O -->|"NodeTool (KpiWorkflowInput)"| W["thelook_kpi_workflow<br/>extract_category_row -> workflow_brief_writer"]
    O -->|"AgentTool (include_plugins=False)"| G["kpi_glossary_specialist<br/>KPI Formula Definitions"]
    W -->|"Deterministic KPI summary"| O
    G -->|"Formula definition"| O
    O --> Out["Combined Executive Answer"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_multi_agent_delegation/l03_2_task_mode_delegation/agent.py
+++ m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/agent.py
@@ -1,32 +1,23 @@
-"""Lesson l03_2: Typed task-mode delegation (mode='task', sub_agent.name, finish_task, leaf isolation)."""
+"""Lesson l03_3: Hybrid orchestration with Workflow as NodeTool and AgentTool(include_plugins=False)."""
 
 from __future__ import annotations
 
 import os
-import re
 from typing import Any
 
 from google.adk.agents import LlmAgent
+from google.adk.tools import AgentTool
+from google.adk.workflow import Workflow
 from pydantic import BaseModel, Field
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+MAX_BYTES_BILLED = 100_000_000
 _CLIENTS: dict[str, Any] = {}
-_MUTATING_SQL_RE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE|MERGE|CREATE|ALTER)\b", re.I)
 
 
-class SqlAuditRequest(BaseModel):
-    """Typed task input contract exposed on the coordinator's synthesized `sql_audit_worker` tool."""
+class KpiWorkflowInput(BaseModel):
+    """Typed input schema automatically exposed on the wrapped NodeTool."""
 
-    sql: str = Field(description="BigQuery Standard SQL query to audit.")
-    max_mb: int = Field(default=50, description="Dry-run scan cap in MB.")
-
-
-class SqlAuditReport(BaseModel):
-    """Typed completion payload validated by the worker's synthesized `finish_task` tool."""
-
-    approved: bool = Field(description="True when SQL is read-only and under max_mb.")
-    estimated_mb: float = Field(description="BigQuery dry-run scan estimate in MB.")
-    issues: list[str] = Field(description="Detected SQL safety or cost violations.")
-    recommendation: str = Field(description="Actionable rewrite or approval note.")
+    category: str = Field(description="TheLook product category to evaluate.")
 
 
@@ -39,44 +30,62 @@
 
 
-def check_sql_dry_run(sql: str) -> dict[str, Any]:
-    """Check read-only compliance and estimate BigQuery dry-run bytes ($0.00 billed)."""
-    cleaned = sql.strip()
-    read_only = cleaned.upper().startswith(("SELECT", "WITH")) and not _MUTATING_SQL_RE.search(cleaned)
+def extract_category_row(node_input: KpiWorkflowInput) -> dict[str, Any]:
+    """Extract read-only BigQuery KPI metrics for the requested TheLook category."""
+    sql = (
+        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
+        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
+        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
+        "WHERE oi.status = 'Complete' AND p.category = @category GROUP BY p.category LIMIT 1"
+    )
     client = _CLIENTS.get("bq")
     if client is not None:
-        est_bytes = int(client.dry_run_bytes(cleaned))
+        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
     else:
         from google.cloud import bigquery
 
         bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-        cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
-        est_bytes = int(bq.query(cleaned, job_config=cfg).total_bytes_processed or 0)
-    return {"read_only": read_only, "estimated_mb": round(est_bytes / (1024 * 1024), 1)}
+        cfg = bigquery.QueryJobConfig(
+            maximum_bytes_billed=MAX_BYTES_BILLED,
+            query_parameters=[
+                bigquery.ScalarQueryParameter("category", "STRING", node_input.category)
+            ],
+        )
+        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
+    top = next((r for r in rows if r.get("category") == node_input.category), rows[0] if rows else {})
+    return {
+        "category": node_input.category,
+        "orders": int(top.get("orders", 0)),
+        "revenue_usd": float(top.get("revenue_usd", 0.0)),
+    }
 
 
-sql_audit_worker = LlmAgent(
-    name="sql_audit_worker",
+workflow_brief_writer = LlmAgent(
+    name="workflow_brief_writer",
     model=MODEL_ID,
-    description="Audits TheLook BigQuery SQL for read-only safety and dry-run scan budget compliance.",
-    instruction=(
-        "ROLE:SQL_AUDIT_WORKER Call check_sql_dry_run on the provided SQL, then invoke finish_task "
-        "with approved, estimated_mb, issues, and recommendation."
-    ),
-    mode="task",
-    input_schema=SqlAuditRequest,
-    output_schema=SqlAuditReport,
-    tools=[check_sql_dry_run],
-    disallow_transfer_to_parent=True,
-    disallow_transfer_to_peers=True,
+    instruction="ROLE:WF_WRITER Summarize the extracted TheLook category metrics in one executive sentence.",
+)
+
+kpi_workflow = Workflow(
+    name="thelook_kpi_workflow",
+    description="Deterministic 2-step BigQuery KPI extract and executive summary workflow.",
+    input_schema=KpiWorkflowInput,
+    edges=[("START", extract_category_row, workflow_brief_writer)],
+)
+
+glossary_agent = LlmAgent(
+    name="kpi_glossary_specialist",
+    model=MODEL_ID,
+    description="Defines TheLook e-commerce KPI formulas such as return rate, AOV, and gross margin.",
+    instruction="ROLE:GLOSSARY Define the requested TheLook e-commerce KPI formula concisely.",
 )
 
 root_agent = LlmAgent(
-    name="thelook_analytics_manager",
+    name="thelook_hybrid_orchestrator",
     model=MODEL_ID,
-    description="Delegates structured TheLook SQL audits to the sql_audit_worker task agent.",
+    description="Calls deterministic KPI workflows as NodeTool and delegates glossary lookups via AgentTool.",
     instruction=(
-        "ROLE:ANALYTICS_MANAGER Delegate SQL audit requests to the sql_audit_worker tool "
-        "and present the structured audit report clearly to the analyst."
+        "ROLE:HYBRID_ORCH Call thelook_kpi_workflow for deterministic KPI extraction and "
+        "kpi_glossary_specialist for formula definitions, then combine both in a clear answer."
     ),
-    sub_agents=[sql_audit_worker],
+    tools=[kpi_workflow, AgentTool(agent=glossary_agent, include_plugins=False)],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Typed `Workflow` Passed Directly into `tools=[...]` (`agent.py`):** Because `kpi_workflow` specifies `input_schema=KpiWorkflowInput`, ADK `2.15`'s `_wrap_base_node_as_tool` automatically wraps it in a `NodeTool` exposing `{"category": "..."}`.

```python
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.adk.workflow import Workflow

kpi_workflow = Workflow(
    name="thelook_kpi_workflow",
    description="Deterministic 2-step BigQuery KPI extract and executive summary workflow.",
    input_schema=KpiWorkflowInput,
    edges=[("START", extract_category_row, workflow_brief_writer)],
)
```

2. **Hybrid Tool Registration (`agent.py`):** Combining `kpi_workflow` (`NodeTool`) and `AgentTool(agent=glossary_agent, include_plugins=False)` lets `root_agent` invoke both tools sequentially in one user turn with zero deprecation warnings.

```python
root_agent = LlmAgent(
    name="thelook_hybrid_orchestrator",
    model=MODEL_ID,
    description="Calls deterministic KPI workflows as NodeTool and delegates glossary lookups via AgentTool.",
    instruction=(
        "ROLE:HYBRID_ORCH Call thelook_kpi_workflow for deterministic KPI extraction and "
        "kpi_glossary_specialist for formula definitions, then combine both in a clear answer."
    ),
    tools=[kpi_workflow, AgentTool(agent=glossary_agent, include_plugins=False)],
)
```

3. **Recursive Offline Patching (`adk_lab/offline.py`):** In `--offline` mode, `adk_lab.offline.patch_agent_models` traverses both `NodeTool.node` (`workflow_brief_writer` inside `kpi_workflow`) and `AgentTool.agent` (`glossary_agent`), routing all three `ROLE:*` agents deterministically through `ScriptedLlm`.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) proves two core ADK `2.15` type invariants:

1. `issubclass(Workflow, BaseAgent)` is `False`, and passing `LlmAgent(sub_agents=[kpi_workflow])` fails immediately with Pydantic `ValidationError`.
2. Passing `tools=[kpi_workflow, AgentTool(agent=glossary_agent, include_plugins=False)]` compiles to `["NodeTool", "AgentTool"]` with zero `DeprecationWarning`s.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (`5` LLM turns total across orchestrator, workflow narrator, and glossary specialist).
- **BigQuery guardrail:** `extract_category_row` enforces `maximum_bytes_billed=100_000_000`. Measured live cost is \$0.02–\$0.04; offline CI costs \$0.00.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_node_tool_orchestrator` wrapping a 2-step `Workflow(input_schema=RegionMetricInput)` directly inside `LlmAgent(tools=[wf])`, asserting `type(orch.tools[0]).__name__ == "NodeTool"`, and compare with `solution.py`:

```bash
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/exercise.py
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l03_2_task_mode_delegation`](../l03_2_task_mode_delegation/README.md) (`mode="task"` and `finish_task` contracts).
- **Next lesson:** [`l04_1_agent_lifecycle_callbacks`](../../m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/README.md) (8-hook `LlmAgent` callbacks and Cloud Logging telemetry).
- **Companion Reference Hubs:** [Module 03 Overview](../README.md) | [Lecture 03](../../lectures/03_multi_agent_delegation_and_hybrid_coordination.md) | [Architecture 03](../../architectures/03_multi_agent_delegation_and_node_tool_topology.md) | [Cheatsheet 05](../../cheatsheets/05_multi_agent_delegation_decision_matrix.md).

## Official Documentation

- [ADK Multi-Agent Collaboration](https://adk.dev/workflows/collaboration/)
- [ADK Workflow Patterns](https://adk.dev/workflows/patterns/)
- [ADK Function Tools](https://adk.dev/tools-custom/function-tools/)
- [ADK Graphs Overview](https://adk.dev/graphs/)

## Go Deeper

- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [Scaling on GCP ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [See Also: ADK LangChain & A2A Demo](../../../../demos/adk-langchain-a2a/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
