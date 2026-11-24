# Module 05 — Model Context Protocol (MCP) and Managed GCP MCP

> **Estimated time:** 100–120 min (4 lessons) | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.02–\$0.05 (live) | **Google Cloud services:** Vertex AI, Cloud Run, BigQuery MCP, IAM, MCP Toolbox for Databases

## Executive Overview

Hard-coding custom REST wrappers inside every agent duplicates authentication, schema parsing, and retry logic across teams. Module 05 teaches the **Model Context Protocol (`2026-07-28`)** progression across four production tiers for the **TheLook e-commerce analyst** (`bigquery-public-data.thelook_ecommerce`), replacing legacy weather stubs with real deterministic catalog servers, authenticated Cloud Run endpoints, Google Cloud managed MCP endpoints, and parameterized SQL templates:

1. **Local MCP over Stdio (`l05_1`):** Author a deterministic FastMCP server (`server.py`) communicating over stdin/stdout pipes via camelCase `McpToolset` and `StdioConnectionParams`, closing subprocesses cleanly with `await toolset.close()`.
2. **Remote MCP on Cloud Run (`l05_2`):** Host a FastMCP server over GA **Streamable HTTP** (`StreamableHTTPConnectionParams`) on non-8000 loopback (`127.0.0.1:8081/mcp`) locally or Cloud Run remotely with an OIDC ID-token `header_provider` (explicitly marking legacy SSE transport deprecated).
3. **Google Cloud Managed MCP (`l05_3`):** Connect directly to Google-hosted **`https://bigquery.googleapis.com/mcp`** using ADC bearer tokens, `x-goog-user-project`, read-only `tool_filter` (`execute_sql_readonly`), and IAM `roles/mcp.toolUser` + `tool.isReadOnly == true` conditions, alongside the full Google Cloud Managed MCP catalog.
4. **MCP Toolbox for Databases (`l05_4`):** Decouple DBA-approved parameterized SQL (`tools.yaml`) from the LLM via `ToolboxToolset` so the model supplies typed parameters (`@row_limit`) rather than free-form SQL.

## Architecture & Four-Tier MCP Progression

```mermaid
flowchart LR
    A["TheLook LlmAgent<br/>(gemini-3.8-flash)"] --> T1["l05_1 McpToolset<br/>StdioConnectionParams"]
    A --> T2["l05_2 McpToolset<br/>StreamableHTTP + ID-Token"]
    A --> T3["l05_3 McpToolset<br/>Managed BigQuery MCP"]
    A --> T4["l05_4 ToolboxToolset<br/>Parameterized tools.yaml"]
    T1 --> S1["Local FastMCP<br/>server.py (stdin/stdout)"]
    T2 --> S2["Cloud Run FastMCP<br/>127.0.0.1:8081/mcp or HTTPS"]
    T3 --> S3["bigquery.googleapis.com/mcp<br/>roles/mcp.toolUser + isReadOnly"]
    T4 --> S4["MCP Toolbox Server<br/>127.0.0.1:5000 -> BigQuery"]
```

## Lesson Map

| Lesson | Path | Core ADK 2.15 APIs | Google Cloud Services | Target Time |
| :--- | :--- | :--- | :--- | :---: |
| **`l05_1`** | [Local MCP over Stdio](./l05_1_local_mcp_stdio/README.md) | `McpToolset`, `StdioConnectionParams`, `FastMCP` (`stdio`) | Vertex AI | 25 min |
| **`l05_2`** | [Remote MCP on Cloud Run (Streamable HTTP)](./l05_2_remote_mcp_on_cloud_run/README.md) | `McpToolset`, `StreamableHTTPConnectionParams`, `header_provider` (SSE deprecated) | Vertex AI, Cloud Run | 25 min |
| **`l05_3`** | [Google Cloud Managed MCP (BigQuery)](./l05_3_google_cloud_managed_mcp/README.md) | `McpToolset`, `tool_filter`, `roles/mcp.toolUser`, IAM CEL `tool.isReadOnly` | Vertex AI, BigQuery MCP, IAM | 30 min |
| **`l05_4`** | [MCP Toolbox for Databases](./l05_4_mcp_toolbox_for_databases/README.md) | `ToolboxToolset`, declarative `tools.yaml` (`bigquery-sql`) | Vertex AI, BigQuery | 25 min |

## Direct Artifact Index

- `l05_1_local_mcp_stdio/` — 7-file lesson bundle + local deterministic FastMCP `server.py`.
- `l05_2_remote_mcp_on_cloud_run/` — 7-file lesson bundle + Streamable HTTP FastMCP `server.py` (`127.0.0.1:8081`).
- `l05_3_google_cloud_managed_mcp/` — 7-file lesson bundle targeting `https://bigquery.googleapis.com/mcp` with managed MCP catalog.
- `l05_4_mcp_toolbox_for_databases/` — 7-file lesson bundle + DBA-approved `tools.yaml`.

## Key Engineering Invariants & Bug Fixes

