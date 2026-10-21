# Cheatsheet 02 — Sandboxed CLI vs. Agent Skills (`SKILL.md`) vs. Eager MCP vs. Lazy MCP

> **Scope:** Quantitative comparison of the 4 tool/capability execution paradigms across token efficiency, latency, Unix pipe composability, and enterprise governance.

---

## 1. 4-Way Capability Execution Matrix (`40` Capabilities Installed)

| Dimension | A. Sandboxed CLI & Unix Pipes | B. Agent Skill (`SKILL.md` + `scripts/`) | C. Eager MCP Server (`40` Tools) | D. Lazy On-Demand MCP (`call_mcp_tool`) |
| :--- | :---: | :---: | :---: | :---: |
| **Turn-0 Startup Tokens** | **`~140` tok** | **`~1,680` tok** (`~42` tok/skill) | `32,400+` tok (`~810` tok/tool) | **`~640` tok** (Server + tool names) |
| **Active Turn Tokens (1 Used)** | **`~390` tok** | **`~3,280` tok** | `33,100+` tok | **`~1,480` tok** (Read `.json` + call) |
| **Unix Pipe Composability (`a \| b`)** | **Native** (`git diff \| grep ...`) | **High** (Scripts run in bash/microVM) | None (Every step round-trips through LLM) | None (JSON-RPC request/response) |
| **LLM Training Prior Familiarity** | **Very High** (`git`, `jq`, `curl`, `uv`) | **High** (Markdown SOP + Python CLI) | Medium (Custom JSON Schema per server) | Medium (Reads `.json` schema before call) |
| **Multi-Tenant OAuth 2.1 & ABAC** | Low (Uses local ambient credentials) | Medium (Governed by Policy Engine NLC) | **High** (Agent Gateway + OAuth 2.1) | **High** (Agent Gateway + OAuth 2.1) |
| **Zero-Copy DB Federated Query** | Manual CLI flags | Via bundled helper script | **Native** (`BigQuery`/`Spanner`/`AlloyDB`) | **Native** (`BigQuery`/`Spanner`/`AlloyDB`) |

---

## 2. Prefix-Matchable Sandbox Command Rules (Antigravity Terminal Sandbox)

When using **Paradigm A (Sandboxed CLI)** or **Paradigm B (Skill Scripts)** in Antigravity:
- **DO:** Invoke target binaries directly with literal arguments (`pytest tests/unit`, `uv run python demo.py --dry-run`) so user "Always Allow" approvals generalize by prefix.
- **DO NOT:** Wrap commands in `$(...)`, backticks, `eval`, `env VAR=1`, or brace expansions `{a,b}`—these disable prefix-matching and force manual approval on every invocation.
- **DO NOT:** Chain sandboxed prep steps (`mkdir`, `rm`) with unsandboxed auth tools in a single `&&` command; split them into separate tool calls.
