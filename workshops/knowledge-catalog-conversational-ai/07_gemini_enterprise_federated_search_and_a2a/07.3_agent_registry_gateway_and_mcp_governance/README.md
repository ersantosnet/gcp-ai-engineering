# 07.3 — Agent Registry, Agent Gateway & MCP Governance

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [MCP & Agent-to-Agent (A2A) Protocols](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)

Once teams start connecting custom MCP servers, hosted Knowledge Catalog MCP endpoints, and remote A2A agents, point-to-point wiring becomes unmanageable. Without a central catalog and enforcement proxy, security teams lose visibility into which tools an agent can call, which models reach external APIs, and whether an engineer quietly pointed a client straight at a backend URL to dodge rate limits.

This lesson governs hosted and custom **`StreamableHTTP`** MCP servers alongside A2A agents through **Agent Registry** (`agentregistry.googleapis.com`) and **Agent Gateway**, builds canonical **`GET {url}/v1/card`**, **`POST {url}/v1/message:send`**, and **`POST {url}/v1/message:stream`** descriptors, guards against the **direct-A2A gateway bypass**, and provides the decision matrix separating **unscoped connectors** from **scoped Data Agents**.

## 🧠 Intuition First

Separate **Agent Registry** and **Agent Gateway** the same way cloud networks separate DNS discovery from a Layer-7 ingress/egress firewall:

1. **Agent Registry (Control Plane / Directory):** Answers *"what agents and MCP tool servers exist, who owns them, what tools they expose, and which apps are permitted to bind them?"* It catalogs both Google's three hosted Knowledge Catalog / Data Lineage remote MCP servers (15 unique tools total) and custom `StreamableHTTP` MCP servers.
2. **Agent Gateway (Data Plane / Policy Enforcement Point):** Sits inline on `CLIENT_TO_AGENT` ingress and `AGENT_TO_ANYWHERE` egress traffic to enforce IAM/OAuth verification, Model Armor prompt/response screening, quotas, VPC egress allowlists, and centralized audit telemetry.
3. **Direct-A2A Bypass Trap:** If a caller connects straight to an agent's raw Cloud Run or external URL instead of its Agent Gateway route, **direct A2A completely skips Agent Gateway policies** — no centralized Model Armor inspection, no gateway rate limiting, and no unified egress audit trail.

## Governed Control Plane vs. Direct-A2A Bypass

```mermaid
flowchart LR
    CLI["Gemini Enterprise / Orchestrator"] -->|"Governed Path (Required)"| GW["Agent Gateway (IAM, Model Armor, Quotas, Audit)"]
    REG["Agent Registry (Discovery & Tool Bindings)"] -.->|"Syncs Approved Inventory"| GW
    GW -->|"StreamableHTTP MCP"| KC1["dataplex.googleapis.com/mcp (3 tools)"]
    GW -->|"StreamableHTTP MCP"| KC2["dataplex.googleapis.com/mcp/data-products (11 tools)"]
    GW -->|"StreamableHTTP MCP"| KC3["datalineage.googleapis.com/mcp (1 tool)"]
    GW -->|"StreamableHTTP MCP"| CMCP["Custom MCP Server (OAuth 2.0)"]
    GW -->|"GET /v1/card | POST /v1/message:send|stream"| A2A["Scoped Data Agent / ADK A2A"]
    CLI -.->|"BYPASS RISK: Skips Gateway Policies!"| A2A
```

> [!CAUTION]
> **Direct-A2A Bypass Warning:** Registering an A2A agent in Agent Registry alone does **not** force traffic through Agent Gateway. Enforce Cloud Run ingress restrictions (`internal-and-cloud-load-balancing` or Gateway service-account-only `roles/run.invoker`) and reject raw non-gateway A2A URLs in CI so callers cannot bypass Agent Gateway policies.

## Transport & Endpoint Contracts

### `StreamableHTTP` for Hosted & Custom MCP Servers

Modern remote MCP servers use **`StreamableHTTP`** (`google.adk.tools.mcp_tool.StreamableHTTPConnectionParams`) rather than legacy stdio child processes or deprecated split SSE channels. In `kc_ai_lab.catalog_ops.HOSTED_MCP_ENDPOINTS`, Google's hosted Knowledge Catalog and Data Lineage servers expose 15 verified unique tools across three HTTPS endpoints:

| Endpoint URL (`StreamableHTTP`) | Tool Count | Verified Tools |
| :--- | :---: | :--- |
| `https://dataplex.googleapis.com/mcp` | `3` | `search_entries`, `lookup_context`, `lookup_entry` |
| `https://dataplex.googleapis.com/mcp/data-products` | `11` | `create_data_product`, `get_data_product`, `list_data_products`, `update_data_product`, `delete_data_product`, `create_data_asset`, `get_data_asset`, `list_data_assets`, `update_data_asset`, `delete_data_asset`, `get_operation` |
| `https://datalineage.googleapis.com/mcp` | `1` | `search_lineage` |

