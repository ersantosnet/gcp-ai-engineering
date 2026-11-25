# Google ADK Agents CLI: Production Lifecycle, GEPA Evals, WIF CI/CD & Day-2 Operations

> **Estimated Time:** 9–11 hours (5 Modules / 16 Pure-Python Lessons + `reference_app/` + Ops Console) | **Level:** Production / Advanced Ops (L300–L400) | **Prerequisite:** [Google ADK Advanced](../google-adk-advanced/README.md) | **Runtime:** Python `3.12` + `uv` + `google-adk==2.15.0` + `google-agents-cli==1.15.0` on Vertex AI (live default + `--offline` CI) | **Estimated Live Cost:** `<\$2.50` full track (`\$0.00` offline)

Operate Stage 4 of the **TheLook Analyst** platform over `bigquery-public-data.thelook_ecommerce` end-to-end with **`google-agents-cli==1.15.0`** and **`google-adk==2.15.0`**. Rather than duplicating 16 diverging copies of `agent.py`, you take **one canonical `reference_app/`** through the complete production engineering assembly line: Open Agent Skills (`agentskills.io`) and Spec-Driven Prototype Scaffolding, the 5-Stage Quality Flywheel with all 17 built-in Vertex AI evaluation metrics and budget-guarded GEPA optimization, in-place `scaffold enhance` with Org-Policy Terraform and keyless Workload Identity Federation (WIF) CI/CD, multi-target deployment across **Vertex AI Agent Runtime**, **Cloud Run** (IAP + Pub/Sub OIDC), and **GKE Autopilot + Preview GKE Agent Gateway**, Gemini Enterprise publishing (`agents-cli publish gemini`), OpenTelemetry GenAI Cloud Trace + BigQuery `agent_events` analytics, `5%`-sampled Online Evaluation alerts, FinOps billing attribution (Detailed & Preview FOCUS), and the loopback **Ops Console (`127.0.0.1:8087`)**.

- **Quick Navigation:** [Instructor Guide](./INSTRUCTOR_GUIDE.md) | [Infrastructure & Teardown](./infra/README.md) | [`reference_app/`](./reference_app/) | [Ops Console (`:8087`)](./console/) | [Lectures](./lectures/README.md) | [Architectures](./architectures/README.md) | [Cheatsheets](./cheatsheets/README.md) | [Slides](./slides/README.md) | [References](./references/README.md) | [Stage 3 Advanced](../google-adk-advanced/README.md) | [Shared `adk_lab`](../google-adk-shared/README.md)

## Stage 4 Running Scenario & Production Lifecycle Blueprint

Every module advances one shared **TheLook Analyst** application (`reference_app/`) anchored by `agents-cli-manifest.yaml`. Each lesson's `demo.py` drives `agents-cli==1.15.0` against an isolated temporary copy of `reference_app/` so you exercise real scaffolding, evaluation, Terraform validation, multi-target deployment, and observability workflows without mutating the committed baseline.

```mermaid
flowchart TD
    M1["M01: Open Agent Skills & Spec Gate<br/>scaffold create --prototype -> reference_app/<br/>playground :8080 | run --start-server | lint"]
    M2["M02: 5-Stage Quality Flywheel<br/>eval_cases + 17 OOTB Metrics + --fail-under<br/>eval analyze & GEPA (CLI + Python Skills)"]
    M3["M03: Production Infrastructure<br/>scaffold enhance --dry-run / --from-adk-project<br/>Org-Policy Terraform (L1) + Keyless WIF CI/CD"]
    M4["M04: Multi-Target Deployment<br/>Agent Runtime (:streamQuery, CMEK) | Cloud Run (IAP/OIDC)<br/>GKE Autopilot + Preview GKE Agent Gateway CRDs"]
    M5["M05: Publish, Observe & FinOps<br/>publish gemini (--gemini-app-id) + Agent Registry<br/>OTel GenAI Trace + agent_events SQL + Online Eval + Billing"]
    CON["Stage 4 Ops Console (console/)<br/>get_fast_api_app on 127.0.0.1:8087<br/>Status | Eval Scores | Trace Deep Links | Cost"]

    M1 --> M2 --> M3 --> M4 --> M5 --> CON
```

