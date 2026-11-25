# Lesson l03_2: Structured Task-Mode Delegation (`mode="task"` and `finish_task`)

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery

## Why This Matters

Conversational `transfer_to_agent` handoffs from `l03_1` hand control of the user conversation directly to a specialist—which works well for chat triage, but breaks down when an analytics manager needs a **typed, schema-validated audit verdict** back from a worker before responding to the user. Worse, outdated examples often tell the coordinator to invoke a fabricated prefixed task-request tool name that does not exist in ADK `2.15`.

ADK `2.15` implements strict coordinator-to-worker contracts via **`mode="task"`** with Pydantic **`input_schema`** (`SqlAuditRequest`) and **`output_schema`** (`SqlAuditReport`). Attaching a `mode="task"` leaf worker (`disallow_transfer_to_parent=True, disallow_transfer_to_peers=True`) automatically synthesizes a coordinator tool named **`sub_agent.name`** (`sql_audit_worker`, with zero added task prefix) and a worker completion tool named **`finish_task`**, while keeping the worker isolated on `SingleFlow`.

## Learning Objectives

1. Define a typed task worker with `mode="task"`, `input_schema=SqlAuditRequest`, and `output_schema=SqlAuditReport`.
2. Distinguish the real ADK `2.15` synthesized tool names—coordinator tool `sql_audit_worker` (`sub_agent.name`) and worker tool `finish_task`—from legacy fabricated prefixed task-request names.
3. Enforce strict leaf isolation (`disallow_transfer_to_parent=True`, `disallow_transfer_to_peers=True`, `sub_agents=[]`) so the worker runs on `SingleFlow` with zero `transfer_to_agent` targets.
4. Verify how `FinishTaskTool` validates worker completion payloads against `SqlAuditReport` and returns structured retry errors when required fields are omitted.

## 🧠 Intuition First

### Typed Task Contracts vs. Chat Transfers

- **What it does:** Wraps a `mode="task"` sub-agent as a callable tool named `sub_agent.name` on the parent and forces the worker to commit a validated Pydantic payload via `finish_task`, returning control to the coordinator.
- **Why you care:** The coordinator retains control of the user conversation while receiving strongly typed fields (`approved`, `estimated_mb`, `issues`, `recommendation`) instead of unstructured text.
- **Knob to turn:** Always set both `disallow_transfer_to_parent=True` and `disallow_transfer_to_peers=True` on `mode="task"` leaf workers so ADK excludes them from conversational transfers and compiles `SingleFlow`.
- **Python intuition:**

```python
worker_name = "sql_audit_worker"
synthesized = {"coordinator_tool": worker_name, "worker_tool": "finish_task"}
print(f"Real ADK 2.15 tools: {synthesized} (exact worker.name, zero prefix)")
```

- **Worked example:** Comparing `mode="chat"` (`transfer_to_agent`) against `mode="task"` (`sub_agent.name` + `finish_task`) in TheLook Stage 2 (`gemini-3.8-flash` at \$0.75/1M input and \$3.75/1M output tokens):

| Dimension | `mode="chat"` (`l03_1`) | `mode="task"` (`l03_2`) |
| :--- | :--- | :--- |
| Coordinator invocation tool | Built-in `transfer_to_agent` | Synthesized `sub_agent.name` (`sql_audit_worker`) |
| Worker completion mechanism | Free-form text directly to user | Validated `finish_task(**SqlAuditReport)` back to manager |
| Leaf flow isolation | `AutoFlow` (transfer-aware) | `SingleFlow` (`disallow_transfer_to_parent/peers=True`) |
| Final author seen by user | Specialist agent | Coordinator (`thelook_analytics_manager`) |

- **Go deeper:** Review multi-agent delegation boundaries in [`04_multi_agent_patterns.ipynb`](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb).

## Architecture

