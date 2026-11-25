# Architecture 03: Multi-Agent Delegation and `NodeTool` Topology (`m03_multi_agent_delegation`)

Architecture Decision Record (ADR) for Module 03 (`l03_1`–`l03_3`), defining the structural boundaries between conversational `transfer_to_agent` handoffs, isolated `mode="task"` leaf workers (`finish_task`), and hybrid `LlmAgent(tools=[workflow])` (`NodeTool`) + `AgentTool` orchestration.

- **Module covered:** `m03_multi_agent_delegation/` (`l03_1`–`l03_3`)
- **Companion material:** [Lecture 03](../lectures/03_multi_agent_delegation_and_hybrid_coordination.md) | [Cheatsheet 05](../cheatsheets/05_multi_agent_delegation_decision_matrix.md) | [Architectures Index](./README.md)

## 1. Context and Scope

Not every analytical workflow belongs inside a rigid static graph. Front-door TheLook requests mix open-ended policy questions, ad-hoc BigQuery revenue slices, structured SQL compliance audits, and repeatable multi-step KPI extractions. Putting all tools on a single monolithic `LlmAgent` bloats prompt instructions, dilutes tool selection accuracy, and exposes unrelated tools across trust boundaries.

Module 03 separates multi-agent coordination into three distinct ADK `2.15.0` architectural patterns:

1. **Conversational Delegation (`l03_1`):** `thelook_triage_coordinator` transfers turn ownership to `bigquery_kpi_specialist` or `policy_search_specialist` via `transfer_to_agent`.
2. **Typed Sub-Task Isolation (`l03_2`):** `thelook_analytics_manager` invokes `sql_audit_worker` (`mode="task"`) through an ADK-synthesized `_TaskAgentTool` named `sql_audit_worker`; the leaf worker validates SQL and returns a Pydantic `SqlAuditReport` via `finish_task`.
3. **Hybrid Deterministic + Autonomous Composition (`l03_3`):** `thelook_hybrid_orchestrator` invokes a deterministic `Workflow` directly as a **`NodeTool`** (`tools=[kpi_workflow]`) alongside a stateless `AgentTool(agent=glossary_agent, include_plugins=False)`.

## 2. System Topology

```mermaid
flowchart TB
    USER["Analyst Request"] --> P1["Pattern A: transfer_to_agent (l03_1)<br/>thelook_triage_coordinator"]
    USER --> P2["Pattern B: mode='task' (l03_2)<br/>thelook_analytics_manager"]
    USER --> P3["Pattern C: Hybrid Tools (l03_3)<br/>thelook_hybrid_orchestrator"]

    subgraph CHAT["Conversational Handoff (Shared Session History)"]
        P1 -->|"transfer_to_agent"| BQ_SP["bigquery_kpi_specialist<br/>BigQuery KPI Tool"]
        P1 -->|"transfer_to_agent"| POL_SP["policy_search_specialist<br/>Policy Lookup / Vertex AI Search"]
    end

    subgraph TASK["Isolated Task Sub-Agent (SingleFlow Leaf)"]
        P2 -->|"_TaskAgentTool('sql_audit_worker')<br/>input_schema=SqlAuditRequest"| AUDIT["sql_audit_worker (mode='task')<br/>disallow_transfer_to_parent=True<br/>disallow_transfer_to_peers=True"]
        AUDIT -->|"finish_task(SqlAuditReport)"| P2
    end

    subgraph HYBRID["Workflow-as-Tool + AgentTool"]
        P3 -->|"NodeTool (auto-wrapped BaseNode)<br/>input_schema=KpiWorkflowInput"| WF["thelook_kpi_workflow<br/>extract_category_row -> brief_writer"]
        P3 -->|"AgentTool(include_plugins=False)"| GLOSS["kpi_glossary_specialist<br/>Stateless Formula Lookup"]
        WF --> P3
        GLOSS --> P3
    end
```

## 3. Runtime Sequence (`mode="task"` vs. `NodeTool` Control Return)

Unlike `transfer_to_agent` (where the specialist authors the final turn directly), both `mode="task"` and `NodeTool` return structured results to the parent coordinator, which retains control of final response synthesis.

```mermaid
sequenceDiagram
    participant User as Analyst
    participant Mgr as thelook_analytics_manager
    participant TaskTool as _TaskAgentTool(sql_audit_worker)
    participant Worker as sql_audit_worker (mode='task', SingleFlow)
    participant BQ as BigQuery Dry-Run

    User->>Mgr: Audit CROSS JOIN query against 50 MB cap
    Mgr->>TaskTool: function_call sql_audit_worker(sql=..., max_mb=50)
    Note over TaskTool: Validates SqlAuditRequest Pydantic schema
    TaskTool->>Worker: Isolated invocation (zero transfer targets)
    Worker->>BQ: check_sql_dry_run(sql)
    BQ-->>Worker: estimated_mb = 238.4 MB
    Worker->>Worker: finish_task(approved=False, estimated_mb=238.4, issues=[...])
    Note over Worker: FinishTaskTool validates SqlAuditReport schema
    Worker-->>TaskTool: validated SqlAuditReport JSON
    TaskTool-->>Mgr: FunctionResponse(SqlAuditReport)
    Mgr-->>User: Final executive rejection & rewrite guidance
```

