# 📋 Google ADK 2.x Advanced Context, Plugins, Sandbox & Governance Cheatsheet (`google-adk-advanced`)

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference

---

## 1. Enterprise Production Capabilities Matrix (`google-adk 2.12+`)

| Capability | Primary Classes & Imports | Production Guidance |
| :--- | :--- | :--- |
| **Graph Suspension & Human-in-the-Loop** | `RequestInput`, `FunctionNode(rerun_on_resume=True)`, `ResumabilityConfig(is_resumable=True)`, `create_request_input_response` | Suspend long-running approvals deterministically and resume with the captured `interrupt_id`. |
| **Context Caching & Event Compaction** | `ContextCacheConfig(min_tokens=2048, ttl_seconds=1800)`, `EventsCompactionConfig(compaction_interval=4, overlap_size=1)` | Cuts repeated system-prompt input token costs by up to 90% and bounds multi-turn history growth. |
| **App-Wide Global Plugins** | `BasePlugin`, `GlobalInstructionPlugin`, `ContextFilterPlugin`, `SaveFilesAsArtifactsPlugin` | Register once on `App(plugins=[...])` so every agent, sub-agent, and tool inherits policy and telemetry hooks. |
| **On-Demand Progressive Skills** | `SkillToolset`, `load_skill_from_dir` (`google.adk.tools.skill_toolset`) | Exposes L1 skill summaries first and loads L2 `SKILL.md` instructions + L3 `references/` only when invoked. |
| **Managed Code Execution (`Agent Sandbox`)** | `AgentEngineSandboxCodeExecutor` (`google.adk.code_executors`) | Isolates LLM-generated Python/Bash inside ephemeral microVMs with zero host credential access. |
| **Agent Gateway, Policy Engine & Model Armor** | Natural Language Constraints (NLC), `sanitizeUserPrompt`, `sanitizeModelResponse` (`INSPECT_AND_BLOCK`) | Enforces zero-trust MCP egress controls and blocks prompt injection, jailbreaks, and PII leakage. |
