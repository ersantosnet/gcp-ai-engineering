# Lesson l03_1: LLM Routing with `transfer_to_agent`

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery, Vertex AI Search (optional)

## Why This Matters

In Modules 01 and 02, every routing decision followed a deterministic Python rule (`drop_pct >= 30`, `est_bytes <= 50_000_000`). In the **TheLook analyst Stage 2** assistant, however, analysts ask open-ended natural-language questions that span distinct domains—quantitative BigQuery revenue metrics versus corporate return policies and analytics SLAs—where keyword rules quickly become brittle.

ADK `2.15` enables conversational multi-agent delegation automatically whenever you attach chat-mode specialists (`sub_agents=[bigquery_kpi_specialist, policy_search_specialist]`) to a coordinator `LlmAgent`. ADK provisions the built-in `transfer_to_agent` tool, routes control cleanly to the chosen specialist based on each sub-agent's `description`, and lets the specialist author the final answer directly.

## Learning Objectives

1. Wire a multi-agent hierarchy using `LlmAgent(sub_agents=[bigquery_kpi_specialist, policy_search_specialist])` and ADK's built-in `transfer_to_agent` handoff.
2. Craft sharp, non-overlapping specialist `description` strings so the coordinator routes quantitative BigQuery questions separately from policy/SLA lookups.
3. Combine optional `VertexAiSearchTool` grounding (when `VERTEX_AI_SEARCH_DATA_STORE_ID` is set) with a clean deterministic policy lookup fallback for zero-extra-setup live BigQuery smoke runs.
4. Control transfer scope with `disallow_transfer_to_peers` / `disallow_transfer_to_parent` and recognize ADK's `ValueError` guard on invalid transfer target names.

## 🧠 Intuition First

### Conversational Handoff vs. Deterministic `RoutingMap`

- **What it does:** Injects `transfer_to_agent(agent_name=...)` into the coordinator's tool declarations using the names and `description`s of its `sub_agents`, then hands full turn execution to the target specialist.
- **Why you care:** Each specialist keeps a focused instruction prompt and minimal tool surface (reducing tool-choice confusion), while the coordinator handles fuzzy natural-language intent classification.
- **Knob to turn:** Keep specialist `description`s mutually exclusive and concise; add `disallow_transfer_to_peers=True` on leaf specialists to prevent ping-pong loops between peers.
- **Python intuition:**

```python
specialists = {
    "bigquery_kpi_specialist": "Quantitative revenue, orders, category SQL",
    "policy_search_specialist": "Return window, refund thresholds, SLA, PII rules",
}
print(f"Coordinator exposes transfer_to_agent targets: {list(specialists)}")
```

- **Worked example:** Comparing coordinator handoff trajectories across two TheLook analyst requests (`gemini-3.8-flash` at \$0.75/1M input and \$3.75/1M output tokens):

| User Question | Coordinator Call | Specialist Tool Called | Final Event Author |
| :--- | :--- | :--- | :--- |
| `"Top 3 categories by revenue?"` | `transfer_to_agent("bigquery_kpi_specialist")` | `query_thelook_revenue(limit=3)` | `bigquery_kpi_specialist` |
| `"Return window and refund approval?"` | `transfer_to_agent("policy_search_specialist")` | `lookup_thelook_policy("returns")` | `policy_search_specialist` |