## 4. Control-Plane, Data-Plane, and Class Hierarchy Contracts

| Primitive | ADK Base Class | Valid Attachment Point | Control Returns to Parent? | Verified `2.15.0` Guardrail |
| :--- | :--- | :--- | :---: | :--- |
| `LlmAgent` (`mode="chat"`) | `BaseAgent` | `LlmAgent(sub_agents=[...])` | No (sub-agent answers turn) | Single-parent rule; `"user"` is a reserved agent name |
| `LlmAgent` (`mode="task"`) | `BaseAgent` | `LlmAgent(sub_agents=[worker])` | **Yes** (via `_TaskAgentTool` named `worker.name`) | Must be a leaf (`sub_agents=[]`, `disallow_transfer_to_parent/peers=True`); worker calls `finish_task` |
| `Workflow` | `BaseNode` (**not** `BaseAgent`) | **`LlmAgent(tools=[wf])`** (`NodeTool`) | **Yes** (graph output returned as tool result) | Passing `Workflow` to `sub_agents` raises Pydantic `ValidationError` |
| `AgentTool` | `BaseTool` | `LlmAgent(tools=[AgentTool(..., include_plugins=False)])` | **Yes** (child output returned as tool result) | Pass `include_plugins=False` to avoid internal `Runner(plugins=...)` `DeprecationWarning` |

## 5. Architectural Trade-Offs and Anti-Patterns

| Decision | Chosen Pattern (ADK `2.15.0`) | Rejected Anti-Pattern | Rationale |
| :--- | :--- | :--- | :--- |
| **Nesting a `Workflow` under an LLM** | `LlmAgent(tools=[kpi_workflow])` (`NodeTool`) with `input_schema` | `LlmAgent(sub_agents=[wf])` or wrapping `Workflow` in `AgentTool` | `_wrap_base_node_as_tool()` natively adapts `BaseNode` workflows into typed tools without `BaseAgent` type errors. |
| **Audited sub-tasks** | `mode="task"` leaf worker with `input_schema` + `output_schema` + `finish_task` | Prompting coordinator to call a fabricated prefixed task-request tool name | ADK `2.15.0` names the parent's tool strictly after `worker.name` and rejects unknown tool calls. |
| **Specialist isolation** | Use `mode="task"` or `AgentTool` when worker must not see unrelated chat turns | Always using `transfer_to_agent` for internal helper tasks | `transfer_to_agent` forwards full conversation history (higher token spend and wider prompt surface) and hands away final response formatting. |
| **Optional Vertex AI Search** | Activate `VertexAiSearchTool` when `VERTEX_AI_SEARCH_DATA_STORE_ID` is set; use deterministic TheLook policy lookup otherwise | Hardcoding a private datastore ID or crashing when Basics datastore is absent | Keeps `l03_1` live-smoke runnable on any project without hidden cross-workshop datastore dependencies. |

## 6. Verification and Break-It Contract

1. **`l03_1`:** Verifies `transfer_to_agent` routes quantitative prompts to `bigquery_kpi_specialist` (`query_thelook_revenue` called) and policy prompts to `policy_search_specialist`. Stage 5 verifies transferring to an unknown agent name raises `ValueError`.
2. **`l03_2`:** Verifies `tools_called == ["sql_audit_worker", "check_sql_dry_run", "finish_task"]` with `tools_not_called == ["transfer_to_agent"]`. Stage 5 inspects `root_agent.tools` and `sql_audit_worker._llm_flow` to prove the coordinator exposes strictly `["sql_audit_worker"]` matching `worker.name`, `SingleFlow` leaf isolation holds, and invalid `finish_task` arguments trigger schema validation feedback.
3. **`l03_3`:** Verifies both `thelook_kpi_workflow` (`NodeTool`) and `kpi_glossary_specialist` (`AgentTool`) run in one hybrid session with `0` deprecation warnings. Stage 5 confirms `issubclass(Workflow, BaseAgent) is False` and `LlmAgent(sub_agents=[kpi_workflow])` raises Pydantic `ValidationError`.

## 7. Token Overhead, Trust Boundaries, and Offline Testing Contract

Each delegation pattern trades off token cost, prompt context visibility, and coordinator authority. Using `adk_lab/pricing.json` (`gemini-3.8-flash` at `\$0.75/1M` input and `\$3.75/1M` output tokens), the reference profile below quantifies per-1,000-request spend for the Stage 2 TheLook workload:

