# 08.1 — Hosted Remote MCP & Local MCP Toolbox

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Tools & Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)

Hand-writing boilerplate REST wrappers for every Google Cloud catalog and lineage endpoint duplicates schema definitions, drifts whenever API fields evolve, and forces every agent team to re-implement retry and auth plumbing. The **Model Context Protocol (MCP)** replaces brittle bespoke glue with self-describing tool contracts that any MCP-compliant agent runtime—including **Google ADK `2.15.0`**—discovers and invokes over standard transports.

In this lesson you wire two complementary MCP integration surfaces for Knowledge Catalog and Data Lineage:

1. **Google's Three Hosted Remote MCP Endpoints (`15` unique tools total)** using stateless **MCP `2026-07-28`** over **`StreamableHTTP`** (`McpToolset` + `StreamableHTTPConnectionParams`).
2. **Local MCP Toolbox for Databases (`v0.31.0+`)** wired through **`ToolboxToolset`** (`google.adk.tools.toolbox_toolset`, backed by `toolbox-adk==1.4.0`), pairing the prebuilt Dataplex binary mode (`toolbox --prebuilt dataplex --stdio`, exposing **`search_aspect_types`**) with a declarative Data Lineage `--config` YAML file that maps `datalineage-search-lineage` to `search_lineage`.

## 🧠 Intuition First

Think of **Hosted Remote MCP** as a managed airline gate operated directly by Google Cloud, and **MCP Toolbox** as a portable private charter bridge you run next to your workstation or inside your VPC:

- **Hosted Remote MCP (`https://*.googleapis.com/mcp*`)** requires **zero server processes** to deploy, patch, or scale. Each request is stateless under protocol revision **`2026-07-28`**, authenticated with standard Google Cloud IAM/OAuth bearer tokens, and routed directly through Google Cloud's service frontends (`dataplex.googleapis.com` and `datalineage.googleapis.com`). Because each tool call maps directly to Google Cloud APIs, Cloud Audit Logs and VPC Service Controls apply automatically.
- **Local MCP Toolbox (`toolbox`, `v0.31.0+`)** runs as a lightweight single Go binary—either spawned over `stdio` for local IDE/CLI workflows (`DATAPLEX_PROJECT` in the environment) or hosted on loopback/Cloud Run over HTTP (`http://127.0.0.1:5000`) for **`ToolboxToolset`**. Use it when you need prebuilt tools that are **not** on the three hosted endpoints—most notably **`search_aspect_types`**—or when you want custom YAML-pinned queries, bound parameters, and unified toolsets combining Dataplex, Data Lineage, and relational databases.

### Choosing Between Hosted Remote MCP and Local MCP Toolbox

Every production deployment should default to Hosted Remote MCP for the core 15 catalog, data product, and lineage tools, and reach for MCP Toolbox when custom parameter binding or extra prebuilt tools are needed.

| Dimension | Hosted Remote MCP (`McpToolset`) | Local MCP Toolbox (`ToolboxToolset`) |
| :--- | :--- | :--- |
| **Operational Footprint** | Zero servers to deploy or patch (Google-managed) | Self-managed Go binary (`v0.31.0+`) locally or on Cloud Run |
| **Transport & Protocol** | Stateless `StreamableHTTP` (MCP `2026-07-28`) | Local `--stdio` or loopback/VPC HTTP (`server_url`) |
| **ADK `2.15.0` Class** | `google.adk.tools.mcp_tool.McpToolset` | `google.adk.tools.toolbox_toolset.ToolboxToolset` (`toolbox-adk==1.4.0`) |
| **Core Catalog & Lineage** | `15` unique tools across `3` HTTPS endpoints | Prebuilt `dataplex` set (includes `search_aspect_types`) + YAML `datalineage` |
| **Custom Parameter Binding** | Caller passes all arguments (enforce via `tool_filter` + IAM) | Supports server-side `bound_params` & custom SQL/API tool YAML |
| **Best Fit** | Cloud-native multi-tenant ADK agents & Gemini Enterprise | Local dev, aspect-type discovery, custom composite tool servers |

## Architecture: Dual MCP Control Surface

