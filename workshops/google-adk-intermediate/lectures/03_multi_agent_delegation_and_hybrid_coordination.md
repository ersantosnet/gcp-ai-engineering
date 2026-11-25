# Lecture 03: Multi-Agent Delegation and Hybrid Coordination

- **Module Alignment:** `m03_multi_agent_delegation/`
- **Lessons Covered:** `l03_1_llm_routing_with_transfer`, `l03_2_task_mode_delegation`, `l03_3_workflows_as_tools_and_decision_matrix`
- **Google Cloud Services:** Vertex AI (`gemini-3.8-flash`), BigQuery (`bigquery-public-data.thelook_ecommerce`), optional Vertex AI Search (`VertexAiSearchTool`)
- **Companion Navigation:** [Workshop Home](../README.md) | [Architecture 03](../architectures/03_multi_agent_delegation_and_node_tool_topology.md) | [Cheatsheet 05](../cheatsheets/05_multi_agent_delegation_decision_matrix.md) | [Deck 02](../slides/02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md)

## 1. Engineering Problem & Production Stakes

Modules 01 and 02 showed why deterministic `Workflow` graphs outperform prompt-only chains whenever step ordering is fixed in code. Production analytics assistants, however, sit behind open-ended analyst chat interfaces where incoming questions cannot be hardwired into a single linear pipeline. One analyst asks *"What are the top 3 TheLook product categories by completed revenue?"*, the next asks *"What is our return window and refund approval threshold?"*, a third pastes a risky `CROSS JOIN` query requesting a compliance review against our `50 MB` scan cap, and a fourth asks for both a deterministic category KPI extraction and the exact mathematical formula for return rate in the same message.

Attempting to solve all four requests inside one monolithic `LlmAgent` creates four concrete production failures:

1. **Tool-selection dilution:** Attaching 15 heterogeneous BigQuery, policy, audit, and glossary tools onto one prompt inflates input tokens on every turn and increases tool-argument hallucinations.
2. **Broken schema governance on delegated sub-tasks:** When a coordinator delegates a SQL compliance audit through free-form conversational chat (`transfer_to_agent`), the worker can ramble in prose instead of returning a machine-verifiable `approved: bool` and `estimated_mb: float` contract, and the coordinator loses control of the final turn.
3. **Context bleed and lateral ping-pong:** Without strict isolation (`disallow_transfer_to_peers=True`, `mode="task"` leaf rules), specialists forward full conversation histories across unrelated domains and waste `3–5x` more tokens per request.
4. **ADK `2.15.0` class-hierarchy errors:** Teams migrating from ADK 1.x try to place a `Workflow` inside `LlmAgent(sub_agents=[kpi_workflow])`, crashing immediately with a Pydantic `ValidationError` because `Workflow` subclasses `BaseNode`, not `BaseAgent` — or wrap `BaseAgent` specialists in `AgentTool(agent=...)` without `include_plugins=False`, polluting logs with deprecation warnings.

Module 03 establishes the three verified ADK `2.15.0` delegation mechanisms — **`transfer_to_agent` (`l03_1`)**, **`mode="task"` with `finish_task` (`l03_2`)**, and **hybrid `NodeTool` (`LlmAgent(tools=[workflow])`) + `AgentTool` (`l03_3`)** — alongside a quantitative decision matrix so architects pick the lowest-cost, tightest-boundary pattern for every use case.

## 2. Core Mental Model & First Principles

Every multi-agent coordination pattern in ADK `2.15.0` is defined by **three architectural axes**:

1. **Who owns turn completion?**
   - Under **`transfer_to_agent`** (`mode="chat"`, default), the coordinator hands conversational control to the specialist, and the specialist authors the final user-facing response directly.
   - Under **`mode="task"`**, **`NodeTool`** (`LlmAgent(tools=[workflow])`), and **`AgentTool`**, the delegate behaves like a function call: it runs in an isolated child scope and returns its structured result back to the coordinator, which retains control over synthesis and follow-up calls.
2. **How much conversation history crosses the boundary?**
   - **`transfer_to_agent`** exposes full shared session history to the target specialist — ideal for continuous conversational triage, expensive when the specialist only needs two structured parameters.
   - **`mode="task"`** and **`NodeTool`** pass only the validated Pydantic `input_schema` payload (`SqlAuditRequest`, `KpiWorkflowInput`), shrinking prompt tokens and preventing irrelevant chat messages from distorting worker reasoning.
