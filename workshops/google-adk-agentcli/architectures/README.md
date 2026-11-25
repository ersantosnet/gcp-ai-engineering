# Architecture Decision Records — Google ADK Agents CLI

Architecture blueprints and Architecture Decision Records (ADRs) for **Google ADK Agents CLI** (Stage 4 of the **TheLook analyst** production lifecycle over `bigquery-public-data.thelook_ecommerce` on `google-adk==2.15.0` and `google-agents-cli==1.15.0`). Each ADR defines control-plane vs. data-plane boundaries, Mermaid flowcharts and execution sequences, key trade-offs, and production guardrails.

- **Quick Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [Slide Decks](../slides/README.md) | [References](../references/README.md) | [Infrastructure & Teardown](../infra/README.md)

## Architecture Index

| # | Architecture Document | Scope | Primary Topology & Google Cloud Services |
| :-: | :--- | :--- | :--- |
| **00** | [`00_agentcli_track_blueprint.md`](./00_agentcli_track_blueprint.md) | Full Stage 4 Track | Single `reference_app/` temp-copy execution, Vertex AI `global` vs. regional `us-central1` split, live vs. `--offline` (`ScriptedLlm` v2 + `adk_lab.fakes`), `infra/main.tf` L1 billing override, `fcntl`-locked ledger & 10-category teardown |
| **01** | [`01_spec_skills_and_inner_loop_topology.md`](./01_spec_skills_and_inner_loop_topology.md) | Module 01 (`l01_1`–`l01_3`) | Open Agent Skills (`agentskills.io`) L1/L2/L3 progressive disclosure, Spec Gate (`.agents-cli-spec.md`), `scaffold create --prototype`, `agents-cli-manifest.yaml`, `playground` (`127.0.0.1:8080`), persistent `run --start-server`, `lint` |
| **02** | [`02_quality_flywheel_and_gepa_topology.md`](./02_quality_flywheel_and_gepa_topology.md) | Module 02 (`l02_1`–`l02_3`) | 5-stage Quality Flywheel (`dataset synthesize`, `eval generate`, `eval grade`, `eval analyze`, `eval optimize`, `eval compare`, `eval submit`), `--fail-under` gates, 17 OOTB metrics, CLI prompt-only vs. Python `GEPARootAgentOptimizer` |
| **03** | [`03_scaffold_enhance_terraform_and_wif_cicd_topology.md`](./03_scaffold_enhance_terraform_and_wif_cicd_topology.md) | Module 03 (`l03_1`–`l03_2`) | Non-destructive `scaffold enhance --dry-run` / `--from-adk-project` & 3-way `scaffold upgrade`, Org-Policy Terraform (`modules/base` + `agentcli` root with `user_project_override`), keyless GitHub Actions OIDC -> STS -> WIF Pool -> `adk-agentcli-rt` SA |
| **04** | [`04_multi_target_deployment_and_gke_agent_gateway_topology.md`](./04_multi_target_deployment_and_gke_agent_gateway_topology.md) | Module 04 (`l04_1`–`l04_3`) | Unified `agents-cli deploy` dispatcher (`1.15.0`) across Agent Runtime (`:streamQuery`, CMEK `--key`), Cloud Run (FastAPI ASGI, IAP, `/health`, Cloud SQL, Pub/Sub OIDC push), and GKE Autopilot + Preview GKE Agent Gateway (`GCPAgentGateway`, `GCPAuthzPolicy`, `GCPExtensionBinding`) |
| **05** | [`05_publish_observability_online_eval_finops_and_console_topology.md`](./05_publish_observability_online_eval_finops_and_console_topology.md) | Module 05 (`l05_1`–`l05_5`) + `console/` | `publish gemini --gemini-app-id` (ADK/A2A) & Agent Registry, OTel GenAI spans (`invocation`, `invoke_agent`, `generate_content`, `execute_tool`, `invoke_node`), `BigQueryAgentAnalyticsPlugin` -> `agent_events`, `OnlineEvaluatorService`, Detailed/FOCUS billing exports & Ops Console (`127.0.0.1:8087`) |

## How to Use These ADRs

1. Read [`00_agentcli_track_blueprint.md`](./00_agentcli_track_blueprint.md) before running `infra/bootstrap.py --dry-run` so the single-`reference_app/` model, regional vs. `global` Vertex AI split, and R5 safe defaults are clear.
2. Open the matching module ADR (`01_`–`05_`) before running that module's `demo.py` to trace IAM boundaries, CLI control planes, and data-plane contracts.
3. Pair each ADR with its matching [Textbook Lecture](../lectures/README.md) and [Production Cheatsheet](../cheatsheets/README.md) for exact `agents-cli==1.15.0` flags and ADK `2.15.0` signatures.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