## Five-Module Curriculum Summary

All 16 pure-Python lessons use valid Python-identifier folder names (`mNN_slug/lNN_M_slug`) with **no per-lesson `agent.py` files** (agent code lives once in `reference_app/`).

| Module | Directory | Lessons | Core `agents-cli==1.15.0` & Google Cloud Capabilities | Reference Companions |
| :---: | :--- | :---: | :--- | :--- |
| **M01** | [`m01_spec_driven_scaffolding/`](./m01_spec_driven_scaffolding/README.md) | `3` | `setup`, `info`, Open Agent Skills (`agentskills.io`, `84.3%` progressive disclosure savings), `.agents-cli-spec.md`, `scaffold create --prototype`, `playground` (`127.0.0.1:8080`), `run --start-server`, `lint` | [Lecture 01](./lectures/01_spec_driven_scaffolding_skills_and_inner_loop.md) · [Arch 01](./architectures/01_spec_skills_and_inner_loop_topology.md) · [CS 01](./cheatsheets/01_agents_cli_command_matrix.md) |
| **M02** | [`m02_quality_flywheel/`](./m02_quality_flywheel/README.md) | `3` | Canonical `eval_cases` & `metrics_to_run` (17 OOTB + `custom_metrics`), `eval run --qps --fail-under`, `dataset synthesize`, `eval analyze` loss clusters, `eval submit`/`results`, GEPA (`eval optimize` prompt-only vs. Python `GEPARootAgentOptimizer` with `optimizer_model="gemini-3.8-flash"`) | [Lecture 02](./lectures/02_quality_flywheel_eval_and_gepa_optimization.md) · [Arch 02](./architectures/02_quality_flywheel_and_gepa_topology.md) · [CS 02](./cheatsheets/02_eval_datasets_metrics_and_gepa.md) |
| **M03** | [`m03_production_infrastructure/`](./m03_production_infrastructure/README.md) | `2` | `scaffold enhance --dry-run` / `--from-adk-project`, 3-way `scaffold upgrade`, Org-Policy Terraform (`infra/main.tf` L1 `user_project_override` + `modules/base`), `infra single-project` / `infra cicd`, keyless WIF OIDC (`assertion.repository`), two-stage PR gating (`80.0%` CI savings) | [Lecture 03](./lectures/03_production_infrastructure_terraform_and_wif_cicd.md) · [Arch 03](./architectures/03_scaffold_enhance_terraform_and_wif_cicd_topology.md) · [CS 03](./cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md) |
| **M04** | [`m04_deployment_targets/`](./m04_deployment_targets/README.md) | `3` | Unified `agents-cli deploy` (`--key`, `--agent-gateway-*`, `--ingress`, `--update-labels`, `--timeout`), Agent Runtime (`\$8.87/mo` active compute), hardened Cloud Run (FastAPI ASGI, `/health`, `--iap`, Pub/Sub OIDC), GKE Autopilot + **Preview GKE Agent Gateway** CRDs | [Lecture 04](./lectures/04_deployment_targets_runtime_cloud_run_and_gke_gateway.md) · [Arch 04](./architectures/04_multi_target_deployment_and_gke_agent_gateway_topology.md) · [CS 03](./cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md) |
| **M05** | [`m05_publish_observe_operate/`](./m05_publish_observe_operate/README.md) | `5` | `publish gemini --gemini-app-id` (hidden alias `publish gemini-enterprise`) & Agent Registry, ADK `2.15.0` OTel GenAI spans (`invocation`, `invoke_agent`, `generate_content`, `execute_tool`, `invoke_node`), `BigQueryAgentAnalyticsPlugin` -> `agent_events`, `5%` Online Eval (`\$30/mo`), Detailed & **Preview FOCUS** FinOps, Stage 4 Capstone + Ops Console (`:8087`) | [Lecture 05](./lectures/05_publish_observability_online_eval_and_finops.md) · [Arch 05](./architectures/05_publish_observability_online_eval_finops_and_console_topology.md) · [CS 04](./cheatsheets/04_observability_agent_events_sql_and_traces.md) · [CS 05](./cheatsheets/05_finops_billing_exports_budgets_and_teardown.md) |

