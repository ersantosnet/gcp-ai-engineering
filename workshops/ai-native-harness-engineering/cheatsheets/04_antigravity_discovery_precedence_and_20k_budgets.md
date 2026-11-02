# Cheatsheet 04 — Google Antigravity Customization Discovery (`.agents/` vs. `.gemini/`), `20k` Rule Budgets & 6-Event `hooks.json` Reference

> **Scope:** Quick-reference specification for Antigravity's 7-level discovery hierarchy, `.agents/` vs. `.gemini/` directory scoping, rule budgets, plugin collision rules, and all 6 lifecycle hook schemas.

---

## 1. The 7-Level Discovery Precedence Hierarchy (Highest $\to$ Lowest)

| Priority | Scope Name | Rules Discovery Paths | Skills Discovery Paths | Agents / Hooks / Plugins |
| :---: | :--- | :--- | :--- | :--- |
| **1 (Highest)** | **Personal Repo Override** | `<personal_customization_dir>/.agents/rules/*.md` *(set via `<workspace>/.gemini/config.json`)* | `<personal_customization_dir>/.agents/skills/<name>/SKILL.md` | `<personal_customization_dir>/.agents/{agents,hooks.json,plugins}` |
| **2** | **Workspace Walk-Up (`.agents/`)** | `.agents/rules/*.md` *(or `.agent/rules/*.md`)*, `AGENTS.md`, `GEMINI.md`, `.agents/AGENTS.md` | `.agents/skills/<name>/SKILL.md` *(or `.agent/skills/<name>/SKILL.md`)* | `.agents/agents/*.md`, `.agents/hooks.json`, `.agents/plugins/<p>/plugin.json` |
| **3** | **Repository-Root Shared (`.agents/`)** | `<repo_root>/.agents/rules/*.md` | `<repo_root>/.agents/skills/<name>/SKILL.md` | `<repo_root>/.agents/agents/*.md`, `<repo_root>/.agents/plugins/<p>/plugin.json` |
| **4** | **Workspace JSON Manifests** | `.agents/rules.json` | `.agents/skills.json` | `.agents/agents.json`, `.agents/plugins.json` |
| **5** | **Global User (`~/.gemini/config/`)** | `~/.gemini/GEMINI.md`, `~/.gemini/config/AGENTS.md`, `~/.gemini/config/rules/*.md` | `~/.gemini/config/skills/<name>/SKILL.md` | `~/.gemini/config/{agents,hooks.json,mcp_config.json,plugins}` |
| **6** | **User Enabled Plugins** | `~/.gemini/config/plugins/<p>/rules/*.md` | `~/.gemini/config/plugins/<p>/skills/<s>/SKILL.md` | `~/.gemini/config/plugins/<p>/{agents,hooks.json,mcp_config.json}` |
| **7 (Lowest)** | **Built-in System & Global JSON Configs** | System defaults & `~/.gemini/config/rules.json` | Built-in skills & `~/.gemini/config/skills.json` | Built-in subagents (`self`, `browser-subagent`, `image-generator`) & `~/.gemini/config/plugins.json` |

---

## 2. Should I Use `.agents/` or `.gemini/` in Google Antigravity?

In Google Antigravity, **`.agents/` and `.gemini/` serve distinct scopes**. Placing `rules/`, `skills/`, `agents/`, or `hooks.json` directly inside `<workspace>/.gemini/` is a common anti-pattern because **Antigravity does NOT scan `<workspace>/.gemini/` for customizations**.

