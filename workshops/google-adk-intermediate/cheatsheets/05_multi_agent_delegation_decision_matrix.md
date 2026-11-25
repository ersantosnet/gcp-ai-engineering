# Cheatsheet 05: Multi-Agent Delegation Decision Matrix (ADK `2.15.0`)

Architectural decision rules and verified ADK `2.15.0` syntax for selecting among `Workflow` graphs, `NodeTool` (`LlmAgent(tools=[workflow])`), `AgentTool`, `mode="task"` (`finish_task`), and `transfer_to_agent` in Module M03.

- **Companion material:** [Lecture 03](../lectures/03_multi_agent_delegation_and_hybrid_coordination.md) | [Architecture 03](../architectures/03_multi_agent_delegation_and_node_tool_topology.md) | [Cheatsheets Index](./README.md)

## Five-Pattern Coordination Decision Matrix

| Pattern | Control Owner | Conversation History Visible to Worker | Schema Contract | Best Production Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **`Workflow` DAG** (`google.adk.workflow`) | Deterministic Python edges | Explicit via `ctx.state` / `node_input` | `input_schema`, `output_schema`, `state_schema` | Repeatable KPI pipelines, fan-out/join, cyclic SQL verification |
| **`NodeTool`** (`LlmAgent(tools=[wf])`) | LLM chooses when to call deterministic graph | Scoped tool arguments (`Workflow.input_schema`) | Pydantic `input_schema` -> graph output | Conversational analyst invoking a fixed multi-step pipeline on demand |
| **`AgentTool`** (`AgentTool(agent=spec, include_plugins=False)`) | Parent LLM retains control and synthesizes | Isolated child invocation (`request` string or `input_schema`) | Optional `input_schema` / `output_schema` | Calling a specialist `LlmAgent` (glossary, SQL explainer) as a stateless tool |
| **`mode="task"`** (`LlmAgent(..., mode="task")`) | Parent calls synthesized tool named `worker.name`; worker returns via `finish_task` | Isolated task invocation (`SingleFlow` leaf) | Strict Pydantic `input_schema` + `output_schema` | Audited sub-tasks (SQL dry-run review) requiring structured JSON sign-off |
| **`transfer_to_agent`** (`mode="chat"`, default) | Sub-agent takes over the conversation turn | Full shared session history | Free-form conversational turn | Front-door triage routing directly to domain specialists (BigQuery vs. Policy) |

## Verified ADK `2.15.0` Rules and Invariants

| Rule | Exact ADK `2.15.0` Behavior | Failure Mode If Violated |
| :--- | :--- | :--- |
| **`Workflow` is a `BaseNode`, NOT a `BaseAgent`** | `issubclass(Workflow, BaseAgent)` is `False`. Pass `Workflow` in `LlmAgent(tools=[wf])` so `_wrap_base_node_as_tool()` wraps it into **`NodeTool`**. | Passing `LlmAgent(sub_agents=[wf])` raises Pydantic `ValidationError`. |
| **`AgentTool` zero-deprecation flag** | Always pass `AgentTool(agent=specialist, include_plugins=False)` for `BaseAgent` specialists. | Default `include_plugins=True` triggers an internal `Runner(plugins=...)` `DeprecationWarning` in ADK `2.15.0`. |
| **`mode="task"` tool names** | Parent receives a synthesized `_TaskAgentTool` named **`sub_agent.name`** (with zero added task prefix). Worker receives **`finish_task`** (`FinishTaskTool`). | Prompting the coordinator to call a prefixed task-request name instead of `sub_agent.name` causes tool-not-found errors. |
| **`mode="task"` leaf-agent invariant** | Task workers MUST be leaf agents (`sub_agents=[]`, `disallow_transfer_to_parent=True`, `disallow_transfer_to_peers=True`), running under `SingleFlow`. | Attaching nested sub-agents or enabling transfers breaks task-mode isolation. `RemoteA2aAgent(mode="task")` cannot be used as a `Workflow` node. |
| **Single-parent & reserved name rules** | Each agent instance can belong to only one `sub_agents` list. The agent name `"user"` is reserved by ADK. | Reusing the same agent instance across two parents or naming an agent `"user"` raises `ValueError`. |

## Pattern A: `transfer_to_agent` Conversational Routing (`l03_1`)

