---
marp: true
theme: default
paginate: true
---

# AI-Native Engineering (Part 2)
## Antigravity Harness Internals, MCP Servers & Pareto Architecture Trade-Offs

**Modules 04–06 Executive Slide Deck**
Google Antigravity • Model Context Protocol (`2026-07-28`) • SpecForge Studio

---

## 1. Module 04: Cybernetic Harness — Guides & Sensors

- **Feed-Forward Guides (Before Action):**
  - **`.agents/` vs. `.gemini/` Scope:** Workspace rules/skills/hooks live in `<workspace>/.agents/` (or bridged via `.agents/{rules,skills}.json`); global configs live in `~/.gemini/config/`; `<workspace>/.gemini/config.json` is for repo discovery settings (`personal_customization_dir`)
  - 7-Level Rules Hierarchy (`AGENTS.md`, `.agents/rules/*.md`, `<= 24 KB`/file)
  - **`20,000`-token `defaultRulesBudget`** with automatic pointer demotion (`~28` tok)
  - `SessionStart`, `PreInvocation` (`injectSteps`), and `PreToolUse` (`allow`/`deny`/`ask`/`force_ask`/`overwrite`)
- **Feedback Sensors (After Action):**
  - `PostToolUse` AST/architectural linter (`overwriteResult`)
  - `Stop` Definition-of-Done gate (`decision: "continue"`)

---

## 2. Module 04: Plugins, Custom Agents & Runnable AuxPane Sidecars

- **Plugin Bundle (`plugin.json`):** Packages `rules/`, `skills/`, `agents/`, `hooks.json`, `mcp_config.json`, and `sidecars/` as one toggleable unit.
- **Runnable UI Sidecar (`sidecar.json`):** Launches backend server on `ANTIGRAVITY_SIDECAR_WEB_PORT`, styled with host CSS variables (`--background`, `--foreground`, `--card`), bridged to active conversations via `agentapi`.

---

## 3. Module 05: CLI vs. Skills vs. Eager MCP vs. Lazy MCP

| Paradigm (40 Capabilities) | Startup Tokens | Active Turn Tokens | Pipe Composable | Enterprise OAuth 2.1 / ABAC |
| :--- | :---: | :---: | :---: | :---: |
| **A. Sandboxed CLI & Pipes** | `~140` | `~390` | **Yes (`a \| b`)** | Local env |
| **B. `SKILL.md` + `scripts/`** | `~1,680` | `~3,280` | **Yes** | Policy Engine NLC |
| **C. Eager 40-Tool MCP** | `32,400+` | `33,100+` | No | Agent Gateway |
| **D. Lazy MCP (`call_mcp_tool`)** | **`~640`** | **`~1,480`** | No | **Agent Gateway + Federated Query** |

---

## 4. Module 06: The 8-Primitive Matrix & SpecForge Studio (`127.0.0.1:8088`)

1. Push determinism to the boundaries (Pure Code, `PreToolUse` guards, `PostToolUse` linters, `Stop` gates).
2. Route across model tiers (`gemini-3.5-flash-lite` $\to$ `gemini-3.8-flash` $\to$ `gemini-4-argon`).
3. Audit trajectories via `.system_generated/logs/transcript.jsonl`, OpenTelemetry spans (`assistToken`), and OWASP Agentic Top 10 (`ASI02`, `ASI03`, `ASI08`, `ASI10`) gates.
