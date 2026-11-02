# 📦 Module 02 — Agentic Workflows, Subagents, Swarms & Cross-Runtime Protocols

> **Executive References:** [Synthesis Lecture](../lectures/02_agentic_workflows_subagents_swarms_and_protocols.md) • [Architecture Blueprint](../architectures/04_workflow_vs_agent_vs_subagent_vs_swarm_topologies.md) • [Decision Matrix Cheatsheet](../cheatsheets/03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md) • [Foundational Applied AI Track](../../../learning/16-agents-and-tool-use/README.md)

---

## 1. Module Overview & Architectural Flow

```mermaid
flowchart LR
    L1["02.1: Deterministic DAG Workflows vs. Autono"] --> L2["02.2: Subagent Context Isolation, Model Tier"]
    L2 --> L3["02.3: Programmatic `run_workflow` (`parallel"]
    L3 --> L4["02.4: Cross-Runtime A2A (`AgentCard` + SPIFF"]
```

---

## 2. Sub-Module Lesson Catalog (`4` Runnable Lessons)

| Lesson | Directory | Core Engineering Build | Key Tradeoff Analyzed |
| :---: | :--- | :--- | :--- |
| **`02.1`** | [`01_deterministic_workflows_vs_autonomous_agents`](01_deterministic_workflows_vs_autonomous_agents/README.md) | Comparing pure Python pipelines, ADK 2.x graph `Workflow`s (`FunctionNode`, `AgentNode`, `JoinNode`), and bounded ReAct `LlmAgent`s with compounding error math ($p^k$) and SHA-256 idempotency keys. | Predictable DAG `Workflow`s (`80%` enterprise sweet spot, `<2s` p99) vs. open-ended autonomous loops (`20%` novel discovery tasks). |
| **`02.2`** | [`02_subagents_context_isolation_and_workspaces`](02_subagents_context_isolation_and_workspaces/README.md) | Delegating noisy exploration to isolated subagents (`invoke_subagent`), routing across `gemini-3.5-flash-lite` / `gemini-3.8-flash` / `gemini-4-argon`, isolating workspaces (`inherit`, `share`, `branch`), and choosing between `invoke_subagent` branch racing vs. Agent Manager `/fork` + `New Worktree Mode` + Split View for Multi-Model Best-of-N comparison. | Quadratic token growth in a single monolithic agent vs. isolated subagent context windows with structured synthesis handoffs and cross-model isolated branches. |
| **`02.3`** | [`03_programmatic_workflows_swarms_and_hitl`](03_programmatic_workflows_swarms_and_hitl/README.md) | Code-driven multi-agent orchestration via Antigravity `run_workflow` (`parallel`, `race`, `retry`, `best_of`, `verify`), sensor-gated Multi-Model Best-of-N evaluation (`flipEnabled` position-bias elimination + FinOps tie-breaking), shared-board `swarm` + stall monitor, and `RequestInput` / `Approval` HITL gates. | Deterministic Python orchestration & sensor-gated Best-of-N judging (`run_workflow`, zero extra user prompts) vs. asynchronous peer message-board coordination (`swarm`). |
| **`02.4`** | [`04_cross_runtime_a2a_agent_cards_and_a2ui`](04_cross_runtime_a2a_agent_cards_and_a2ui/README.md) | Connecting distributed microservices via the Agent2Agent (`A2A`) protocol (`AgentCard`, SPIFFE `principal://...`) and rendering safe declarative UIs via **A2UI (`v0.8`/`v0.9`)** Basic (`Row`, `Column`, `Card`, `Modal`, `Tabs`, `ChoicePicker`) and Material (`MaterialCard`, `MaterialDialog`, `MaterialTable`) catalogs. | In-process subagent calls (`0` network overhead) vs. cross-team/cross-framework (`ADK <-> LangGraph`) process & IAM isolation with declarative A2UI surfaces. |

---

## 3. Running This Module Locally (`$0` Default `--dry-run`)

```bash
# Run all demo.py and solution.py scripts in Module 02
for d in 02-agentic-workflows-swarms-and-topologies/*/; do
  ../.venv/bin/python "$d/demo.py" --dry-run
  ../.venv/bin/python "$d/solution.py"
done
```