3. **What is the ADK class contract?**
   - **`LlmAgent`** subclasses **`BaseAgent`**, so it attaches to `sub_agents=[...]` (for `transfer_to_agent` or `mode="task"`) or wraps inside `AgentTool(agent=..., include_plugins=False)`.
   - **`Workflow`** subclasses **`BaseNode`** (NOT `BaseAgent`), so it NEVER goes in `sub_agents`; passing `LlmAgent(tools=[kpi_workflow])` invokes ADK's `_wrap_base_node_as_tool()` hook to wrap the graph automatically into a **`NodeTool`**.

### The `mode="task"` Leaf Isolation Model

When you attach a sub-agent declared with `mode="task"` into a parent's `sub_agents=[sql_audit_worker]`, ADK `2.15.0` rewrites both sides of the boundary automatically:

- On the **parent coordinator**, ADK suppresses `transfer_to_agent` targeting that worker and synthesizes a `_TaskAgentTool` whose tool name equals **`sql_audit_worker.name`** (`"sql_audit_worker"` — with zero added task prefix!).
- On the **leaf worker**, ADK injects `FinishTaskTool` named **`finish_task`** whose arguments validate strictly against `output_schema` (or a default `{"result": ...}` wrapper if `output_schema` is omitted).
- Setting `sub_agents=[]`, `disallow_transfer_to_parent=True`, and `disallow_transfer_to_peers=True` locks the worker onto **`SingleFlow`** with `_get_transfer_targets == []`, guaranteeing the worker cannot escape its scoped audit task.

## 3. Intuition & One Worked Example

Choosing the wrong delegation pattern quietly multiplies token spend and latency across thousands of daily analyst requests.

### Operational Math: Per-1,000-Run Token Spend Across Four Patterns

Using verified pricing from `workshops/google-adk-shared/adk_lab/pricing.json` for `gemini-3.8-flash` (`\$0.75 / 1M` input tokens, `\$3.75 / 1M` output tokens), the USD cost per `1,000` invocations for a pattern averaging $I$ input tokens and $O$ output tokens per run is:

$$C_{1\text{K}} = \frac{1000 \cdot I}{10^{6}} \cdot 0.75 + \frac{1000 \cdot O}{10^{6}} \cdot 3.75$$

```python
patterns = {
    "Workflow DAG": (1_600, 320),
    "NodeTool (tools=[wf])": (3_100, 560),
    "mode='task' (finish_task)": (4_400, 740),
    "transfer_to_agent": (6_200, 1_050),
}
for name, (inp, out) in patterns.items():
    usd_1k = (inp * 1_000 / 1e6) * 0.75 + (out * 1_000 / 1e6) * 3.75
    print(f"{name:26s} -> ${usd_1k:.2f} / 1,000 runs")
```

### Concrete TheLook Worked Example Table

Compare all four coordination topologies on the exact Stage 2 TheLook workload (`1,000` daily requests):

| Orchestration Pattern | Avg LLM Turns | Input Tokens / Run | Output Tokens / Run | Est. USD / 1,000 Runs | Schema Enforcement |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`Workflow` DAG** (Module 01) | `1.0` | `1,600` | `320` | `\$2.40` | Explicit `ctx.state` / `output_schema` |
| **`NodeTool` (`tools=[wf]`)** (`l03_3`) | `2.2` | `3,100` | `560` | `\$4.43` | Pydantic `KpiWorkflowInput` -> graph output |
| **`mode="task"` (`finish_task`)** (`l03_2`) | `3.0` | `4,400` | `740` | `\$6.08` | Strict Pydantic `SqlAuditRequest` -> `SqlAuditReport` |
| **`transfer_to_agent`** (`l03_1`) | `3.8` | `6,200` | `1,050` | `\$8.59` | Free-form conversational turn (shared history) |

Switching repeatable SQL audits from conversational `transfer_to_agent` (`\$8.59 / 1K`) to scoped `mode="task"` (`\$6.08 / 1K`) saves `29%` in token spend while enforcing strict Pydantic validation; replacing conversational KPI extraction with a `NodeTool` workflow (`\$4.43 / 1K`) cuts spend nearly in half (`48%` reduction).

Explore complementary multi-agent patterns and permission boundaries in [`../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb`](../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb), [`../../../demos/adk-model-routing/README.md`](../../../demos/adk-model-routing/README.md), and [`../../../demos/adk-subagent-permissions/README.md`](../../../demos/adk-subagent-permissions/README.md).

## 4. ADK `2.15.0` Internals & Source Contract

Every internal contract below was verified directly against `google-adk==2.15.0` source files (`google/adk/agents/llm_agent.py`, `agents/base_agent.py`, `agents/llm/task/_finish_task_tool.py`, `flows/llm_flows/_agent_transfer.py`, and `tools/agent_tool.py`).

### Verified Delegation Internals Table

