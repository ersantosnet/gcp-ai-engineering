# Infrastructure & Teardown Runbook (`workshops/google-adk-basics/infra/`)

This root provisions the Google Cloud foundation for **Google ADK Basics** by calling the shared base module (`workshops/google-adk-shared/infra/modules/base/`) and adding a free-tier-friendly named Firestore Native database (`adk-basics-sessions`). Higher-cost services (`enable_cloud_sql`, `enable_vertex_ai_search`, `enable_budget_alert`) default to `false`.

## Provisioned Resources

| Component | Default State | Cost & Org-Policy Guardrail |
| :--- | :---: | :--- |
| Shared Base Module (`base`) | Enabled | UBLA + PAP enforced GCS bucket (`<project>-adk-basics`, 7-day lifecycle), 7-day expiring `adk_workshop` & `agent_analytics` BigQuery datasets, Artifact Registry repo, keyless `adk-basics-rt` SA (zero JSON keys) |
| Firestore Native (`adk-basics-sessions`) | Enabled (`enable_firestore = true`) | Free-tier session backend (`DELETE_PROTECTION_DISABLED`) |
| Vertex AI Search (`thelook-policies-ds`) | Disabled (`enable_vertex_ai_search = false`) | Opt-in Discovery Engine store for TheLook policy docs |
| Cloud SQL Postgres 16 (`adk-basics-sessions`) | Disabled (`enable_cloud_sql = false`) | Opt-in `db-f1-micro` zonal instance for `DatabaseSessionService` |
| Cloud Billing Budget Alert | Disabled (`enable_budget_alert = false`) | Opt-in project budget alert (50% / 80% / 100%) |

## Option A — Declarative Terraform Workflow

1. Copy the sanitized variable template into a local git-ignored `terraform.tfvars` file:

   ```bash
   cp workshops/google-adk-basics/infra/terraform.tfvars.example workshops/google-adk-basics/infra/terraform.tfvars
   ```

2. Set `project_id` and `region` in `terraform.tfvars` (never commit real project IDs).

3. Initialize, validate, and apply:

   ```bash
   terraform -chdir=workshops/google-adk-basics/infra init
   terraform -chdir=workshops/google-adk-basics/infra validate
   terraform -chdir=workshops/google-adk-basics/infra apply
   ```

## Option B — Python Bootstrap & Teardown CLIs

```bash
# Preview bootstrap steps with zero cloud calls (works with bare python3)
python3 workshops/google-adk-basics/infra/bootstrap.py --dry-run

# Apply Terraform after running adk_lab.preflight
uv run --directory workshops/google-adk-basics python infra/bootstrap.py --apply

# Preview ledger-tracked ephemeral resources without cloud calls
python3 workshops/google-adk-basics/infra/teardown.py --dry-run

# Tear down live ephemeral resources tracked in .adk_lab_state.json
uv run --directory workshops/google-adk-basics python infra/teardown.py
```

## Official Documentation References

- [ADK Get Started on Google Cloud](https://adk.dev/get-started/google-cloud/)
- [ADK Firestore Session Service Integration](https://adk.dev/integrations/firestore-session-service/)
- [Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
