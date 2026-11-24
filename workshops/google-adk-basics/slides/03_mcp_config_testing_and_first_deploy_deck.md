---
marp: true
theme: default
paginate: true
---

# Google ADK Basics — Deck 03
## MCP, Declarative Config, Testing, and First Deploy (`m05`, `m06`)

- **Scope:** Lessons `l05_1`–`l05_4` (MCP Ecosystem) and `l06_1`–`l06_4` (Stage 1 Capstone)
- **Deliverable:** Deployed TheLook Analyst on Vertex AI Agent Runtime (`grade.py` `100/100`)
- **Companions:** [Lecture 05](../lectures/05_model_context_protocol_and_managed_mcp.md) · [Lecture 06](../lectures/06_declarative_config_testing_and_first_deploy.md) · [Cheatsheet 05](../cheatsheets/05_mcp_transports_and_managed_mcp_endpoints.md) · [Cheatsheet 06](../cheatsheets/06_adk_cli_quick_reference.md)

---

## Model Context Protocol (`2026-07-28`) Architecture

Standardize tool discovery and execution across local, self-hosted, and Google-managed servers:

```mermaid
flowchart LR
    H["ADK Host (LlmAgent)"] --> C["McpToolset (MCP Client)"]
    C -->|"Stdio (l05_1)"| S1["Local FastMCP Subprocess"]
    C -->|"Streamable HTTP + OIDC (l05_2)"| S2["Cloud Run FastMCP Service"]
    C -->|"Streamable HTTP + OAuth (l05_3)"| S3["Google Cloud Managed MCP"]
    H --> T["ToolboxToolset (l05_4)"] --> S4["MCP Toolbox for Databases"]
```

- **JSON-RPC 2.0 contract:** Clients discover capabilities via `tools/list` and execute typed calls via `tools/call`.
- **Caching win:** Setting `tool_list_cache_ttl_seconds=300` eliminates 19 redundant `tools/list` round-trips over a 20-turn session (`~3.0s` saved).

---

## Local Stdio vs. Remote Cloud Run Streamable HTTP (`l05_1`, `l05_2`)

Always import camelCase `McpToolset` and avoid legacy SSE:

| Pattern | ADK `2.15.0` Connection Params | Auth & Deployment Rule |
| :--- | :--- | :--- |
| **Local Stdio (`l05_1`)** | `StdioConnectionParams(server_params=...)` | Subprocess over stdin/stdout; zero open network ports. |
| **Cloud Run HTTP (`l05_2`)** | `StreamableHTTPConnectionParams(url=...)` | GA remote standard; inject OIDC ID token via `header_provider`. |
| **Legacy SSE** | `SseConnectionParams` | **Deprecated**—migrate all remote endpoints to Streamable HTTP. |

- **Local port separation:** Run `adk web` on `127.0.0.1:8000` and local Streamable HTTP MCP servers (`MCP_HTTP_URL`) on `127.0.0.1:8081/mcp`.

---

## Google Cloud Managed Remote MCP (`l05_3`)

Connect directly to `https://bigquery.googleapis.com/mcp` with zero custom server maintenance:

- **Mandatory headers (never API keys!):**
  - `Authorization: Bearer <adc_oauth_access_token>`
  - `x-goog-user-project: <quota_project_id>`
- **Dual IAM enforcement:** Principal needs `roles/mcp.toolUser` **and** BigQuery service roles (`roles/bigquery.jobUser`, `roles/bigquery.dataViewer`).
- **Defense-in-depth read-only controls:**
  - Client-side: `tool_filter=["list_table_ids", "get_table_info", "execute_sql_readonly"]`
  - Server-side IAM CEL condition: `resource.service == "bigquery.googleapis.com" && tool.isReadOnly == true`

---

## Google Cloud Managed MCP Ecosystem Catalog

BigQuery is one entry in a growing managed Google Cloud MCP control plane:

| Service | Managed Endpoint | Stage | Key Companion |
| :--- | :--- | :---: | :--- |
| **BigQuery** | `https://bigquery.googleapis.com/mcp` | **GA** | Basics `l05_3` |
| **Knowledge Catalog** | `https://dataplex.googleapis.com/mcp` | **GA** | Intermediate `l04_5` |
| **Spanner** | `https://spanner.googleapis.com/mcp` | **GA** | Advanced `l04_5` |
| **Managed Spark** | `https://dataproc.googleapis.com/mcp` | **GA** | [Spark MCP 07.3](../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/README.md) |
| **Cloud Run & GCS** | `run.googleapis.com/mcp`, `storage.googleapis.com/storage/mcp` | **GA** | Ops & artifacts |
| **Agent Retrieval / Search** | `vectorsearch.googleapis.com/mcp`, `discoveryengine.googleapis.com/mcp` | **Preview** | Semantic retrieval |

---

## `ToolboxToolset` — Declarative Parameterized SQL (`l05_4`)

When DBAs prohibit free-form model-generated SQL, deploy **MCP Toolbox for Databases**:

- **Declarative `tools.yaml`:** Engineers author reviewed parameterized SQL templates (`sources`, `tools`, `toolsets`).
- **ADK integration:** `ToolboxToolset(server_url=..., toolset_name="thelook_analytics", bound_params={"row_limit": 20})`.
- **Tamper-proof bindings:** `bound_params` injects tenant IDs or row limits from trusted server code so prompt injection cannot override query predicates.
- **When to choose:** Use `BigQueryToolset` / Managed BigQuery MCP for open exploration; use `ToolboxToolset` for audited, repeatable enterprise KPIs.