| Internal Mechanism | Exact Source File & Behavior (`google-adk==2.15.0`) | Mandatory Rule in Stage 2 Code |
| :--- | :--- | :--- |
| **`LlmAgent.mode`** | `Literal['chat', 'task', 'single_turn'] \| AgentMode \| None` (default `None` -> chat behavior) | Declare `mode="task"` explicitly on typed leaf workers (`l03_2`). |
| **`_TaskAgentTool` synthesis** | `agents/llm_agent.py:1435-1458`, `tools/agent_tool.py:624-675` synthesizes parent tool named **`sub_agent.name`** using `input_schema` | Never reference fabricated prefixed task-request tool names in prompts or scripts; use the worker's exact `name` (`"sql_audit_worker"`). |
| **`FinishTaskTool` (`finish_task`)** | `agents/llm/task/_finish_task_tool.py:39-111` injects `finish_task` on task worker and validates against `output_schema` (or default `_DefaultTaskOutput` wrapper `"result"`) | Always instruct `mode="task"` workers to finish by calling `finish_task` with all required `output_schema` fields. |
| **`SingleFlow` leaf invariant** | `_agent_transfer.py:73,221,257` excludes task sub-agents from `transfer_to_agent` targets; `disallow_transfer_to_parent=True, disallow_transfer_to_peers=True` with `sub_agents=[]` forces `SingleFlow` | Task-mode sub-agents MUST be leaf agents; `RemoteA2aAgent(mode="task")` cannot be used as a `Workflow` node. |
| **`_wrap_base_node_as_tool()` -> `NodeTool`** | `agents/llm_agent.py:151-163` detects any non-`BaseAgent` `BaseNode` inside `LlmAgent.tools` and wraps it automatically as `NodeTool` | Pass `Workflow` directly in `LlmAgent(tools=[kpi_workflow])` (NEVER `LlmAgent(sub_agents=[kpi_workflow])`). |
| **`AgentTool` deprecation trap** | `tools/agent_tool.py:301-305` defaults to `include_plugins=True`, which passes `plugins=` into an internal nested `Runner` and emits a `DeprecationWarning` in `2.15.0` | Always construct `AgentTool(agent=specialist, include_plugins=False)` for `BaseAgent` specialists. |
| **`transfer_to_agent` signature** | `transfer_to_agent(agent_name: str, tool_context: ToolContext, *, transfer_reason: str = '') -> None`; unknown names raise `ValueError` | Write non-overlapping `description` strings on every sub-agent and enforce single-parent + non-`"user"` naming (`base_agent.py`). |

### Critical `adk_lab` Offline Patching Detail for `NodeTool` (`l03_3`)

In `workshops/google-adk-shared/adk_lab/offline.py`, `patch_agent_models()` automatically traverses `tool.agent` (covering `AgentTool`) and `sub_agents` (covering `transfer_to_agent` and `mode="task"`), but does **not** traverse `tool.node` on a `NodeTool`. Inside `l03_3`'s offline `runner_fn`, always iterate `getattr(target, "tools", [])` and call `patch_agent_models(tool.node, target.model)` whenever `getattr(tool, "node", None)` is present so inner workflow LLM nodes execute deterministically against `ScriptedLlm` v2 with zero network calls.

## 5. Google Cloud Reference Architecture & Dataflow

The topology diagram below illustrates all three Module 03 coordination patterns operating over Vertex AI, BigQuery, and optional Vertex AI Search.

```mermaid
flowchart TB
    USER["TheLook Analyst Turn"] --> L31["l03_1: thelook_triage_coordinator<br/>(mode='chat' transfer_to_agent)"]
    USER --> L32["l03_2: thelook_analytics_manager<br/>(mode='task' coordinator)"]
    USER --> L33["l03_3: thelook_hybrid_orchestrator<br/>(NodeTool + AgentTool)"]

    L31 -->|"transfer_to_agent"| BQ_SP["bigquery_kpi_specialist<br/>BigQuery Revenue Slice"]
    L31 -->|"transfer_to_agent"| POL_SP["policy_search_specialist<br/>Policy Lookup / Vertex AI Search"]

    L32 -->|"_TaskAgentTool('sql_audit_worker')<br/>SqlAuditRequest"| AUDIT["sql_audit_worker (mode='task')<br/>SingleFlow Leaf"]
    AUDIT -->|"dry_run check"| BQ_DRY["BigQuery Dry-Run ($0.00)"]
    AUDIT -->|"finish_task(SqlAuditReport)"| L32

    L33 -->|"NodeTool (tools=[wf])<br/>KpiWorkflowInput"| WF["thelook_kpi_workflow<br/>extract_category_row -> brief_writer"]
    L33 -->|"AgentTool(include_plugins=False)"| GLOSS["kpi_glossary_specialist<br/>Stateless KPI Definitions"]
    WF --> L33
    GLOSS --> L33
```

