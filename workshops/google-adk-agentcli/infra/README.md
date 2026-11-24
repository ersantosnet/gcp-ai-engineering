# Infrastructure & Teardown Runbook (`workshops/google-adk-agentcli/infra/`)

This root provisions the Google Cloud foundation for **Google ADK Agents CLI** by calling the shared base module (`workshops/google-adk-shared/infra/modules/base/`) and enabling Cloud Build, Cloud Run, IAP, Agent Registry, and keyless IAM federation APIs. Optional Workload Identity Federation (`enable_wif_cicd`), GKE Autopilot (`enable_gke_autopilot`), and project budget alerts (`enable_budget_alert`) default to `false`.

## Provisioned Resources

| Component | Default State | Cost & Org-Policy Guardrail |
| :--- | :---: | :--- |
| Shared Base Module (`base`) | Enabled | UBLA + PAP enforced GCS bucket (`<project>-adk-agentcli`, 7-day lifecycle), 7-day expiring `adk_workshop` & `agent_analytics` BigQuery datasets, Artifact Registry repo, keyless `adk-agentcli-rt` SA (zero JSON keys) |
| Build & Deploy IAM Roles | Enabled | Grants `artifactregistry.writer`, `cloudbuild.builds.builder`, and `run.developer` to the keyless runtime SA |
| Workload Identity Federation (`adk-agentcli-cicd-pool`) | Disabled (`enable_wif_cicd = false`) | Keyless GitHub Actions OIDC federation scoped to `github_repository` |
| GKE Autopilot + Private Google Access VPC (`adk-agentcli-autopilot`) | Disabled (`enable_gke_autopilot = false`) | Validated offline via Terraform and dry-run manifests without live cluster spend |
| Cloud Billing Budget Alert | Disabled (`enable_budget_alert = false`) | Opt-in project budget alert (50% / 80% / 100%) |

## Option A — Declarative Terraform Workflow

1. Copy the sanitized variable template into a local git-ignored `terraform.tfvars` file:

   ```bash
   cp workshops/google-adk-agentcli/infra/terraform.tfvars.example workshops/google-adk-agentcli/infra/terraform.tfvars
   ```

2. Set `project_id` and `region` in `terraform.tfvars` (never commit real project IDs).

3. Initialize, validate, and apply:

   ```bash
   terraform -chdir=workshops/google-adk-agentcli/infra init
   terraform -chdir=workshops/google-adk-agentcli/infra validate
   terraform -chdir=workshops/google-adk-agentcli/infra apply
   ```

## Option B — Python Bootstrap & Teardown CLIs

```bash
# Preview bootstrap steps with zero cloud calls (works with bare python3)
python3 workshops/google-adk-agentcli/infra/bootstrap.py --dry-run

# Apply Terraform after running adk_lab.preflight
uv run --directory workshops/google-adk-agentcli python infra/bootstrap.py --apply

# Preview ledger-tracked ephemeral resources without cloud calls
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run

# Tear down live ephemeral resources tracked in .adk_lab_state.json
uv run --directory workshops/google-adk-agentcli python infra/teardown.py
```

## Official Documentation References

- [ADK Agents CLI Getting Started](https://adk.dev/get-started/agents-cli/)
- [Workload Identity Federation with Deployment Pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)
- [GKE Agent Workloads](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/machine-learning/agent-workloads)
- [Cloud Run Deploy ADK Agent](https://docs.cloud.google.com/run/docs/ai/build-and-deploy-ai-agents/deploy-adk-agent)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
