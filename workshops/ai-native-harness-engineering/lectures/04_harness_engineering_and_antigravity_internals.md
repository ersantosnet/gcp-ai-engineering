# Lecture 04 — Harness Engineering & Google Antigravity Internals

> **Module Alignment:** [Module 04: Harness Engineering & Google Antigravity](../04-harness-engineering-and-antigravity/README.md)

---

## 1. What Is Harness Engineering?

Coined across modern agentic systems engineering (OpenAI Codex, Martin Fowler's *Guides & Sensors*, Anthropic, and Google Antigravity), **Harness Engineering** is the discipline of designing the deterministic environment, context compiler, tool sandboxes, and verification feedback loops that wrap a frontier model:

- **Feed-Forward Guides:** `AGENTS.md`, `.agents/rules/*.md`, `SKILL.md`, and `PreInvocation`/`PreToolUse` hooks that narrow the action space *before* tool execution.
- **Feedback Sensors:** `PostToolUse` AST/architectural linters (`overwriteResult`) and `Stop` Definition-of-Done hooks (`decision: "continue"`) that inspect reality *after* an action and force deterministic self-correction before the user ever sees a broken result.

---

## 2. Inside Antigravity's Customization Engine

### `.agents/` vs. `.gemini/` — Scope Separation & The Cross-Tool Bridge Pattern
A frequent question when configuring Google Antigravity is whether to place files in **`.agents/`** or **`.gemini/`**:
- **Workspace Customizations (`<workspace>/.agents/`, legacy alias `.agent/`):** All project-level `rules/`, `skills/`, `agents/`, `plugins/`, `hooks.json`, `mcp_config.json`, and JSON manifests (`rules.json`, `skills.json`, `agents.json`, `plugins.json`) belong in **`.agents/`** (alongside directory walk-up `AGENTS.md` / `GEMINI.md` files). **Antigravity does NOT auto-discover `<workspace>/.gemini/{rules,skills,agents,hooks.json}`.**
- **The Single Workspace `.gemini/` Exception (`<workspace>/.gemini/config.json`):** The only file Antigravity reads inside a workspace's `.gemini/` directory is `<workspace>/.gemini/config.json`, which configures repository-wide settings such as `"personal_customization_dir"` (e.g., `"configs/users/{user}"`).
- **Global Machine-Wide Customizations (`~/.gemini/config/` & `~/.gemini/GEMINI.md`):** Workstation-wide rules, skills, agents, plugins, hooks, and MCP servers belong in `~/.gemini/config/`.
- **Cross-Tool Bridge (`.agents/{rules,skills}.json`):** If a repository keeps rules or skills in `<workspace>/.gemini/rules/` and `<workspace>/.gemini/skills/` for standalone CLI tools, bridge them into Antigravity without file duplication by declaring `"entries": [{"path": "../.gemini/rules"}]` in `.agents/rules.json` and `"entries": [{"path": "../.gemini/skills"}]` in `.agents/skills.json`.

### 7-Level Discovery & The `20,000`-Token `defaultRulesBudget`
Antigravity discovers customizations from **1. Personal Repo Override (`personal_customization_dir` via `.gemini/config.json`) $\to$ 2. Workspace Walk-Up (`AGENTS.md`, `GEMINI.md`, `.agents/rules/*.md`) $\to$ 3. Repo-Root Shared (`.agents/`) $\to$ 4. Workspace JSON Manifests (`.agents/rules.json`) $\to$ 5. Global User (`~/.gemini/config/`, `~/.gemini/GEMINI.md`) $\to$ 6. Enabled Plugins (`~/.gemini/config/plugins/`) $\to$ 7. Built-in System & Global JSON Configs**.
- Every individual rule file is capped at **`24,000` bytes (`24 KB`)**.
- All `always_on` rules share a **`20,000`-token (`~80,000`-char) `defaultRulesBudget`**. When exceeded, lower-priority rules are gracefully **demoted to compact file pointers** (`~28` tokens) rather than silently discarded.

### All 6 Lifecycle Hook Events (`hooks.json`)
Hooks execute deterministic external commands communicating via **protojson camelCase** on `stdin`/`stdout`:
1. `SessionStart` (`injectSteps`)
2. `PreInvocation` (`injectSteps`)
3. `PreToolUse` (`decision`: `"allow" | "deny" | "ask" | "force_ask"`, `overwrite`)
4. `PostToolUse` (`overwriteResult` — *note: unlike Claude Code's `additionalContext`, Antigravity `PostToolUse` uses `overwriteResult` to replace/append linter feedback to the tool output*)
5. `PostInvocation` (`injectSteps`)
6. `Stop` (`decision: "continue"` when Definition-of-Done verification is incomplete; honors `stopHookActive` to prevent infinite loops)

### Custom Agents, Plugins (`plugin.json`) & Runnable AuxPane UI Sidecars (`sidecar.json`)
- **Custom Agents:** Defined as Markdown files (`# ` H1 headers split configuration from `SystemPrompt` or YAML frontmatter + Markdown body) or declarative `config.yaml` / `agent.json`.
- **UI Sidecars:** `sidecar.json` launches a backend process (`command` + `args`) listening on `ANTIGRAVITY_SIDECAR_WEB_PORT`, styled with host CSS variables (`--background`, `--foreground`, `--card`), and communicating with active agent conversations via `agentapi`.
