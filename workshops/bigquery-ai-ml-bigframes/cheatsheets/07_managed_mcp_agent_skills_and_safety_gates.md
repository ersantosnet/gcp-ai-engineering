# Cheatsheet 07: Managed BigQuery MCP, Agent Skills, ADK 2.x & Safety Gates

> **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 08](../architectures/08_mlops_dlp_before_model_armor_adr.md) | [Architecture 09](../architectures/09_agentic_mcp_adk2_workflow_and_studio_adr.md) | [References](../references/README.md)

## 1. Mandatory Enterprise Safety Gate: Cloud DLP v2 BEFORE Regional Model Armor

Every prompt and tool output in Modules `08`–`09` and `studio/` Tab 5 flows through a deterministic two-stage safety sequence implemented in `bq_ai_lab.safety.screen_text_dlp_then_model_armor`:

```mermaid
flowchart LR
    In["User Prompt or Non-Dict Tool Output"] --> Ser["Safe Serialization · Pydantic / List / Dict"]
    Ser --> DLP["Stage 1: Cloud DLP v2 De-Identification · bq-ai-workshop-dlp-deid"]
    DLP --> MA["Stage 2: Regional Model Armor REP · bq-ai-workshop-ma-guard"]
    MA -->|"MATCH_NOT_FOUND"| LLM["Allow to Gemini / BigQuery MCP"]
    MA -->|"MATCH_FOUND"| Block["Fail-Closed SafetyVerdict · Block & Audit"]
```

### Non-Negotiable Safety Implementation Rules

| Invariant | Exact Contract | Why |
| :--- | :--- | :--- |
| **Strict Stage Ordering** | **Cloud DLP v2 runs FIRST (`dlp_call_seq < ma_call_seq`), Regional Model Armor runs SECOND** | Guarantees raw PII/SSN/email/phone tokens are de-identified before prompt-injection screening or LLM inference ever sees the payload. |
| **AIP-122 Hyphenated Template IDs** | DLP: `bq-ai-workshop-dlp-deid` · Model Armor: `bq-ai-workshop-ma-guard` | Matches Google Cloud AIP-122 naming rules (`^[a-z0-9-]+$`) and isolates workshop templates from shared project resources. |
| **Regional Model Armor Endpoint** | `modelarmor.{region}.rep.googleapis.com` (e.g., `modelarmor.us-central1.rep.googleapis.com`) | Regional Endpoint (REP) routing prevents cross-region data egress and matches `google-cloud-modelarmor==0.7.5`. |
| **Zero Project Floor Mutations** | Never alter project-wide Model Armor Floor Settings | Preserves organizational defaults and prevents unintended blast radius across sibling apps. |
| **Live DLP Finding Count** | `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` when `resp.overview` is present | Accurate nested proto traversal for audit trails and `SafetyVerdict.dlp_findings_count`. |
| **Error & Payload Resilience** | Handle both `NotFound` and `InvalidArgument` cleanly; serialize non-`dict` tool outputs (Pydantic models, lists) before screening | Prevents unhandled exceptions from bypassing safety gates. |

## 2. Public Google-Hosted Managed BigQuery MCP Server Ecosystem

Connect AI agents directly to Google's managed Streamable HTTP MCP endpoints using OAuth 2.0 ADC credentials and `roles/mcp.toolUser`.

| Managed MCP Server | Endpoint / Reference Hub | Primary Tools & Security Posture |
| :--- | :--- | :--- |
| **BigQuery Core MCP** (`https://bigquery.googleapis.com/mcp`) | [BigQuery MCP Reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp) | **9 tools:** `list_dataset_ids`, `get_dataset_info`, `list_table_ids`, `get_table_info`, **`execute_sql_readonly`** *(allowlist default)*, `execute_sql` *(only mutating tool — restrict via IAM deny or `tool_filter`)*, `get_query_results`, `cancel_job`, `get_job`. |
| **BigQuery Migration MCP** | [Migration MCP Reference](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp) | **12 tools:** `translate_query`, `get_translation`, `explain_translation`, `generate_ddl_suggestion`, `fetch_ddl_suggestion`, `translate_batch_queries`, `fetch_batch_translation`, `generate_batch_ddl_suggestion`, `fetch_batch_ddl_suggestion`, `translate_metadata`, `trace_lineage`, `get_lineage`. |
| **BigQuery Data Transfer MCP** | [Data Transfer MCP Reference](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp) | **13 tools:** `list_data_sources`, `get_data_source`, `create_transfer_config`, `update_transfer_config`, `delete_transfer_config`, `get_transfer_config`, `list_transfer_configs`, `start_manual_transfer_runs`, `list_transfer_runs`, `get_transfer_run`, `delete_transfer_run`, `list_transfer_logs`, `check_valid_creds`. |

### Core BigQuery MCP Hard Limits & Read-Only Allowlist

