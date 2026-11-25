# Architecture 03 — Prototype Enhancement, Org-Policy Terraform & Keyless WIF CI/CD

- **Module Alignment:** `m03_production_infrastructure` (`l03_1_scaffold_enhance_and_terraform`, `l03_2_cicd_with_workload_identity_federation`)
- **CLI & SDK Versions:** `google-agents-cli==1.15.0` + `google-adk==2.15.0` + Terraform `>= 1.5`
- **Companion Navigation:** [Track Blueprint](./00_agentcli_track_blueprint.md) | [Lecture 03](../lectures/03_production_infrastructure_terraform_and_wif_cicd.md) | [Cheatsheet 03](../cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md) | [Slide Deck 02](../slides/02_terraform_wif_cicd_and_multi_target_deploy_deck.md)

## Architectural Context & Constraints

Moving an ADK agent from a local `--prototype` directory into enterprise staging and production environments traditionally triggers two high-friction rewrite traps: (1) overwriting custom agent business logic when bolting on Dockerfiles, Terraform roots, and CI pipelines, and (2) provisioning static service account JSON keys inside CI secrets, which violates Google Cloud Organization Policies (`iam.disableServiceAccountKeyCreation`) and leaves indefinite-lifetime credentials in GitHub or build servers. Module 03 solves both with **in-place `agents-cli scaffold enhance` / 3-way `scaffold upgrade`**, **Org-Policy-compliant Terraform**, and **keyless Workload Identity Federation (WIF)**.

Four platform invariants anchor this architecture:

1. **Non-Destructive Promotion (`scaffold enhance` & `scaffold upgrade`):** `agents-cli scaffold enhance . --dry-run` previews every added infrastructure file (`Dockerfile`, `deployment/terraform/`, CI workflow YAML) without mutating `app/agent.py`. In `agents-cli==1.15.0`, `--from-adk-project` can also stamp a minimal `agents-cli-manifest.yaml` onto an existing standalone ADK project without regenerating templates, while `agents-cli scaffold upgrade` executes a 3-way merge across old template, new template, and customized project code.
2. **Terraform L1 Billing Override & Org-Policy Foundation:** Both `provider "google"` and `provider "google-beta"` in `workshops/google-adk-agentcli/infra/main.tf` set `user_project_override = true` and `billing_project = var.project_id`, while `infra/bootstrap.py` reads `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` so `GOOGLE_CLOUD_LOCATION=global` never leaks into regional Terraform resources. The shared base module (`workshops/google-adk-shared/infra/modules/base/`) enforces Uniform Bucket-Level Access (UBLA), Public Access Prevention (PAP), 7-day GCS object lifecycle expiration, expiring `adk_workshop` and `agent_analytics` BigQuery datasets, Artifact Registry, and the keyless `adk-agentcli-rt` runtime service account.
3. **Keyless WIF with Strict CEL `attribute_condition`:** `infra/main.tf` (toggled via `enable_wif_cicd`) and `agents-cli infra cicd` provision `google_iam_workload_identity_pool` (`adk-agentcli-cicd-pool`), `google_iam_workload_identity_pool_provider` (`github-oidc`), and `roles/iam.workloadIdentityUser` bound strictly to `assertion.repository == '<owner/repo>'`. Every CI token expires automatically in 1 hour and cannot be reused by forked or external repositories.
4. **Two-Stage PR Gating:** Every push executes Stage 1 offline (`agents-cli lint`, `pytest --offline`, `terraform validate`, `\$0.00` spend), while Stage 2 live Vertex AI evaluation (`agents-cli eval run --fail-under`) runs once per PR merge candidate against staging — cutting weekly CI evaluation cost by `80.0%` across a 25-PR/week team.

## Primary System Topology

