# Lecture 02 — Agentic Workflows, Subagents, Swarms & Cross-Runtime Protocols (`A2A` / `A2UI`)

> **Module Alignment:** [Module 02: Agentic Workflows, Swarms & Topologies](../02-agentic-workflows-swarms-and-topologies/README.md) | **Cross-Link:** [learning/16-agents-and-tool-use](../../../learning/16-agents-and-tool-use/README.md)

---

## 1. The 80/20 Law: Deterministic Workflows vs. Autonomous Agents

The single most expensive architectural mistake in AI engineering is deploying an open-ended autonomous ReAct loop or multi-agent swarm when the task's control flow is known ahead of time:

- **Deterministic DAG `Workflow` (`FunctionNode` + `AgentNode` + `JoinNode`):** Owns control flow in Python code and invokes LLMs only at bounded reasoning nodes. Captures **80%+ of enterprise use cases** with predictable latency, bounded cost, and `>98%` pass rate.
- **Autonomous `LlmAgent` Loop:** Owns its own control flow (`Thought -> Tool Call -> Observation`). Reserve for the **20%** of tasks where the sequence of steps depends dynamically on unpredictable discoveries (e.g., root-cause debugging across an unfamiliar repository).

---

## 2. Subagent Context Isolation, `run_workflow` & Shared-Board Swarms

1. **Subagent Context Isolation (`invoke_subagent`):** When a parent agent delegates a 15-step codebase search to a `research-google` or custom subagent running on `gemini-3.5-flash-lite` or `gemini-3.8-flash`, the `25,000` tokens of intermediate file reads stay inside the subagent's disposable context window. The parent (`gemini-4-argon`) receives only the `500`-token structured synthesis.
2. **Programmatic `run_workflow` (`parallel`, `race`, `retry`, `best_of`, `verify`):** When the orchestration itself is code—fanning out over 20 files concurrently (`parallel`), racing alternative strategies (`race`), or running adversarial verification (`verify`)—`run_workflow` executes a Python script with schema-validated `finish` outputs and zero interactive user prompts.
3. **Shared-Board `swarm` (`inherit`, `share`, `branch`):** Coordinates peer workers asynchronously via a shared message board, giving concurrent authors isolated working copies (`workspace="share"` or `"branch"`).

---

## 3. Distributed `A2A` (`AgentCard`) & Declarative `A2UI (v0.8 / v0.9)`

When agents cross team, repository, or cloud-project boundaries:
- **A2A Protocol:** Exposes a well-known `AgentCard` JSON contract (`/.well-known/agent.json`), `on_message_send` task lifecycle, and **SPIFFE Agent Identity (`principal://...`)** for zero-trust cross-service calls.
- **A2UI (`v0.8` & `v0.9`):** Separates data from presentation so remote agents return safe, declarative component trees (**Basic Catalog**: `Row`, `Column`, `Card`, `Modal`, `Tabs`, `ChoicePicker`; **Material Catalog**: `MaterialCard`, `MaterialDialog`, `MaterialTable`) rendered natively by the host UI.