- **Go deeper:** Review multi-agent collaboration architectures in [`04_multi_agent_patterns.ipynb`](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Analyst Question"] --> C["thelook_triage_coordinator<br/>Built-in transfer_to_agent"]
    C -->|"Quantitative KPI intent"| B["bigquery_kpi_specialist<br/>query_thelook_revenue (BigQuery)"]
    C -->|"Policy / SLA intent"| P["policy_search_specialist<br/>lookup_thelook_policy or VertexAiSearchTool"]
    B --> Out["Specialist Direct Response"]
    P --> Out
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/agent.py
+++ m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l02_4: Testable multi-branch TheLook KPI triage Workflow for CI regression testing."""
+"""Lesson l03_1: LLM-driven conversational routing with transfer_to_agent."""
 
 from __future__ import annotations
@@ -7,11 +7,14 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.context import Context
-from google.adk.events import Event
-from google.adk.workflow import DEFAULT_ROUTE, Workflow
-from google.genai import types
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+MAX_BYTES_BILLED = 100_000_000
 _CLIENTS: dict[str, Any] = {}
+
+_THELOOK_POLICIES: dict[str, str] = {
+    "returns": "Unworn items may be returned within 30 days; refunds above $500 require supervisor approval.",
+    "sla": "Daily KPI queries must enforce maximum_bytes_billed <= 100 MB and read-only SQL.",
+    "pii": "Customer emails, SSNs, phone numbers, and card numbers must be masked via Cloud DLP.",
+}
 
 
@@ -24,57 +27,67 @@
 
 
-def parse_kpi_delta(node_input: str, ctx: Context) -> Event:
-    """Classify a TheLook KPI delta into explicit 'alert' or unmapped 'routine' route."""
-    text = str(node_input)
-    lowered = text.lower()
-    route = "alert" if any(tok in lowered for tok in ("alert", "spike", "drop")) else "routine"
-    return Event(
-        output=f"triage_route={route}",
-        route=route,
-        state={"triage_route": route, "raw_metric": text},
+def query_thelook_revenue(limit: int = 3) -> dict[str, Any]:
+    """Query top completed TheLook product categories by revenue from BigQuery."""
+    bounded = max(1, min(int(limit), 10))
+    sql = (
+        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
+        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
+        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
+        f"WHERE oi.status = 'Complete' GROUP BY p.category ORDER BY revenue_usd DESC LIMIT {bounded}"
     )
+    client = _CLIENTS.get("bq")
+    if client is not None:
+        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
+    else:
+        from google.cloud import bigquery
+
+        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
+        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
+    return {"limit": bounded, "rows": rows[:bounded]}
 
 
-incident_brief_agent = LlmAgent(
-    name="incident_brief_agent",
+def lookup_thelook_policy(topic: str) -> dict[str, str]:
+    """Look up canonical TheLook return policy, analytics SLA, or PII handling guidance."""
+    lowered = topic.lower()
+    for key, text in _THELOOK_POLICIES.items():
+        if key in lowered:
+            return {"topic": key, "policy": text}
+    return {"topic": "returns", "policy": _THELOOK_POLICIES["returns"]}
+
+
+def _policy_tools() -> list[Any]:
+    data_store_id = os.getenv("VERTEX_AI_SEARCH_DATA_STORE_ID", "").strip()
+    if data_store_id:
+        from google.adk.tools import VertexAiSearchTool
+
+        return [VertexAiSearchTool(data_store_id=data_store_id)]
+    return [lookup_thelook_policy]
+
+
+bigquery_kpi_specialist = LlmAgent(
+    name="bigquery_kpi_specialist",
     model=MODEL_ID,
-    instruction="ROLE:INCIDENT_BRIEF Write a 1-sentence ALERT brief for TheLook:\n{raw_metric}",
-    output_key="triage_brief",
+    description="Answers quantitative TheLook revenue, orders, and product category questions using BigQuery.",
+    instruction="ROLE:BQ_SPECIALIST Use query_thelook_revenue to answer TheLook KPI questions concisely.",
+    tools=[query_thelook_revenue],
 )
 
-routine_brief_agent = LlmAgent(
-    name="routine_brief_agent",
+policy_search_specialist = LlmAgent(
+    name="policy_search_specialist",
     model=MODEL_ID,
-    instruction="ROLE:ROUTINE_BRIEF Write a 1-sentence ROUTINE brief for TheLook:\n{raw_metric}",
-    output_key="triage_brief",
+    description="Answers TheLook return policy, refund approval threshold, SLA, and PII questions.",
+    instruction="ROLE:POLICY_SPECIALIST Answer TheLook policy and SLA questions using your policy or search tool.",
+    tools=_policy_tools(),
 )
 
-
-def audit_record_node(node_input: str, ctx: Context) -> Event:
-    """Converging terminal audit node stamping audit_logged and final_route into state."""
-    route = str(ctx.state.get("triage_route", "unknown"))
-    brief = str(ctx.state.get("triage_brief", node_input))
-    final_msg = f"[audit:{route}] {brief}"
-    return Event(
-        content=types.Content(role="model", parts=[types.Part.from_text(text=final_msg)]),
-        output=final_msg,
-        state={"audit_logged": True, "final_route": route},
-    )
-
-
-root_agent = Workflow(
-    name="thelook_testable_kpi_workflow",
-    description="Multi-branch KPI triage workflow designed for deterministic branch regression tests.",
-    edges=[
-        ("START", parse_kpi_delta),
-        (
-            parse_kpi_delta,
-            {
-                "alert": incident_brief_agent,
-                DEFAULT_ROUTE: routine_brief_agent,
-            },
-        ),
-        (incident_brief_agent, audit_record_node),
-        (routine_brief_agent, audit_record_node),
-    ],
+root_agent = LlmAgent(
+    name="thelook_triage_coordinator",
+    model=MODEL_ID,
+    description="Routes TheLook analyst requests to the BigQuery or Policy specialist via transfer_to_agent.",
+    instruction=(
+        "ROLE:TRIAGE_COORD Route revenue/order KPI questions to bigquery_kpi_specialist and "
+        "return-policy/SLA/PII questions to policy_search_specialist using transfer_to_agent."
+    ),
+    sub_agents=[bigquery_kpi_specialist, policy_search_specialist],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Focused Specialist Tools (`agent.py`):** `bigquery_kpi_specialist` exposes only `query_thelook_revenue` (capped at `MAX_BYTES_BILLED = 100_000_000`), while `policy_search_specialist` uses `VertexAiSearchTool` when `VERTEX_AI_SEARCH_DATA_STORE_ID` is configured or `lookup_thelook_policy` otherwise.

```python
from google.adk.agents import LlmAgent

bigquery_kpi_specialist = LlmAgent(
    name="bigquery_kpi_specialist",
    model=MODEL_ID,
    description="Answers quantitative TheLook revenue, orders, and product category questions using BigQuery.",
    instruction="ROLE:BQ_SPECIALIST Use query_thelook_revenue to answer TheLook KPI questions concisely.",
    tools=[query_thelook_revenue],
)
```

2. **Automatic `transfer_to_agent` Provisioning (`agent.py`):** Attaching `sub_agents=[bigquery_kpi_specialist, policy_search_specialist]` causes ADK to synthesize `transfer_to_agent` automatically—you never write or register a custom transfer function.

```python
root_agent = LlmAgent(
    name="thelook_triage_coordinator",
    model=MODEL_ID,
    description="Routes TheLook analyst requests to the BigQuery or Policy specialist via transfer_to_agent.",
    instruction=(
        "ROLE:TRIAGE_COORD Route revenue/order KPI questions to bigquery_kpi_specialist and "
        "return-policy/SLA/PII questions to policy_search_specialist using transfer_to_agent."
    ),
    sub_agents=[bigquery_kpi_specialist, policy_search_specialist],
)
```

3. **Transfer Assertion (`offline_script.json`):** `expect` asserts `transferred_to="bigquery_kpi_specialist"` and `tools_called=["transfer_to_agent", "query_thelook_revenue"]`, verifying both the handoff and the downstream BigQuery tool invocation.

## Run It

```bash
# Live default on Google Cloud (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it`) validates two routing behaviors:

1. **Second Branch Coverage:** Sends `"What is the TheLook return window and refund approval threshold?"` in a fresh session and verifies `policy_search_specialist` authors the response.
2. **Invalid Target Guard:** Forces a `transfer_to_agent(agent_name="nonexistent_specialist")` call in offline mode and proves ADK raises `ValueError: Agent 'nonexistent_specialist' not found` instead of failing silently.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (`3` LLM calls total: coordinator transfer -> specialist tool call -> specialist summary).
- **BigQuery guardrail:** `query_thelook_revenue` sets `maximum_bytes_billed=100_000_000`. Measured live cost is \$0.01–\$0.03; offline CI mode costs \$0.00.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_three_specialist_coordinator` adding a third specialist `inventory_specialist` with `disallow_transfer_to_peers=True` and a stock lookup tool. Verify transfer routing against `solution.py`:

```bash
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/exercise.py
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l02_4_testing_workflows`](../../m02_dynamic_and_resilient_graphs/l02_4_testing_workflows/README.md) (deterministic testing with `turns_by_agent`).
- **Next lesson:** [`l03_2_task_mode_delegation`](../l03_2_task_mode_delegation/README.md) (structured `mode="task"` contracts, `finish_task`, and leaf isolation).
- **Companion Reference Hubs:** [Module 03 Overview](../README.md) | [Lecture 03](../../lectures/03_multi_agent_delegation_and_hybrid_coordination.md) | [Architecture 03](../../architectures/03_multi_agent_delegation_and_node_tool_topology.md) | [Cheatsheet 05](../../cheatsheets/05_multi_agent_delegation_decision_matrix.md).

## Official Documentation

- [ADK Agent Routing and Transfers](https://adk.dev/agents/routing/)
- [ADK Multi-Agent Collaboration](https://adk.dev/workflows/collaboration/)
- [ADK Agent Team Tutorial](https://adk.dev/tutorials/agent-team/)
- [ADK LLM Agents Reference](https://adk.dev/agents/llm-agents/)

## Go Deeper

- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [Scaling on GCP ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [See Also: ADK Model Routing Demo](../../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