- **CamelCase `McpToolset`:** Always import `McpToolset` from `google.adk.tools.mcp_tool` (never deprecated `MCPToolset`).
- **Streamable HTTP Over Legacy SSE:** MCP `2026-07-28` standardizes on `StreamableHTTPConnectionParams`; `SseConnectionParams` is retained solely for legacy migration.
- **Zero Port Clash with `adk web`:** Local remote MCP servers bind to `127.0.0.1:8081/mcp` (and MCP Toolbox to `127.0.0.1:5000`), leaving `127.0.0.1:8000` free for `adk web`.
- **Two-Layer Managed MCP Security:** Pair ADK client-side `tool_filter` (allowing only read-only tools like `execute_sql_readonly`) with server-side IAM `roles/mcp.toolUser` + `tool.isReadOnly == true` CEL conditions and OAuth bearer + `x-goog-user-project` headers (never API keys).
- **Deterministic Local Fixtures:** Zero external third-party weather API dependencies remain anywhere in the module.

## MCP Tier Selection Matrix

Select the simplest MCP deployment tier that satisfies your trust boundary, scaling profile, and SQL governance requirements:

| Tier | Lesson | Transport & ADK Class | Authentication Model | Hosting Owner | Best Fit |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **Tier 1 — Local Stdio** | `l05_1` | `StdioConnectionParams` (`McpToolset`) | Local process trust (OS user) | Developer workstation / container sidecar | Rapid local tool prototyping and deterministic unit testing |
| **Tier 2 — Remote Cloud Run** | `l05_2` | `StreamableHTTPConnectionParams` (`McpToolset`) | OIDC ID token via `header_provider` + `roles/run.invoker` | Your team (Cloud Run `--no-allow-unauthenticated`) | Shared internal microservices and custom enterprise APIs |
| **Tier 3 — Managed GCP MCP** | `l05_3` | `StreamableHTTPConnectionParams` (`McpToolset`) | ADC OAuth bearer + `x-goog-user-project` + `roles/mcp.toolUser` | Google Cloud (zero servers to patch) | Native BigQuery, Compute, GKE, Maps, and Developer Knowledge access |
| **Tier 4 — MCP Toolbox** | `l05_4` | `ToolboxToolset` (`tools.yaml`) | IAM / DB credentials on Toolbox server | Your team or Cloud Run Toolbox binary | DBA-governed parameterized SQL where the LLM never writes raw DDL/DML |

## Google Cloud Managed MCP Endpoints Reference

Lesson `l05_3` focuses on BigQuery Managed MCP (`https://bigquery.googleapis.com/mcp`) and introduces the broader Google-hosted MCP catalog using the same ADC + `x-goog-user-project` + `roles/mcp.toolUser` pattern:

| Google Cloud Service | Managed MCP Endpoint | Primary Capability |
| :--- | :--- | :--- |
| **BigQuery** | `https://bigquery.googleapis.com/mcp` | Dataset inspection, table schemas, and `execute_sql_readonly` analytics |
| **Compute Engine** | `https://compute.googleapis.com/mcp` | VM instance and zone metadata inspection |
| **Google Kubernetes Engine** | `https://container.googleapis.com/mcp` | Cluster topology and workload diagnostics |
| **Google Maps Grounding** | `https://mapstools.googleapis.com/mcp` | Geospatial search, routing, and place lookup |
| **Developer Knowledge** | `https://developerknowledge.googleapis.com/mcp` | Live Google Cloud documentation retrieval |

## Companion Reference Hubs

- **Theoretical Lecture:** [Lecture 05 — Model Context Protocol and Managed MCP](../lectures/05_model_context_protocol_and_managed_mcp.md)
- **Architecture ADR:** [Architecture 05 — MCP Stdio, Cloud Run, and Managed MCP Topology](../architectures/05_mcp_stdio_cloud_run_and_managed_mcp_topology.md)
- **Production Cheatsheet:** [Cheatsheet 05 — MCP Transports and Managed MCP Endpoints](../cheatsheets/05_mcp_transports_and_managed_mcp_endpoints.md)
- **Presentation Slides:** [Deck 03 — MCP, Config, Testing, and First Deploy](../slides/03_mcp_config_testing_and_first_deploy_deck.md)

## Quickstart Run Commands

```bash
# Deterministic offline verification across all four M05 lessons
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_1_local_mcp_stdio/demo.py --offline
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/demo.py --offline
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_3_google_cloud_managed_mcp/demo.py --offline
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/demo.py --offline

# Live Managed BigQuery MCP smoke (requires roles/mcp.toolUser on active ADC principal)
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_3_google_cloud_managed_mcp/demo.py
```

## Module Production Checklist

- [ ] Every stdio `McpToolset` closes cleanly in `finally:` (`await toolset.close()`) with zero lingering subprocesses.
- [ ] Cloud Run MCP endpoints deploy with `--no-allow-unauthenticated` and receive OIDC ID tokens via `header_provider`.
- [ ] Managed GCP MCP endpoints use ADC bearer tokens + `x-goog-user-project`, read-only `tool_filter`, and IAM `tool.isReadOnly == true` conditions.
- [ ] `tools.yaml` queries use typed `@parameter` bindings with zero string interpolation or DDL/DML statements.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
