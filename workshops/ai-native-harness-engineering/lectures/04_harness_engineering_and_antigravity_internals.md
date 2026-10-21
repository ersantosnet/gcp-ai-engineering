# Lecture 04 — Harness Engineering & Google Antigravity Internals

> **Module Alignment:** [Module 04: Harness Engineering & Google Antigravity](../04-harness-engineering-and-antigravity/README.md)

---

## 1. What Is Harness Engineering?

Coined across modern agentic systems engineering (OpenAI Codex, Martin Fowler's *Guides & Sensors*, Anthropic, and Google Antigravity), **Harness Engineering** is the discipline of designing the deterministic environment, context compiler, tool sandboxes, and verification feedback loops that wrap a frontier model:

- **Feed-Forward Guides:** `AGENTS.md`, `.gemini/rules/*.md`, `SKILL.md`, and `PreInvocation`/`PreToolUse` hooks that narrow the action space *before* tool execution.
- **Feedback Sensors:** `PostToolUse` AST/architectural linters (`overwriteResult`) and `Stop` Definition-of-Done hooks (`decision: "continue"`) that inspect reality *after* an action and force deterministic self-correction before the user ever sees a broken result.

---

## 2. Inside Antigravity's Customization Engine

### 7-Level Discovery & The `20,000`-Token `defaultRulesBudget`
Antigravity discovers customizations from **1. Personal (`.local.md`) $\to$ 2. Workspace walk-up (`AGENTS.md`, `.gemini/rules/*.md`) $\to$ 3. Shared (`_agents/`) $\to$ 4. JSON manifests (`_agents/rules.json`) $\to$ 5. Global (`~/.gemini/`) $\to$ 6. Plugins $\to$ 7. Built-in**.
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
- **Custom Agents:** Defined as Markdown files (`# ` H1 headers split configuration from `SystemPrompt`) or declarative `config.yaml` / `manifest.yaml`.
- **UI Sidecars:** `sidecar.json` launches a backend process (`command` + `args`) listening on `ANTIGRAVITY_SIDECAR_WEB_PORT`, styled with host CSS variables (`--background`, `--foreground`, `--card`), and communicating with active agent conversations via `agentapi`.
