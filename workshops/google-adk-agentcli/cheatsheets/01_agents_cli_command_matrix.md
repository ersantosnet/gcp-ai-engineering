# Cheatsheet 01 — `agents-cli==1.15.0` Complete Command & Environment Matrix

- **Verified Against:** `google-agents-cli==1.15.0` (`agents-cli --version`) & `google-adk==2.15.0`
- **Modules Covered:** M01–M05 (`l01_1`–`l05_5`)
- **Companion Navigation:** [Cheatsheets Index](./README.md) | [Lecture 01](../lectures/01_spec_driven_scaffolding_skills_and_inner_loop.md) | [Arch 01](../architectures/01_spec_skills_and_inner_loop_topology.md)

## 1. Setup, Auth, Skills & Project Scaffolding (`agents-cli==1.15.0`)

| Command | Verified `1.15.0` Options & Arguments | Operational Notes & Gotchas |
| :--- | :--- | :--- |
| `agents-cli --version` | *(none)* | Prints `agents-cli, version 1.15.0`. Pin `"google-agents-cli>=1.15.0,<2"` in `pyproject.toml`. |
| `agents-cli setup` | `--workspace`, `--skip-auth`, `--dry-run` / `--dryrun`, `--dev`, `-i` / `--interactive`, `--skills-source TEXT`, `--agent TEXT` (`claude-code`, `cursor`, `all`) | Installs CLI via `uv tool install` + injects Google Agent Skills via `npx skills` into `~/.agents/skills/` (or project dir with `--workspace`). |
| `agents-cli update` | `--workspace`, `-i` / `--interactive`, `-y` / `--yes` / `--auto-approve` | Force-reinstalls Agent Skills across detected coding assistants. |
| `agents-cli login` | `-i` / `--interactive`, `--status` | Authenticates with Google Cloud ADC or API keys; `--status` checks active session. |
| `agents-cli info` | `--json` | Outputs active project configuration, manifest path, and CLI version. |
| `agents-cli install` | `--clean`, `--locked` | Wraps `uv sync` for the active project virtual environment. |
| `agents-cli build` | *(build options)* | Builds the agent binary or deployable package artifact. |
| `agents-cli extension` | *(experimental subcommands)* | Manages experimental `agents-cli` extensions (`data-ingestion` was removed in `1.15.0`). |
| `agents-cli scaffold create [PROJECT_NAME]` *(alias: `create`)* | `-a`/`--agent`, `-o`/`--output-dir`, `--root-agent-name`, `--agent-guidance-filename`, `-bt`/`--base-template`, `--bq-analytics`, `--memory-bank`, `--agent-gateway` / `--no-agent-gateway`, `--cloud-run-identity-default [agent_identity\|service_account]`, `--agent-runtime-identity-default [agent_identity\|service_account]`, `-dir`/`--agent-directory`, `-d`/`--deployment-target [agent_runtime\|cloud_run\|gke\|none]`, `--cicd-runner [google_cloud_build\|github_actions\|skip]`, `-p`/`--prototype`, `--session-type [in_memory\|cloud_sql\|agent_platform_sessions]`, `--region` (default `us-east1` -> pass `--region us-central1`), `-s`/`--skip-checks`, `-ag`/`--agent-garden`, `-i`/`--interactive`, `-y`/`--yes`/`--auto-approve`, `--adk`, `--debug` | Writes `agents-cli-manifest.yaml`. Project name `<= 26` chars (`[a-z0-9-]`); do NOT `mkdir` first. New projects default to `agent_identity` for Cloud Run identity. |
| `agents-cli scaffold enhance [TEMPLATE_PATH]` | `-n`/`--name`, `--from-adk-project`, `--force`, `--dry-run`/`--dryrun`, `--prefer-new`, plus all `scaffold create` target/identity/analytics flags | Preview in-place productionization (`Dockerfile`, Terraform, CI/CD) with `--dry-run` without touching `app/agent.py`. Use `--from-adk-project` to emit a minimal manifest for an existing ADK repo. |
| `agents-cli scaffold upgrade [PROJECT_PATH]` | `--dry-run` / `--dryrun`, `-y` / `--auto-approve` / `--yes`, `-i` / `--interactive`, `--debug` | 3-way merge across old template, new template, and customized project files. |

