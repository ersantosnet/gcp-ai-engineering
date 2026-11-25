# Module 03: Production Infrastructure, Terraform & Keyless WIF CI/CD

> **Estimated time:** 1.5–2.0 hours | **Level:** Advanced | **Running scenario:** TheLook Analyst (Stage 4) | **Toolchain:** `agents-cli==1.15.0`, Terraform (`hashicorp/google >= 6.12.0`), GitHub Actions OIDC WIF

Module 03 promotes the evaluated TheLook Analyst prototype in [`../reference_app/`](../reference_app/README.md) into a production-hardened, infrastructure-as-code deployment repository. You will use `agents-cli==1.15.0` `scaffold enhance` (always with `cwd=project_dir` and `--dry-run` first) and `scaffold upgrade --dry-run`, enforce container and `.dockerignore` hygiene for Cloud Run and GKE, audit single-project Terraform (`user_project_override = true`, keyless service accounts, UBLA + PAP storage), and configure keyless Workload Identity Federation (WIF) CI/CD compliant with `constraints/iam.disableServiceAccountKeyCreation`.

## Module Objectives

By the end of Module 03, you will be able to:

1. Promote an existing prototype safely with `agents-cli scaffold enhance . --dry-run`, `--from-adk-project`, and 3-way template updates via `agents-cli scaffold upgrade --dry-run`.
2. Audit `Dockerfile`, `.dockerignore`, and `app/fast_api_app.py` to enforce a valid ASGI entrypoint (`app.fast_api_app:app`), Cloud Run-safe `/health` probing, zero secret copying, and loopback local defaults.
3. Validate single-project Terraform (`deployment/terraform/single-project/`) and the workshop's shared `infra/` root (`bootstrap.py --dry-run`, `teardown.py --dry-run`) with `user_project_override = true` and zero static keys.
4. Design and audit keyless multi-environment CI/CD (`agents-cli infra cicd`, `wif.tf`, and `.github/workflows/{pr_checks,staging,deploy-to-prod}.yaml`) using GitHub OIDC (`https://token.actions.githubusercontent.com`), repo-scoped `attribute_condition`, and manual production approval gates.

## Module Architecture

```mermaid
flowchart LR
    PROTO["Evaluated Prototype<br/>reference_app/"] --> L1["l03_1: Scaffold Enhance & Terraform<br/>scaffold enhance --dry-run + Container Hygiene"]
    L1 --> L2["l03_2: Keyless WIF CI/CD<br/>infra cicd + GitHub OIDC + 3 Workflows"]
    L2 --> M4["Module 04: Multi-Target Deployment<br/>Agent Runtime, Cloud Run & GKE"]
```

## Lesson Progression

| Lesson | Folder | Core Focus | Primary `agents-cli==1.15.0` & Terraform Surface |
| :--- | :--- | :--- | :--- |
| **03.1** | [`l03_1_scaffold_enhance_and_terraform/`](l03_1_scaffold_enhance_and_terraform/README.md) | Prototype-to-prod upgrade, container hygiene & single-project TF | `scaffold enhance . --dry-run`, `--from-adk-project`, `scaffold upgrade --dry-run`, `infra single-project`, `infra/bootstrap.py --dry-run` |
| **03.2** | [`l03_2_cicd_with_workload_identity_federation/`](l03_2_cicd_with_workload_identity_federation/README.md) | Keyless WIF OIDC & 3-stage GitHub Actions pipelines | `infra cicd`, `google_iam_workload_identity_pool`, `attribute_condition`, `google-github-actions/auth@v2`, `environment: production` |

## Workshop `infra/main.tf` Toggle Matrix

| Variable | Default | Purpose |
| :--- | :---: | :--- |
| `enable_wif_cicd` | `false` | Provisions `google_iam_workload_identity_pool`, GitHub OIDC provider, and `roles/iam.workloadIdentityUser` binding. |
| `enable_gke_autopilot` | `false` | Provisions optional Org-Policy-compliant GKE Autopilot cluster (validated offline via Terraform & dry-run per safe defaults). |
| `enable_budget_alert` | `false` | Provisions optional Cloud Billing budget alert on the base module. |
| `force_destroy_storage` | `true` | Allows workshop teardown to purge ephemeral 7-day artifacts buckets cleanly. |

## Companion Reference Hubs

- **Lecture:** [Lecture 03 — Production Infrastructure, Terraform, and Keyless WIF CI/CD](../lectures/03_production_infrastructure_terraform_and_wif_cicd.md)
- **Architecture:** [Architecture 03 — Scaffold Enhance, Terraform, and WIF CI/CD Topology](../architectures/03_scaffold_enhance_terraform_and_wif_cicd_topology.md)
- **Cheatsheet:** [Cheatsheet 03 — Terraform, WIF CI/CD, and Deployment Targets](../cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md)
- **Slides:** [Deck 02 — Terraform, WIF CI/CD, and Multi-Target Deployment](../slides/02_terraform_wif_cicd_and_multi_target_deploy_deck.md)

## Key `reference_app/` Infrastructure Artifacts