### Canonical A2A v1 HTTP Routes

Every A2A target exposed behind Agent Gateway implements three uniform HTTPS endpoints:

| Operation | HTTP Method & Path | Semantics |
| :--- | :--- | :--- |
| **Agent Card Discovery** | `GET {url}/v1/card` | Returns A2A metadata, protocol version (`0.3` compat), skills, and auth schemes |
| **Unary Turn** | `POST {url}/v1/message:send` | Submits a single message and returns a completed task or response artifact |
| **Streaming Turn** | `POST {url}/v1/message:stream` | Streams incremental SSE status updates, SQL frames, Vega-Lite charts, and final text |

## Unscoped Connector vs. Scoped Data Agent Matrix

Teams often debate whether to hand an assistant an **unscoped raw database connector** (`bigquery_mcp` over a whole project) or publish a **scoped Data Agent** (`<= 20` certified tables + P1 `ExampleQuery` templates). Use the comparison below to choose the right abstraction.

| Dimension | Unscoped Connector (Raw MCP / DB Tool) | Scoped Data Agent (`geminidataanalytics` `v1`) |
| :--- | :--- | :--- |
| **Table Blast Radius** | Every table the user's IAM role can read (including staging dumps) | Curated domain subset (`<= 20` recommended; `100` hard cap) |
| **KPI Consistency** | Ad-hoc SQL generated fresh each turn; prone to formula drift | Deterministic P1 `@param` `ExampleQuery` + P2 `GlossaryTerm` |
| **Join Precision** | Model infers joins across large schema graphs | Explicit `Context.SchemaRelationship` keys + certified gold tables |
| **Cost Predictability** | Relies solely on user/project quotas unless wrapped | Built-in `big_query_max_billed_bytes >= 50 MiB` + `data-agent-id` labels |
| **Best Fit** | Data engineers exploring unfamiliar schemas interactively | Executive, finance, risk, and cross-functional self-service analytics |
| **Governance Effort** | Low upfront; high ongoing auditing and incident triage | Moderate upfront context-as-code; low ongoing KPI drift |

## Hands-On Walkthrough

### Least-Privilege MCP Tool Filtering

When attaching Google's hosted Knowledge Catalog remote MCP servers inside an ADK agent (covered end-to-end in Module 08), bind `StreamableHTTPConnectionParams` with an explicit `tool_filter` so read-only analysts cannot invoke Data Product write operations:

```python
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

catalog_readonly_tools = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://dataplex.googleapis.com/mcp",
        timeout=30.0,
    ),
    tool_filter=["search_entries", "lookup_context", "lookup_entry"],
)
```

### Closing the Direct-A2A Bypass in Production

Defense in depth takes three layers so no client can skip Agent Gateway policies:

1. **Configuration gate (CI):** Run `verify_gateway_enforced(target_url, approved_gateway_hosts=...)` on every registered agent descriptor and fail the build on raw `*.run.app` or direct external hostnames.
2. **Network ingress:** Configure Cloud Run services for internal and load-balancer ingress rather than unrestricted public traffic where supported by your topology.
3. **IAM invoker binding:** Restrict `roles/run.invoker` exclusively to the Agent Gateway service account so even a leaked service URL rejects direct caller tokens with `HTTP 403`.

### A2A v1 Curl Verification Pattern (Through Agent Gateway)

```bash
# Discover Agent Card through the approved Agent Gateway host
curl -sS -H "Authorization: Bearer ${USER_OAUTH2_TOKEN}" \
  "https://${AGENT_GATEWAY_HOST}/agents/kc-ai-certified-analyst/v1/card"

# Send a unary A2A message through Agent Gateway
curl -sS -X POST \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${USER_OAUTH2_TOKEN}" \
  -d '{"message":{"role":"user","parts":[{"text":"Summarize Net Realized Margin by region."}]}}' \
  "https://${AGENT_GATEWAY_HOST}/agents/kc-ai-certified-analyst/v1/message:send"
```

### Commands

