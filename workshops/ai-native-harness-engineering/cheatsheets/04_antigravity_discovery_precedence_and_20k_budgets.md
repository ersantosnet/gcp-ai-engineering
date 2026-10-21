# Cheatsheet 04 — Google Antigravity Customization Discovery Precedence, `20k` Rule Budgets & 6-Event `hooks.json` Reference

> **Scope:** Quick-reference specification for Antigravity's 7-level discovery hierarchy, rule budgets, plugin collision rules, and all 6 lifecycle hook schemas.

---

## 1. The 7-Level Discovery Precedence Hierarchy (Highest $\to$ Lowest)

| Priority | Scope Name | Rules Discovery Paths | Skills Discovery Paths | Agents / Hooks / Plugins |
| :---: | :--- | :--- | :--- | :--- |
| **1 (Highest)** | **Personal Overlay** | `.gemini/rules/*.local.md`, `GEMINI.local.md`, `AGENTS.local.md` | — | — |
| **2** | **Workspace Walk-Up** | `.gemini/rules/*.md`, `.agents/rules/*.md`, `GEMINI.md`, `AGENTS.md` | `.gemini/skills/<name>/SKILL.md`, `.agents/skills/<name>/SKILL.md` | `.gemini/agents/*.md`, `.gemini/hooks.json`, `.gemini/plugins/<p>/plugin.json` |
| **3** | **Shared Project (`_agents/`)** | `_agents/rules/*.md` | `_agents/skills/<name>/SKILL.md` | `_agents/agents/*.md`, `_agents/plugins/<p>/plugin.json` |
| **4** | **JSON Manifests** | `_agents/rules.json`, `.gemini/rules.json` | `_agents/skills.json`, `.gemini/skills.json` | `_agents/agents.json`, `_agents/hooks.json`, `_agents/plugins.json` |
| **5** | **Global User (`~/.gemini/`)** | `~/.gemini/GEMINI.md`, `~/.gemini/AGENTS.md`, `~/.gemini/rules/*.md` | `~/.gemini/skills/<name>/SKILL.md` | `~/.gemini/agents/*.md`, `~/.gemini/hooks.json`, `~/.gemini/plugins/<p>/plugin.json` |
| **6** | **User Enabled Plugins** | `~/.gemini/config/plugins/<p>/rules/*.md` | `~/.gemini/config/plugins/<p>/skills/<s/>SKILL.md` | `~/.gemini/config/plugins/<p>/{agents,hooks.json,mcp_config.json}` |
| **7 (Lowest)** | **Built-in System** | System defaults | `jetski/builtin/skills/<s/>SKILL.md` | Built-in subagents (`self`, `research-google`, `image-generator`, `jetski-guide`) |

---

## 2. Hard File Caps & Token Budgets

- **Per-Rule File Byte Cap:** `24,000` bytes (`24 KB`). Content beyond `24 KB` is truncated.
- **Total Inline Rules Budget (`defaultRulesBudget`):** `20,000` tokens (`~80,000` characters).
- **Pointer Demotion Behavior:** When `always_on` rules exceed `20,000` tokens, lower-priority rules are **not dropped**—they are automatically demoted to a compact file-path pointer (`~28` tokens) so the agent can still read them on demand via `read_file`.
- **Import Expansion:** `@path/to/file.md` lines inside rules expand recursively up to **5 hops** with circular-import detection.

---

## 3. Complete 6-Event `hooks.json` Contract Matrix

| Hook Event | Matcher Target | Allowed JSON `stdout` Fields (Protojson `camelCase`) | Primary Engineering Use Case |
| :--- | :--- | :--- | :--- |
| **`SessionStart`** | `"*"` (Always matches) | `{"injectSteps": [...], "terminationBehavior": ...}` | Inject git branch status, active environment health, or sprint context on turn 1. |
| **`PreInvocation`** | `"*"` (Always matches) | `{"injectSteps": [...], "terminationBehavior": ...}` | Inject dynamic per-turn reminders or remaining token/step budget before model call. |
| **`PreToolUse`** | Regex on `toolName` (`"run_command"`, `"edit_file\|write_file"`) | `{"decision": "allow"\|"deny"\|"ask"\|"force_ask", "reason": "...", "overwrite": {...}}` | Block destructive SQL/shell commands (`"deny"`), redact secrets (`"overwrite"`), or force human approval (`"force_ask"`). |
| **`PostToolUse`** | Regex on `toolName` | `{}` (keep output) or `{"overwriteResult": "..."}` *(Never `injectSteps`!)* | Run fast AST/style linters after `edit_file`/`write_file` and append remediation hints via `overwriteResult`. |
| **`PostInvocation`** | `"*"` (Always matches) | `{"injectSteps": [...], "terminationBehavior": ...}` | Post-step telemetry auditing or follow-up step injection. |
| **`Stop`** | `"*"` (Always matches) | `{}` (allow stop) or `{"decision": "continue", "reason": "..."}` | **Definition-of-Done Gate:** Prevent agent from finishing until required tests pass (`stopHookActive` prevents infinite loops). |
