# Architecture 04 — Orchestration Topologies: DAG Workflows, Subagents, `run_workflow`, Swarms & A2A

> **Scope:** Structural comparison of the 6 execution topologies across determinism, context isolation, workspace modes (`inherit`, `share`, `branch`), and enterprise quotas.

---

## 1. Execution Topology Decision Graph

```mermaid
flowchart TD
    START["Incoming Engineering Task"] --> Q1{"Is control flow known ahead of time?"}
    Q1 -- "Yes (Fixed transformations & validations)" --> Q2{"Is any natural-language reasoning needed?"}
    Q2 -- "No (Pure parsing, math, SQL, CRUD)" --> T1["Topology 1: Deterministic Python / SQL Code ($0, <5ms, 100% Reliable)"]
    Q2 -- "Yes (80% Enterprise Sweet Spot)" --> T2["Topology 2: ADK 2.x Graph Workflow (FunctionNode + AgentNode + JoinNode)"]
    Q1 -- "No (Dynamic multi-step exploration)" --> Q3{"Does it fan out across many files or need peer debate?"}
    Q3 -- "Single bounded domain (<8 steps)" --> T3["Topology 3: Single Bounded LlmAgent + Harness Sensors (max_steps + idempotency)"]
    Q3 -- "Hierarchical specialist delegation" --> T4["Topology 4: Router + Isolated Subagents (invoke_subagent | flash_lite / flash / pro)"]
    Q3 -- "Code-driven map-reduce / best_of / verify" --> T5["Topology 5: Programmatic run_workflow (parallel, race, retry, best_of, verify)"]
    Q3 -- "Peer message-board or cross-runtime boundary" --> T6["Topology 6: Shared-Board Swarm (share/branch) or Cross-Runtime A2A + A2UI"]
```

---

## 2. Production Quotas & Workspace Isolation Boundaries

| Orchestration Topology | Context Window Isolation | Workspace Mode (`inherit` / `share` / `branch`) | Enterprise Structural Quotas |
| :--- | :--- | :--- | :--- |
| **ADK 2.x `Workflow` / Workflow Builder** | Shared typed state dictionary across DAG nodes | `inherit` (Single process) | Max **`100` nodes** per flow; max **`20` skills/actions** per node; explicit `RequestInput` / `Approval` HITL pauses. |
| **Hierarchical Subagents (`invoke_subagent`)** | **Full isolation** (Parent sees only final summary, saving `10k–50k` scratchpad tokens) | `inherit` (Read/research), `share` (Concurrent worktree), `branch` (Full isolated clone) | Max **`1`-level subagent depth** in managed Enterprise flows; max **`50` subagents** per chat root. Supports `Model` tier overrides (`flash_lite`, `flash`, `pro`) for **Cross-Tier Best-of-N** branch races. |
| **Agent Manager Worktree Fork (`/fork` + `New Worktree Mode`)** | **Independent forked conversation** per pane in **Split View** | Isolated Git worktree per candidate (`New Worktree Mode`) | Each Split View pane preserves its own **Model Selector** choice independently (e.g., **Gemini 3.1 Pro** vs. **Claude Sonnet 4.6**); promotes to ADK 2.x `AgentNode` $\to$ `JoinNode` $\to$ `PairwiseMetric` (`flipEnabled=True`) in production. |
| **Programmatic `run_workflow` (`advanced`)** | Each `agent(prompt, schema)` runs in an isolated context and returns validated JSON via `finish` | `inherit` or subagent-scoped | Bounded by `max_concurrency` and `with_timeout(awaitable, seconds)`. |
| **Cross-Runtime `A2A` + `A2UI (v0.8/v0.9)`** | Complete process, container, and IAM isolation (`RemoteA2aAgent` over HTTPS) | Independent remote microservice | Authenticated via **SPIFFE Agent Identity (`principal://...`)** and declarative `AgentCard` discovery. |

---

## 3. Related References
- [Cheatsheet 03: Workflow vs. Agent vs. Swarm vs. A2A Matrix](../cheatsheets/03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md)
- [Module 02.1: Deterministic Workflows vs. Autonomous Agents](../02-agentic-workflows-swarms-and-topologies/01_deterministic_workflows_vs_autonomous_agents/README.md)
- [Module 02.3: Programmatic Workflows, Swarms & HITL](../02-agentic-workflows-swarms-and-topologies/03_programmatic_workflows_swarms_and_hitl/README.md)
