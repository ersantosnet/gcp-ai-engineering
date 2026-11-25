# Lesson 4.1 — Deploy to Vertex AI Agent Runtime

**Estimated Time:** 35 minutes | **Level:** Production / Advanced Ops | **Measured Live Cost:** ~$0.01 (API & pre-deploy query; active runtime compute $0.085/vCPU-hr if full deploy enabled) | **GCP Services:** Vertex AI Agent Runtime, BigQuery, Cloud KMS (optional), Secret Manager

## Why This Matters

Moving an ADK agent from a local terminal into production requires a managed execution runtime that scales automatically, isolates credentials with Agent Identity, and records every provisioned cloud resource so teardown never leaves orphaned billable storage behind. Vertex AI Agent Runtime hosts ADK agents directly behind a `:streamQuery` endpoint with active-only compute billing and built-in Sessions and Memory Bank integration. Using `agents-cli 1.15.0` against a temporary copy of `reference_app/` keeps deployment repeatable across dev, staging, and production without duplicating agent source code.

## Learning Objectives

By completing this lesson, you will be able to:

1. Drive `agents-cli 1.15.0 deploy --deployment-target agent_runtime` using verified flags (`--no-wait`, `--status`, `--list`, `--agent-identity`, `--key`, `--secrets`, `--agent-gateway-ingress`, `--agent-gateway-egress`, `--update-env-vars`).
2. Enforce the global-versus-regional endpoint split (`GEMINI_MODEL_LOCATION=global` for Gemini 3.x models while deploying Agent Runtime in `us-central1`).
3. Enforce privacy-first tracing (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`) during deployment.
4. Register provisioned Reasoning Engines in `adk_lab.ledger` **before** polling so Stage 6 teardown cleanly deletes both the engine and its `$0.30/GiB-month` session storage.

## Intuition First

Think of Vertex AI Agent Runtime as serverless container hosting tailored specifically for ADK `App` objects. You hand `agents-cli` the `reference_app/` package (identified by `agents-cli-manifest.yaml`), and the platform builds the runtime, attaches your Agent Identity principal, and charges compute only during active turns (`$0.085/vCPU-hr` and `$0.009/GiB-hr`). Idle time between requests costs `$0.00`, while persisted Sessions and Memory Bank storage incur `$0.30/GiB-month` until purged.

```python
# Active-only turn compute intuition (200 active turns/day, 1 vCPU, 1.5s/turn)
active_vcpu_hours = (200 * 1.5) / 3600.0
daily_compute_usd = active_vcpu_hours * 0.085  # ~$0.0071 USD/day
```

## Architecture

```mermaid
sequenceDiagram
    participant Dev as Operator / CI (agents-cli 1.15.0)
    participant Tmp as Temp Copy of reference_app/
    participant Ledger as adk_lab.ledger (.adk_lab_state.json)
    participant AR as Vertex AI Agent Runtime (us-central1)
    participant Gemini as Vertex AI Gemini (global)
    participant BQ as BigQuery (thelook_ecommerce)

    Dev->>Tmp: Copy reference_app/ & validate NestedAgentLoader
    Dev->>Ledger: Record agent_runtime_engine BEFORE polling
    Dev->>AR: agents-cli deploy --deployment-target agent_runtime --no-wait
    Dev->>AR: Poll --status until ACTIVE & write deployment_metadata.json
    AR->>Gemini: generate_content (gemini-3.8-flash on global)
    AR->>BQ: query_thelook_revenue_by_category (50 MB cap)
    Dev->>Ledger: teardown_owner() purges sessions + deletes engine
```

## What Changed

Unlike Module 03 (`m03_production_infrastructure`), which focused on Terraform foundations and keyless GitHub Actions WIF pipelines, Lesson 4.1 executes the first live deployment target against Vertex AI Agent Runtime:

- **No per-lesson `agent.py`:** `demo.py` copies `workshops/google-adk-agentcli/reference_app/` into a `TemporaryDirectory` and discovers the agent package dynamically via `NestedAgentLoader` and `agents-cli-manifest.yaml`.
- **`agents-cli 1.15.0` flags:** Adds `--key` (Cloud KMS CMEK, create-only), `--agent-gateway-ingress`, `--agent-gateway-egress`, `--agent-identity`, `--update-env-vars`, `--secrets`, `--no-wait`, `--status`, and `--list`.
- **Fail-closed live mode:** Missing GCP credentials or placeholder project IDs immediately exit with code `2` instead of silently falling back to offline stubs.

## Code Walkthrough

### 1. Dynamic `reference_app/` Loading (`demo.py`)

```python
def _discover_agent_name(ref_dir: Path) -> tuple[str, NestedAgentLoader]:
    manifest = ref_dir / "agents-cli-manifest.yaml"
    declared = ""
    if manifest.is_file():
        parsed = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
        if isinstance(parsed, dict):
            declared = str(parsed.get("agent_directory", "")).strip()
    loader = NestedAgentLoader(str(ref_dir))
    discovered = list(loader.list_agents())
    if not discovered:
        raise RuntimeError(f"NestedAgentLoader found 0 agents in {ref_dir}")
    if declared and declared in discovered:
        return declared, loader
    return discovered[0], loader
```

### 2. Verified `agents-cli 1.15.0` Deploy Plan (`solution.py`)

```python
def build_agent_runtime_deploy_plan(
    project_id: str,
    region: str,
    service_account: str,
    *,
    dry_run: bool = False,
    no_wait: bool = True,
    use_agent_identity: bool = True,
    kms_key_name: str = "",
    agent_gateway_egress: str = "",
    agent_gateway_ingress: str = "",
    secrets: tuple[str, ...] = (),
) -> dict[str, Any]:
    ...
```

Key flags enforced in `build_agent_runtime_deploy_plan()`:
- Always uses `--deployment-target agent_runtime` (never legacy positional syntax).
- Sets `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT`, `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, and `GEMINI_MODEL_LOCATION=global`.
- Rejects `"global"` as the Agent Runtime deployment region because Reasoning Engines are strictly regional resources (such as `us-central1`).

## Run It

### Offline Mode (Zero Cloud Calls)

```bash
uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_1_deploy_to_agent_runtime/demo.py --offline
```

### Live Run (Google Cloud `us-central1` + `global` Gemini)

```bash
GOOGLE_CLOUD_PROJECT=my-real-project GOOGLE_CLOUD_REGION=us-central1 \
  uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_1_deploy_to_agent_runtime/demo.py
```

To execute a full live Reasoning Engine creation (takes 3–6 minutes and tears down automatically in Stage 6 unless `--keep` is passed):

```bash
ADK_LIVE_DEPLOY=1 GOOGLE_CLOUD_PROJECT=my-real-project GOOGLE_CLOUD_REGION=us-central1 \
  uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_1_deploy_to_agent_runtime/demo.py
```

Inspect `reference_app/` interactively on loopback before deploying:

```bash
cd workshops/google-adk-agentcli/reference_app
agents-cli playground --host 127.0.0.1 --port 8080
```

## Break-It

Stage 5 (`run_break_it`) intentionally passes `region="global"` to `build_agent_runtime_deploy_plan(...)` and confirms the validator rejects it before any cloud API call occurs. Two other common production misconfigurations prevented by this lesson:
1. Omitting `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, which causes legacy ADK-owned spans to record raw user prompts into Cloud Trace.
2. Deploying before writing an `agent_runtime_engine` record into `adk_lab.ledger`, which risks leaking orphaned Reasoning Engines if deployment times out mid-flight.

## Cost and Cleanup

- **Compute & Memory:** Vertex AI Agent Runtime bills active execution only (`$0.085` per vCPU-hour and `$0.009` per GiB-hour per `adk_lab/pricing.json`).
- **Storage Drift Guard:** Sessions and Memory Bank storage bill `$0.30` per GiB-month until purged. Stage 6 runs `teardown_owner("l04_1_agent_runtime")` automatically unless `--keep` is passed.
- **Verify Clean State:**

```bash
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_agent_runtime_deploy_plan(...)` so it constructs a valid `agents-cli 1.15.0` deploy argument list, populates privacy-hardened environment variables, validates non-global regions, and builds a matching `agent_runtime_engine` ledger record.

### Solution & Verification

```bash
uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_1_deploy_to_agent_runtime/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Module 03 — Production Infrastructure](../../m03_production_infrastructure/README.md) (`reference_app/` Terraform & WIF CI/CD).
- **Next Lesson:** [Lesson 4.2 — Deploy to Cloud Run with Triggers and IAP](../l04_2_deploy_to_cloud_run_with_triggers/README.md).

## Official Documentation

- [ADK Deployment Overview](https://adk.dev/deploy/)
- [ADK Deploy to Agent Runtime](https://adk.dev/deploy/agent-runtime/)
- [Deploy with Agents CLI](https://adk.dev/deploy/agent-runtime/agents-cli/)
- [Agent Runtime Deployment Guide](https://adk.dev/deploy/agent-runtime/deploy/)
- [Testing Deployed Agent Runtime Agents](https://adk.dev/deploy/agent-runtime/test/)
- [Create an ADK Agent on Agent Platform Runtime](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/create-an-adk-agent)

## Go Deeper

- [Scale on GCP: ADK and Agent Runtime (Notebook)](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Lecture 04 — Deployment Targets](../../lectures/04_deployment_targets_runtime_cloud_run_and_gke_gateway.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