| Artifact | Role in Module 03 |
| :--- | :--- |
| [`../reference_app/Dockerfile`](../reference_app/Dockerfile) | Clean ASGI container (`uvicorn app.fast_api_app:app`), `/health` check, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, zero secret copy. |
| [`../reference_app/.dockerignore`](../reference_app/.dockerignore) | Blocks `.env`, `.venv/`, `.adk/`, `uv.lock`, `tests/`, and `deployment/` from image build contexts. |
| [`../reference_app/deployment/terraform/single-project/`](../reference_app/deployment/terraform/single-project/providers.tf) | Keyless runtime SA, UBLA+PAP bucket, Artifact Registry, `agent_analytics` dataset, `vars/env.tfvars.example`. |
| [`../reference_app/deployment/terraform/cicd/wif.tf`](../reference_app/deployment/terraform/cicd/wif.tf) | GitHub OIDC WIF pool/provider with repo-scoped `attribute_condition` and `principalSet://` impersonation. |
| [`../reference_app/.github/workflows/`](../reference_app/.github/workflows/staging.yaml) | Keyless 3-stage pipeline: `pr_checks.yaml` -> `staging.yaml` (deploy + `--fail-under` eval) -> `deploy-to-prod.yaml` (manual approval). |

## Running Module 03 Locally

```bash
# Deterministic offline pass across both Module 03 lessons
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation/demo.py --offline

# Preview workshop Terraform bootstrap plan without cloud calls
uv run --directory workshops/google-adk-agentcli python infra/bootstrap.py --dry-run
```

## Production Security & Org-Policy Invariants

1. **Zero static service account keys:** All Terraform roots comply with `constraints/iam.disableServiceAccountKeyCreation`; CI/CD authenticates via GitHub OIDC (`https://token.actions.githubusercontent.com`) and `roles/iam.workloadIdentityUser`.
2. **Repository-scoped WIF trust:** `attribute_condition = "assertion.repository == '<owner>/<repo>'"` blocks cross-repository token exchange.
3. **Explicit billing project override:** Both `provider "google"` and `provider "google-beta"` set `user_project_override = true` and `billing_project = var.project_id` (or `var.cicd_runner_project_id`) so Service Usage and IAM checks never fail under ADC quota-project mismatches.
4. **Hardened storage & container boundaries:** GCS buckets enforce `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, and 7-day lifecycle cleanup; Dockerfiles run ASGI `app.fast_api_app:app`, probe `/health`, default `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and exclude `.env` via `.dockerignore`.

## Key `agents-cli==1.15.0` Infrastructure Commands

| Command | Mode | Key Flags & Behavior |
| :--- | :--- | :--- |
| `agents-cli scaffold enhance .` | Mutates `os.getcwd()` | Always run with `cwd=project_dir`; preview first with `--dry-run`, `--from-adk-project`, `--prefer-new`, `--deployment-target`, `--cicd-runner` |
| `agents-cli scaffold upgrade` | 3-way template merge | Preview template diffs cleanly via `agents-cli scaffold upgrade --dry-run` |
| `agents-cli infra single-project` | Plan by default | Previews single-project Terraform (`--project`); pass `--apply` only after inspecting plan |
| `agents-cli infra cicd` | Plan by default | Previews multi-environment WIF + CI/CD Terraform (`--staging-project`, `--prod-project`, `--cicd-runner github_actions`, `--apply`) |
| `python infra/bootstrap.py --dry-run` | Zero cloud calls | Prints workshop base + agentcli Terraform plan JSON with optional toggles disabled by default |

## Common Module 03 Pitfalls & Fixes

| Symptom | Root Cause | Resolution |
| :--- | :--- | :--- |
| `scaffold enhance` modifies repo root `.github/` | Invoked from repository root instead of project directory | Always `cd` into the target temp copy (`cwd=project_dir`) and pass `--dry-run` first. |
| Cloud Run revision fails startup probe | Non-ASGI entrypoint (`agent:root_agent`) or reserved health route | Serve `uvicorn app.fast_api_app:app --port 8080` and configure probes on `GET /health`. |
| GitHub Actions `auth@v2` rejected by STS | Missing `permissions: id-token: write` or mismatched `attribute_condition` | Grant `id-token: write` and verify `assertion.repository` matches `<owner>/<repo>`. |

## Module 03 Completion Checklist

- [ ] `l03_1` executes `agents-cli scaffold upgrade --dry-run` inside a temp copy (`cwd=project_dir`), passes container and single-project Terraform hygiene audits, verifies `infra/bootstrap.py --dry-run`, and catches broken non-ASGI `Dockerfile` / `.dockerignore` mutations in Stage 5.
- [ ] `l03_2` audits both `reference_app/deployment/terraform/cicd/wif.tf` and `infra/main.tf` plus all 3 GitHub Actions workflows for keyless WIF invariants, and blocks missing `attribute_condition` or static `credentials_json` injections in Stage 5.

## Next Module

Proceed to [Module 04: Multi-Target Deployment](../m04_deployment_targets/README.md) to deploy `reference_app/` to Agent Runtime, Cloud Run (with triggers and IAP), and GKE Autopilot.

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