---

## Declarative YAML Agents (`l06_1`)

Author simple, reviewable agents in `root_agent.yaml` without Python boilerplate:

```yaml
name: thelook_yaml_analyst
model: gemini-3.8-flash
description: Declarative TheLook KPI analyst.
instruction: Answer concise retail KPI questions using registered tools.
tools:
  - name: google.adk.tools.load_artifacts
  - name: m06_config_testing_and_first_deploy.l06_1_declarative_yaml_agents.tools.lookup_kpi
```

- **ADK `2.15.0` schema catch:** `ToolConfig` enforces `extra='forbid'`—**never** add a `module:` key under `tools:`.
- **CLI path syntax:** Pass the **folder** path (`adk run path/to/lesson_folder "query"`), not the `.yaml` filename.

---

## Deterministic Testing Pyramid (`l06_2`)

Ship agent changes with CI confidence at \$0.00 token spend before running live Vertex AI checks:

1. **Fast Unit & Integration (`pytest` + `InMemoryRunner` + `adk_lab`):**
   - `ScriptedLlm` v2 drives deterministic tool calls and structured outputs with zero fabricated cache tokens.
   - `adk_lab.fakes` simulates 9 GCP services **only** under `--offline` (refuses live mode).
   - `AgentLoader` test proves all 23 lessons load cleanly without import errors.
2. **Trajectory & Rubric Evaluation (`adk eval` / `adk test`):**
   - Verifies tool trajectories and answer quality via `*.evalset.json` and `adk test`.
3. **Conformance Replay (`adk conformance test --mode replay`):**
   - Conceptually replays `spec.yaml` + `generated-recordings.yaml`; in `2.15.0`, `record` is WIP and `--mode live` is unimplemented, so `ScriptedLlm` + `adk_lab.fakes` remain primary CI.

---

## First Deploy to Vertex AI Agent Runtime (`l06_3`)

Package and deploy a self-contained ADK agent cleanly with modern `2.15.0` flags:

```bash
uv run --directory workshops/google-adk-basics adk deploy agent_engine \
  --project "$GOOGLE_CLOUD_PROJECT" \
  --region us-central1 \
  --display_name "thelook-analyst-stage1" \
  --python_version 3.12 \
  --otel_to_cloud \
  m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime
```

- **Self-contained `agent.py`:** Keep `l06_3` and `l06_4` `agent.py` importing only stdlib, `google.adk.*`, `google.genai.*`, and `google.cloud.*` (zero `adk_lab` imports in `agent.py`).
- **Avoid deprecated flags:** Never pass `--trace_to_cloud`, `--staging_bucket`, `--adk_app`, or `--requirements_file`.

---

## Capstone Stage 1: TheLook Analyst (`l06_4`) and `grade.py`

Combines Modules 01–06 into one deployed production foundation:

```mermaid
flowchart LR
    U["Executive User"] --> AE["Vertex AI Agent Runtime<br/>TheLook Analyst (gemini-3.8-flash)"]
    AE --> BQ["BigQueryToolset<br/>WriteMode.BLOCKED + 50 MiB Cap"]
    AE --> FS["Session State<br/>user: & session scopes"]
    AE --> GCS["GcsArtifactService<br/>Executive Summary Artifacts"]
    AE --> OT["Cloud Trace (--otel_to_cloud)<br/>Message Content Off"]
```

- **Automated Grading (`grade.py`):** 5 weighted criteria x 20 points = `100` points verifying ADK 2.15 `App` + `BigQueryToolset` purity, scoped state, GCS artifacts, Break-It guardrails, and deploy/teardown hygiene under `--offline` (failing fast with exit code `2` if invoked live without GCP credentials).

---

## Runtime Economics and Zero-Orphan Teardown Sign-Off

Know where costs actually accrue on Agent Platform (`adk_lab/pricing.json`):

- **Active compute:** \$0.085 / vCPU-hr + \$0.009 / GiB-hr (**idle time between turns is unbilled**).
- **Hidden ongoing risk:** Unpurged Sessions and Memory Bank storage incur **\$0.30 / GiB-month** until deleted!
- **Mandatory sign-off sequence:**
  ```bash
  python3 workshops/google-adk-basics/infra/teardown.py --dry-run
  uv run --directory workshops/google-adk-basics python infra/teardown.py
  python3 workshops/google-adk-basics/infra/teardown.py --dry-run  # Must report 0 active entries
  ```

---

## Track Progression: Stage 1 Complete -> Stage 2 Intermediate

You have built, tested, and deployed **TheLook Analyst Stage 1** on Google Cloud!

| Stage | Workshop | What You Unlock Next |
| :---: | :--- | :--- |
| **1 (Done)** | `google-adk-basics` | Foundations, schemas, BigQuery, Firestore, GCS, MCP, Agent Runtime deploy |
| **2 (Next)** | [`google-adk-intermediate`](../../google-adk-intermediate/README.md) | `Workflow` graphs, parallel fan-out, conditional routing, DLP & Knowledge Catalog guardrails, HITL resume, Pub/Sub & Eventarc |
| **3** | [`google-adk-advanced`](../../google-adk-advanced/README.md) | Custom `BaseAgent`, A2A, Context Cache, Memory Bank, Agent Identity, Model Armor, Governance Studio (`:8086`) |
| **4** | [`google-adk-agentcli`](../../google-adk-agentcli/README.md) | `agents-cli` lifecycle, GEPA optimization, Cloud Run/GKE deploys, FinOps & Ops Console (`:8087`) |
