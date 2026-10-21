# 📦 `harness_pack/` — Reference Antigravity Plugin, Skills, 6-Event Hooks, Sidecar & Dual-Transport `FastMCP` Bundle

This directory contains a complete, standards-compliant **Google Antigravity Plugin Bundle** used across Modules `03`, `04`, `05`, and `06` of [`workshops/ai-native-harness-engineering/`](../README.md).

---

## 1. Bundle Anatomy

| Component | Path | Specification Demonstrated |
| :--- | :--- | :--- |
| **Plugin Manifest** | [`plugin.json`](plugin.json) | Namespaced Antigravity plugin metadata (`name`, `title`, `version`, `description`) and collision-safe bundling. |
| **Always-On Rule** | [`rules/AGENTS.md`](rules/AGENTS.md) | Compact `<2 KB` `always_on` workspace rule preserving the `20,000`-token `defaultRulesBudget` and `<24 KB` file cap. |
| **Model-Decision Rule** | [`rules/01-mcp-and-security-gate.md`](rules/01-mcp-and-security-gate.md) | On-demand `trigger: model_decision` rule (`~35` startup index tokens) activated only when editing MCP or security code. |
| **Progressive Skills (`3`)** | [`skills/architecture-adr-auditor/SKILL.md`](skills/architecture-adr-auditor/SKILL.md)<br/>[`skills/mcp-schema-slimmer/SKILL.md`](skills/mcp-schema-slimmer/SKILL.md)<br/>[`skills/release-readiness-gate/SKILL.md`](skills/release-readiness-gate/SKILL.md) | 3-Tier Progressive Disclosure (`~40` tok metadata $\to$ `SKILL.md` body $\to$ `references/*.md` & executable `scripts/*.py`). |
| **6-Event Lifecycle Hooks** | [`hooks.json`](hooks.json) + `hook_scripts/*.py` | Deterministic handlers for `SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `PostInvocation`, and `Stop`. |
| **Custom Markdown Subagent** | [`agents/architecture-critic.md`](agents/architecture-critic.md) | `# ` H1 section-split custom agent (`Description`, `SystemPrompt`, `EnableWriteTools: false`). |
| **Runnable AuxPane Sidecar** | [`sidecars/harness_inspector/sidecar.json`](sidecars/harness_inspector/sidecar.json) | Executable backend server (`server.py`) listening on `ANTIGRAVITY_SIDECAR_WEB_PORT` + adaptive host-themed UI (`index.html`). |
| **Dual-Transport MCP Server** | [`mcp_config.json`](mcp_config.json) + `mcp_server/server.py` | Working `FastMCP` server supporting both `stdio` and Stateless `Streamable HTTP` (`/mcp`) across Tools, Resources, and Prompts. |
