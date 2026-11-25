# Lecture 03 — Production Infrastructure, Org-Policy Terraform & Keyless WIF CI/CD

- **Module Alignment:** `m03_production_infrastructure`
- **Lessons Covered:** `l03_1_scaffold_enhance_and_terraform`, `l03_2_cicd_with_workload_identity_federation`
- **Google Cloud Services:** Terraform (`google` & `google-beta` providers with L1 billing override), IAM Workload Identity Federation (`sts.googleapis.com`, `iamcredentials.googleapis.com`), Cloud Build, Artifact Registry, Cloud Storage (UBLA + PAP), BigQuery
- **Toolchain Baseline:** Python `3.12` + `uv` + `google-adk==2.15.0` + `google-agents-cli==1.15.0` + Terraform `>= 1.5`
- **Companion Navigation:** [Workshop README](../README.md) | [Lectures Index](./README.md) | [Architecture 03](../architectures/03_scaffold_enhance_terraform_and_wif_cicd_topology.md) | [Cheatsheet 03](../cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md) | [Slide Deck 02](../slides/02_terraform_wif_cicd_and_multi_target_deploy_deck.md)

## 1. Engineering Problem & Production Stakes

Once **TheLook Analyst** clears its Module 02 evaluation gates (`MULTI_TURN_TASK_SUCCESS >= 0.85`, `SAFETY >= 0.95`), the project must graduate from a local `--prototype` directory into automated staging and production environments governed by enterprise security policies. Three operational bottlenecks routinely derail this transition.

### Failure Mode 1 — Destructive Prototype-to-Production Rewrites & Template Drift

Teams that start with a lean prototype frequently hit a painful cliff when adding Dockerfiles, Terraform modules, and CI workflows. Copy-pasting infrastructure files from a separate repository breaks package import paths, overwrites customized `pyproject.toml` dependencies, or drifts out of sync whenever upstream security templates patch container base images or IAM permissions. Without a non-destructive promotion primitive (`scaffold enhance`) and a 3-way merge tool (`scaffold upgrade`), platform teams either rebuild prototypes from scratch or stop taking security upgrades altogether.

### Failure Mode 2 — Blocked Static Service Account JSON Keys & Missing Billing Attribution

Traditional CI tutorials tell developers to download a Google Cloud Service Account JSON key and paste it into a GitHub Actions secret. In real enterprises — and in Google Cloud Organization Policy-hardened environments enforcing `constraints/iam.disableServiceAccountKeyCreation` — key creation is explicitly blocked. Even where allowed, a leaked static JSON key remains valid indefinitely across every environment until manually revoked. A closely related operational failure strikes Terraform runs on Argolis and enterprise projects when Application Default Credentials (ADC) omit quota-project billing attribution (`user_project_override = true` and `billing_project = var.project_id`), causing `terraform plan` to fail with `403 Quota project required` errors even though the caller holds Project Owner or Editor roles.

### Failure Mode 3 — Runaway CI Evaluation Spend & Unvalidated Infrastructure Mutations

Running live Vertex AI multi-turn AutoRater evaluations on every developer commit push burns budget linearly with noisy work-in-progress commits (`5+` pushes per PR across dozens of weekly pull requests), while executing `terraform apply` automatically without plan inspection risks deleting or recreating stateful datasets and IAM pools.

Module 03 solves all three problems using **`agents-cli scaffold enhance` / `scaffold upgrade` (`1.15.0`)**, **Org-Policy Terraform (`infra/main.tf` + `google-adk-shared/infra/modules/base`)**, **keyless Workload Identity Federation (WIF)**, and **two-stage PR gating**.

## 2. Core Mental Model & First Principles

Productionizing an ADK agent cleanly requires separating **four orthogonal contracts**:

1. **In-Place Infrastructure Overlay (`scaffold enhance` vs. `scaffold upgrade`):**
   - `agents-cli scaffold enhance` layers production scaffolding (`Dockerfile`, `deployment/terraform/`, CI workflow YAML) onto an existing prototype directory **without touching `app/agent.py` or `tests/eval/`** (always preview first via `--dry-run`).
   - In `agents-cli==1.15.0`, `--from-adk-project` goes one step further: for teams who already built an ADK codebase manually (such as graduating from Stages 1–3), it writes a minimal `agents-cli-manifest.yaml` in place so `eval`, `deploy`, and `publish` work immediately with zero template overwrite.
   - `agents-cli scaffold upgrade` computes a **3-way merge** across the original template version, the newest template release, and your customized repository files — preserving local business logic while applying upstream hardening.
