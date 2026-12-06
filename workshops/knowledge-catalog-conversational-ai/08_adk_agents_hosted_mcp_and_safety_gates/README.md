# Module 08 — Google ADK Agents, Hosted MCP & Safety Gates

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

Module 08 turns Knowledge Catalog metadata, Data Lineage graphs, and Conversational Analytics Data Agents into production **Google ADK `2.15.0`** agents defended by a three-layer safety pipeline. You connect to Google's three hosted remote MCP endpoints alongside the local **MCP Toolbox**, run identifier-safe multi-agent packages under `adk web`, compose compiled **`Workflow`** DAGs with strictly read-only **`DataAgentToolset`** and **`BigQueryToolset`** integrations, and enforce **Metadata Gate (`0 B`) → Cloud DLP v2 → Regional Model Armor REP** with zero-content BigQuery telemetry.

## Module Architecture

```mermaid
flowchart LR
    USR["Analyst / User Prompt"] --> L2P["Layer 2: Cloud DLP v2 (kc-ai-workshop-dlp-deid)"]
    L2P --> L3P["Layer 3: Regional Model Armor REP (kc-ai-workshop-ma-guard)"]
    L3P --> WF["ADK 2.15 Compiled Workflow DAG"]
    WF --> DISC["adk_agents/discovery_agent (search_entries -> lookup_context)"]
    WF --> ENR["adk_agents/enrichment_agent (HITL diff -> changeRequest)"]
    WF --> ANA["adk_agents/conversational_analyst & guarded_analyst"]
    DISC -->|"StreamableHTTP MCP (2026-07-28)"| RMCP["3 Hosted Remote MCP Endpoints (15 unique tools)"]
    DISC -->|"stdio / HTTP"| TBX["MCP Toolbox (toolbox-adk, search_aspect_types)"]
    ANA --> L1["Layer 1: before_tool_callback Metadata Gate (0 B block)"]
    L1 -->|"Certified GOLD + DQ Pass"| DAT["DataAgentToolset (modification=False) & BigQueryToolset (BLOCKED)"]
    DAT --> L2R["after_tool_callback: DLP v2 -> Model Armor REP"]
    WF -.->|"Zero-Content OTel & Plugin"| BQ["kc_ai_workshop.agent_events"]
```

## Lessons

| Lesson | Topic | Key Contracts & Guardrails | Artifacts |
| :--- | :--- | :--- | :--- |
| [08.1 — Hosted Remote MCP & MCP Toolbox](./08.1_hosted_remote_mcp_and_mcp_toolbox/README.md) | 3 hosted Remote MCP endpoints (`15` unique tools) + local MCP Toolbox (`v0.31.0+`) | Stateless MCP `2026-07-28`, `McpToolset` + `StreamableHTTPConnectionParams`, `ToolboxToolset` (`toolbox-adk==1.4.0`), `search_aspect_types`, `datalineage-search-lineage` → `search_lineage` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| [08.2 — Discovery & Metadata Enrichment ADK Agents](./08.2_discovery_and_metadata_enrichment_adk_agents/README.md) | Semantic discovery, `AgentTool` composition & 4-step HITL metadata enrichment | `adk_agents/discovery_agent/`, `adk_agents/enrichment_agent/`, `NestedAgentLoader` identifier-safe layout, `adk web --host 127.0.0.1 --port 8000 adk_agents` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| [08.3 — Compiled Workflow DAG, Data Agent & BigQuery Toolsets](./08.3_compiled_workflow_dag_data_agent_and_bigquery_toolsets/README.md) | Compiled ADK `2.15.0` `Workflow` DAG + read-only Data Agent & BigQuery toolsets | Direct `LlmAgent` edges in `Workflow` (no `AgentNode`), `DataAgentToolset(enable_data_agent_modification=False)`, `google.adk.integrations.bigquery.BigQueryToolset` (`WriteMode.BLOCKED`), `get_bigquery_skill` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| [08.4 — Three-Layer Defense-in-Depth Safety & Telemetry](./08.4_three_layer_defense_in_depth_safety_and_telemetry/README.md) | `0 B` Metadata Gate → Cloud DLP v2 → Regional Model Armor REP + BigQuery telemetry | `adk_agents/guarded_analyst/`, `ModelArmorPlugin`, `modelarmor.<region>.rep.googleapis.com`, `BigQueryAgentAnalyticsPlugin`, zero-content OTel flags | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |

## Agent Package Directory Layout

ADK's `NestedAgentLoader` imports each agent folder as a standard Python package, so all five runnable agents live in identifier-safe directories under [`../adk_agents/`](../adk_agents/) rather than dotted lesson folders (`08.2_*`):

| Package | Root Type | Role | Lesson |
| :--- | :--- | :--- | :--- |
| `adk_agents/discovery_agent` | `LlmAgent` | Semantic `search_entries` + YAML `lookup_context` (`<= 10` entries) | 08.2 |
| `adk_agents/enrichment_agent` | `LlmAgent` | 4-step HITL `download → enrich → unified diff → changeRequest` | 08.2 |
| `adk_agents/conversational_analyst` | `LlmAgent` | Read-only `DataAgentToolset` + `BigQueryToolset` + MCP allowlist | 08.3 |
| `adk_agents/guarded_analyst` | `LlmAgent` | 3-layer safety callbacks (`metadata_first_before_tool`, `screen_output_after_tool`) | 08.4 |
| `adk_agents/capstone_workflow` | `Workflow` | End-to-end 3-stage compiled DAG (`discover → analyze → synthesize`) | 08.3 & 09.3 |

```bash
# Launch the interactive ADK Dev UI on loopback (VS Code Remote SSH auto-forwards port 8000)
uv run adk web --host 127.0.0.1 --port 8000 adk_agents
```

## Prerequisites

1. Workshop virtual environment synced via `uv sync` (`google-adk==2.15.0`, `toolbox-adk==1.4.0`).
2. All `--print-plan` and `--dry-run` invocations run completely offline without cloud credentials.
3. For live runs, complete Module 00 bootstrap (`infra/bootstrap_knowledge_catalog.py`) so `kc_ai_workshop`, the Terraform Cloud DLP template (`kc-ai-workshop-dlp-deid`), and the SDK Regional Model Armor template (`kc-ai-workshop-ma-guard`) are active.

## Official Documentation

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog MCP Overview | [MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) |
| Use Remote MCP Servers | [Use Remote MCP](https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp) |
| Pre-Built Tools with MCP Toolbox | [MCP Toolbox for Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/pre-built-tools-with-mcp-toolbox) |
| Use Discovery Agent | [Discovery Agent](https://docs.cloud.google.com/knowledge-catalog/docs/use-discovery-agent) |
| Build Agent to Enrich Metadata | [Metadata Enrichment Agent](https://docs.cloud.google.com/knowledge-catalog/docs/build-agent-to-enrich-metadata) |
| Security, Privacy & Compliance | [Knowledge Catalog Security](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) |
| Google ADK Documentation | [adk.dev](https://adk.dev/) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