### Empirical Turn Overhead and Token Spend Visualization

The dual-panel baseline chart below (`assets/generate_charts.py`) compares average LLM turns per request (left) and estimated USD per `1,000` invocations on `gemini-3.8-flash` (right) across all four orchestration patterns:

![Module 03 Delegation Patterns Latency and Token Overhead](../assets/03_delegation_patterns_latency_and_token_overhead.png)

### Infrastructure and Optional Search Alignment (`infra/main.tf`)

- **Zero cross-workshop datastore coupling:** In `l03_1`, `policy_search_specialist` checks `os.getenv("VERTEX_AI_SEARCH_DATA_STORE_ID", "")`. When set, it mounts `VertexAiSearchTool(data_store_id=...)`; when unset, it mounts deterministic `lookup_thelook_policy` so live smoke runs pass cleanly without requiring Basics' optional Search datastore.
- **IAM & billing caps:** Runtime service account `adk-intermediate-rt` holds `roles/aiplatform.user` and `roles/bigquery.jobUser`; every analytical query enforces `maximum_bytes_billed=100_000_000`.

## 6. Annotated Production Code Walkthrough

### Snippet A: Conversational Triage with `transfer_to_agent` (`l03_1`)

```python
import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools import VertexAiSearchTool

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

_THELOOK_POLICIES = {
    "returns": "TheLook accepts returns within 30 days; refunds above $500 require manager approval.",
    "sla": "Daily KPI queries must stay read-only and below 100 MB maximum_bytes_billed.",
}


def lookup_thelook_policy(topic: str) -> dict[str, str]:
    """Deterministic TheLook policy lookup when no Vertex AI Search datastore is configured."""
    key = "returns" if "return" in topic.lower() or "refund" in topic.lower() else "sla"
    return {"topic": key, "policy": _THELOOK_POLICIES[key]}


def query_thelook_revenue(limit: int = 3) -> dict[str, Any]:
    """Queries top completed TheLook categories with a 100 MB billing cap."""
    return execute_top_categories_query(limit=limit, maximum_bytes_billed=100_000_000)


data_store_id = os.getenv("VERTEX_AI_SEARCH_DATA_STORE_ID", "")
policy_tools = (
    [VertexAiSearchTool(data_store_id=data_store_id)] if data_store_id else [lookup_thelook_policy]
)

bigquery_kpi_specialist = LlmAgent(
    name="bigquery_kpi_specialist",
    model=MODEL_ID,
    description="Answers quantitative TheLook revenue, orders, and product category questions using BigQuery.",
    instruction="ROLE:BQ_SPECIALIST Use query_thelook_revenue to answer quantitative TheLook questions concisely.",
    tools=[query_thelook_revenue],
    disallow_transfer_to_peers=True,
)

policy_search_specialist = LlmAgent(
    name="policy_search_specialist",
    model=MODEL_ID,
    description="Answers TheLook return policy, SLA, and refund approval questions.",
    instruction="ROLE:POLICY_SPECIALIST Answer TheLook policy and SLA questions using your policy tool.",
    tools=policy_tools,
    disallow_transfer_to_peers=True,
)

triage_coordinator = LlmAgent(
    name="thelook_triage_coordinator",
    model=MODEL_ID,
    description="Routes TheLook analyst requests to the BigQuery or Policy specialist.",
    instruction=(
        "ROLE:TRIAGE_COORD Route revenue and order KPI questions to bigquery_kpi_specialist "
        "and return-policy or SLA questions to policy_search_specialist via transfer_to_agent."
    ),
    sub_agents=[bigquery_kpi_specialist, policy_search_specialist],
)
```

### Snippet B: Scoped `mode="task"` SQL Audit Leaf Worker (`l03_2`)