2. **Composable Org-Policy Terraform (`modules/base` + Workshop Root):**
   - Shared platform primitives (11 core APIs, UBLA + PAP enforced GCS bucket with 7-day object lifecycle, auto-expiring `adk_workshop` and `agent_analytics` BigQuery datasets, Artifact Registry, and the keyless runtime SA `adk-agentcli-rt`) live once in `workshops/google-adk-shared/infra/modules/base/`.
   - Workshop-specific APIs (`cloudbuild`, `run`, `iap`, `agentregistry`, `iamcredentials`, `sts`), runtime SA build/deploy roles, and opt-in toggles (`enable_wif_cicd`, `enable_gke_autopilot`, `enable_budget_alert` — all `false` by default) live in `workshops/google-adk-agentcli/infra/main.tf`.
3. **Keyless Short-Lived Federation (OIDC -> STS -> Impersonated SA):**
   - Instead of storing long-lived private keys inside GitHub or Cloud Build, the CI runner requests a signed short-lived OpenID Connect (OIDC) JWT from its identity provider (`https://token.actions.githubusercontent.com`), exchanges it at Google Cloud Security Token Service (`sts.googleapis.com`) against a Workload Identity Pool Provider guarded by a strict CEL **`attribute_condition`**, and receives a **1-hour impersonated OAuth2 token** for `adk-agentcli-rt`.
   - Zero private keys ever touch disk, Git, or CI secret stores.
4. **Two-Stage Cost-Conscious PR Gating:**
   - **Stage 1 (Every Push — `\$0.00` Offline):** Runs `agents-cli lint`, `pytest --offline`, and `terraform validate` in seconds on every commit push.
   - **Stage 2 (PR Merge Gate — Live Staging Eval):** Authenticates via keyless WIF and runs `agents-cli eval run --qps 10 --fail-under MULTI_TURN_TASK_SUCCESS=0.85` once per review-ready PR against staging before promoting the artifact digest to production.

### Trust Boundary Diagram (Zero Static Keys)

```text
GitHub Actions Job (permissions: id-token: write)
  --[1. OIDC JWT: sub, repository, ref]--> Google Cloud STS (sts.googleapis.com)
  --[2. CEL check: assertion.repository == "owner/repo"]--> WIF Pool (adk-agentcli-cicd-pool)
  --[3. IAM Credentials impersonation]--> adk-agentcli-rt@<project>.iam.gserviceaccount.com (1h TTL)
  --[4. Least-privilege Artifact Registry push + Staging Eval]--> Release Gate
```

## 3. Intuition & One Worked Quantitative Example

Two quantitative laws govern Module 03: **two-stage CI evaluation cost compression** and **credential blast-radius reduction** when moving from static JSON keys to keyless WIF OIDC tokens.

### Operational Cost Formula

For a team opening $P$ pull requests per week with an average of $K$ commit pushes per PR and live Vertex AI evaluation cost $C_{\text{eval}}$ per run:

$$\text{Spend}_{\text{ungated}} = P \cdot K \cdot C_{\text{eval}}, \qquad \text{Spend}_{\text{two-stage}} = P \cdot (0 + C_{\text{eval}})$$

$$\text{SavingsRatio}_{\text{CI}} = 1 - \frac{1}{K}$$

### Concise Python Verification (`pricing.json` Grounded)

```python
prs_per_week, pushes_per_pr, eval_run_usd = 25, 5, 0.291
ungated_wk = prs_per_week * pushes_per_pr * eval_run_usd
two_stage_wk = prs_per_week * eval_run_usd
savings_pct = (1 - two_stage_wk / ungated_wk) * 100
print(f"Ungated: \${ungated_wk:.2f}/wk | Two-Stage: \${two_stage_wk:.2f}/wk | Savings: {savings_pct:.1f}%")
```

### Worked Numerical Calculation (25-PR/Week Team & Credential TTL)