```bash
# 1. Print Registry inventory, Gateway routes, A2A endpoints, and connector comparison (offline)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.3_agent_registry_gateway_and_mcp_governance/demo.py --print-plan

# 2. Validate StreamableHTTPConnectionParams, direct-A2A bypass guard, and regional alignment (offline)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.3_agent_registry_gateway_and_mcp_governance/demo.py --dry-run

# 3. Verify live ADC & agentregistry.googleapis.com readiness (read-only)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.3_agent_registry_gateway_and_mcp_governance/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough testing `StreamableHTTPConnectionParams` and gateway route enforcement.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `build_streamable_http_params(url, *, headers=None, timeout_s=30.0)` — enforce HTTPS (reject plain `http://`) and return a real `google.adk.tools.mcp_tool.StreamableHTTPConnectionParams` instance.
2. `detect_direct_a2a_bypass(target_url, *, approved_gateway_hosts)` — parse `target_url` with `urllib.parse.urlparse`, require `https`, and raise `ValueError` whenever the host bypasses `approved_gateway_hosts`.
3. `build_a2a_endpoint_descriptors(gateway_base_url, *, agent_slug)` — emit exact `GET {url}/v1/card`, `POST {url}/v1/message:send`, and `POST {url}/v1/message:stream` route specs.

Compare against [`solution.py`](./solution.py) and run `--dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Direct-A2A bypass** | Point client straight to `https://raw-agent.us-central1.run.app` | `detect_direct_a2a_bypass` raises `ValueError` | Restrict Cloud Run `roles/run.invoker` exclusively to the Agent Gateway service identity |
| **Plaintext MCP transport** | Pass `http://mcp.internal.example/mcp` | `build_streamable_http_params` rejects non-HTTPS scheme | Require TLS 1.2+ `StreamableHTTP` endpoints across all registered MCP servers |
| **Over-broad write tools exposed** | Bind all 11 `/mcp/data-products` tools to a read-only analyst | Analyst can invoke `delete_data_product` / `delete_data_asset` | Filter `tool_filter=["search_entries", "lookup_context", "lookup_entry"]` for read-only agents |
| **Unscoped connector in exec chat** | Expose raw `kc_ai_workshop` dataset without P1 context | Model queries `tmp_retail_revenue_dump_v2` with duplicated rows | Publish a scoped BigQuery Data Agent with curated `<= 20` certified sources |
| **Gateway/app region mismatch** | Bind `eu` Gemini Enterprise app to `us-central1` Gateway | `validate_regional_alignment` raises `ValueError` | Co-locate `global -> us-central1` and `eu -> europe-west1` |
| **Trailing-slash double paths** | Concatenate `url + "/v1/card"` when `url` ends with `/` | `404` on `//v1/card` | Normalize `base.rstrip("/")` before constructing `/v1/card`, `/v1/message:send`, and `/v1/message:stream` |

## Key Takeaways

- **Discovery is not enforcement:** Agent Registry catalogs tools and agents, while Agent Gateway enforces inline policies; block direct-A2A URLs so traffic cannot bypass Gateway controls.
- **Standardize on `StreamableHTTP` and A2A v1 routes:** Use `StreamableHTTPConnectionParams` for MCP servers (least-privilege tool filters) and `GET {url}/v1/card` + `POST {url}/v1/message:send|stream` for A2A agents.
- **Scope production analytics:** Reserve unscoped connectors for data-engineer exploration; publish scoped Data Agents for shared business KPIs.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — MCP Overview | [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) |
| Knowledge Catalog — MCP Reference | [Knowledge Catalog MCP Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp) |
| Knowledge Catalog — `lookup_context` MCP Tool | [MCP Tool: lookup_context](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/lookup_context) |
| Conversational Analytics — Connect MCP | [Connect MCP Servers](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/connect-mcp) |
| Agent Registry — Overview | [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview) |
| Agent Registry — A2A Protocol | [Agent Registry A2A Protocol](https://docs.cloud.google.com/agent-registry/a2a-protocol) |
| Agent Registry — Manage MCP Tools | [Manage MCP Tools](https://docs.cloud.google.com/agent-registry/manage-mcp-tools) |
| Agent Registry — Authenticate Toolsets | [Authenticate Toolsets](https://docs.cloud.google.com/agent-registry/authenticate-toolsets) |
| Gemini Enterprise — Import & Govern MCP Server | [Import and Govern a Custom MCP Server via Agent Registry](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/import-govern-mcp-server-agent-registry) |
| Gemini Enterprise — A2A v1 REST Reference | [assistants.agents.a2a.v1](https://docs.cloud.google.com/gemini/enterprise/docs/reference/rest/v1/projects.locations.collections.engines.assistants.agents.a2a.v1) |
| Gemini Enterprise — A2A v1 Message REST Reference | [assistants.agents.a2a.v1.message](https://docs.cloud.google.com/gemini/enterprise/docs/reference/rest/v1/projects.locations.collections.engines.assistants.agents.a2a.v1.message) |
| Google ADK — MCP Tools | [ADK Custom MCP Tools](https://adk.dev/tools-custom/mcp-tools/) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