```mermaid
flowchart LR
    AGT["Google ADK 2.15 LlmAgent"] -->|"McpToolset + StreamableHTTPConnectionParams"| H1["dataplex.googleapis.com/mcp (3 tools)"]
    AGT -->|"McpToolset (tool_filter for least privilege)"| H2["dataplex.googleapis.com/mcp/data-products (10 + get_operation)"]
    AGT -->|"McpToolset + StreamableHTTPConnectionParams"| H3["datalineage.googleapis.com/mcp (1 tool: search_lineage)"]
    AGT -->|"ToolboxToolset (toolbox-adk==1.4.0)"| TB["MCP Toolbox v0.31.0+ (127.0.0.1:5000 or --stdio)"]
    TB -->|"--prebuilt dataplex (DATAPLEX_PROJECT)"| DPX["Dataplex API (search_aspect_types, ...)"]
    TB -->|"--config lineage_tools.yaml"| LIN["Data Lineage API (datalineage-search-lineage -> search_lineage)"]
```

## The Three Hosted Remote MCP Endpoints (`15` Unique Tools)

`kc_ai_lab.catalog_ops.HOSTED_MCP_ENDPOINTS` pins the exact three official endpoints and their `15` unique tools. Notice that **`get_operation`** polls long-running operations (LROs) returned by mutating data product/asset calls, bringing the `/mcp/data-products` endpoint to `10` CRUD tools plus `1` shared LRO polling tool (`3 + 11 + 1 = 15` unique tools total):

| Endpoint (`StreamableHTTP`) | Count | Tool Names | Analyst Read-Only Allowlist |
| :--- | :---: | :--- | :--- |
| `https://dataplex.googleapis.com/mcp` | `3` | `search_entries`, `lookup_context`, `lookup_entry` | All `3` tools |
| `https://dataplex.googleapis.com/mcp/data-products` | `10` + `1` LRO | `create_data_product`, `get_data_product`, `list_data_products`, `update_data_product`, `delete_data_product`, `create_data_asset`, `get_data_asset`, `list_data_assets`, `update_data_asset`, `delete_data_asset`, `get_operation` | `get_data_product`, `list_data_products`, `get_data_asset`, `list_data_assets`, `get_operation` |
| `https://datalineage.googleapis.com/mcp` | `1` | `search_lineage` | `search_lineage` |

### Least-Privilege `tool_filter` Wiring in ADK `2.15.0`

Never expose `create_*`, `update_*`, or `delete_*` tools from `/mcp/data-products` to an interactive analyst agent. Always pass an explicit `tool_filter` allowlist and a per-request `header_provider` (never hardcoded bearer tokens) when constructing `McpToolset`:

```python
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

catalog_mcp = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://dataplex.googleapis.com/mcp",
        headers={"MCP-Protocol-Version": "2026-07-28"},
        timeout=30.0,
    ),
    tool_filter=["search_entries", "lookup_context", "lookup_entry"],
)
```

> [!IMPORTANT]
> **Stateless MCP `2026-07-28` Headers:** Always supply `x-goog-user-project: <project_id>` alongside `Authorization: Bearer <oauth_token>` via a dynamic `header_provider` callback in live runs so quota billing attaches cleanly to your workshop project without baking short-lived tokens into static connection configs.

## Local MCP Toolbox Configuration (`v0.31.0+`)

### 1. Prebuilt Dataplex Mode (`stdio`)

The prebuilt Dataplex bundle exposes **`search_aspect_types`** (not `list_aspect_types`—a frequent naming mistake!) and reads the target project from **`DATAPLEX_PROJECT`**:

```bash
export DATAPLEX_PROJECT="your-gcp-project-id"
toolbox --prebuilt dataplex --stdio
```

When serving over local HTTP for ADK's `ToolboxToolset`, bind explicitly to loopback `127.0.0.1` (`toolbox --prebuilt dataplex --address 127.0.0.1 --port 5000`) and connect with:

```python
from google.adk.tools.toolbox_toolset import ToolboxToolset

dataplex_toolbox = ToolboxToolset(
    server_url="http://127.0.0.1:5000",
    tool_names=["search_aspect_types"],
)
```

### 2. Data Lineage Declarative `--config` YAML

For Data Lineage through MCP Toolbox, pass `--config lineage_tools.yaml` mapping the `datalineage-search-lineage` tool kind to the exposed tool name `search_lineage`:

```yaml
sources:
  kc-lineage-source:
    kind: datalineage
    project: ${DATAPLEX_PROJECT}

tools:
  search_lineage:
    kind: datalineage-search-lineage
    source: kc-lineage-source
    description: Search upstream and downstream Data Lineage links for a FQN.

toolsets:
  kc_lineage_readonly:
    - search_lineage
```

## Hands-On Walkthrough

