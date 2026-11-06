# 📦 Module 05 — Model Context Protocol (MCP) Servers, Tradeoffs & Enterprise Governance

> **Executive References:** [Synthesis Lecture](../lectures/05_mcp_servers_transports_and_enterprise_governance.md) • [Architecture Blueprint](../architectures/05_mcp_stdio_vs_streamable_http_and_agent_gateway.md) • [Decision Matrix Cheatsheet](../cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md) • [Foundational Applied AI Track](../../../learning/16-agents-and-tool-use/README.md)

---

## 1. Module Overview & Architectural Flow

```mermaid
flowchart LR
    L1["05.1: MCP Protocol Primitives: Tools, Resour"] --> L2["05.2: MCP Transports: Local `Stdio` vs. Stat"]
    L2 --> L3["05.3: 4-Way Benchmark: Sandboxed CLI vs. `SK"]
    L3 --> L4["05.4: Enterprise MCP Security: Tool Poisonin"]
```

---

## 2. Sub-Module Lesson Catalog (`4` Runnable Lessons)

| Lesson | Directory | Core Engineering Build | Key Tradeoff Analyzed |
| :---: | :--- | :--- | :--- |
| **`05.1`** | [`01_mcp_protocol_primitives_tools_resources_prompts`](01_mcp_protocol_primitives_tools_resources_prompts/README.md) | Building `harness_pack/mcp_server/server.py` with `FastMCP` and inspecting JSON-RPC 2.0 wire contracts across **Tools** (model-controlled), **Resources** (app-controlled URI context), **Prompts** (user-controlled), **Roots**, **Sampling**, and **Elicitation**. | Exposing read-only reference data as an MCP **Resource** (`0` tool-choice confusion) vs. overloading MCP **Tools** for static lookups. |
| **`05.2`** | [`02_mcp_transports_stdio_vs_streamable_http`](02_mcp_transports_stdio_vs_streamable_http/README.md) | Benchmarking local `stdio` pipes (`<1ms`, `stdout` corruption hazard) against remote **Stateless Streamable HTTP** (`/mcp`, `MCP-Protocol-Version`, `Mcp-Method`, `Mcp-Name`, `Mcp-Param-Region` headers) and `mcp_config.json`. | Local `stdio` (`0` network setup, single-user) vs. Stateless `Streamable HTTP` (horizontal L7 load balancing, up to `100` MCP servers/agent). |
| **`05.3`** | [`03_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_benchmark`](03_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_benchmark/README.md) | Head-to-head quantitative benchmark comparing **(A) Sandboxed CLI + Unix pipes**, **(B) `SKILL.md` + `scripts/`**, **(C) Eager 40-tool MCP**, and **(D) Lazy MCP (`call_mcp_tool` schema on demand)**. | Turn-0 token overhead (`140` vs. `168` vs. `32,400` vs. `640` tokens), Unix pipe composability (`a \| b`), and cross-org OAuth governance. |
| **`05.4`** | [`04_enterprise_mcp_security_federated_query_and_gateway`](04_enterprise_mcp_security_federated_query_and_gateway/README.md) | Defending against MCP tool-description poisoning, post-approval schema rug pulls (SHA-256 pinning), and confused-deputy attacks via OAuth 2.1 elicitation, zero-copy **Federated Query Mode** (`BigQuery`/`Spanner`/`Cloud SQL`/`AlloyDB`), and **Agent Gateway** SPIFFE ABAC (`5,000` resources). | Ambient local developer credentials vs. per-user OAuth 2.1 delegation + Agent Gateway SPIFFE ABAC + Model Armor inline inspection. |

---

## 3. Running This Module Locally (`$0` Default `--dry-run`)

```bash
# Run all demo.py and solution.py scripts in Module 05
for d in 05-mcp-servers-and-tool-architecture/*/; do
  ../.venv/bin/python "$d/demo.py" --dry-run
  ../.venv/bin/python "$d/solution.py"
done
```