```python
from pydantic import BaseModel, Field
from google.adk.agents import LlmAgent


class SqlAuditRequest(BaseModel):
    sql: str = Field(description="BigQuery Standard SQL to audit.")
    max_mb: int = Field(default=50, description="Dry-run scan cap in MB.")


class SqlAuditReport(BaseModel):
    approved: bool = Field(description="True if read-only and under scan cap.")
    estimated_mb: float = Field(description="Dry-run scan estimate in MB.")
    issues: list[str] = Field(description="Detected SQL or cost issues.")
    recommendation: str = Field(description="Concrete rewrite or approval advice.")


def check_sql_dry_run(sql: str) -> dict[str, Any]:
    """Computes read-only safety and BigQuery dry-run scan estimate ($0.00 billed)."""
    est_bytes = estimate_bq_dry_run_bytes(sql)
    return {
        "is_readonly": sql.strip().upper().startswith(("SELECT", "WITH")),
        "estimated_mb": round(est_bytes / (1024 * 1024), 2),
    }


sql_audit_worker = LlmAgent(
    name="sql_audit_worker",
    model=MODEL_ID,
    description="Audits TheLook BigQuery SQL for read-only safety and scan budget compliance.",
    instruction=(
        "ROLE:SQL_AUDIT_WORKER Call check_sql_dry_run on the SQL, then call finish_task "
        "with approved, estimated_mb, issues, and recommendation."
    ),
    mode="task",
    input_schema=SqlAuditRequest,
    output_schema=SqlAuditReport,
    tools=[check_sql_dry_run],
    disallow_transfer_to_parent=True,
    disallow_transfer_to_peers=True,
)

analytics_manager = LlmAgent(
    name="thelook_analytics_manager",
    model=MODEL_ID,
    description="Delegates structured TheLook SQL audits to sql_audit_worker.",
    instruction=(
        "ROLE:ANALYTICS_MANAGER Delegate SQL audit requests to the sql_audit_worker tool "
        "(matching worker.name directly) and present the structured report."
    ),
    sub_agents=[sql_audit_worker],
)
```

### Snippet C: Hybrid `NodeTool` (`tools=[workflow]`) + `AgentTool` (`l03_3`)

```python
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.adk.workflow import START, Workflow
from pydantic import BaseModel, Field


class KpiWorkflowInput(BaseModel):
    category: str = Field(description="TheLook product category to evaluate.")


def extract_category_row(node_input: KpiWorkflowInput) -> dict[str, Any]:
    return {"category": node_input.category, "orders": 1420, "revenue_usd": 184250.0}


workflow_brief_writer = LlmAgent(
    name="workflow_brief_writer",
    model=MODEL_ID,
    instruction="ROLE:WF_WRITER Summarize the extracted TheLook category metrics in one sentence.",
)

kpi_workflow = Workflow(
    name="thelook_kpi_workflow",
    description="Deterministic 2-step KPI extract and summary workflow.",
    input_schema=KpiWorkflowInput,
    edges=[(START, extract_category_row, workflow_brief_writer)],
)

glossary_agent = LlmAgent(
    name="kpi_glossary_specialist",
    model=MODEL_ID,
    description="Defines TheLook KPI formulas (return rate, AOV, gross margin).",
    instruction="ROLE:GLOSSARY Define the requested TheLook e-commerce KPI formula concisely.",
)

hybrid_orchestrator = LlmAgent(
    name="thelook_hybrid_orchestrator",
    model=MODEL_ID,
    description="Invokes deterministic KPI workflows as NodeTool and glossary via AgentTool.",
    instruction=(
        "ROLE:HYBRID_ORCH Use thelook_kpi_workflow for deterministic KPI extraction "
        "and kpi_glossary_specialist for formula definitions."
    ),
    tools=[
        kpi_workflow,  # Auto-wrapped in NodeTool because Workflow is a BaseNode.
        AgentTool(agent=glossary_agent, include_plugins=False),  # Zero deprecation warning.
    ],
)
```

### Snippet D: Inspecting Delegation Events and Patching `NodeTool` Offline (`l03_3`)

When testing a hybrid orchestrator (`LlmAgent(tools=[kpi_workflow, AgentTool(...)])`) offline in CI, `adk_lab.offline.patch_agent_models()` patches `root_agent` and `AgentTool.agent`, while `NodeTool` holds the wrapped `Workflow` on `tool.node`. Patching `tool.node` explicitly ensures inner workflow LLM nodes (`workflow_brief_writer`) use `ScriptedLlm` v2 without touching Vertex AI:

```python
from typing import Any

from google.adk.runners import InMemoryRunner, RunConfig
from google.genai import types
from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models


async def run_hybrid_delegation_offline(
    root_agent: Any,
    prompt: str,
    script: dict[str, Any],
) -> tuple[list[str], str]:
    """Runs a NodeTool + AgentTool orchestrator deterministically with zero cloud calls."""
    with offline_mode_context(True):
        llm = ScriptedLlm.from_script(script)
        patch_agent_models(root_agent, llm)
        for tool in getattr(root_agent, "tools", []) or []:
            wrapped_node = getattr(tool, "node", None)
            if wrapped_node is not None:
                patch_agent_models(wrapped_node, llm)

        runner = InMemoryRunner(agent=root_agent, app_name="l03_3_hybrid_test")
        session = await runner.session_service.create_session(
            app_name="l03_3_hybrid_test", user_id="analyst-ci"
        )
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        called_tools: list[str] = []
        final_text = ""

        async for ev in runner.run_async(
            user_id="analyst-ci",
            session_id=session.id,
            new_message=msg,
            run_config=RunConfig(max_llm_calls=12),
        ):
            for fc in ev.get_function_calls():
                called_tools.append(fc.name)
            if ev.is_final_response() and ev.content and ev.content.parts:
                final_text = "".join(p.text or "" for p in ev.content.parts)

        return called_tools, final_text
```

