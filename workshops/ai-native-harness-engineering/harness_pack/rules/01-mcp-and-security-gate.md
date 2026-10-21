---
description: Activate when designing, configuring, or auditing Model Context Protocol (MCP) servers, OAuth 2.1 flows, Federated Query connectors, or Agent Gateway security policies.
trigger: model_decision
---

# MCP Server & Agent Gateway Security Rule (`model_decision`)

1. **Transport Selection:** Prefer local `stdio` only for single-user local dev utilities (`<8` tools); use **Stateless Streamable HTTP (`/mcp`, `2026-07-28` spec)** with `MCP-Protocol-Version`, `Mcp-Method`, `Mcp-Name`, and `Mcp-Param-Region` headers for shared cloud services.
2. **Lazy over Eager Mounting:** When a server exposes `>10` tools, configure lazy loading (`call_mcp_tool`) so tool schemas are read on demand rather than consuming `30,000+` startup tokens.
3. **Zero Ambient Credentials:** Never pass developer `~/.gcloud` or `.env` admin secrets to shared MCP servers; enforce per-user **OAuth 2.1 Dynamic Elicitation**, **Federated Query Mode**, and **Agent Gateway SPIFFE Identity (`principal://...`)** ABAC.
4. **Tool Poisoning & Rug-Pull Defense:** Pin SHA-256 hashes of approved `tools/list` schemas and inspect untrusted tool outputs with **Model Armor (`INSPECT_AND_BLOCK`, `FAIL_CLOSED`)**.
