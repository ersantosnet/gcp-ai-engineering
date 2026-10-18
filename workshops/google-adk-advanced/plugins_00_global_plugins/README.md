# 🔌 Lesson: Application-Wide Governance with Global Plugins (`BasePlugin`)

> ⏱️ **Estimated Time:** 30 mins | 📊 **Level:** Advanced | 💰 **Cost:** Free Tier / Vertex AI

## 💡 Why This Matters

While per-agent callbacks (`before_model_callback`, `before_tool_callback`) work well for single agents, enterprise multi-agent applications require **cross-cutting policies** that automatically apply to *every* agent, sub-agent, and tool in the `App`. ADK's **`BasePlugin`** architecture lets you register global interceptors once on `App(plugins=[...])`.

## 🎯 Learning Objectives

1. **Author Custom `BasePlugin` Classes:** Implement `before_model_callback`, `after_model_callback`, and `after_tool_callback` to collect unified telemetry and enforce guardrails across all agents.
2. **Compose Built-In ADK Plugins:** Attach `GlobalInstructionPlugin`, `ContextFilterPlugin(num_invocations_to_keep=...)`, and `SaveFilesAsArtifactsPlugin` to an `App`.

## 🌟 Architecture & Flow

```mermaid
flowchart LR
    User(["User Request"]) --> Runner["Runner(app=App(plugins=[...]))"]
    subgraph Plugins["Global App Plugin Chain"]
        P1["GlobalInstructionPlugin"]
        P2["ContextFilterPlugin"]
        P3["SaveFilesAsArtifactsPlugin"]
        P4["TelemetryAuditPlugin (Custom BasePlugin)"]
    end
    Runner --> Plugins --> Agent["FinOpsGovernanceAgent + Sub-Agents"]
```

## 🚀 How to Run

```bash
cd workshops/google-adk-advanced/plugins_00_global_plugins
uv run python agent_noweb.py --offline
```

## 📚 Official Documentation & References

- [Google ADK Plugins Guide](https://adk.dev/plugins/)
- [Google ADK Context Filter & Compaction](https://adk.dev/context/)