### Event Stream Anatomy Across All Three Delegation Patterns

Understanding the exact event sequence produced by `runner.run_async(...)` makes debugging multi-agent trajectories straightforward in both `adk web` and pytest:

| Event Step | `transfer_to_agent` (`l03_1`) | `mode="task"` (`l03_2`) | `NodeTool` + `AgentTool` (`l03_3`) |
| :---: | :--- | :--- | :--- |
| **1** | Coordinator emits `FunctionCall(transfer_to_agent, agent_name="bigquery_kpi_specialist")` | Coordinator emits `FunctionCall(sql_audit_worker, sql=..., max_mb=50)` | Coordinator emits `FunctionCall(thelook_kpi_workflow, category=...)` |
| **2** | ADK sets `event.actions.transfer_to_agent = "bigquery_kpi_specialist"` | Isolated `SingleFlow` worker runs `check_sql_dry_run` | `NodeTool` executes `extract_category_row -> workflow_brief_writer` |
| **3** | Specialist calls `query_thelook_revenue` and authors final response (`event.is_final_response() == True`) | Worker calls `finish_task(approved=..., estimated_mb=...)`; `FinishTaskTool` validates `SqlAuditReport` | Coordinator receives workflow output, optionally calls `kpi_glossary_specialist` (`AgentTool`), then authors final response |
| **4** | Coordinator never speaks again on that turn | Coordinator receives `FunctionResponse` and synthesizes the final response (`event.is_final_response() == True`) | Coordinator combines both tool outputs cleanly into one unified executive answer |

### Writing Non-Overlapping Specialist Descriptions

In `l03_1` and `l03_3`, Gemini routes using the exact `name` and `description` fields declared on each sub-agent or tool. Three rules keep routing accuracy near `100%`:

1. **Disjoint domain nouns:** Give `bigquery_kpi_specialist` quantitative metric nouns (*revenue, order counts, product categories, SQL slices*) and `policy_search_specialist` governance nouns (*return window, refund threshold, SLA, compliance policy*).
2. **Explicit negative boundaries when domains border each other:** If an SLA mentions query byte limits, specify in `policy_search_specialist.description` that it answers *written policy questions* rather than executing live BigQuery aggregations.
3. **Unique role markers in instructions:** Include concise role prefixes (`ROLE:BQ_SPECIALIST`, `ROLE:POLICY_SPECIALIST`, `ROLE:SQL_AUDIT_WORKER`) so both Cloud Logging telemetry and offline `ScriptedLlm` v2 `turns_by_agent` routing remain completely unambiguous.

### Module 03 Lesson-by-Lesson Progression Map

| Lesson Folder | Migrated From | Key ADK `2.15.0` Mechanism | Primary Offline Assertions | Live Smoke |
| :--- | :--- | :--- | :--- | :---: |
| `l03_1_llm_routing_with_transfer` | `routing_00_transfer_to_agent` | `transfer_to_agent` + `sub_agents` + optional `VertexAiSearchTool` | `transferred_to="bigquery_kpi_specialist"`, `tools_called=["transfer_to_agent", "query_thelook_revenue"]` | Yes |
| `l03_2_task_mode_delegation` | `../google-adk-advanced/task_mode_00_delegation` | `mode="task"` + `_TaskAgentTool(worker.name)` + `finish_task` + `SingleFlow` | `tools_called=["sql_audit_worker", "check_sql_dry_run", "finish_task"]`, `tools_not_called=["transfer_to_agent"]` | Optional |
| `l03_3_workflows_as_tools_and_decision_matrix` | *(new)* | `LlmAgent(tools=[kpi_workflow])` (`NodeTool`) + `AgentTool(..., include_plugins=False)` | `tools_called=["thelook_kpi_workflow", "kpi_glossary_specialist"]`, `0` deprecation warnings | Optional |

## 7. Failure Modes, Break-It Forensics & Security Controls