```mermaid
sequenceDiagram
    actor Analyst
    participant Mgr as thelook_analytics_manager
    participant W as sql_audit_worker (mode=task, SingleFlow)
    participant BQ as BigQuery dry_run=True

    Analyst->>Mgr: "Audit SELECT * ... CROSS JOIN (50 MB budget)"
    Mgr->>W: sql_audit_worker(sql=..., max_mb=50)
    W->>BQ: check_sql_dry_run(sql)
    BQ-->>W: read_only=True, estimated_mb=238.4
    W->>Mgr: finish_task(approved=False, estimated_mb=238.4, issues=[...], recommendation=...)
    Mgr-->>Analyst: Structured REJECTED audit summary
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/agent.py
+++ m03_multi_agent_delegation/l03_2_task_mode_delegation/agent.py
@@ -1,20 +1,32 @@
-"""Lesson l03_1: LLM-driven conversational routing with transfer_to_agent."""
+"""Lesson l03_2: Typed task-mode delegation (mode='task', sub_agent.name, finish_task, leaf isolation)."""
 
 from __future__ import annotations
 
 import os
+import re
 from typing import Any
 
 from google.adk.agents import LlmAgent
+from pydantic import BaseModel, Field
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-MAX_BYTES_BILLED = 100_000_000
 _CLIENTS: dict[str, Any] = {}
+_MUTATING_SQL_RE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE|MERGE|CREATE|ALTER)\b", re.I)
 
-_THELOOK_POLICIES: dict[str, str] = {
-    "returns": "Unworn items may be returned within 30 days; refunds above $500 require supervisor approval.",
-    "sla": "Daily KPI queries must enforce maximum_bytes_billed <= 100 MB and read-only SQL.",
-    "pii": "Customer emails, SSNs, phone numbers, and card numbers must be masked via Cloud DLP.",
-}
+
+class SqlAuditRequest(BaseModel):
+    """Typed task input contract exposed on the coordinator's synthesized `sql_audit_worker` tool."""
+
+    sql: str = Field(description="BigQuery Standard SQL query to audit.")
+    max_mb: int = Field(default=50, description="Dry-run scan cap in MB.")
+
+
+class SqlAuditReport(BaseModel):
+    """Typed completion payload validated by the worker's synthesized `finish_task` tool."""
+
+    approved: bool = Field(description="True when SQL is read-only and under max_mb.")
+    estimated_mb: float = Field(description="BigQuery dry-run scan estimate in MB.")
+    issues: list[str] = Field(description="Detected SQL safety or cost violations.")
+    recommendation: str = Field(description="Actionable rewrite or approval note.")
 
 
@@ -27,67 +39,44 @@
 
 
-def query_thelook_revenue(limit: int = 3) -> dict[str, Any]:
-    """Query top completed TheLook product categories by revenue from BigQuery."""
-    bounded = max(1, min(int(limit), 10))
-    sql = (
-        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
-        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
-        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
-        f"WHERE oi.status = 'Complete' GROUP BY p.category ORDER BY revenue_usd DESC LIMIT {bounded}"
-    )
+def check_sql_dry_run(sql: str) -> dict[str, Any]:
+    """Check read-only compliance and estimate BigQuery dry-run bytes ($0.00 billed)."""
+    cleaned = sql.strip()
+    read_only = cleaned.upper().startswith(("SELECT", "WITH")) and not _MUTATING_SQL_RE.search(cleaned)
     client = _CLIENTS.get("bq")
     if client is not None:
-        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
+        est_bytes = int(client.dry_run_bytes(cleaned))
     else:
         from google.cloud import bigquery
 
         bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
-        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
-    return {"limit": bounded, "rows": rows[:bounded]}
+        cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
+        est_bytes = int(bq.query(cleaned, job_config=cfg).total_bytes_processed or 0)
+    return {"read_only": read_only, "estimated_mb": round(est_bytes / (1024 * 1024), 1)}
 
 
-def lookup_thelook_policy(topic: str) -> dict[str, str]:
-    """Look up canonical TheLook return policy, analytics SLA, or PII handling guidance."""
-    lowered = topic.lower()
-    for key, text in _THELOOK_POLICIES.items():
-        if key in lowered:
-            return {"topic": key, "policy": text}
-    return {"topic": "returns", "policy": _THELOOK_POLICIES["returns"]}
-
-
-def _policy_tools() -> list[Any]:
-    data_store_id = os.getenv("VERTEX_AI_SEARCH_DATA_STORE_ID", "").strip()
-    if data_store_id:
-        from google.adk.tools import VertexAiSearchTool
-
-        return [VertexAiSearchTool(data_store_id=data_store_id)]
-    return [lookup_thelook_policy]
-
-
-bigquery_kpi_specialist = LlmAgent(
-    name="bigquery_kpi_specialist",
+sql_audit_worker = LlmAgent(
+    name="sql_audit_worker",
     model=MODEL_ID,
-    description="Answers quantitative TheLook revenue, orders, and product category questions using BigQuery.",
-    instruction="ROLE:BQ_SPECIALIST Use query_thelook_revenue to answer TheLook KPI questions concisely.",
-    tools=[query_thelook_revenue],
-)
-
-policy_search_specialist = LlmAgent(
-    name="policy_search_specialist",
-    model=MODEL_ID,
-    description="Answers TheLook return policy, refund approval threshold, SLA, and PII questions.",
-    instruction="ROLE:POLICY_SPECIALIST Answer TheLook policy and SLA questions using your policy or search tool.",
-    tools=_policy_tools(),
+    description="Audits TheLook BigQuery SQL for read-only safety and dry-run scan budget compliance.",
+    instruction=(
+        "ROLE:SQL_AUDIT_WORKER Call check_sql_dry_run on the provided SQL, then invoke finish_task "
+        "with approved, estimated_mb, issues, and recommendation."
+    ),
+    mode="task",
+    input_schema=SqlAuditRequest,
+    output_schema=SqlAuditReport,
+    tools=[check_sql_dry_run],
+    disallow_transfer_to_parent=True,
+    disallow_transfer_to_peers=True,
 )
 
 root_agent = LlmAgent(
-    name="thelook_triage_coordinator",
+    name="thelook_analytics_manager",
     model=MODEL_ID,
-    description="Routes TheLook analyst requests to the BigQuery or Policy specialist via transfer_to_agent.",
+    description="Delegates structured TheLook SQL audits to the sql_audit_worker task agent.",
     instruction=(
-        "ROLE:TRIAGE_COORD Route revenue/order KPI questions to bigquery_kpi_specialist and "
-        "return-policy/SLA/PII questions to policy_search_specialist using transfer_to_agent."
+        "ROLE:ANALYTICS_MANAGER Delegate SQL audit requests to the sql_audit_worker tool "
+        "and present the structured audit report clearly to the analyst."
     ),
-    sub_agents=[bigquery_kpi_specialist, policy_search_specialist],
+    sub_agents=[sql_audit_worker],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Pydantic Input & Output Contracts (`agent.py`):** `SqlAuditRequest` drives the argument schema of the coordinator's synthesized `sql_audit_worker` tool, while `SqlAuditReport` validates every `finish_task` call made by the worker.

```python
from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field