## 2. Inner Development Loop, Evaluation, Infrastructure, Deploy & Publish

| Command | Verified `1.15.0` Options & Arguments | Operational Notes & Gotchas |
| :--- | :--- | :--- |
| `agents-cli playground` | `--port INTEGER` (default `8080`), `--host TEXT` (always pass `--host 127.0.0.1`), `--reload_agents` / `--no-reload_agents`, `--otel-to-cloud` | Interactive web UI on loopback for Cloudtop VS Code port forwarding. Note hyphenated `--otel-to-cloud` here vs. underscored `--otel_to_cloud` on `adk` CLI. |
| `agents-cli run MESSAGE` | `--url TEXT`, `--mode [a2a\|adk]`, `--app-name TEXT`, `-f`/`--file PATH` (repeatable), `--session-id TEXT`, `-H`/`--header TEXT`, `--start-server`, `--stop-server`, `--otel-to-cloud`, `-v`/`--verbose` | `--start-server` keeps a persistent loopback server (30-min idle auto-restart), avoiding 2.8s cold starts between turns. |
| `agents-cli lint` | `--fix`, `--mypy`, `--skip-codespell`, `--skip-ty` | Runs `ruff check`, `ruff format --check`, `codespell`, `ty check`, and optional `mypy` locally (`\$0.00`). |
| `agents-cli eval metric list` | *(none)* | Prints the exact **17** built-in OOTB evaluation metrics. |
| `agents-cli eval generate` | `--dataset TEXT` (default `tests/eval/datasets/basic-dataset.json`), `-o`/`--output TEXT` | Executes local agent over canonical `eval_cases` and writes traces under `artifacts/traces/`. |
| `agents-cli eval grade` | `--traces PATH`, `--output DIRECTORY`, `--metrics TEXT`, `--config FILE`, `--project TEXT`, `--region TEXT` (default `global`) | Grades generated traces via Vertex AI Eval Service (`metrics_to_run` + `custom_metrics`). |
| `agents-cli eval run` | `--dataset`, `--output`, `--metrics`, `--config`, `--project`, `--region`, `--url`, `--mode [adk\|adk_live]`, `--app-name`, `--concurrency [x>=1]`, `-H`/`--header`, **`--qps FLOAT`** (default `15.0; x>0`), **`--fail-under METRIC=SCORE`** (repeatable) | Chains `generate` + `grade`. Exits `1` when any `--fail-under` metric mean falls below threshold (ideal for Stage 2 CI gating). |
| `agents-cli eval compare` | `BASELINE CANDIDATE` (positional JSON files) | In-process regression diff comparing two grade result JSON files. |
| `agents-cli eval dataset synthesize` | `-n`/`--count` (`3`), `--instruction`, `--environment-context`, `--model`, `--max-turns` (`5`), `-o`/`--output` | `[Experimental]` Model-based user simulator generating multi-turn traces directly consumable by `eval grade`. |
| `agents-cli eval analyze` | `--eval-result FILE` (required), `--top-k`, `--metric [multi_turn_task_success\|multi_turn_tool_use_quality]`, `--output`, `--output-format [json\|html]`, `--project` | `[Experimental]` Groups failures into ranked loss clusters. |
| `agents-cli eval optimize` | `--dataset`, `--target-metric`, `--config` (default `tests/eval/optimization_config.json`) | `[Experimental]` Wraps `adk optimize` (`GEPARootAgentPromptOptimizer`, prompt-only). Set `optimizer_model: "gemini-3.8-flash"` explicitly! |
| `agents-cli eval submit` / `eval results` | `submit`: `--resource-name`, `--dataset` (req), `--dest gs://...` (req), `--metrics`, `--config`, `--project`, `--region`. `results`: `--run-id` (req), `--output`, `--project`, `--region` | `[Experimental]` Batch cloud-side evaluation on Vertex AI Eval Service. |
| `agents-cli infra single-project` / `cicd` | `single-project`: `--project`, `--apply`. `cicd`: `--dev-project`, `--staging-project`, `--prod-project`, `--cicd-project`, `--region`, `--repository-name`, `--repository-owner`, `--host-connection-name`, `--github-pat`, `--github-app-installation-id`, `--local-state`, `--cicd-runner [google_cloud_build\|github_actions]`, `--create`, `--apply`, `-i`/`--interactive`, `--debug` | Runs `terraform init` + `terraform plan` by default; pass `--apply` only after inspecting the plan. |
| `agents-cli deploy` | `--project`, `--region`, `-d`/`--deployment-target [agent_runtime\|cloud_run\|gke]`, `--agent-identity`/`--no-agent-identity`, `--service-account`, `--iap`, **`--key`** (CMEK create-only), **`--ingress [all\|internal\|internal-and-cloud-load-balancing]`**, **`--agent-gateway-ingress`**, **`--agent-gateway-egress`**, `--secrets`/`--update-secrets`/`--remove-secrets`/`--clear-secrets`, `--env-vars`/`--update-env-vars`/`--remove-env-vars`/`--clear-env-vars`, `--labels`/`--update-labels`/`--remove-labels`/`--clear-labels`, `--framework`, `--port`, `--memory` (`4Gi`), `--cpu` (`1`), `--min-instances` (`0`), `--max-instances` (`10`), `--concurrency` (`8`), **`--timeout [1<=x<=3600]`**, `--service-name`, `--image`, `--build-args`, `--cluster-name`, `--network-attachment`, `--dns-peering-{domain,project,network}`, `-n`/`--dry-run`/`--dryrun`, **`--skip-preflight`**, `--update-only`, `--list`, `--no-wait`, `--status`, `-i`/`--interactive`, `--no-confirm-project` | Reads `deployment_target` from `agents-cli-manifest.yaml` unless `-d` overrides. Never pass positional target names. Use `'my-internal.corp.example.com.'` in DNS peering examples. |
| `agents-cli publish gemini` *(hidden legacy alias: `publish gemini-enterprise`)* | **`--gemini-app-id TEXT`** (env: `GEMINI_APP_ID`; hidden legacy alias `--gemini-enterprise-app-id`), `--agent-runtime-id`, `--metadata-file` (`deployment_metadata.json`), `--display-name`, `--description`, `--tool-description`, `--project-id`/`--project`, `--project-number`, `--authorization-id`, **`--agent-card-url`**, `--deployment-target [agent_runtime\|cloud_run\|gke]`, **`--registration-type [a2a\|adk]`**, `-i`/`--interactive`, `--list` | Primary `1.15.0` publish command. Registers ADK agents (`:streamQuery`) or A2A agents (`/.well-known/agent-card.json`) into Gemini Enterprise. |

