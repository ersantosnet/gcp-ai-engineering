# Infrastructure & Teardown Runbook (`workshops/google-adk-intermediate/infra/`)

This root provisions the Google Cloud foundation for **Google ADK Intermediate** by calling the shared base module (`workshops/google-adk-shared/infra/modules/base/`) and adding lightweight event-driven and data-governance resources: Pub/Sub alert topic & subscription, Eventarc triage message bus, Sensitive Data Protection (Cloud DLP) de-identify template, and Knowledge Catalog sensitivity aspect type.

## Provisioned Resources

| Component | Default State | Cost & Org-Policy Guardrail |
| :--- | :---: | :--- |
| Shared Base Module (`base`) | Enabled | UBLA + PAP enforced GCS bucket (`<project>-adk-intermediate`, 7-day lifecycle), 7-day expiring `adk_workshop` & `agent_analytics` BigQuery datasets, Artifact Registry repo, keyless `adk-intermediate-rt` SA (zero JSON keys) |
| Pub/Sub Topic & Subscription (`adk-thelook-pipeline-alerts`) | Enabled | 24-hour message retention, pay-per-message (free tier eligible) |
| Eventarc Message Bus (`adk-thelook-triage-bus`) | Enabled | Regional event bus for structured triage decisions |
| Cloud DLP De-Identify Template (`adk-thelook-pii-deid`) | Enabled | Replaces detected PII infoTypes with `[INFO_TYPE]` tokens before model or Model Armor handoff (repo safety rule) |
| Knowledge Catalog Aspect Type (`adk-data-sensitivity`) | Enabled (`enable_knowledge_catalog_aspect = true`) | Sensitivity classification attached to copied TheLook tables in `adk_workshop` |
| Cloud Billing Budget Alert | Disabled (`enable_budget_alert = false`) | Opt-in project budget alert (50% / 80% / 100%) |

## Option A — Declarative Terraform Workflow

1. Copy the sanitized variable template into a local git-ignored `terraform.tfvars` file:

   ```bash
   cp workshops/google-adk-intermediate/infra/terraform.tfvars.example workshops/google-adk-intermediate/infra/terraform.tfvars
   ```

2. Set `project_id` and `region` in `terraform.tfvars` (never commit real project IDs).

3. Initialize, validate, and apply:

   ```bash
   terraform -chdir=workshops/google-adk-intermediate/infra init
   terraform -chdir=workshops/google-adk-intermediate/infra validate
   terraform -chdir=workshops/google-adk-intermediate/infra apply
   ```

## Option B — Python Bootstrap & Teardown CLIs

```bash
# Preview bootstrap steps with zero cloud calls (works with bare python3)
python3 workshops/google-adk-intermediate/infra/bootstrap.py --dry-run

# Apply Terraform after running adk_lab.preflight
uv run --directory workshops/google-adk-intermediate python infra/bootstrap.py --apply

# Preview ledger-tracked ephemeral resources without cloud calls
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run

# Tear down live ephemeral resources tracked in .adk_lab_state.json
uv run --directory workshops/google-adk-intermediate python infra/teardown.py
```

## Official Documentation References

- [ADK Workflow Graphs Overview](https://adk.dev/graphs/)
- [Sensitive Data Protection De-Identification Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-deid)
- [Knowledge Catalog Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview)
- [ADK Pub/Sub Integration](https://adk.dev/integrations/pubsub/)
- [ADK Eventarc Integration](https://adk.dev/integrations/eventarc/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
