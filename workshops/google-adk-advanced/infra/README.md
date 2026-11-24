# Infrastructure & Teardown Runbook (`workshops/google-adk-advanced/infra/`)

This root provisions the Google Cloud foundation for **Google ADK Advanced** by calling the shared base module (`workshops/google-adk-shared/infra/modules/base/`) and adding Secret Manager and Pub/Sub ambient-event resources. Optional Spanner provisioning (`enable_spanner`) and project budget alerts (`enable_budget_alert`) default to `false`.

> **Safety Note:** Regional Model Armor templates (`modelarmor.<REGION>.rep.googleapis.com`) are managed per-lesson with teardown ledger tracking rather than mutating project-wide Model Armor floor settings in Terraform.

## Provisioned Resources

| Component | Default State | Cost & Org-Policy Guardrail |
| :--- | :---: | :--- |
| Shared Base Module (`base`) | Enabled | UBLA + PAP enforced GCS bucket (`<project>-adk-advanced`, 7-day lifecycle), 7-day expiring `adk_workshop` & `agent_analytics` BigQuery datasets, Artifact Registry repo, keyless `adk-advanced-rt` SA (zero JSON keys) |
| Secret Manager (`adk-thelook-demo-secret`) | Enabled | Non-sensitive placeholder secret for `SecretManagerClient` lessons |
| Pub/Sub Topic & Subscription (`adk-thelook-ambient-events`) | Enabled | 24-hour message retention for ambient agent trigger demos |
| Cloud Spanner (`adk-thelook-ops` / `thelook_orders`) | Disabled (`enable_spanner = false`) | Optional lesson `l04_5_spanner_operational_data_and_vector_search` (`FREE_INSTANCE` by default when enabled; excluded from `live_smoke.txt`) |
| Cloud Billing Budget Alert | Disabled (`enable_budget_alert = false`) | Opt-in project budget alert (50% / 80% / 100%) |

## Option A — Declarative Terraform Workflow

1. Copy the sanitized variable template into a local git-ignored `terraform.tfvars` file:

   ```bash
   cp workshops/google-adk-advanced/infra/terraform.tfvars.example workshops/google-adk-advanced/infra/terraform.tfvars
   ```

2. Set `project_id` and `region` in `terraform.tfvars` (never commit real project IDs).

3. Initialize, validate, and apply:

   ```bash
   terraform -chdir=workshops/google-adk-advanced/infra init
   terraform -chdir=workshops/google-adk-advanced/infra validate
   terraform -chdir=workshops/google-adk-advanced/infra apply
   ```

## Option B — Python Bootstrap & Teardown CLIs

```bash
# Preview bootstrap steps with zero cloud calls (works with bare python3)
python3 workshops/google-adk-advanced/infra/bootstrap.py --dry-run

# Apply Terraform after running adk_lab.preflight
uv run --directory workshops/google-adk-advanced python infra/bootstrap.py --apply

# Preview ledger-tracked ephemeral resources without cloud calls
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run

# Tear down live ephemeral resources tracked in .adk_lab_state.json
uv run --directory workshops/google-adk-advanced python infra/teardown.py
```

## Official Documentation References

- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)
- [Secret Manager Overview](https://docs.cloud.google.com/secret-manager/docs/overview)
- [ADK Agent Identity Integration](https://adk.dev/integrations/agent-identity/)
- [ADK Spanner Integration](https://adk.dev/integrations/spanner/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