## 3. `agents-cli-manifest.yaml` Reference Layout

```yaml
name: thelook-analyst
agent_directory: app
root_agent_name: root_agent
deployment_target: agent_runtime
region: us-central1
session_type: agent_platform_sessions
bq_analytics: true
memory_bank: false
agent_gateway: false
agent_runtime_identity_default: agent_identity
cloud_run_identity_default: agent_identity
```

## 4. `agents-cli` vs. Core `adk` CLI Parity Table

| Lifecycle Task | `agents-cli==1.15.0` Command | Underlying `adk` CLI (`2.15.0`) Equivalent |
| :--- | :--- | :--- |
| **Interactive Web UI** | `agents-cli playground --host 127.0.0.1 --port 8080` | `adk web --host 127.0.0.1 --port 8000 --otel_to_cloud` |
| **Headless Single Prompt** | `agents-cli run --start-server "Top 5 categories"` | `adk run <agent_dir>` |
| **Prompt-Only GEPA** | `agents-cli eval optimize --config tests/eval/optimization_config.json` | `adk optimize <agent_dir>` |
| **Deploy to Agent Runtime** | `agents-cli deploy -d agent_runtime --region us-central1` | `adk deploy agent_engine --otel_to_cloud --region us-central1` |
| **Deploy to Cloud Run** | `agents-cli deploy -d cloud_run --region us-central1 --iap` | `adk deploy cloud_run --otel_to_cloud --region us-central1` |
| **Deploy to GKE** | `agents-cli deploy -d gke --cluster-name adk-agentcli-autopilot` | `adk deploy gke --otel_to_cloud --cluster_name ...` |
| **CLI Usage Telemetry** | *(none — managed via `adk`)* | `adk telemetry status \| enable \| disable` (CLI metrics ONLY — NOT OTel tracing!) |