| Path | Auto-Discovered by Antigravity? | Scope | What Belongs Here |
| :--- | :---: | :--- | :--- |
| **`<workspace>/.agents/`** *(or legacy `.agent/`)* | ✅ **Yes (Primary Workspace Dir)** | Workspace / Project | `rules/*.md`, `skills/<name>/SKILL.md`, `agents/*.md`, `plugins/<p>/plugin.json`, `hooks.json`, `mcp_config.json`, `{rules,skills,agents,plugins}.json` |
| **`<workspace>/AGENTS.md` or `GEMINI.md`** | ✅ **Yes** | Directory / Project Walk-Up | Always-on Markdown rules scoped to that directory and its subdirectories |
| **`<workspace>/.gemini/config.json`** | ✅ **Yes (Config Only)** | Workspace Repository Config | The **only** file read inside `<workspace>/.gemini/`; configures `{"personal_customization_dir": "path/to/users/{user}"}` |
| **`<workspace>/.gemini/{rules,skills,agents,hooks.json}`** | ❌ **No (Ignored!)** | Unscanned unless bridged | Used by standalone Gemini CLI; **must** be bridged via `.agents/{rules,skills}.json` to load in Antigravity |
| **`~/.gemini/config/`** & **`~/.gemini/GEMINI.md`** | ✅ **Yes (Primary Global Dir)** | Global (Machine-Wide) | Workstation-wide `rules/`, `skills/`, `agents/`, `plugins/`, `hooks.json`, `mcp_config.json` |

### Cross-Tool Bridge Pattern (Sharing `<workspace>/.gemini/` with Antigravity)
If a repository already stores rules or skills in `<workspace>/.gemini/rules/` and `<workspace>/.gemini/skills/` for standalone CLI tools, expose them to Antigravity without duplicating files by adding `.agents/rules.json` and `.agents/skills.json`:

```json
// .agents/rules.json
{
  "entries": [
    { "path": "../.gemini/rules" }
  ]
}
```

```json
// .agents/skills.json
{
  "entries": [
    { "path": "../.gemini/skills" }
  ]
}
```

---

## 3. Hard File Caps & Token Budgets

- **Per-Rule File Byte Cap:** `24,000` bytes (`24 KB`). Content beyond `24 KB` is truncated on line boundaries.
- **Total Inline Rules Budget (`defaultRulesBudget`):** `20,000` tokens (`~80,000` characters).
- **Pointer Demotion Behavior:** When `always_on` rules exceed `20,000` tokens, lower-priority / oversized rules are **not dropped**—they are automatically demoted to a compact file-path pointer (`~28` tokens) so the agent can still read them on demand via `read_file`.
- **Import Expansion:** `@path/to/file.md` lines inside rules expand recursively up to **5 hops** with circular-import detection.

---

## 4. Complete 6-Event `hooks.json` Contract Matrix

| Hook Event | Matcher Target | Allowed JSON `stdout` Fields (Protojson `camelCase`) | Primary Engineering Use Case |
| :--- | :--- | :--- | :--- |
| **`SessionStart`** | `"*"` (Always matches) | `{"injectSteps": [...], "terminationBehavior": ...}` | Inject git branch status, active environment health, or sprint context on turn 1. |
| **`PreInvocation`** | `"*"` (Always matches) | `{"injectSteps": [...], "terminationBehavior": ...}` | Inject dynamic per-turn reminders or remaining token/step budget before model call. |
| **`PreToolUse`** | Regex on `toolName` (`"run_command"`, `"edit_file\|write_file"`) | `{"decision": "allow"\|"deny"\|"ask"\|"force_ask", "reason": "...", "overwrite": {...}}` | Block destructive SQL/shell commands (`"deny"`), redact secrets (`"overwrite"`), or force human approval (`"force_ask"`). |
| **`PostToolUse`** | Regex on `toolName` | `{}` (keep output) or `{"overwriteResult": "..."}` *(Never `injectSteps`!)* | Run fast AST/style linters after `edit_file`/`write_file` and append remediation hints via `overwriteResult`. |
| **`PostInvocation`** | `"*"` (Always matches) | `{"injectSteps": [...], "terminationBehavior": ...}` | Post-step telemetry auditing or follow-up step injection. |
| **`Stop`** | `"*"` (Always matches) | `{}` (allow stop) or `{"decision": "continue", "reason": "..."}` | **Definition-of-Done Gate:** Prevent agent from finishing until required tests pass (`stopHookActive` prevents infinite loops). |
