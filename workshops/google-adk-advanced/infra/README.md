# Infrastructure & Teardown Runbook (`workshops/google-adk-advanced/infra/`)

This root provisions the Google Cloud foundation for **Google ADK Advanced** by calling the shared base module (`workshops/google-adk-shared/infra/modules/base/`) and adding Secret Manager, Pub/Sub ambient topics, an Eventarc message bus, Cloud DLP inspect and de-identify templates, and GCS uploads for the synthetic TheLook RAG policy corpus (`data/thelook_policies/*.md`). Optional Spanner provisioning (`enable_spanner`) and project budget alerts (`enable_budget_alert`) default to `false`.

> **Safety Note:** Regional Model Armor templates (`modelarmor.<REGION>.rep.googleapis.com`) are managed per-lesson with `adk_lab.ledger` teardown tracking (`kind="model_armor_template"`). Project-wide Model Armor floor settings are **never** mutated in Terraform or `--live-gcp` smoke runs.

## Provisioned Resources

| Component | Default State | Cost & Org-Policy Guardrail |
| :--- | :---: | :--- |
| Shared Base Module (`base`) | Enabled | UBLA + PAP enforced GCS bucket (`<project>-adk-advanced`, 7-day lifecycle), 7-day expiring `adk_workshop` & `agent_analytics` BigQuery datasets, Artifact Registry repo, keyless `adk-advanced-rt` SA (zero JSON keys) |
| Secret Manager (`adk-thelook-demo-secret`) | Enabled | Non-sensitive placeholder secret for `SecretManagerClient` (`l05_1`) |
| Pub/Sub Topic, Subscription & Eventarc Bus | Enabled | 24-hour message retention (`adk-thelook-ambient-events`) and regional Eventarc bus (`adk-thelook-ambient-bus`) for ambient triggers (`l06_3`) |
| Cloud DLP Inspect & De-Identify Templates | Enabled | Regional templates (`adk-thelook-pii-inspect`, `adk-advanced-pii-deid`) supporting the repository's DLP-before-Model-Armor rule (`l05_4`, `l07_2`) |
| RAG Policy GCS Objects (`rag_policies/*.md`) | Enabled | Uploads `data/thelook_policies/*.md` to the workshop bucket for Vertex AI RAG Engine import (`l04_3`) |
| Preview & Governance Manifests (`infra/manifests/`) | Validated locally | Declarative JSON/YAML specs for Agent Identity (`AGENT_IDENTITY`), Agent Registry bindings, Agent Gateway ingress/egress, Semantic Governance NLC (`DRY_RUN`), and opt-in `capstone_reasoning_engine.tf.example` |
| Cloud Spanner (`adk-thelook-ops` / `thelook_orders`) | Disabled (`enable_spanner = false`) | Optional lesson `l04_5_spanner_operational_data_and_vector_search` (`FREE_INSTANCE` by default when enabled; excluded from `tests/live_smoke.txt`) |
| Cloud Billing Budget Alert | Disabled (`enable_budget_alert = false`) | Opt-in project budget alert (50% / 80% / 100%) |

## Option A — Declarative Terraform Workflow

Both `provider "google"` and `provider "google-beta"` set `user_project_override = true` and `billing_project = var.project_id` so ADC quota billing routes cleanly to your workshop project.

1. Copy the sanitized variable template into a local git-ignored `terraform.tfvars` file:

   ```bash
   cp workshops/google-adk-advanced/infra/terraform.tfvars.example workshops/google-adk-advanced/infra/terraform.tfvars
   ```

2. Set `project_id` and `region` (`us-central1`) in `terraform.tfvars` (never commit real project IDs).

3. Initialize, validate, and apply:

   ```bash
   terraform -chdir=workshops/google-adk-advanced/infra init
   terraform -chdir=workshops/google-adk-advanced/infra validate
   terraform -chdir=workshops/google-adk-advanced/infra apply
   ```

## Option B — Python Bootstrap & Teardown CLIs

`bootstrap.py` resolves regional resources from `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` first so `GOOGLE_CLOUD_LOCATION=global` (for Gemini 3.x / 4 endpoints) never passes `global` into regional Terraform resources.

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

## Regional Model Armor Template & Preview Dry-Run Commands

- **Regional Model Armor template (`l05_4`, `l07_2`):** Always target `modelarmor.<REGION>.rep.googleapis.com` (never `global`). Lesson demos create and delete temporary regional templates via `adk_lab.ledger` (`kind="model_armor_template"`).
- **Preview Agent Gateway & Semantic Governance (`l05_3`):** Validate manifests under `infra/manifests/` locally before running allowlisted `gcloud network-services agent-gateways import` or `gcloud beta ai semantic-governance-policies create` commands.
- **Vertex AI RAG Engine corpus (`l04_3`):** Import `gs://<artifacts-bucket>/rag_policies/` into your regional corpus and export `VERTEX_RAG_CORPUS`.

## Official Documentation References

- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)
- [Manage Model Armor Templates](https://docs.cloud.google.com/model-armor/manage-templates)
- [Secret Manager Overview](https://docs.cloud.google.com/secret-manager/docs/overview)
- [ADK Agent Identity Integration](https://adk.dev/integrations/agent-identity/)
- [ADK Spanner Integration](https://adk.dev/integrations/spanner/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