1. **Two-Stage PR Gating Spend (using Module 02's verified `\$0.291` 20-case eval run cost):**
   - Suppose a 6-engineer platform team opens **`25` PRs/week** averaging **`5` commit pushes per PR** (`125` pushes/week).
   - **Ungated live eval on every push:** `125 × \$0.291 = \$36.38 / week` (`~\$1,891 / year`), mostly wasted grading typos, lint errors, and incomplete intermediate commits.
   - **Two-stage PR gating:** Stage 1 (`agents-cli lint` + `pytest --offline` + `terraform validate`) executes on all `125` pushes for **`\$0.00`**. Stage 2 runs live Vertex AI evaluation once per ready PR (`25 × \$0.291 = \$7.28 / week`, or `~\$378 / year`).
   - **Net reduction:** **`80.0%` weekly CI spend reduction** (`\$29.10 / week` saved) while cutting developer feedback latency on broken syntax or schemas from minutes to under `15` seconds.
2. **Credential Blast-Radius Window Compression:**
   - **Unrotated static SA JSON key:** `8,760+` hours (`1+` year) of continuous exposure if leaked into logs, forks, or build caches.
   - **90-day rotated static key:** `2,160` hours of exposure plus ongoing secret-rotation toil.
   - **Keyless WIF OIDC token scoped by `assertion.repository`:** **`1.0` hour maximum TTL** — a `99.95%` reduction in exposure window vs. 90-day keys, with zero secret material persisted on disk.

![Module 03 Two-Stage PR Gating Cost Savings and Keyless WIF Exposure Window](../assets/03_wif_cicd_pipeline_stages_and_terraform_drift_guard.png)

For deeper operational patterns on CI regression gating and LLMOps release engineering, see [`learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) and [`learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb`](../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb).

## 4. ADK `2.15.0` & Agents CLI `1.15.0` Internals

Every command, Terraform block, and provider attribute below was verified directly against `google-agents-cli==1.15.0` and `workshops/google-adk-agentcli/infra/{main,variables}.tf`.

### 4.1 `agents-cli scaffold enhance`, `scaffold upgrade` & `infra` (`1.15.0`)

| Command (`agents-cli==1.15.0`) | Key Options | Exact Operational Semantics |
| :--- | :--- | :--- |
| `agents-cli scaffold enhance [TEMPLATE_PATH]` | `--dry-run`/`--dryrun`, **`--from-adk-project`**, `--prefer-new`, `--force`, `-n`/`--name`, `-d`/`--deployment-target [agent_runtime\|cloud_run\|gke\|none]`, `--cicd-runner [google_cloud_build\|github_actions\|skip]`, `--bq-analytics`, `--memory-bank`, `--agent-gateway`/`--no-agent-gateway`, `--cloud-run-identity-default`, `--agent-runtime-identity-default`, `--session-type`, `--region` | Overlays production `Dockerfile`, `deployment/terraform/`, and CI pipelines onto a prototype without touching `app/agent.py`. `--from-adk-project` writes a minimal `agents-cli-manifest.yaml` for existing standalone ADK repos without rendering template files. |
| `agents-cli scaffold upgrade [PROJECT_PATH]` | `--dry-run`/`--dryrun`, `-y`/`--yes`/`--auto-approve`, `-i`/`--interactive`, `--debug` | Performs a 3-way merge across old template baseline, new template release, and customized local files. |
| `agents-cli infra single-project` | `--project TEXT`, `--apply` | Runs `terraform init` + `terraform plan` by default for single-project dev environments; mutates GCP only with `--apply`. |
| `agents-cli infra cicd` | `--dev-project`, `--staging-project`, `--prod-project`, `--cicd-project`, `--region`, `--repository-name`, `--repository-owner`, `--host-connection-name`, `--github-pat`, `--github-app-installation-id`, `--local-state`, `--cicd-runner [google_cloud_build\|github_actions]`, `--create`, `--apply`, `-i`/`--interactive`, `--debug` | Provisions multi-environment CI/CD pipelines and keyless WIF/Cloud Build federation; defaults to safe `terraform plan` preview unless `--apply` is passed. |

#### How 3-Way `agents-cli scaffold upgrade` Protects Local Edits

When a newer release of `google-agents-cli` ships hardened Docker base images, updated Terraform provider constraints, or revised GitHub Actions runner versions, running `agents-cli scaffold upgrade . --dry-run` compares three snapshots for every template-managed file:

1. **Ancestor (Old Template):** The exact file emitted when the project was originally scaffolded (tracked via template metadata in `agents-cli-manifest.yaml`).
2. **Upstream (New Template):** The newly rendered file from the upgraded CLI version.
3. **Local (Working Tree):** Your repository's current file including custom environment variables, BigQuery dataset flags, or organization-specific security labels.

Files unchanged locally fast-forward cleanly; files customized locally without overlapping upstream hunks auto-merge; and genuine overlapping hunks surface standard diff conflict markers rather than silently clobbering `app/agent.py` or `tests/eval/`.

### 4.2 Terraform L1 Billing Override & Regional Bootstrap Resolution

In Enterprise and Argolis Google Cloud environments, user ADC credentials require an explicit billing/quota project header on every API call. Both providers in `workshops/google-adk-agentcli/infra/main.tf` enforce this via L1:

```hcl
provider "google" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}

provider "google-beta" {
  project               = var.project_id
  region                = var.region
  user_project_override = true
  billing_project       = var.project_id
}
```

Equally important, `workshops/google-adk-agentcli/infra/bootstrap.py` resolves regional Terraform targets in strict priority order (`GOOGLE_CLOUD_REGION` -> `ADK_LAB_REGION` -> `"us-central1"`) rather than reading `GOOGLE_CLOUD_LOCATION=global`, preventing invalid `region = "global"` errors when provisioning Artifact Registry, Cloud Run, or VPC subnets.

### 4.3 Shared Base Module + `agentcli` Root Resource Inventory

| Layer | Enabled APIs & Provisioned Resources | Keyless IAM Roles & Guardrails |
| :--- | :--- | :--- |
| **`google-adk-shared/infra/modules/base`** | `serviceusage`, `cloudresourcemanager`, `iam`, `aiplatform`, `bigquery`, `bigquerystorage`, `storage`, `artifactregistry`, `logging`, `monitoring`, `cloudtrace`; GCS bucket (`UBLA=true`, `PAP=enforced`, `7-day` object lifecycle); expiring `adk_workshop` & `agent_analytics` BQ datasets; Artifact Registry repo; keyless `adk-agentcli-rt` SA | `roles/aiplatform.user`, `roles/bigquery.jobUser`, `roles/bigquery.dataViewer`, `roles/logging.logWriter`, `roles/monitoring.metricWriter`, `roles/cloudtrace.agent`, `roles/artifactregistry.reader`; `workshop = "google-adk"` labels |
| **`agentcli` Root (`infra/main.tf`)** | `cloudbuild.googleapis.com`, `run.googleapis.com`, `iap.googleapis.com`, `agentregistry.googleapis.com`, `iamcredentials.googleapis.com`, `sts.googleapis.com` (+ optional `compute`, `container` if `enable_gke_autopilot = true`; + optional `billingbudgets` if `enable_budget_alert = true`) | Adds `roles/artifactregistry.writer`, `roles/cloudbuild.builds.builder`, `roles/run.developer` to `adk-agentcli-rt`; zero downloadable JSON keys |
| **Opt-in WIF (`enable_wif_cicd = true`)** | `google_iam_workload_identity_pool` (`adk-agentcli-cicd-pool`), `google_iam_workload_identity_pool_provider` (`github-oidc`), `google_service_account_iam_member` (`roles/iam.workloadIdentityUser`) | Strict CEL `attribute_condition = "assertion.repository == '${var.github_repository}'"` + principalSet bound to `attribute.repository/${var.github_repository}` |

#### Org-Policy Storage & Dataset Expiration Invariants (`modules/base`)

Every bucket and BigQuery dataset created by `modules/base` encodes hard enterprise safety defaults directly in HCL so no manual post-apply console hardening is ever needed:

```hcl
resource "google_storage_bucket" "workshop" {
  name                        = "${var.project_id}-adk-${var.workshop_short_name}"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = var.force_destroy_storage
  labels                      = local.common_labels

  lifecycle_rule {
    action    { type = "Delete" }
    condition { age  = 7 }
  }
}
```

Both `adk_workshop` and `agent_analytics` datasets carry `default_table_expiration_ms = 604800000` (7 days) alongside `workshop = "google-adk"` resource labels so FinOps queries attribute storage cleanly and forgotten tables self-expire.

## 5. Google Cloud Reference Architecture & Dataflow

The diagrams below illustrate the promotion flow from prototype `reference_app/` through Org-Policy Terraform and keyless WIF OIDC authentication in a two-stage PR pipeline.

```mermaid
flowchart TD
    subgraph LOCAL["Prototype Promotion (Developer Workstation)"]
        REF["reference_app/ Prototype<br/>app/agent.py + tests/eval/"]
        ENH["agents-cli scaffold enhance --dry-run<br/>(or --from-adk-project / scaffold upgrade)"]
        FILES["Production Overlays<br/>Dockerfile + deployment/terraform/ + CI YAML"]
    end

    subgraph TF["Terraform Foundation (infra/main.tf)"]
        PROV["google & google-beta Providers<br/>user_project_override=true + billing_project"]
        BASE["modules/base<br/>UBLA+PAP GCS (7d), Expiring BQ, AR, adk-agentcli-rt SA"]
        WIF["WIF Pool (adk-agentcli-cicd-pool)<br/>github-oidc + CEL assertion.repository"]
    end

    subgraph PIPELINE["Two-Stage CI/CD (GitHub Actions / Cloud Build)"]
        S1["Stage 1: Every Push ($0.00 Offline)<br/>agents-cli lint + pytest --offline + terraform validate"]
        S2["Stage 2: Staging Merge Gate (Keyless 1h OIDC)<br/>Build Container -> eval run --fail-under"]
        REL["Production Promotion<br/>Immutable Digest + Manual Approval"]
    end

    REF --> ENH --> FILES --> S1
    PROV --> BASE --> WIF
    S1 -->|"Offline checks green"| S2
    WIF -->|"1-hour SA token"| S2
    S2 -->|"All --fail-under thresholds met"| REL
```

```mermaid
sequenceDiagram
    participant Dev as Engineer
    participant GH as GitHub Actions Runner
    participant STS as Google Cloud STS
    participant IAM as IAM Credentials API
    participant GCP as Artifact Registry & Vertex AI Eval

    Dev->>GH: Push PR commit to feature branch
    GH->>GH: Stage 1 ($0.00): agents-cli lint, pytest --offline, terraform validate
    alt PR Ready for Review / Merge
        GH->>STS: Submit OIDC JWT (issuer=token.actions.githubusercontent.com)
        STS->>STS: Verify signature & CEL assertion.repository == owner/repo
        STS-->>GH: Short-lived federated token
        GH->>IAM: generateAccessToken for adk-agentcli-rt SA (lifetime 3600s)
        IAM-->>GH: Impersonated OAuth2 token (zero JSON keys)
        GH->>GCP: Push image to Artifact Registry & run agents-cli eval run --fail-under
        GCP-->>GH: Exit 0 (all thresholds met) -> PR eligible to merge
    end
```

## 6. Annotated Production Walkthrough

Module 03 delivers two focused hands-on lessons (`l03_1` and `l03_2`) validated via `terraform validate`, `infra/bootstrap.py --dry-run`, and isolated temp copies of `reference_app/`.

### 6.1 Lesson `l03_1` — Non-Destructive `scaffold enhance`, 3-Way `upgrade` & Terraform Validate

Always preview enhancement overlays before writing files to disk, then validate the Terraform foundation without mutating cloud state:

```bash
# 1. Preview production overlays in-place without touching app/agent.py
agents-cli scaffold enhance . --dry-run \
  -d agent_runtime \
  --cicd-runner github_actions \
  --bq-analytics \
  --region us-central1

# 2. Or adopt an existing hand-built ADK project into agents-cli 1.15.0
agents-cli scaffold enhance . --from-adk-project --dry-run

# 3. Preview a 3-way merge when upgrading to a newer template release
agents-cli scaffold upgrade . --dry-run

# 4. Validate workshop Terraform root and bootstrap plan offline ($0.00)
terraform -chdir=workshops/google-adk-agentcli/infra validate
python3 workshops/google-adk-agentcli/infra/bootstrap.py --dry-run
```

Notice the difference between `--prefer-new` and `--force` during `scaffold enhance`:
- `--dry-run`: Prints the exact file overlay diff with zero filesystem mutations (always run first).
- `--prefer-new`: Adopts updated template files while skipping untouched user Python modules.
- `--force`: Overwrites existing template-managed files unconditionally (reserve for clean scratch environments only).

### 6.2 Lesson `l03_2` — Keyless WIF Provisioning & Two-Stage GitHub Actions Workflow

Inspect the keyless WIF pool, OIDC provider, and SA impersonation binding in `workshops/google-adk-agentcli/infra/main.tf`:

```hcl
resource "google_iam_workload_identity_pool" "cicd" {
  count                     = var.enable_wif_cicd ? 1 : 0
  project                   = var.project_id
  workload_identity_pool_id = var.wif_pool_id
  display_name              = "ADK AgentCLI CI/CD Pool"
  depends_on                = [module.base]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  count                              = var.enable_wif_cicd ? 1 : 0
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.cicd[0].workload_identity_pool_id
  workload_identity_pool_provider_id = var.wif_provider_id
  attribute_condition                = "assertion.repository == '${var.github_repository}'"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "wif_impersonation" {
  count              = var.enable_wif_cicd ? 1 : 0
  service_account_id = module.base.runtime_service_account_name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.cicd[0].name}/attribute.repository/${var.github_repository}"
}
```

Pair that Terraform binding with a two-stage GitHub Actions workflow (`id-token: write`, zero static secrets):

```yaml
permissions:
  contents: read
  id-token: write

jobs:
  stage1-offline:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: agents-cli lint && uv run pytest tests -q
      - run: terraform -chdir=workshops/google-adk-agentcli/infra validate

  stage2-staging-gate:
    needs: stage1-offline
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: ${{ vars.WIF_PROVIDER }}
          service_account: ${{ vars.RUNTIME_SA_EMAIL }}
      - run: >-
          agents-cli eval run
          --dataset tests/eval/datasets/thelook_eval.json
          --config tests/eval/eval_config.yaml
          --qps 10.0
          --fail-under MULTI_TURN_TASK_SUCCESS=0.85
          --fail-under SAFETY=0.95
```

Or generate a multi-environment CI/CD plan directly via `agents-cli infra cicd` (plan-only by default):

```bash
agents-cli infra cicd \
  --staging-project my-staging-project \
  --prod-project my-prod-project \
  --cicd-project my-cicd-project \
  --region us-central1 \
  --cicd-runner github_actions \
  --repository-owner my-org \
  --repository-name thelook-analyst
```

Teams running natively inside Google Cloud Build instead of GitHub Actions swap `--cicd-runner google_cloud_build` and attach a dedicated regional Cloud Build service account (`adk-agentcli-rt`) with private worker pools when VPC-SC perimeters restrict public egress. Both runner topologies enforce the exact same two-stage offline-then-staging release contract.

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Symptom / Error Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- |
| `terraform plan` fails with `403 Your application is authenticating by using local Application Default Credentials` | Missing L1 `user_project_override = true` and `billing_project = var.project_id` on `google` / `google-beta` providers | Add both attributes to both provider blocks in `infra/main.tf` and verify ADC quota project |
| `infra/bootstrap.py` passes `region = "global"` to Terraform and fails validation | Bootstrap read `GOOGLE_CLOUD_LOCATION=global` instead of regional compute variable | Resolve Terraform region from `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` (default `us-central1`) |
| `Error: iam.disableServiceAccountKeyCreation` during CI setup | Pipeline attempts to generate a downloadable SA JSON key | Switch to keyless WIF (`enable_wif_cicd = true` + `google-github-actions/auth@v2` + `id-token: write`) |
| External fork or unrelated GitHub repo can impersonate the staging SA | `google_iam_workload_identity_pool_provider` omits CEL `attribute_condition` | Enforce `attribute_condition = "assertion.repository == '${var.github_repository}'"` and scope `principalSet://` to `attribute.repository/...` |
| `agents-cli scaffold enhance` overwrites custom `Dockerfile` tweaks unexpectedly | Passed `--force` or `--prefer-new` without running `--dry-run` first | Always preview with `--dry-run`, commit clean Git state first, and use 3-way `scaffold upgrade` for ongoing template updates |
| `google-github-actions/auth@v2` returns `Error: Unable to get ACTIONS_ID_TOKEN_REQUEST_URL` | Workflow YAML omits `permissions: id-token: write` | Add `id-token: write` alongside `contents: read` at the job or workflow scope |
| GCS bucket creation fails under Org Policy `storage.uniformBucketLevelAccess` or PAP | Raw bucket resource omits UBLA or `public_access_prevention = "enforced"` | Provision exclusively through `workshops/google-adk-shared/infra/modules/base` |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Decision Axis | Keyless WIF + Two-Stage Gate | Cloud Build Native Triggers | Static SA Key + Every-Push Eval |
| :--- | :--- | :--- | :--- |
| **Org-Policy Compliance** | Full (`disableServiceAccountKeyCreation` clean) | Full (uses Cloud Build SA / worker pool) | Fails enterprise Org Policies |
| **Credential Exposure TTL** | `1` hour OIDC token scoped to repo | Managed Google IAM binding | Indefinite (`8,760+` hours) |
| **Weekly CI Eval Spend (25 PRs)** | `\$7.28/wk` (`80.0%` savings) | `\$7.28/wk` (with two-stage config) | `\$36.38/wk` (wasted on WIP pushes) |
| **Multi-cloud / GitHub ergonomics** | Native GitHub Actions PR checks & annotations | Requires GitHub App host connection | High rotation & secret-sprawl burden |

### Mandatory Security & Cost Guardrails for Module 03

- **Keep Heavy Terraform Toggles Off by Default:** `enable_wif_cicd`, `enable_gke_autopilot`, and `enable_budget_alert` all default to `false` in `infra/variables.tf` so baseline workshop validation incurs zero accidental cluster or pool sprawl.
- **Enforce `--dry-run` and `terraform plan` Before Apply:** Never automate unreviewed `terraform apply --auto-approve` in production; require a human-reviewed plan artifact on infrastructure PRs.
- **Least-Privilege Runtime SA (`adk-agentcli-rt`):** Never grant `roles/owner` or `roles/editor` to CI/CD service accounts. Scope `adk-agentcli-rt` strictly to the 7 base roles plus `artifactregistry.writer`, `cloudbuild.builds.builder`, and `run.developer`.
- **Clean State & Teardown:** Keep `terraform.tfvars` and `.terraform/` git-ignored, use `force_destroy_storage = true` in ephemeral workshop sandboxes, and verify `python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run` reports `0` orphaned entries.

### 8.1 Pre-Merge Infrastructure Verification Checklist

Before approving any infrastructure pull request under `workshops/google-adk-agentcli/infra/` or `deployment/terraform/`, confirm all six checks pass locally and in Stage 1 CI:

| # | Check | Command / Inspection Target | Expected Result |
| :-: | :--- | :--- | :--- |
| 1 | **Provider Billing Override (L1)** | Inspect `provider "google"` & `provider "google-beta"` in `infra/main.tf` | Both set `user_project_override = true` and `billing_project = var.project_id` |
| 2 | **Regional Bootstrap Resolution** | `python3 workshops/google-adk-agentcli/infra/bootstrap.py --dry-run` | Resolves `us-central1` from `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` (never `global`) |
| 3 | **HCL Syntax & Module Wiring** | `terraform -chdir=workshops/google-adk-agentcli/infra validate` | `Success! The configuration is valid.` with zero cloud calls |
| 4 | **WIF CEL Guardrail** | Inspect `google_iam_workload_identity_pool_provider.github` | `attribute_condition` pins exact `assertion.repository == '<owner/repo>'` |
| 5 | **Org-Policy Storage Defaults** | Inspect `workshops/google-adk-shared/infra/modules/base/main.tf` | `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, 7-day TTL |
| 6 | **Zero Secret Material** | `git status -u` | Zero `.env`, `terraform.tfvars`, `*.tfstate`, or downloadable SA JSON keys tracked |

### 8.2 Key Terraform Outputs Consumed by CI & Lessons (`infra/outputs.tf`)

| Output Name | Consumed By | Purpose |
| :--- | :--- | :--- |
| `runtime_service_account_email` | GitHub Actions WIF (`service_account`), `agents-cli deploy` | Least-privilege keyless SA (`adk-agentcli-rt@<project>.iam.gserviceaccount.com`) |
| `artifact_registry_repository` | Cloud Build, `agents-cli deploy -d cloud_run` / `-d gke` | Regional Docker image registry (`us-central1-docker.pkg.dev/...`) |
| `workshop_bucket_name` | `BigQueryLoggerConfig(gcs_bucket_name=...)`, `eval submit --dest` | UBLA + PAP + 7-day auto-expiring artifact and payload-offload bucket |
| `analytics_dataset_id` | `BigQueryAgentAnalyticsPlugin`, `console/` | `agent_analytics` BigQuery dataset hosting 17-column `agent_events` |
| `wif_provider_resource_name` | GitHub Actions `google-github-actions/auth@v2` (when `enable_wif_cicd=true`) | Full OIDC provider resource path for short-lived 1-hour federation |
| `gke_cluster_name` | `agents-cli deploy -d gke --dry-run` (when `enable_gke_autopilot=true`) | Regional GKE Autopilot cluster identifier inside custom PGA VPC |

Inspecting outputs with `terraform -chdir=workshops/google-adk-agentcli/infra output` eliminates hardcoded resource strings in GitHub Actions variables and prevents cross-environment copy-paste mistakes between dev, staging, and production projects.

#### Remote Terraform State vs. `--local-state`

For team-managed staging and production projects, store Terraform state inside a dedicated versioned GCS bucket configured with Uniform Bucket-Level Access and Public Access Prevention (`backend "gcs"`) so concurrent CI runs acquire object-level state locks automatically:

```hcl
terraform {
  backend "gcs" {
    bucket = "my-org-adk-tfstate-prod"
    prefix = "google-adk-agentcli/prod"
  }
}
```

Reserve `agents-cli infra cicd --local-state` strictly for single-engineer workshop sandboxes where ephemeral teardown runs immediately after the lab.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Question 1 — Calculating Two-Stage CI Savings for a Scaling Organization
An organization grows to `60` PRs/week with an average of `4` pushes per PR and expands its Vertex AI eval suite to `\$0.50` per full run. Compare weekly spend under every-push live evaluation vs. two-stage PR gating.

<details>
<summary>Worked Solution</summary>

- **Every-push live evaluation:** `60 × 4 × \$0.50 = \$120.00 / week` (`\$6,240 / year`).
- **Two-stage PR gating:** Stage 1 (`agents-cli lint`, `pytest --offline`, `terraform validate`) costs `\$0.00` on all `240` pushes; Stage 2 runs once per PR (`60 × \$0.50 = \$30.00 / week`, or `\$1,560 / year`).
- **Savings:** `(1 - 1/4) × 100 = 75.0%` savings (`\$90.00 / week`, `\$4,680 / year`).

</details>

### Question 2 — Why Are Both `attribute_condition` AND `principalSet://.../attribute.repository/...` Needed in WIF?
A junior engineer configures `google_iam_workload_identity_pool_provider` with `issuer_uri = "https://token.actions.githubusercontent.com"` and grants `roles/iam.workloadIdentityUser` to `principalSet://.../attribute.repository/my-org/thelook`, but leaves `attribute_condition` blank. Why is setting `attribute_condition` still a critical defense-in-depth guardrail?

<details>
<summary>Worked Solution</summary>

Without `attribute_condition`, **any** repository on public GitHub can successfully exchange its OIDC JWT at Google Cloud STS for a federated token inside your Workload Identity Pool — even if IAM blocks impersonation of one specific service account. Adding `attribute_condition = "assertion.repository == 'my-org/thelook'"` rejects unauthorized tokens at the STS trust boundary before IAM policy evaluation even begins, protecting every future service account attached to that pool.

</details>

### Question 3 — Promoting an Existing Hand-Built ADK Repo Without Losing Code
A team built an ADK `2.15.0` agent manually in Stage 3 (`google-adk-advanced`) and wants to adopt `agents-cli==1.15.0` for `eval run --fail-under` and `deploy` without regenerating or overwriting their existing Python files. Which exact `1.15.0` flag solves this?

<details>
<summary>Worked Solution</summary>

Run `agents-cli scaffold enhance . --from-adk-project` (previewing with `--dry-run` first). In `agents-cli==1.15.0`, `--from-adk-project` writes a minimal `agents-cli-manifest.yaml` referencing your existing ADK project layout without rendering or overwriting template source files.

</details>

### Question 4 — Diagnosing Terraform L1 & Regional Bootstrap Errors
Your CI job sets `GOOGLE_CLOUD_LOCATION=global` for Gemini 3.8 Flash and runs `terraform plan` against an Argolis project. Name the two exact Terraform / bootstrap fixes required so regional resources validate and apply cleanly.

<details>
<summary>Worked Solution</summary>

1. Add `user_project_override = true` and `billing_project = var.project_id` to **both** `provider "google"` and `provider "google-beta"` in `infra/main.tf` so ADC quota/billing attribution succeeds.
2. Ensure `infra/bootstrap.py` reads `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` (defaulting to `us-central1`) for Terraform `var.region` rather than reading `GOOGLE_CLOUD_LOCATION=global`.

</details>

### Official Documentation & Companion Links

- [Workload Identity Federation Overview](https://docs.cloud.google.com/iam/docs/workload-identity-federation)
- [WIF with Deployment Pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)
- [WIF Security Best Practices](https://docs.cloud.google.com/iam/docs/best-practices-for-using-workload-identity-federation)
- [ADK Agents CLI Getting Started](https://adk.dev/get-started/agents-cli/)
- [ADK Deploy Agent Runtime with Agents CLI](https://adk.dev/deploy/agent-runtime/agents-cli/)
- **Go Deeper:** [`learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) · [`learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb`](../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