```bash
# 1. Print the 3 hosted MCP endpoints, 15 unique tools, and MCP Toolbox specs (offline)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.1_hosted_remote_mcp_and_mcp_toolbox/demo.py --print-plan

# 2. Instantiate real McpToolset & ToolboxToolset objects and validate Lineage YAML (offline)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.1_hosted_remote_mcp_and_mcp_toolbox/demo.py --dry-run

# 3. Verify live GCP pre-flight (dataplex.googleapis.com + datalineage.googleapis.com)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.1_hosted_remote_mcp_and_mcp_toolbox/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough inspecting toolsets, `tool_filter` boundaries, and YAML rendering.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `build_hosted_mcp_toolsets(*, readonly: bool = True, protocol_version: str = "2026-07-28")` — construct three real `McpToolset` instances over `StreamableHTTPConnectionParams`, withholding all `create_*`/`update_*`/`delete_*` tools when `readonly=True`.
2. `build_toolbox_dataplex_toolset(server_url: str = "http://127.0.0.1:5000")` — validate loopback/HTTPS URL safety and return a real `ToolboxToolset` requesting `["search_aspect_types"]`.
3. `render_lineage_toolbox_yaml(project_id: str)` — return valid YAML defining source kind `datalineage` and mapping `datalineage-search-lineage` to `search_lineage`.

Compare your implementation against [`solution.py`](./solution.py) and run `solution.py --dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Wrong prebuilt tool name** | Request `list_aspect_types` instead of `search_aspect_types` | Toolbox fails tool lookup (`tool not found`) | Pin verified prebuilt name `search_aspect_types` in unit tests and CI |
| **Write tools leaked to analyst** | Mount `/mcp/data-products` without `tool_filter` | Analyst agent receives `delete_data_product` and `delete_data_asset` | Always apply explicit read-only `tool_filter` **and** least-privilege IAM (`roles/dataplex.viewer`) |
| **Missing `DATAPLEX_PROJECT`** | Run `toolbox --prebuilt dataplex --stdio` without env var | Startup fails before serving JSON-RPC | Export `DATAPLEX_PROJECT` explicitly or inject via secret/runtime config |
| **Plaintext remote MCP URL** | Pass `http://dataplex.googleapis.com/mcp` to `StreamableHTTPConnectionParams` | Builder raises `ValueError` | Require `https://` for all remote MCP endpoints; allow `http://` strictly on `127.0.0.1`/`localhost` |
| **Outdated Toolbox binary** | Run MCP Toolbox `< v0.31.0` | Missing `datalineage-search-lineage` kind or Dataplex prebuilt flags | Pin `toolbox >= v0.31.0` and `toolbox-adk==1.4.0` in container images |
| **Missing quota project header** | Call hosted MCP with user ADC lacking quota project | `HTTP 403 USER_PROJECT_DENIED` | Inject `x-goog-user-project` dynamically via `header_provider` |
| **Orphaned LRO mutation** | Call `create_data_product` and ignore returned operation name | Async failure goes unnoticed by agent | Include `get_operation` in steward/admin toolsets and poll until `done=true` |

## Key Takeaways

- **Prefer Hosted Remote MCP first:** Three Google-managed `StreamableHTTP` endpoints expose `15` unique catalog, data product, and lineage tools with zero infrastructure under stateless MCP `2026-07-28`.
- **Add MCP Toolbox (`v0.31.0+`) for gaps & binding:** Pair `ToolboxToolset` (`toolbox-adk==1.4.0`) with `--prebuilt dataplex --stdio` (`search_aspect_types`, `DATAPLEX_PROJECT`) and declarative YAML (`datalineage-search-lineage` → `search_lineage`).
- **Filter twice:** Combine ADK `tool_filter` allowlists with per-user IAM so read-only analysts can never invoke data-product mutations.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — MCP Overview | [MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) |
| Knowledge Catalog — Use Remote MCP | [Use Remote MCP Servers](https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp) |
| Knowledge Catalog — MCP Reference | [MCP Tool Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp) |
| Knowledge Catalog — `lookup_context` Tool | [MCP Tool: lookup_context](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/lookup_context) |
| Knowledge Catalog — `get_operation` Tool | [MCP Tool: get_operation](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/get_operation) |
| Knowledge Catalog — MCP Toolbox Pre-Built Tools | [Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/knowledge-catalog/docs/pre-built-tools-with-mcp-toolbox) |
| Data Lineage — Use Remote MCP | [Use Data Lineage MCP](https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage-mcp) |
| Data Lineage — Use MCP Toolbox | [Use Data Lineage MCP Toolbox](https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage-mcp-toolbox) |
| Data Lineage — `search_lineage` Reference | [MCP Tool: search_lineage](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp/tools_list/search_lineage) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
