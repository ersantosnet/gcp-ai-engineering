# Lesson 5.1 — Publish to Gemini Enterprise and Agent Registry

**Estimated Time:** 30 minutes | **Level:** Production / Advanced Ops | **Measured Live Cost:** 0.00 USD (R5 Safe Default: offline / dry-run ONLY; zero enterprise catalog mutations) | **GCP Services:** Gemini Enterprise, Agent Registry, Cloud Run IAM, Vertex AI Agent Runtime

## Why This Matters

Deploying an agent endpoint makes it reachable over HTTP or `:streamQuery`, but employees and peer agents still cannot discover or invoke it safely until it is registered in **Gemini Enterprise** and indexed in **Agent Registry**. In `agents-cli 1.15.0`, the publish command was updated to `agents-cli publish gemini --gemini-app-id` (reading `GEMINI_APP_ID`), while preserving `publish gemini-enterprise` and `--gemini-enterprise-app-id` as hidden backwards-compatible aliases for existing automation scripts.

## Learning Objectives

By completing this lesson, you will be able to:

1. Register an Agent Runtime deployment using `agents-cli 1.15.0 publish gemini --gemini-app-id` with `--registration-type adk` and `--metadata-file deployment_metadata.json`.
2. Register a Cloud Run or GKE A2A microservice using `--registration-type a2a` and `--agent-card-url https://<service>/.well-known/agent-card.json` backed by `roles/run.invoker`.
3. Distinguish `agents-cli 1.15.0` primary flags (`publish gemini`, `--gemini-app-id`) from hidden backwards-compatible aliases (`publish gemini-enterprise`, `--gemini-enterprise-app-id`).
4. Configure fleet-wide discovery in **Agent Registry** across Agent Runtime (automatic), Cloud Run (`--functional-type=mcp-server`), and GKE (`registry.gke.io/functional-type: "AGENT"`).

## Intuition First

Think of **Gemini Enterprise** as the employee-facing directory and **Agent Registry** as the machine-readable service mesh catalog:

- **ADK registration (`--registration-type adk`)** connects Gemini directly to a Vertex AI Agent Runtime Reasoning Engine ID (captured automatically in `deployment_metadata.json` during Lesson 4.1).
- **A2A registration (`--registration-type a2a`)** fetches an open Agent2Agent discovery document (`/.well-known/agent-card.json`) over HTTPS from Cloud Run or GKE and requires `roles/run.invoker` so the Gemini service identity can authenticate requests.

```python
# Publish contract check: ADK mode uses runtime ID; A2A mode uses HTTPS AgentCard URL
registration_contracts = {
    "adk": ("--agent-runtime-id", "--metadata-file"),
    "a2a": ("--agent-card-url", "roles/run.invoker"),
}
```

## Architecture

```mermaid
flowchart LR
    CLI["agents-cli 1.15.0<br/>publish gemini --gemini-app-id"]
    Meta["deployment_metadata.json<br/>(agent_runtime_id)"]
    Card["/.well-known/agent-card.json<br/>(HTTPS A2A Discovery)"]
    GE["Gemini Enterprise App<br/>(GEMINI_APP_ID)"]
    Reg["Agent Registry Fleet Catalog<br/>Auto-Discovery + Annotations"]
    AR["Vertex AI Agent Runtime<br/>--registration-type adk"]
    CR["Cloud Run / GKE A2A Service<br/>--registration-type a2a + roles/run.invoker"]

    Meta --> CLI
    Card --> CLI
    CLI --> GE
    AR --> Reg
    CR --> Reg
    GE --> AR
    GE --> CR
```

## What Changed

Compared to legacy scripts written for `agents-cli 1.0.0`, Lesson 5.1 aligns every flag with verified `agents-cli 1.15.0 --help` output:

- **Primary subcommand (`1.15.0`):** Uses `agents-cli publish gemini --gemini-app-id` (`GEMINI_APP_ID`).
- **Hidden backwards-compatible aliases:** `agents-cli publish gemini-enterprise` and `--gemini-enterprise-app-id` still resolve inside `google/agents/cli/publish/cmd_publish.py` for existing CI jobs, but new scripts should target `publish gemini --gemini-app-id`.
- **Verified flag names:** Always uses `--registration-type [adk|a2a]` and `--agent-card-url` (never fabricated flags), and enforces R5 dry-run validation so no unowned Gemini Enterprise entries are created during workshops or CI.