| Symptom / Exception | Root Cause in Code | Break-It Proof (`Stage 5`) | Remediation |
| :--- | :--- | :--- | :--- |
| Pydantic `ValidationError` on `LlmAgent(sub_agents=[wf])` | `Workflow` subclasses `BaseNode`, not `BaseAgent` | `l03_3` Stage 5 asserts `issubclass(Workflow, BaseAgent) is False` | Pass `Workflow` in `LlmAgent(tools=[wf])` (`NodeTool`). |
| Unknown prefixed task-request tool name | Prompt copied legacy fabricated naming convention | `l03_2` Stage 5 inspects `root_agent.tools` names | Reference the worker's exact `.name` (`"sql_audit_worker"`). |
| `DeprecationWarning: plugins argument in Runner` | `AgentTool(agent=...)` left default `include_plugins=True` | `l03_3` Stage 5 checks warning-free construction | Pass `include_plugins=False` explicitly on `AgentTool`. |
| `ValueError: Agent '...' not found` | Coordinator transferred to misspelled or unregistered name | `l03_1` Stage 5 triggers transfer to unknown name | Verify every agent name referenced in instructions matches `sub_agents`. |
| Worker leaks out of task scope via transfer | `mode="task"` worker lacked leaf flags | `l03_2` Stage 5 asserts `SingleFlow` and `_get_transfer_targets == []` | Set `sub_agents=[]`, `disallow_transfer_to_parent=True`, `disallow_transfer_to_peers=True`. |
| Invalid `finish_task` JSON output | Worker omitted required `SqlAuditReport` field | `l03_2` Stage 5 sends incomplete `finish_task` args | `FinishTaskTool` returns structured validation error so worker corrects payload. |
| Offline `NodeTool` hits live Vertex AI | `patch_agent_models()` did not recurse into `tool.node` | `l03_3` offline `runner_fn` patches `tool.node` | Explicitly patch `tool.node` when `offline=True`. |

### Security and Least-Privilege Boundaries for Module 03

- **Scope minimization via `mode="task"` and `NodeTool`:** Never pass full multi-turn analyst chat transcripts into internal SQL auditors or formula tools when a 2-field Pydantic `input_schema` suffices; narrower context lowers prompt-injection blast radius and cuts token cost.
- **Prevent unauthorized peer hopping:** Enable `disallow_transfer_to_peers=True` on specialists so policy-lookup agents cannot pivot laterally into BigQuery execution tools.
- **Trace privacy & caps:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, `RunConfig(max_llm_calls=12)`, and keyless `adk-intermediate-rt` IAM.

## 8. Architectural Decision Matrix, Testing & Observability

### Master Coordination Decision Matrix

| Architectural Requirement | Best Pattern | Why Not the Alternatives? |
| :--- | :--- | :--- |
| Deterministic multi-step KPI pipeline (`l01_1`–`l01_5`) | **`Workflow` DAG** | Lowest cost (`\$2.40 / 1K`), zero routing ambiguity, statically validated edges. |
| Open-ended analyst chat triggering a fixed multi-step pipeline (`l03_3`) | **`NodeTool` (`LlmAgent(tools=[wf])`)** | Combines conversational flexibility with deterministic inner graph execution and typed `input_schema`. |
| Stateless single-turn specialist helper (`l03_3`) | **`AgentTool(agent=spec, include_plugins=False)`** | Keeps parent in charge of final synthesis without `Workflow` boilerplate or `Runner(plugins=...)` deprecation warnings. |
| Audited sub-task returning strict Pydantic verdict (`l03_2`) | **`mode="task"` (`finish_task`)** | Enforces `input_schema` + `output_schema` + `SingleFlow` leaf isolation cleanly under `sub_agents`. |
| Multi-turn conversational handoff to domain specialist (`l03_1`) | **`transfer_to_agent` (`mode="chat"`)** | Specialist needs full chat context and speaks directly to the user for follow-up questions. |

### Deterministic Offline Testing and Observability

- **Role-tagged `ScriptedLlm` v2 (`turns_by_agent`):** Each coordinator and specialist carries an explicit instruction tag (`ROLE:TRIAGE_COORD`, `ROLE:BQ_SPECIALIST`, `ROLE:ANALYTICS_MANAGER`, `ROLE:SQL_AUDIT_WORKER`, `ROLE:HYBRID_ORCH`, `ROLE:WF_WRITER`, `ROLE:GLOSSARY`), allowing `offline_script.json` to script exact tool calls (`transfer_to_agent`, `sql_audit_worker`, `finish_task`, `thelook_kpi_workflow`) deterministically with `0` fake cache tokens.
- **Strict live-mode fake refusal:** `FakeBigQueryClient` refuses instantiation outside `--offline`, ensuring live smoke runs in `l03_1` query real `bigquery-public-data.thelook_ecommerce` tables.
- **Delegation observability:** Inspect `event.actions.transfer_to_agent`, `adk_lab.events.extract_tool_calls(events)`, and `event.is_final_response()` to trace every hop from coordinator to specialist and confirm zero unintended transfers.