| Orchestration Pattern | Avg LLM Turns | Input Tokens / Run | Output Tokens / Run | Est. USD / 1,000 Runs | Context Exposure Boundary |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`Workflow` DAG** (Module 01) | `1.0` | `1,600` | `320` | `\$2.40` | Minimal explicit `ctx.state` keys only |
| **`NodeTool` (`tools=[wf]`)** (`l03_3`) | `2.2` | `3,100` | `560` | `\$4.43` | Scoped `KpiWorkflowInput` Pydantic payload only |
| **`mode="task"` (`finish_task`)** (`l03_2`) | `3.0` | `4,400` | `740` | `\$6.08` | Strict `SingleFlow` leaf; sees only `SqlAuditRequest` |
| **`transfer_to_agent`** (`l03_1`) | `3.8` | `6,200` | `1,050` | `\$8.59` | Full shared conversational history forwarded to specialist |

### Trust-Boundary and Testing Rules

- **Prevent lateral specialist hops:** Set `disallow_transfer_to_peers=True` on domain specialists whenever the front-door coordinator must remain the sole router. On `mode="task"` workers, set both `disallow_transfer_to_parent=True` and `disallow_transfer_to_peers=True` with `sub_agents=[]` so ADK enforces `SingleFlow` leaf execution.
- **Avoid `RemoteA2aAgent(mode="task")` inside `Workflow`:** ADK `2.15.0` prohibits placing a task-mode `RemoteA2aAgent` directly as a `Workflow` node; invoke remote A2A specialists via `google-adk-advanced` patterns instead.
- **Offline `NodeTool` model patching:** In `l03_3/demo.py`, `adk_lab.offline.patch_agent_models()` traverses `tool.agent` (`AgentTool`) automatically, while `NodeTool` stores its wrapped workflow on `tool.node`. Patch `tool.node` explicitly in `runner_fn` when `offline=True` so inner workflow LLM nodes run against `ScriptedLlm` v2 without touching Vertex AI.
- **Zero cross-workshop datastore coupling:** In `l03_1`, `policy_search_specialist` activates `VertexAiSearchTool` only when `VERTEX_AI_SEARCH_DATA_STORE_ID` is populated in the environment, falling back cleanly to `lookup_thelook_policy` so live smoke runs never depend on optional Basics infrastructure.

## 8. Failure-Mode Diagnostics and Verification Commands

| Observed Symptom | Root Architectural Cause | Verified ADK `2.15.0` Fix |
| :--- | :--- | :--- |
| Pydantic `ValidationError` adding a `Workflow` to `sub_agents` | `Workflow` inherits from `BaseNode`, not `BaseAgent` | Pass the workflow in `LlmAgent(tools=[kpi_workflow])` so ADK creates a `NodeTool` automatically |
| Coordinator hallucinates a prefixed task-request tool name | Legacy prompt assumed a fabricated prefixed naming convention instead of `worker.name` | Reference the exact synthesized `_TaskAgentTool` name matching `sql_audit_worker.name` (`"sql_audit_worker"`) |
| `DeprecationWarning: plugins argument in Runner is deprecated` on `AgentTool` | Default `AgentTool(include_plugins=True)` forwards plugins to an internal nested `Runner` | Explicitly construct `AgentTool(agent=glossary_agent, include_plugins=False)` |
| Task worker attempts `transfer_to_agent` back to parent | Missing leaf constraints on `mode="task"` sub-agent | Set `sub_agents=[]`, `disallow_transfer_to_parent=True`, and `disallow_transfer_to_peers=True` to enforce `SingleFlow` |
| Wrong specialist chosen by `thelook_triage_coordinator` | Overlapping or vague `description` strings on `sub_agents` | Write mutually exclusive `description` contracts specifying quantitative BigQuery KPIs vs. return/SLA policy docs |

```bash
# Run all three Module 03 delegation patterns offline with zero deprecation warnings
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/demo.py --offline
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m03_multi_agent_delegation/l03_2_task_mode_delegation/demo.py --offline
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix/demo.py --offline
```

### Decision Rule Summary for Architects

1. Choose **`Workflow`** when execution order, fan-out width, and exit thresholds are known in code.
2. Choose **`NodeTool`** (`LlmAgent(tools=[wf])`) when an open-ended analyst agent must invoke a verified deterministic pipeline as a typed tool.
3. Choose **`mode="task"`** (`finish_task`) when an isolated leaf worker must return a Pydantic-validated JSON verdict (`SqlAuditReport`) to the coordinator.
4. Choose **`transfer_to_agent`** only when the specialist should take direct conversational ownership of the user turn with shared history.

## Official Documentation

- [Agent Routing and Delegation](https://adk.dev/agents/routing/)
- [Multi-Agent Collaboration Patterns](https://adk.dev/workflows/collaboration/)
- [LLM Agents Guide](https://adk.dev/agents/llm-agents/)
- [ADK Agent Team Tutorial](https://adk.dev/tutorials/agent-team/)
- [ADK Multi-Tool Agent Tutorial](https://adk.dev/tutorials/multi-tool-agent/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