## Complete 16-Lesson Index

| # | Lesson | Module & Path | Primary Pattern / Service | Preview / Live Smoke |
| :-: | :--- | :--- | :--- | :---: |
| 01 | Skills & Environment Preflight | [`m01_spec_driven_scaffolding/l01_1_skills_and_environment`](./m01_spec_driven_scaffolding/l01_1_skills_and_environment/README.md) | `agents-cli==1.15.0` setup, `agentskills.io` progressive disclosure, ADC preflight | GA / Preflight |
| 02 | Spec Gate & Prototype Scaffold | [`m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype`](./m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype/README.md) | `.agents-cli-spec.md`, `scaffold create --prototype`, `agents-cli-manifest.yaml` | GA / Offline temp dir |
| 03 | Development Inner Loop | [`m01_spec_driven_scaffolding/l01_3_development_inner_loop`](./m01_spec_driven_scaffolding/l01_3_development_inner_loop/README.md) | `playground` (`127.0.0.1:8080`), persistent `run --start-server`, `lint` | GA / Offline |
| 04 | Eval Datasets & 17 OOTB Metrics | [`m02_quality_flywheel/l02_1_eval_datasets_and_metrics`](./m02_quality_flywheel/l02_1_eval_datasets_and_metrics/README.md) | Canonical `eval_cases` (N+1), `metrics_to_run`, deterministic `custom_metrics` | GA / Optional |
| 05 | Eval Compare, Synthesize & Submit | [`m02_quality_flywheel/l02_2_eval_compare_and_synthesize`](./m02_quality_flywheel/l02_2_eval_compare_and_synthesize/README.md) | `eval run --qps --fail-under`, `compare`, `dataset synthesize`, `analyze`, GCS `submit` | GA / Optional |
| 06 | Optimize with GEPA | [`m02_quality_flywheel/l02_3_optimize_with_gepa`](./m02_quality_flywheel/l02_3_optimize_with_gepa/README.md) | `eval optimize` (prompt-only) vs. Python `GEPARootAgentOptimizer` (`optimizer_model="gemini-3.8-flash"`) | GA (budget-capped) / Offline |
| 07 | `scaffold enhance` & Terraform | [`m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform`](./m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/README.md) | `scaffold enhance --dry-run` / `--from-adk-project`, 3-way `upgrade`, Terraform L1 | GA / Offline & TF validate |
| 08 | Keyless WIF CI/CD Pipelines | [`m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation`](./m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation/README.md) | `infra cicd`, GitHub Actions OIDC -> WIF Pool (`assertion.repository`), two-stage PR | GA / TF validate |
| 09 | Deploy to Agent Runtime | [`m04_deployment_targets/l04_1_deploy_to_agent_runtime`](./m04_deployment_targets/l04_1_deploy_to_agent_runtime/README.md) | `agents-cli deploy -d agent_runtime`, `:streamQuery`, `--key` CMEK, `--no-wait`/`--status` | GA / **Live Smoke** |
| 10 | Deploy to Cloud Run + Triggers | [`m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers`](./m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers/README.md) | Hardened FastAPI ASGI (`/health`, zero `.env` in image), Cloud SQL, `--iap`, Pub/Sub OIDC | GA / **Live Smoke** |
| 11 | Deploy to GKE & Agent Gateway | [`m04_deployment_targets/l04_3_deploy_to_gke`](./m04_deployment_targets/l04_3_deploy_to_gke/README.md) | GKE Autopilot VPC/PGA + **Preview** `GCPAgentGateway`, `GCPAuthzPolicy`, `GCPExtensionBinding` | **Preview** / TF & dry-run only (R5) |
| 12 | Publish to Gemini Enterprise | [`m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry`](./m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry/README.md) | `publish gemini --gemini-app-id`, `--registration-type [adk\|a2a]`, `--agent-card-url`, Agent Registry | GA / Dry-run only (R5) |
| 13 | Observability: Trace & `agent_events` | [`m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics`](./m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics/README.md) | `--otel_to_cloud`, ADK `2.15.0` OTel GenAI spans, `AutoTracingPlugin`, `TelemetryConfig`, `agent_events` SQL | GA / **Live Smoke** |
| 14 | Online Eval & Quality Alerts | [`m05_publish_observe_operate/l05_3_online_evaluation_and_quality_alerts`](./m05_publish_observe_operate/l05_3_online_evaluation_and_quality_alerts/README.md) | `OnlineEvaluatorService` (`5%` stratified sampling), `online_evaluator/scores` alerts, loss clusters | GA / Optional |
| 15 | FinOps, Billing Exports & Teardown | [`m05_publish_observe_operate/l05_4_finops_and_teardown`](./m05_publish_observe_operate/l05_4_finops_and_teardown/README.md) | `pricing.json`, Flex `global`, Detailed & **Preview FOCUS** exports (`data/` synthetic fallback), 10-cat teardown | **Preview** FOCUS / Offline & synthetic |
| 16 | **Capstone: Production Ops Console** | [`m05_publish_observe_operate/l05_5_capstone_production_ops_console`](./m05_publish_observe_operate/l05_5_capstone_production_ops_console/README.md) | Full Stage 4 lifecycle + automated `grade.py` (`100/100`) + Ops Console (`console/` `:8087`) | GA / **Live Smoke** |

