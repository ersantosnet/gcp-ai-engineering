# 📋 Google ADK 2.x Multi-Agent & `Workflow` Orchestration Cheatsheet (`google-adk-intermediate`)

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference

---

## 1. ADK 2.0 Graph `Workflow` vs. Deprecated 1.x Workflow Agents

| Orchestration Pattern | ADK 2.0+ Recommended API (`google.adk.workflows`) | Legacy 1.x API (`@deprecated` in ADK 2.0+) |
| :--- | :--- | :--- |
| **Deterministic Sequential Pipeline** | `Workflow(edges=[(node_a, node_b), (node_b, END)])` | `SequentialAgent(sub_agents=[...])` *(Deprecated)* |
| **Concurrent Fan-Out + Fan-In** | `Workflow` with `ParallelWorker` / multi-edge fan-out (`("START", [worker_a, worker_b])`) -> `JoinNode` | `ParallelAgent(sub_agents=[...])` *(Deprecated)* |
| **Bounded Iterative Refinement Loop** | `Workflow` with conditional edge tuple `(critic_node, refine_node, should_continue)` | `LoopAgent(sub_agents=[...], max_iterations=N)` *(Deprecated)* |
| **Nesting Inside `LlmAgent.sub_agents`** | Wrap `Workflow` inside an `AgentTool` or custom `BaseAgent` (since `Workflow` is not a `BaseAgent` subclass). | Direct `sub_agents=[SequentialAgent(...)]` |
| **Lifecycle Guardrails (`Callbacks`)** | `before_agent_callback`, `before_model_callback`, `before_tool_callback`, `after_tool_callback` | Return `None` to proceed, or return `Content` / `LlmResponse` / `dict` to short-circuit execution. |