```mermaid
flowchart TD
    subgraph DEV["Prototype Promotion (agents-cli 1.15.0)"]
        PROTO["Prototype reference_app/<br/>app/agent.py + tests/eval/"]
        ENH["agents-cli scaffold enhance --dry-run<br/>(or --from-adk-project / scaffold upgrade)"]
        ART["Generated Infra & Pipelines<br/>Dockerfile + deployment/terraform/ + .github/workflows/"]
    end

    subgraph TF["Org-Policy Terraform Stack (infra/main.tf)"]
        BASE["google-adk-shared/infra/modules/base<br/>UBLA+PAP GCS (7d), Expiring BQ, AR, Keyless SA"]
        EXT["AgentCLI Root Extras<br/>Cloud Build, Run, IAP, Registry, STS, IAMCreds"]
        WIF["google_iam_workload_identity_pool<br/>github-oidc + CEL assertion.repository"]
    end

    subgraph CI["Two-Stage Keyless CI/CD Pipeline"]
        ST1["Stage 1: Every Push ($0.00 Offline)<br/>agents-cli lint + pytest --offline + terraform validate"]
        ST2["Stage 2: Staging Merge Gate (Keyless OIDC)<br/>WIF Token -> Build Image -> eval run --fail-under"]
        PROD["Production Release<br/>Manual Approval + Tagged Artifact Digest"]
    end

    PROTO --> ENH --> ART
    ART --> ST1
    TF --> ST2
    BASE --> EXT --> WIF
    ST1 -->|"All offline checks pass"| ST2
    WIF -->|"1-hour OIDC token"| ST2
    ST2 -->|"All --fail-under thresholds met"| PROD
```

## Execution Sequence

```mermaid
sequenceDiagram
    participant Dev as Engineer (PR Author)
    participant GH as GitHub Actions Runner
    participant STS as Google Cloud STS (sts.googleapis.com)
    participant IAM as IAM Credentials (iamcredentials.googleapis.com)
    participant AR as Artifact Registry & Staging Runtime

    Dev->>GH: Push commit to pull request branch
    GH->>GH: Stage 1 offline gate (agents-cli lint, pytest --offline, terraform validate)
    alt PR Approved for Staging Gate
        GH->>STS: Present GitHub OIDC JWT (issuer token.actions.githubusercontent.com)
        STS->>STS: Evaluate attribute_condition (assertion.repository == owner/repo)
        STS-->>GH: Federated short-lived access token
        GH->>IAM: Exchange for impersonated adk-agentcli-rt SA token (1h TTL)
        IAM-->>GH: Short-lived Google Cloud OAuth2 token (zero JSON keys)
        GH->>AR: Push container digest & run agents-cli eval run --fail-under
        AR-->>GH: Staging eval report + pass/fail exit code
    end
```

## Key Trade-Offs & Alternatives Matrix

| Infrastructure Decision | Recommended Pattern | Alternative | Trade-Off Analysis |
| :--- | :--- | :--- | :--- |
| **CI/CD Authentication** | Keyless WIF OIDC (`google_iam_workload_identity_pool`) | Static SA JSON key stored in CI secrets | WIF complies with Org Policies, enforces repo-scoped CEL conditions, and caps blast radius to 1 hour; JSON keys risk indefinite credential exposure. |
| **Template Evolution** | `agents-cli scaffold enhance --dry-run` + `scaffold upgrade` | Copy-pasting reference Terraform/Dockerfiles by hand | 3-way `scaffold upgrade` merges upstream security patches cleanly while preserving custom `app/agent.py` business logic. |
| **CI/CD Runner** | `--cicd-runner github_actions` or `google_cloud_build` | Manual workstation deployments | Automated two-stage PR gating enforces identical lint, Terraform validation, and `--fail-under` quality thresholds on every release. |
| **Terraform State** | Remote GCS bucket with UBLA/PAP + versioning (prod) | `--local-state` (workshop single-developer labs) | Remote state enables team locking and audit history; `--local-state` simplifies ephemeral single-learner sandbox teardown. |
| **Live Eval Cadence** | Stage 1 offline on every push; Stage 2 live on PR merge | Live Vertex AI evaluation on every commit push | Two-stage gating cuts CI eval spend by `80.0%` (`\$7.28/wk` vs. `\$36.38/wk` for 25 PRs × 5 pushes) without sacrificing pre-merge quality gates. |

## Terraform L1 Billing Override & Keyless WIF Contract