class SqlAuditRequest(BaseModel):
    sql: str = Field(description="BigQuery Standard SQL query to audit.")
    max_mb: int = Field(default=50, description="Dry-run scan cap in MB.")


class SqlAuditReport(BaseModel):
    approved: bool = Field(description="True when SQL is read-only and under max_mb.")
    estimated_mb: float = Field(description="BigQuery dry-run scan estimate in MB.")
    issues: list[str] = Field(description="Detected SQL safety or cost violations.")
    recommendation: str = Field(description="Actionable rewrite or approval note.")
```

2. **Leaf `mode="task"` Worker & Manager (`agent.py`):** Setting `disallow_transfer_to_parent=True` and `disallow_transfer_to_peers=True` forces strict `SingleFlow` isolation, and `sub_agents=[sql_audit_worker]` synthesizes the coordinator's `sql_audit_worker` tool without enabling `transfer_to_agent`.

```python
sql_audit_worker = LlmAgent(
    name="sql_audit_worker",
    model=MODEL_ID,
    description="Audits TheLook BigQuery SQL for read-only safety and dry-run scan budget compliance.",
    instruction=(
        "ROLE:SQL_AUDIT_WORKER Call check_sql_dry_run on the provided SQL, then invoke finish_task "
        "with approved, estimated_mb, issues, and recommendation."
    ),
    mode="task",
    input_schema=SqlAuditRequest,
    output_schema=SqlAuditReport,
    tools=[check_sql_dry_run],
    disallow_transfer_to_parent=True,
    disallow_transfer_to_peers=True,
)
```

3. **Zero `transfer_to_agent` Calls (`offline_script.json`):** `expect` asserts `tools_called=["sql_audit_worker", "check_sql_dry_run", "finish_task"]` and `tools_not_called=["transfer_to_agent"]`.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_2_task_mode_delegation/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_2_task_mode_delegation/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) verifies three ADK `2.15` runtime facts programmatically:

1. Coordinator tools equal strictly `["sql_audit_worker"]` (matching `worker.name` with zero added task prefix).
2. Worker tools include `"finish_task"`, its compiled flow is `SingleFlow`, and `_get_transfer_targets(sql_audit_worker)` is `[]`.
3. Invoking `finish_task` without the required `approved` boolean returns a structured validation error dictionary rather than silently emitting malformed output.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (`4` LLM turns total across coordinator dispatch, worker dry-run call, worker `finish_task`, and manager final report).
- **BigQuery guardrail:** `check_sql_dry_run` uses `dry_run=True` (\$0.00 BigQuery cost). Measured live LLM cost is \$0.01–\$0.03; offline CI costs \$0.00.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_threshold_task_coordinator` with a leaf `mode="task"` worker `kpi_threshold_worker` using `ThresholdCheckInput` and `ThresholdCheckOutput`. Verify `SingleFlow` isolation and `finish_task` delegation against `solution.py`:

```bash
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_2_task_mode_delegation/exercise.py
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_2_task_mode_delegation/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l03_1_llm_routing_with_transfer`](../l03_1_llm_routing_with_transfer/README.md) (`mode="chat"` conversational transfers).
- **Next lesson:** [`l03_3_workflows_as_tools_and_decision_matrix`](../l03_3_workflows_as_tools_and_decision_matrix/README.md) (wrapping a deterministic `Workflow` as `NodeTool` alongside `AgentTool(..., include_plugins=False)`).
- **Companion Reference Hubs:** [Module 03 Overview](../README.md) | [Lecture 03](../../lectures/03_multi_agent_delegation_and_hybrid_coordination.md) | [Architecture 03](../../architectures/03_multi_agent_delegation_and_node_tool_topology.md) | [Cheatsheet 05](../../cheatsheets/05_multi_agent_delegation_decision_matrix.md).

## Official Documentation

- [ADK Agent Routing and Transfers](https://adk.dev/agents/routing/)
- [ADK LLM Agents Reference](https://adk.dev/agents/llm-agents/)
- [ADK Multi-Agent Collaboration](https://adk.dev/workflows/collaboration/)
- [ADK 2.0 Architecture Overview](https://adk.dev/2.0/)

## Go Deeper

- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [See Also: ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