### Cross-Workshop Migration Forensics (`task_mode_00_delegation` -> `l03_2`)

Learners who previously encountered `workshops/google-adk-advanced/task_mode_00_delegation/` will note that Stage 2 absorbs and fixes five concrete defects from that legacy lesson when moving it into `m03_multi_agent_delegation/l03_2_task_mode_delegation/`:

1. **Removed fabricated prefixed task-request tool name:** ADK `2.15.0` synthesizes `_TaskAgentTool` strictly under the worker's own `name` (`"sql_audit_worker"`), with zero custom prefix.
2. **Enforced strict `SingleFlow` leaf isolation:** Setting `disallow_transfer_to_parent=True`, `disallow_transfer_to_peers=True`, and `sub_agents=[]` ensures `_get_transfer_targets(sql_audit_worker) == []`.
3. **Aligned domain to TheLook Stage 2:** Replaced the disconnected toy code-review prompt with a BigQuery dry-run SQL audit (`SqlAuditRequest` -> `SqlAuditReport`) over `bigquery-public-data.thelook_ecommerce`.
4. **Removed anti-fake and warning violations:** Eliminated `has_api_key = True`, simulated `except` blocks, `sys.path.insert`, and uncalled `event.is_final_response` attribute reads.
5. **Preserved clean cross-workshop stub pointer:** The legacy path under `workshops/google-adk-advanced/` points directly to `m03_multi_agent_delegation/l03_2_task_mode_delegation/README.md` with zero lingering `.py` or `.env` files.

### End-to-End Offline Verification Commands for Module 03

```bash
# Run all three delegation lessons offline with DeprecationWarning visibility
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/demo.py --offline
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m03_multi_agent_delegation/l03_2_task_mode_delegation/demo.py --offline
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/demo.py --offline
```

## 9. Self-Check Review Questions & Official References

### Review Questions

1. **Why does `LlmAgent(sub_agents=[kpi_workflow])` raise a Pydantic `ValidationError` in ADK `2.15.0`, and how should you expose a `Workflow` to an `LlmAgent`?**
   <details><summary>Worked Answer</summary>
   `Workflow` subclasses `BaseNode`, not `BaseAgent` (`issubclass(Workflow, BaseAgent)` is `False`), whereas `LlmAgent.sub_agents` accepts only `BaseAgent` instances. Pass the workflow in `LlmAgent(tools=[kpi_workflow])` so `_wrap_base_node_as_tool()` wraps it automatically in a typed `NodeTool` backed by `Workflow.input_schema`.
   </details>

2. **In ADK `2.15.0`, what tool name does a coordinator call to invoke a `mode="task"` sub-agent named `sql_audit_worker`, and what tool does `sql_audit_worker` call to return its validated `SqlAuditReport`?**
   <details><summary>Worked Answer</summary>
   ADK synthesizes a `_TaskAgentTool` on the coordinator named strictly after the worker (`"sql_audit_worker"`, with zero added task prefix), and injects `FinishTaskTool` named `"finish_task"` onto `sql_audit_worker`, which validates arguments against `output_schema=SqlAuditReport`.
   </details>

3. **Why should you pass `include_plugins=False` when constructing `AgentTool(agent=glossary_agent, include_plugins=False)` on ADK `2.15.0`?**
   <details><summary>Worked Answer</summary>
   In ADK `2.15.0`, `AgentTool` defaults to `include_plugins=True`, which forwards plugins into an internal nested `Runner(plugins=...)` call and emits a `DeprecationWarning`. Setting `include_plugins=False` eliminates the warning cleanly.
   </details>

4. **When is `transfer_to_agent` worth its higher token cost (`\$8.59 / 1K`) compared to `mode="task"` (`\$6.08 / 1K`) or `NodeTool` (`\$4.43 / 1K`)?**
   <details><summary>Worked Answer</summary>
   Use `transfer_to_agent` when a front-door specialist genuinely needs full multi-turn conversational history and should take direct ownership of follow-up user turns (such as interactive BigQuery vs. policy triage). Whenever the delegate executes a bounded, schema-typed sub-task and the coordinator must synthesize the final answer, choose `mode="task"` or `NodeTool`.
   </details>

### Official Documentation

- [Agent Routing and Delegation](https://adk.dev/agents/routing/)
- [Multi-Agent Collaboration Patterns](https://adk.dev/workflows/collaboration/)
- [LLM Agents Guide](https://adk.dev/agents/llm-agents/)
- [ADK Agent Team Tutorial](https://adk.dev/tutorials/agent-team/)
- [ADK Multi-Tool Agent Tutorial](https://adk.dev/tutorials/multi-tool-agent/)
- [ADK 2.0 Architecture Overview](https://adk.dev/2.0/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
