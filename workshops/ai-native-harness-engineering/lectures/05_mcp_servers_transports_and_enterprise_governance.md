# Lecture 05 — Model Context Protocol (MCP) Servers, Transports & Enterprise Governance

> **Module Alignment:** [Module 05: MCP Servers & Tool Architecture](../05-mcp-servers-and-tool-architecture/README.md)

---

## 1. Solving the $N \times M$ Integration Problem

Model Context Protocol (MCP) replaces $N \times M$ bespoke host-to-tool connectors with an open $N + M$ JSON-RPC 2.0 protocol spanning 6 core primitives:
- **Server Primitives:** **Tools** (model-controlled actions with structured output schemas), **Resources** (application-controlled read-only URI data), and **Prompts** (user-controlled slash templates).
- **Client Primitives:** **Roots** (workspace URI boundaries), **Sampling** (nested LLM completion requests), and **Elicitation** (structured user input / OAuth 2.1 consent flows).

---

## 2. Transports: Local `stdio` vs. Stateless `Streamable HTTP` (`2026-07-28` Spec)

- **Local `stdio`:** Zero network configuration and `<1 ms` IPC latency, but confined to single-user local processes (and any accidental `print()` to `stdout` corrupts the JSON-RPC stream).
- **Stateless `Streamable HTTP` (`/mcp`):** Replaces legacy stateful `HTTP+SSE` with a single stateless `/mcp` endpoint supporting horizontal cloud load balancing and observability headers (`MCP-Protocol-Version`, `Mcp-Method`, `Mcp-Name`, `Mcp-Param-Region`).

---

## 3. When NOT to Use Eager MCP: The 4-Way Benchmark

Mounting 40+ MCP tools eagerly injects `32,000+` schema tokens into Turn 0 and prevents Unix pipe composition (`a | b`). Production harnesses combine:
1. **Sandboxed CLI & Unix Pipes** for fast local developer tools (`git`, `jq`, `uv`, `pytest`).
2. **Agent Skills (`SKILL.md` + `scripts/`)** for domain SOPs and validation workflows (`~40` tok startup).
3. **Lazy On-Demand MCP (`call_mcp_tool`)** for cross-tenant enterprise connectors—reading individual `.json` tool schemas only when needed (`~95%` token reduction).

---

## 4. Enterprise Security: Federated Query Mode, OAuth 2.1 & Agent Gateway

- **Zero-Copy Federated Query Mode:** Queries **BigQuery, Spanner, Cloud SQL, and AlloyDB** in-place over MCP using per-user credentials without copying data into intermediate stores (up to `100` MCP servers per agent).
- **Agent Gateway & Model Armor:** Enforces **SPIFFE Agent Identity (`principal://...`)** ABAC on `tools/list` and `tools/call` across up to `5,000` Agent Registry resources, paired with **Model Armor (`INSPECT_AND_BLOCK`, `FAIL_CLOSED`)** to block tool poisoning and indirect prompt injection.
