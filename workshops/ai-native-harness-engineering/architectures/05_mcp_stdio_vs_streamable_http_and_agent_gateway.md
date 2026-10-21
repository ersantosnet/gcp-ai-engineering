# Architecture 05 — MCP Transports (`Stdio` vs. Stateless `Streamable HTTP`) & Agent Gateway Governance

> **Scope:** Protocol wire topology contrasting local `stdio` child processes against remote **Stateless Streamable HTTP (`2026-07-28` spec)** governed by **Agent Gateway**, **Federated Query Mode**, and **Model Armor**.

---

## 1. Dual-Transport & Enterprise Agent Gateway Topology

```mermaid
flowchart LR
    subgraph HOST["AI Host Runtime (Antigravity / ADK Runner)"]
        EAGER["Eager MCP Loader (Small Core Toolset)"]
        LAZY["Lazy MCP Loader (call_mcp_tool On-Demand Schema)"]
    end

    subgraph LOCAL["Transport A: Local Stdio IPC (<1ms Latency)"]
        STDIO["Child Process stdin/stdout (JSON-RPC 2.0 Newline-Delimited)"]
    end

    subgraph REMOTE["Transport B: Stateless Streamable HTTP (/mcp — 2026-07-28 Spec)"]
        HDR["Headers: MCP-Protocol-Version, Mcp-Method, Mcp-Name, Mcp-Param-Region"]
        GW["Enterprise Agent Gateway (Up to 5,000 Agent Registry Resources)"]
        ABAC["SPIFFE Identity (principal://...) + ABAC on tools/list & tools/call"]
        MA["Model Armor Inline Inspection (INSPECT_AND_BLOCK / FAIL_CLOSED)"]
        OAUTH["OAuth 2.1 Per-User Dynamic Elicitation (Zero Ambient Credentials)"]
        FED["Federated Query Connectors (BigQuery, Spanner, Cloud SQL, AlloyDB)"]
    end

    EAGER --> STDIO
    LAZY --> HDR --> GW --> ABAC --> MA --> OAUTH --> FED
```

---

## 2. Transport & Governance Engineering Comparison

| Dimension | Local `stdio` Transport | Remote Stateless `Streamable HTTP` (`/mcp`) | Legacy `HTTP+SSE` *(Deprecated)* |
| :--- | :--- | :--- | :--- |
| **Wire Mechanism** | OS pipes (`stdin`/`stdout`) on child process; `stderr` reserved strictly for logs (`print()` on `stdout` corrupts JSON-RPC!) | Single unified `/mcp` HTTP `POST`/`GET` endpoint; stateless across requests for horizontal load balancing | Dual endpoints (`/sse` persistent connection + `/messages` POST) — brittle under L7 load balancers |
| **Observability Headers** | Local process PID only | `MCP-Protocol-Version`, `Mcp-Method` (`tools/call`), `Mcp-Name` (tool/resource name), `Mcp-Param-Region` | None standardized |
| **Authentication & Blast Radius** | Inherits local developer environment variables | Per-user **OAuth 2.1** via MCP Elicitation + **SPIFFE Agent Identity** + **Agent Gateway** ABAC + **Model Armor** | Custom static bearer tokens |
| **Enterprise Scale Quota** | Local workstation bound | Up to **`100` MCP servers per agent**; up to **`5,000` resources** per Agent Gateway; zero-copy **Federated Query Mode** | Deprecated in MCP `2025-06-18+` / `2026-07-28` |

---

## 3. Related References
- [Cheatsheet 02: CLI vs. Skills vs. Eager MCP vs. Lazy MCP Matrix](../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)
- [Module 05.2: MCP Transports Stdio vs. Streamable HTTP](../05-mcp-servers-and-tool-architecture/02_mcp_transports_stdio_vs_streamable_http/README.md)
- [Module 05.4: Enterprise MCP Security, Federated Query & Gateway](../05-mcp-servers-and-tool-architecture/04_enterprise_mcp_security_federated_query_and_gateway/README.md)