*Legacy Directory Compatibility:* All 9 pre-upgrade folders under `modules/module_00_skills_onboarding` through `modules/module_07_observability_telemetry` remain on disk as clean `README.md`-only moved-to stubs pointing directly to their upgraded `m01`–`m05` targets.

## Prerequisites & Setup (Vertex AI First)

This workshop defaults to **live Google Cloud Vertex AI** via Application Default Credentials (ADC) and supports `--offline` for zero-cost deterministic CI runs.

```bash
# 1. Install isolated Python 3.12 dependencies with uv (never use unmanaged global installers)
uv sync --directory workshops/google-adk-agentcli

# 2. Install agents-cli and inject open Agent Skills (agentskills.io)
uv tool install google-agents-cli
agents-cli setup --agent all

# 3. Authenticate Application Default Credentials and copy the sanitized environment template
gcloud auth application-default login
cp workshops/google-adk-agentcli/.env.example workshops/google-adk-agentcli/.env
```

Minimum `.env` settings enforcing the Vertex AI `global` vs. regional `us-central1` split and privacy-first tracing:

```dotenv
GOOGLE_CLOUD_PROJECT=my-project-id
GOOGLE_CLOUD_REGION=us-central1
ADK_LAB_REGION=us-central1
GOOGLE_CLOUD_LOCATION=global
GEMINI_MODEL_LOCATION=global
GEMINI_MODEL=gemini-3.8-flash
GOOGLE_GENAI_USE_ENTERPRISE=TRUE
GOOGLE_GENAI_USE_VERTEXAI=TRUE
ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT
GEMINI_APP_ID=your-gemini-app-id
```

Run keyless preflight and preview or apply Terraform infrastructure ([`infra/README.md`](./infra/README.md)):

```bash
uv run --directory workshops/google-adk-agentcli python -m adk_lab.preflight
python3 workshops/google-adk-agentcli/infra/bootstrap.py --dry-run
uv run --directory workshops/google-adk-agentcli python infra/bootstrap.py --apply
```

## Running Lessons, `agents-cli playground` & Ops Console (`:8087`)