## 5. Mandatory Environment Variables (`global` vs. Regional Split)

```dotenv
# Regional GCP infrastructure (Agent Runtime, Cloud Run, GKE, BigQuery, Artifact Registry, IAM)
GOOGLE_CLOUD_PROJECT=my-project-id
GOOGLE_CLOUD_REGION=us-central1
ADK_LAB_REGION=us-central1

# Vertex AI global endpoint for GA Gemini 3.x / Gemini 4 models (gemini-3.8-flash, gemini-3.5-flash-lite, gemini-4-argon)
GOOGLE_CLOUD_LOCATION=global
GEMINI_MODEL_LOCATION=global
GEMINI_MODEL=gemini-3.8-flash

# Dual Enterprise + Vertex AI flags (warning-free ADK 2.15.0)
GOOGLE_GENAI_USE_ENTERPRISE=TRUE
GOOGLE_GENAI_USE_VERTEXAI=TRUE

# Privacy-first tracing: prevent raw prompt/response bodies in legacy ADK spans
ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT

# Gemini Enterprise app identifier (used by agents-cli publish gemini)
GEMINI_APP_ID=your-gemini-app-id
```

## 6. Copy-Pasteable Stage 4 Lifecycle Sequence (`agents-cli==1.15.0`)

```bash
# Step 1: Install CLI & open Agent Skills (agentskills.io)
uv tool install google-agents-cli
agents-cli setup --agent all
agents-cli info --json

# Step 2: Scaffold prototype & validate inner loop on loopback
agents-cli scaffold create thelook-analyst --prototype --region us-central1 --bq-analytics
agents-cli playground --host 127.0.0.1 --port 8080
agents-cli run --start-server "Top 5 TheLook categories by net revenue"
agents-cli lint

# Step 3: Gate quality with --fail-under & --qps before enhancing
agents-cli eval run \
  --dataset tests/eval/datasets/thelook_eval.json \
  --config tests/eval/eval_config.yaml \
  --qps 10.0 --fail-under MULTI_TURN_TASK_SUCCESS=0.85

# Step 4: Promote in-place without touching app/agent.py
agents-cli scaffold enhance . --dry-run -d agent_runtime --cicd-runner github_actions
agents-cli scaffold upgrade . --dry-run

# Step 5: Deploy with labels & CMEK/gateway options, then publish to Gemini Enterprise
agents-cli deploy -d agent_runtime --region us-central1 \
  --update-labels workshop=google-adk,agent=thelook-analyst --no-wait
agents-cli deploy --status
agents-cli publish gemini --gemini-app-id "$GEMINI_APP_ID" --registration-type adk
```

### Key `agents-cli==1.15.0` Additions Quick Check

| Area | `1.15.0` Primary Surface | Compatibility Note |
| :--- | :--- | :--- |
| **Gemini Publishing** | `agents-cli publish gemini --gemini-app-id` (`GEMINI_APP_ID`) | `publish gemini-enterprise` and `--gemini-enterprise-app-id` remain hidden backwards-compatible aliases |
| **Eval CI Gating** | `eval run --fail-under METRIC=SCORE --qps 15.0` | Exits `1` when mean score drops below threshold |
| **Existing ADK Adoption** | `scaffold enhance --from-adk-project` | Emits minimal `agents-cli-manifest.yaml` without overwriting templates |
| **Identity & Gateway Scaffold** | `--root-agent-name`, `--cloud-run-identity-default`, `--agent-runtime-identity-default`, `--agent-gateway`, `--memory-bank` | Defaults Cloud Run identity to `agent_identity` for new projects |
| **Deploy Hardening** | `--key` (CMEK), `--ingress`, `--agent-gateway-{ingress,egress}`, `--update-labels`, `--timeout`, `--skip-preflight` | `--min-instances` defaults to `0` for scale-to-zero dev safety |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
