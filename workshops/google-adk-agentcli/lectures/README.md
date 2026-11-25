# Theoretical Lectures — Google ADK Agents CLI

Five textbook-depth engineering lectures providing the first-principles theory, `google-agents-cli==1.15.0` and `google-adk==2.15.0` source-level internals, worked quantitative calculations, Google Cloud reference architectures, annotated walkthroughs, break-it forensics, and worked self-check review questions for Stage 4 of the **TheLook analyst** production lifecycle (`bigquery-public-data.thelook_ecommerce`).

- **Quick Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architectures](../architectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [Slide Decks](../slides/README.md) | [References](../references/README.md)

## Lecture Index

| # | Lecture | Modules & Lessons | Embedded Chart Asset | Core Production Focus |
| :-: | :--- | :--- | :--- | :--- |
| **01** | [`01_spec_driven_scaffolding_skills_and_inner_loop.md`](./01_spec_driven_scaffolding_skills_and_inner_loop.md) | `m01_spec_driven_scaffolding` (`l01_1`–`l01_3`) | [`01_skills_progressive_disclosure_and_inner_loop_latency.png`](../assets/01_skills_progressive_disclosure_and_inner_loop_latency.png) | `agents-cli==1.15.0` setup, open Agent Skills (`agentskills.io`) progressive disclosure (`84.3%` token savings), Spec Gate, `scaffold create --prototype`, single `reference_app/` + `agents-cli-manifest.yaml`, loopback `playground` (`127.0.0.1:8080`), persistent `run --start-server`, `lint` |
| **02** | [`02_quality_flywheel_eval_and_gepa_optimization.md`](./02_quality_flywheel_eval_and_gepa_optimization.md) | `m02_quality_flywheel` (`l02_1`–`l02_3`) | [`02_quality_flywheel_gepa_pareto_and_eval_cost.png`](../assets/02_quality_flywheel_gepa_pareto_and_eval_cost.png) | 5-Stage Quality Flywheel, canonical `eval_cases` & `metrics_to_run`, all 17 built-in OOTB metrics, `eval run --fail-under` & `--qps`, `eval analyze` loss clusters, GEPA prompt-only (`eval optimize`) vs. Python `GEPARootAgentOptimizer` (`agent_prompt` + `skill_instructions`) with explicit `optimizer_model="gemini-3.8-flash"` |
| **03** | [`03_production_infrastructure_terraform_and_wif_cicd.md`](./03_production_infrastructure_terraform_and_wif_cicd.md) | `m03_production_infrastructure` (`l03_1`–`l03_2`) | [`03_wif_cicd_pipeline_stages_and_terraform_drift_guard.png`](../assets/03_wif_cicd_pipeline_stages_and_terraform_drift_guard.png) | Non-destructive `scaffold enhance --dry-run` / `--from-adk-project`, 3-way `scaffold upgrade`, Org-Policy Terraform (`infra/main.tf` L1 `user_project_override`), keyless WIF OIDC (`assertion.repository`), and two-stage PR gating (`80.0%` CI eval savings) |
| **04** | [`04_deployment_targets_runtime_cloud_run_and_gke_gateway.md`](./04_deployment_targets_runtime_cloud_run_and_gke_gateway.md) | `m04_deployment_targets` (`l04_1`–`l04_3`) | [`04_deployment_targets_cost_latency_and_scaling_profile.png`](../assets/04_deployment_targets_cost_latency_and_scaling_profile.png) | Unified `agents-cli deploy` (`1.15.0` CMEK `--key`, `--ingress`, `--agent-gateway-*`), Agent Runtime (`\$8.87/mo` active-compute economics), hardened Cloud Run (FastAPI ASGI, IAP, `/health`, Pub/Sub OIDC), and GKE Autopilot + Preview GKE Agent Gateway CRDs (`GCPAgentGateway`, `GCPAuthzPolicy`, `GCPExtensionBinding`) |
| **05** | [`05_publish_observability_online_eval_and_finops.md`](./05_publish_observability_online_eval_and_finops.md) | `m05_publish_observe_operate` (`l05_1`–`l05_5`) + `console/` | [`05_observability_agent_events_p95_and_finops_attribution.png`](../assets/05_observability_agent_events_p95_and_finops_attribution.png) | `publish gemini --gemini-app-id` (ADK/A2A) & Agent Registry, ADK `2.15.0` OTel GenAI spans (`invocation`, `invoke_agent`, `generate_content`, `execute_tool`, `invoke_node`), `TelemetryConfig` vs. `adk telemetry`, 17-column `agent_events` SQL (`APPROX_QUANTILES`), `5%` Online Eval (`\$30/mo`), Detailed & Preview FOCUS billing exports, Ops Console (`127.0.0.1:8087`), and 10-category teardown |

## Recommended Study Flow

1. Read Sections 1–4 before running a module's first `demo.py` to anchor the lifecycle mental model, exact `agents-cli==1.15.0` CLI surface, and worked quantitative economics.
2. Keep the paired [Production Cheatsheet](../cheatsheets/README.md) open while completing each lesson's `exercise.py` and checking `solution.py --offline`.
3. Work through Section 9's self-check review questions and break-it diagnostics before moving to the next module.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