```bash
# Live default on Google Cloud (fails closed with exit code 2 if ADC / project env is missing)
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_1_skills_and_environment/demo.py

# Deterministic offline CI mode ($0.00 spend; uses ScriptedLlm v2 + adk_lab.fakes)
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_1_skills_and_environment/demo.py --offline

# Interactive playground over reference_app/ bound strictly to loopback (Cloudtop VS Code port forward)
uv run --directory workshops/google-adk-agentcli agents-cli playground --host 127.0.0.1 --port 8080

# Launch Stage 4 Ops Console on http://127.0.0.1:8087 (zero native browser dialogs)
uv run --directory workshops/google-adk-agentcli uvicorn console.app:app --host 127.0.0.1 --port 8087

# Grade Capstone l05_5 (100/100 on solution.py offline) and verify zero-orphan teardown
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_5_capstone_production_ops_console/grade.py --offline --target solution.py
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## Reference Hubs & Visual Engineering Charts

| Reference Hub | Purpose |
| :--- | :--- |
| [`lectures/README.md`](./lectures/README.md) | Five textbook lectures covering `agents-cli==1.15.0` & ADK `2.15.0` internals, worked operational math, annotated walkthroughs, and self-check Q&A |
| [`architectures/README.md`](./architectures/README.md) | Master Stage 4 track blueprint (`00_`) plus five module ADRs (`01_`–`05_`) with Mermaid flowcharts and execution sequences |
| [`cheatsheets/README.md`](./cheatsheets/README.md) | Five operator reference sheets covering `1.15.0` CLI flags, 17 OOTB eval metrics, Terraform/WIF/GKE Gateway CRDs, `agent_events` SQL, and FinOps/teardown |
| [`slides/README.md`](./slides/README.md) | Three 12-slide Marp instructor decks with HTML/PDF export commands |
| [`references/README.md`](./references/README.md) | Complete module-grouped official ADK, Agent Platform, Open Agent Skills, WIF, GKE Gateway, Observability, and Cloud Billing documentation catalog |

All five headless engineering charts embedded across Lectures 01–05 are deterministically reproducible via [`assets/generate_charts.py`](./assets/generate_charts.py):
[`01_skills_progressive_disclosure_and_inner_loop_latency.png`](./assets/01_skills_progressive_disclosure_and_inner_loop_latency.png) | [`02_quality_flywheel_gepa_pareto_and_eval_cost.png`](./assets/02_quality_flywheel_gepa_pareto_and_eval_cost.png) | [`03_wif_cicd_pipeline_stages_and_terraform_drift_guard.png`](./assets/03_wif_cicd_pipeline_stages_and_terraform_drift_guard.png) | [`04_deployment_targets_cost_latency_and_scaling_profile.png`](./assets/04_deployment_targets_cost_latency_and_scaling_profile.png) | [`05_observability_agent_events_p95_and_finops_attribution.png`](./assets/05_observability_agent_events_p95_and_finops_attribution.png)

## Live-by-Default vs. `--offline` Execution & `agents-cli==1.15.0` Guarantees

| Capability | Live Default (`python demo.py`) | Offline CI Mode (`python demo.py --offline`) |
| :--- | :--- | :--- |
| **Model & Cloud Services** | Live Vertex AI (`global` Gemini 3.x/4), Agent Runtime, Cloud Run, BigQuery `agent_events`, Cloud Trace, Billing Export | `adk_lab.offline.ScriptedLlm` v2 (`cached_content_token_count == 0`) + `adk_lab.fakes` (strictly refuses live mode) |
| **Missing credentials behavior** | Exits cleanly with code `2` and setup guidance (zero fake fallbacks) | Executes deterministically at `\$0.00` spend with `[offline]` prefixes |
| **R5 Safe Smoke Defaults** | Live deploys `l04_1` (Agent Runtime) + `l04_2` (Cloud Run) + `l05_2` (`agent_events`); `l04_3` GKE & `l05_1` Publish stay dry-run | Validates CLI flags (`1.15.0`), `eval_cases`, Terraform HCL, CRD schemas, and Ops Console `:8087` |
| **Privacy & Cost Guardrails** | `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, `enable_otel_correlation=True`, `RunConfig(max_llm_calls=12)`, 10-cat teardown | Zero billable calls; `data/synthetic_billing_export_{detailed.json,focus.csv}` |

## Workshop Directory Layout