## Code Walkthrough

### 1. Verified Publish Command Builder (`solution.py`)

```python
def build_publish_command(
    *,
    app_id: str,
    project_id: str,
    registration_type: str,
    display_name: str,
    agent_runtime_id: str = "",
    agent_card_url: str = "",
    metadata_file: str = "deployment_metadata.json",
    deployment_target: str = "agent_runtime",
    use_legacy_alias: bool = False,
) -> list[str]:
    ...
```

### 2. Primary ADK vs A2A Invocations (`agents-cli 1.15.0`)

```bash
# Primary ADK registration (reads agent_runtime_id from deployment_metadata.json)
agents-cli publish gemini \
  --gemini-app-id "$GEMINI_APP_ID" \
  --project-id "$GOOGLE_CLOUD_PROJECT" \
  --deployment-target agent_runtime \
  --registration-type adk \
  --metadata-file deployment_metadata.json \
  --display-name "TheLook Production Analyst"

# Primary A2A registration for Cloud Run (requires roles/run.invoker on target service)
agents-cli publish gemini \
  --gemini-app-id "$GEMINI_APP_ID" \
  --project-id "$GOOGLE_CLOUD_PROJECT" \
  --deployment-target cloud_run \
  --registration-type a2a \
  --agent-card-url "https://thelook-analyst.us-central1.run.app/.well-known/agent-card.json" \
  --display-name "TheLook Production Analyst (A2A)"

# List registered agents without mutating state
agents-cli publish gemini --gemini-app-id "$GEMINI_APP_ID" --list
```

## Run It

### Offline & Dry-Run Mode (Zero Catalog Mutations)

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry/demo.py --offline
```

Inspect the installed `agents-cli 1.15.0` publish options directly:

```bash
workshops/google-adk-agentcli/.venv/bin/agents-cli publish gemini --help
```

## Break-It

Stage 5 (`run_break_it`) validates three common publish failures before any API call is sent:
1. Selecting `--registration-type a2a` without an HTTPS `--agent-card-url` ending in `agent-card.json`.
2. Selecting `--registration-type adk` with neither `--agent-runtime-id` nor `--metadata-file`.
3. Publishing an A2A Cloud Run agent without granting `roles/run.invoker` to the Gemini Enterprise service identity (`validate_a2a_cloud_run_iam`).

## Cost and Cleanup

- **Safe Default (0.00 USD):** Lesson 5.1 runs strictly in dry-run validation mode and is excluded from `tests/live_smoke.txt` so workshop runs never create orphaned registrations in a tenant's Gemini Enterprise catalog.
- **Listing & Cleanup:** When publishing manually in your own tenant, inspect entries with `agents-cli publish gemini --gemini-app-id "$GEMINI_APP_ID" --list` and remove test registrations via the Agent Registry console or `infra/teardown.py`.

## Exercise

Open `exercise.py` and implement `build_publish_command(...)` supporting primary `agents-cli 1.15.0` (`publish gemini --gemini-app-id`), optional legacy alias mode, `--registration-type [adk|a2a]`, and strict validation of `--agent-card-url` and `--agent-runtime-id`.

### Solution & Verification

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Module 04 — Multi-Target Deployment](../../m04_deployment_targets/README.md).
- **Next Lesson:** [Lesson 5.2 — Observability, Cloud Trace, and BigQuery Agent Analytics](../l05_2_observability_trace_and_bigquery_analytics/README.md).

## Official Documentation

- [Register and Manage an ADK Agent in Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-adk-agent)
- [Register and Manage an A2A Agent in Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-a2a-agent)
- [Agent Registry Automatic Registration](https://docs.cloud.google.com/agent-registry/automatic-registration)
- [Manage Agents in Agent Registry](https://docs.cloud.google.com/agent-registry/manage-agents)

## Go Deeper

- [ADK + LangChain A2A Microservice Demo](../../../../demos/adk-langchain-a2a/README.md)
- [MCP and A2A Protocols (Notebook)](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- [Lecture 05 — Publish, Observability, Online Eval, and FinOps](../../lectures/05_publish_observability_online_eval_and_finops.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
