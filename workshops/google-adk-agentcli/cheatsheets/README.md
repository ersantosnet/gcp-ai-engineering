# Production Cheatsheets — Google ADK Agents CLI

Five concise, high-density operator reference cards verified verbatim against `google-agents-cli==1.15.0`, `google-adk==2.15.0`, `workshops/google-adk-agentcli/infra/main.tf`, and `workshops/google-adk-shared/adk_lab/pricing.json` (retrieved `2026-11-24`). Keep these open while running `m01`–`m05` labs, wiring CI/CD pipelines, debugging Cloud Trace waterfalls, or tuning production spend.

- **Quick Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Architectures](../architectures/README.md) | [Slide Decks](../slides/README.md) | [References](../references/README.md) | [Infrastructure & Teardown](../infra/README.md)

## Cheatsheet Index

| # | Cheatsheet | Modules Covered | Primary Reference Focus |
| :-: | :--- | :---: | :--- |
| **01** | [`01_agents_cli_command_matrix.md`](./01_agents_cli_command_matrix.md) | M01–M05 | Complete `agents-cli==1.15.0` command & flag matrix (`setup`, `scaffold`, `playground`, `run`, `lint`, `eval`, `infra`, `deploy`, `publish gemini`), `agents-cli-manifest.yaml`, `adk` CLI parity, and `global` vs. regional env vars |
| **02** | [`02_eval_datasets_metrics_and_gepa.md`](./02_eval_datasets_metrics_and_gepa.md) | M02 | Canonical `eval_cases` & `metrics_to_run` schemas, all 17 built-in OOTB metrics, `--fail-under` & `--qps` gating, loss clusters, `eval optimize` vs. Python `GEPARootAgentOptimizer`, and GCS `eval submit` |
| **03** | [`03_terraform_wif_cicd_and_deployment_targets.md`](./03_terraform_wif_cicd_and_deployment_targets.md) | M03–M04 | `infra/main.tf` L1 billing override & toggles, keyless WIF GitHub Actions OIDC recipe, 12-row deployment target matrix, Cloud Run container security, and Preview GKE Agent Gateway CRDs (`networking.gke.io/v1`) |
| **04** | [`04_observability_agent_events_sql_and_traces.md`](./04_observability_agent_events_sql_and_traces.md) | M05 (`l05_2`–`l05_3`) | `--otel_to_cloud`, ADK `2.15.0` OTel GenAI spans (`invocation`, `invoke_agent`, `generate_content`, `execute_tool`, `invoke_node`), `TelemetryConfig` vs. `adk telemetry`, 17-col `agent_events` schema, 4 BigQuery SQL queries, Online Eval alerts |
| **05** | [`05_finops_billing_exports_budgets_and_teardown.md`](./05_finops_billing_exports_budgets_and_teardown.md) | M05 (`l05_4`–`l05_5`) | Verified `pricing.json` rates, PayGo Standard / Flex (`global`) / Priority & PT burndown (`10:1` vs. `20:1`), Detailed vs. Preview FOCUS billing export SQL, quotas (`90 QPM`), budgets, and 10-category teardown |

## Operator Symptom-to-Cheatsheet Quick Lookup

| Observed Error or Operational Question | Jump To |
| :--- | :--- |
| Unsure of exact `agents-cli==1.15.0` flags for `publish gemini`, `deploy --key`, `scaffold enhance --from-adk-project`, or `eval run --fail-under` | [`01_agents_cli_command_matrix.md`](./01_agents_cli_command_matrix.md) |
| Need canonical `eval_cases` JSON, exact 17 OOTB metric names, or explicit `optimizer_model="gemini-3.8-flash"` GEPA config for `SkillToolset` | [`02_eval_datasets_metrics_and_gepa.md`](./02_eval_datasets_metrics_and_gepa.md) |
| Terraform ADC quota error (`user_project_override`), keyless WIF `attribute_condition`, Cloud Run `/health` & IAP, or Preview GKE Agent Gateway CRDs | [`03_terraform_wif_cicd_and_deployment_targets.md`](./03_terraform_wif_cicd_and_deployment_targets.md) |
| Missing `trace_id` in `agent_events` (`enable_otel_correlation=True`), `APPROX_QUANTILES` P95 SQL, or `TelemetryConfig` vs. `adk telemetry` confusion | [`04_observability_agent_events_sql_and_traces.md`](./04_observability_agent_events_sql_and_traces.md) |
| Attributing spend across Detailed `resource_v1` vs. Preview FOCUS `x_Labels`, checking Flex `global` discounts, or purging `\$0.30/GiB-month` session storage | [`05_finops_billing_exports_budgets_and_teardown.md`](./05_finops_billing_exports_budgets_and_teardown.md) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