```text
workshops/google-adk-agentcli/
├── README.md                            # Stage 4 master portal, 16-lesson index & setup
├── INSTRUCTOR_GUIDE.md                  # 2-day & 1-day schedules, IAM matrix, Ops Console demo & teardown
├── reference_app/                       # Single canonical TheLook analyst app + agents-cli-manifest.yaml
├── console/                             # Stage 4 Ops Console (get_fast_api_app on 127.0.0.1:8087)
├── m01_spec_driven_scaffolding/         # l01_1 .. l01_3 (Skills, Spec Gate, Prototype, Inner Loop)
├── m02_quality_flywheel/                # l02_1 .. l02_3 (eval_cases, 17 metrics, synthesize, GEPA)
├── m03_production_infrastructure/       # l03_1 .. l03_2 (scaffold enhance/upgrade, Terraform L1, WIF)
├── m04_deployment_targets/              # l04_1 .. l04_3 (Agent Runtime, Cloud Run, GKE + Preview Gateway)
├── m05_publish_observe_operate/         # l05_1 .. l05_5 (publish gemini, OTel/BQ, Online Eval, FinOps, Capstone)
├── modules/                             # 9 clean README.md-only moved-to stubs for legacy paths
├── lectures/                            # 5 textbook lectures (>=450L) + README index
├── architectures/                       # Track blueprint (00_) + 5 module ADRs + README index
├── cheatsheets/                         # 5 verified 1.15.0/2.15.0 cheatsheets + README index
├── slides/                              # 3 Marp slide decks (12 slides each) + README index
├── references/                          # Complete module-grouped official documentation catalog
├── assets/                              # Headless Agg generate_charts.py + 5 dual-panel PNGs
├── infra/                               # Org-Policy Terraform (L1 billing override) + bootstrap/teardown CLIs
├── data/                                # adk_docs_urls.json manifest + synthetic Detailed/FOCUS billing exports
└── tests/                               # CLI/eval schema lint, NestedAgentLoader, test_console.py, live_smoke.txt
```

## Go Deeper & See Also

- **Complete Google ADK Track:** [Google ADK Basics](../google-adk-basics/README.md) · [Google ADK Intermediate](../google-adk-intermediate/README.md) · [Google ADK Advanced](../google-adk-advanced/README.md) · [Shared `adk_lab` Package](../google-adk-shared/README.md)
- **Standalone ADK Reference Demos:** [Context Caching](../../demos/adk-context-caching/README.md) · [LangChain & A2A](../../demos/adk-langchain-a2a/README.md) · [Model Routing](../../demos/adk-model-routing/README.md) · [Subagent Permissions](../../demos/adk-subagent-permissions/README.md) · [Tools Showcase](../../demos/adk-tools-showcase/README.md) · [Vertex Consumption Options](../../demos/vertex-consumption-options/README.md)
- **First-Principles Learning Curriculum:** [Agent & Trajectory Evals](../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) · [Regression Evals in CI](../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) · [Error Analysis & Loss Clusters](../../learning/14-evaluation-and-llm-as-judge/06_error_analysis_and_loss_clusters.ipynb) · [Scale on GCP Gen AI Evaluation](../../learning/14-evaluation-and-llm-as-judge/07_scale_on_gcp_gen_ai_evaluation.ipynb) · [Scale on GCP ADK & Agent Runtime](../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) · [Serving Economics Simulator](../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb) · [Scale on GCP Serving & Consumption](../../learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb) · [Observability with OpenTelemetry](../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb) · [LLMOps Lifecycle](../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb) · [Scale on GCP Model Armor & Monitoring](../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb)

## Verify This Workshop

```bash
# 1. Full 6-gate workshop verification (strict Markdown, links, manifest, AST, CLI/eval schema & loader)
python3 tools/verify_workshop.py google-adk-agentcli --strict-docs

# 2. Execute all 16 offline demos, solutions, capstone grade.py, and exercise stub checks
python3 tools/run_workshop_scripts.py --workshop google-adk-agentcli

# 3. Run workshop pytest suite (CLI flag lint, eval schema, NestedAgentLoader on reference_app/, Ops Console)
workshops/google-adk-agentcli/.venv/bin/pytest workshops/google-adk-agentcli/tests -q

# 4. Regenerate all five headless Matplotlib (Agg) PNG charts deterministically
uv run --directory workshops/google-adk-agentcli python assets/generate_charts.py

# 5. Live Google Cloud smoke list (R5 safe defaults) and zero-orphan teardown check
python3 tools/verify_workshop.py google-adk-agentcli --live-gcp
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).

Sample analytical queries target Google Cloud's public dataset `bigquery-public-data.thelook_ecommerce`.