Use `sub_agents=[...]` with clear, non-overlapping `description` strings. Control return handoffs via `disallow_transfer_to_parent` and `disallow_transfer_to_peers`.

```python
from google.adk.agents import LlmAgent

bigquery_kpi_specialist = LlmAgent(
    name="bigquery_kpi_specialist",
    model="gemini-3.8-flash",
    description="Answers quantitative TheLook revenue, orders, and category KPI questions.",
    instruction="Use query_thelook_revenue to answer quantitative TheLook questions concisely.",
    tools=[query_thelook_revenue],
)

policy_search_specialist = LlmAgent(
    name="policy_search_specialist",
    model="gemini-3.8-flash",
    description="Answers TheLook return policy, SLA, and refund approval questions.",
    instruction="Answer TheLook policy and SLA questions using lookup_thelook_policy.",
    tools=[lookup_thelook_policy],
)

root_agent = LlmAgent(
    name="thelook_triage_coordinator",
    model="gemini-3.8-flash",
    description="Routes TheLook analyst requests to the BigQuery or Policy specialist.",
    instruction=(
        "Route revenue and order KPI questions to bigquery_kpi_specialist and "
        "return-policy or SLA questions to policy_search_specialist via transfer_to_agent."
    ),
    sub_agents=[bigquery_kpi_specialist, policy_search_specialist],
)
```

## Pattern B: `mode="task"` Typed Leaf Worker with `finish_task` (`l03_2`)

```python
from pydantic import BaseModel, Field
from google.adk.agents import LlmAgent


class SqlAuditRequest(BaseModel):
    sql: str = Field(description="BigQuery Standard SQL to audit.")
    max_mb: int = Field(default=50, description="Dry-run scan cap in MB.")


class SqlAuditReport(BaseModel):
    approved: bool
    estimated_mb: float
    issues: list[str]
    recommendation: str


sql_audit_worker = LlmAgent(
    name="sql_audit_worker",
    model="gemini-3.8-flash",
    description="Audits TheLook BigQuery SQL for read-only safety and scan compliance.",
    instruction=(
        "Call check_sql_dry_run on the SQL, then call finish_task with "
        "approved, estimated_mb, issues, and recommendation."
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
    model="gemini-3.8-flash",
    instruction="Delegate SQL audits to sql_audit_worker and present the structured report.",
    sub_agents=[sql_audit_worker],
)
```

## Pattern C: Hybrid `NodeTool` (`tools=[wf]`) + `AgentTool` (`l03_3`)

```python
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.adk.workflow import START, Workflow
from pydantic import BaseModel


class KpiWorkflowInput(BaseModel):
    category: str


kpi_workflow = Workflow(
    name="thelook_kpi_workflow",
    description="Deterministic 2-step KPI extract and summary workflow.",
    input_schema=KpiWorkflowInput,
    edges=[(START, extract_category_row, workflow_brief_writer)],
)

root_agent = LlmAgent(
    name="thelook_hybrid_orchestrator",
    model="gemini-3.8-flash",
    instruction="Use thelook_kpi_workflow for KPI extraction and kpi_glossary_specialist for formulas.",
    tools=[kpi_workflow, AgentTool(agent=glossary_agent, include_plugins=False)],
)
```

## Offline Testing Note for `NodeTool` (`adk_lab.offline`)

When testing an `LlmAgent(tools=[kpi_workflow])` offline with `adk_lab.offline.ScriptedLlm`, verify that every LLM node inside the wrapped `NodeTool.node` receives the active `ScriptedLlm` instance:

```python
from adk_lab.offline import ScriptedLlm, patch_agent_models

if isinstance(getattr(root_agent, "model", None), ScriptedLlm):
    for tool in getattr(root_agent, "tools", []) or []:
        wrapped = getattr(tool, "node", None)
        if wrapped is not None:
            patch_agent_models(wrapped, root_agent.model)
```

## Official Documentation

- [Agent Routing and Delegation](https://adk.dev/agents/routing/)
- [Multi-Agent Collaboration Patterns](https://adk.dev/workflows/collaboration/)
- [LLM Agents Guide](https://adk.dev/agents/llm-agents/)
- [ADK Agent Team Tutorial](https://adk.dev/tutorials/agent-team/)
- [ADK 2.0 Architecture Overview](https://adk.dev/2.0/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