- **Required IAM Roles:** `roles/mcp.toolUser` (`mcp.tools.call`), `roles/bigquery.jobUser` (`bigquery.jobs.create`), `roles/bigquery.dataViewer` (`bigquery.tables.getData`).
- **OAuth Scope:** `https://www.googleapis.com/auth/bigquery`.
- **Execution Bounds:** `3`-minute default query timeout, **`3,000`-row** direct response cap, no Google Drive external tables, and `execute_sql_readonly` blocks DDL/DML, Python UDFs, and GQL queries.
- **Production Agent Rule:** Pass an explicit read-only `tool_filter` (`["list_dataset_ids", "get_dataset_info", "list_table_ids", "get_table_info", "execute_sql_readonly"]`) to `McpToolset` so autonomous agents cannot invoke `execute_sql`.

## 3. BigQuery Agent Skills & `BigQueryAgentAnalyticsPlugin`

### 3.1 Open Agent Skills (`agentskills.io`)

```bash
# Foundational BigQuery CLI, client libraries, Terraform, IAM & MCP skill
npx skills add google/skills --skill bigquery-basics

# BigQuery AI & ML skill (AI.GENERATE, AI.FORECAST, AI.DETECT_ANOMALIES)
npx skills add google/skills --skill bigquery-ai-ml
```

### 3.2 Agent Telemetry via `BigQueryAgentAnalyticsPlugin` -> `agent_events`

Attach `BigQueryAgentAnalyticsPlugin` to stream multi-turn user requests, model responses, tool invocations, token metrics, and errors asynchronously via the **BigQuery Storage Write API (gRPC)** into `bq_ai_workshop.agent_events` without blocking agent latency. Analyze causal traces directly with SQL and `AI.GENERATE` root-cause summaries.

## 4. Google ADK 2.x (`google-adk==2.15.0`) Verified Graph & Evaluation Imports

> [!IMPORTANT]
> **Empirically Verified ADK `2.15.0` Contract:** Build multi-stage capstone pipelines with graph-based **`Workflow`** (`Edge`, `START`, `FunctionNode`) — never deprecated `SequentialAgent`, `ParallelAgent`, or `LoopAgent`. Use **`AgentEvaluator`** from `google.adk.evaluation` (`GraderPipeline` does not exist in `2.15.0`).

```python
from google.adk.agents import LlmAgent, BaseAgent
from google.adk.evaluation import AgentEvaluator
from google.adk.integrations.bigquery import BigQueryCredentialsConfig, BigQueryToolset
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import BigQueryAgentAnalyticsPlugin
from google.adk.runners import InMemoryRunner
from google.adk.tools import FunctionTool
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
from google.adk.workflow import Edge, FunctionNode, START, Workflow
```

## 5. `BigQuery AI Showcase Studio` (`127.0.0.1:8091`) Operations Quick Reference

| Setting / Endpoint | Exact Contract |
| :--- | :--- |
| **Bind Address & Port** | Strictly loopback **`127.0.0.1:8091`** (`BQ_AI_STUDIO_PORT=8091`; never `0.0.0.0`; avoids `:8086`–`:8090`). |
| **Health Endpoints** | `GET /api/health` and `GET /health` (avoids reserved Cloud Run internal probe paths) returning `{"status": "ok", "mode": "live" \| "offline_preview", "badge": "LIVE BIGQUERY" \| "OFFLINE PREVIEW", "project_masked": "..."}`. |
| **5 Interactive Tabs** | Tab 1 `/api/tab1/sql-playground` · Tab 2 `/api/tab2/document-explorer` (GCS bucket allowlist + HTTP `422` SSRF guard) · Tab 3 `/api/tab3/hybrid-rank` · Tab 4 `/api/tab4/foundation-ml` · Tab 5 `/api/tab5/safety-agent` (DLP -> Model Armor + graph preview). |
| **Browser Security** | Strict CSP (`default-src 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, zero native browser alerts, zero unsafe `innerHTML`. |

```bash
# Start the interactive Showcase Studio locally (accessible via VS Code port forwarding)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python -m studio.app
# Open http://localhost:8091  |  Health check: curl -s http://127.0.0.1:8091/api/health
```

## 6. Official Documentation References

- [Use the BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)
- [BigQuery MCP Server Reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp)
- [BigQuery Migration MCP Reference](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp)
- [BigQuery Data Transfer MCP Reference](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp)
- [BigQuery Agent Skills Overview](https://docs.cloud.google.com/bigquery/docs/agent-skills-overview)
- [BigQuery Agent Analytics](https://docs.cloud.google.com/bigquery/docs/bigquery-agent-analytics)
- [Conversational Analytics Overview](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)
- [Create BigQuery Data Agents](https://docs.cloud.google.com/bigquery/docs/create-data-agents)
- [Scan BigQuery Data with Sensitive Data Protection (DLP)](https://docs.cloud.google.com/bigquery/docs/scan-with-dlp)