Enterprise and Argolis environments enforce ADC quota-project attribution. Both `provider "google"` and `provider "google-beta"` in `workshops/google-adk-agentcli/infra/main.tf` declare `user_project_override = true` and `billing_project = var.project_id`, while `infra/bootstrap.py` resolves regional infrastructure from `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` so `GOOGLE_CLOUD_LOCATION=global` remains scoped strictly to Gemini inference.

```hcl
provider "google" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}

resource "google_iam_workload_identity_pool_provider" "github" {
  count                              = var.enable_wif_cicd ? 1 : 0
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.cicd[0].workload_identity_pool_id
  workload_identity_pool_provider_id = var.wif_provider_id
  attribute_condition                = "assertion.repository == '${var.github_repository}'"
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}
```

### `scaffold enhance` vs. `scaffold upgrade` Command Semantics (`agents-cli==1.15.0`)

| Operation | Exact Command | Files Touched | Preservation Guarantee |
| :--- | :--- | :--- | :--- |
| **Dry-Run Preview** | `agents-cli scaffold enhance . --dry-run -d cloud_run --cicd-runner github_actions` | None (stdout diff only) | Validates template overlay before writing a single file |
| **Adopt Existing ADK App** | `agents-cli scaffold enhance . --from-adk-project` | Minimal `agents-cli-manifest.yaml` | Enables `agents-cli deploy` and `eval` without rendering template boilerplate |
| **In-Place Productionize** | `agents-cli scaffold enhance . -d agent_runtime --bq-analytics` | Adds `Dockerfile`, `deployment/terraform/`, CI workflows | Never overwrites custom `app/agent.py` or `tests/eval/` without `--force` |
| **Upstream Template Sync** | `agents-cli scaffold upgrade . --dry-run` | 3-way merge (old template, new template, local repo) | Retains local edits while importing security and Terraform upgrades |

### Two-Stage GitHub Actions WIF Job Skeleton

```yaml
permissions:
  contents: read
  id-token: write
jobs:
  stage1-offline:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: agents-cli lint && uv run pytest --offline -q
      - run: terraform -chdir=infra validate
  stage2-staging-eval:
    needs: stage1-offline
    runs-on: ubuntu-latest
    steps:
      - uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: ${{ vars.WIF_PROVIDER }}
          service_account: ${{ vars.RUNTIME_SA_EMAIL }}
      - run: agents-cli eval run --dataset tests/eval/datasets/thelook.json --fail-under MULTI_TURN_TASK_SUCCESS=0.85
```

## Production Guardrails & Anti-Patterns

- **Always Plan Before Apply:** Both `agents-cli infra single-project` and `agents-cli infra cicd` run `terraform init` and `terraform plan` by default and require explicit `--apply` to mutate cloud resources. Always inspect the plan diff before applying.
- **Lock WIF `attribute_condition` Strictly:** Never create a GitHub OIDC provider without restricting `assertion.repository` (and optionally `assertion.ref` for production deployments); omitting `attribute_condition` allows any GitHub repository to request federated tokens from the pool.
- **Zero Static Secrets in Containers or Git:** Never copy `.env` into a container build context, always maintain a strict `.dockerignore`, and mount runtime secrets exclusively via Secret Manager (`--secrets`).
- **Keep Terraform Toggles Off by Default:** In `workshops/google-adk-agentcli/infra/variables.tf`, `enable_wif_cicd`, `enable_gke_autopilot`, and `enable_budget_alert` default to `false` so baseline validation and workshop runs stay fast, low-cost, and Org-Policy compliant.

## Official Documentation References

- [Workload Identity Federation Overview](https://docs.cloud.google.com/iam/docs/workload-identity-federation)
- [WIF with Deployment Pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)
- [WIF Security Best Practices](https://docs.cloud.google.com/iam/docs/best-practices-for-using-workload-identity-federation)
- [ADK Agents CLI Getting Started](https://adk.dev/get-started/agents-cli/)
- [ADK Deploy Agent Runtime with Agents CLI](https://adk.dev/deploy/agent-runtime/agents-cli/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
