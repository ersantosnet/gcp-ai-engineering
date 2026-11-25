# Lesson l03_2: Keyless CI/CD with Workload Identity Federation (WIF)

> **Estimated time:** 40–50 minutes | **Level:** Advanced | **Measured cost:** \$0.00 offline / Terraform plan, < \$0.01 live IAM federation | **Google Cloud services:** IAM Workload Identity Federation, Security Token Service (STS), Cloud Build / GitHub Actions OIDC, Agent Runtime

## Why This Matters

Enterprise Google Cloud organizations enforce `constraints/iam.disableServiceAccountKeyCreation` so long-lived JSON keys can never be exported, committed to Git, or stolen from CI runners. Instead of storing `credentials_json` secrets, `agents-cli==1.15.0` `infra cicd` provisions **keyless Workload Identity Federation (WIF)**: GitHub Actions mints a short-lived OIDC JWT (`id-token: write`), Google STS verifies the repository-scoped `attribute_condition`, and IAM issues temporary credentials for `cicd_runner_sa` across staging and production projects.

Combined with 3-stage GitHub Actions gating (`pr_checks.yaml` -> `staging.yaml` with `agents-cli eval run --fail-under` -> `deploy-to-prod.yaml` with manual `environment: production` approval), every promotion is auditable, keyless, and quality-gated.

## Learning Objectives

After completing this lesson, you will be able to:

1. Construct plan-by-default multi-environment CI/CD provisioning commands using `agents-cli==1.15.0` `infra cicd --staging-project ... --prod-project ... --cicd-runner github_actions`.
2. Audit Terraform WIF configurations (`wif.tf` and workshop `infra/main.tf`) for `google_iam_workload_identity_pool`, GitHub OIDC `issuer_uri`, repository-scoped `attribute_condition`, `roles/iam.workloadIdentityUser` bound to `principalSet://...`, and zero static `google_service_account_key` resources.
3. Verify GitHub Actions workflows for `permissions: id-token: write`, `google-github-actions/auth@v2`, `workload_identity_provider`, explicit `--deployment-target` flags, and manual `environment: production` gating.
4. Detect and block cross-repository token impersonation (missing `attribute_condition`) and static key regressions (`credentials_json`) in automated security audits.

## Intuition First

Short-lived OIDC tokens shrink credential blast radius dramatically compared to static 10-year service account keys:

```python
static_key_lifetime_hours = 10 * 365 * 24   # 87,600 hours
oidc_token_lifetime_hours = 1.0             # 1 hour (default STS exchange)
exposure_reduction_x = static_key_lifetime_hours / oidc_token_lifetime_hours  # 87,600x smaller window
```

Even more importantly, scoping `attribute_condition = "assertion.repository == 'org/repo'"` ensures no other GitHub repository can exchange a GitHub OIDC token against your WIF pool. Review [Threat Model for LLM Apps](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb) for supply-chain and CI identity threats.

## Architecture

```mermaid
sequenceDiagram
    participant GH as GitHub Actions (id-token: write)
    participant STS as Google Cloud STS + WIF Pool
    participant IAM as IAM Credentials API
    participant GCP as Staging / Prod Projects
    GH->>STS: Present OIDC JWT (issuer=token.actions.githubusercontent.com)
    STS->>STS: Evaluate attribute_condition (assertion.repository == org/repo)
    STS-->>GH: Federated token
    GH->>IAM: Impersonate cicd_runner_sa (roles/iam.workloadIdentityUser)
    IAM-->>GH: Short-lived OAuth2 access token (zero JSON keys)
    GH->>GCP: agents-cli deploy --deployment-target agent_runtime + eval run --fail-under
```

## What Changed

Completing Module 03, `reference_app/` adds multi-environment WIF Terraform and the three keyless GitHub Actions workflows:

```diff
--- l03_1_single_project_tf
+++ workshops/google-adk-agentcli/reference_app
@@ -0,0 +1,5 @@
+deployment/terraform/cicd/wif.tf            # GitHub OIDC pool + repo attribute_condition
+deployment/terraform/cicd/vars/env.tfvars.example
+.github/workflows/pr_checks.yaml            # Offline ruff + pytest smoke (zero static keys)
+.github/workflows/staging.yaml              # WIF auth + deploy + eval run --fail-under
+.github/workflows/deploy-to-prod.yaml       # WIF auth + manual `environment: production` gate
```

## Code Walkthrough

`demo.py` audits both `reference_app/deployment/terraform/cicd/wif.tf` and the workshop root `infra/main.tf` alongside all three GitHub Actions workflows:

```python
def audit_wif_terraform(wif_tf_text: str) -> list[str]:
    ...

def audit_github_workflow_wif(workflow_yaml: dict[str, Any], *, require_prod_env: bool = False) -> list[str]:
    ...

def build_infra_cicd_command(
    staging_project: str,
    prod_project: str,
    *,
    cicd_runner: str = "github_actions",
    region: str = "us-central1",
    apply: bool = False,
) -> list[str]:
    ...
```

And `reference_app/.github/workflows/staging.yaml` authenticates keylessly via `google-github-actions/auth@v2` before deploying and running `agents-cli eval run --fail-under`:

```yaml
permissions:
  contents: read
  id-token: write
```

## Run It

```bash
# Live default (preflight + WIF Terraform & 3-workflow audit)
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation/demo.py

# Deterministic offline CI run
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation/demo.py --offline

# Inspect agents-cli 1.15.0 infra cicd options
uv run --directory workshops/google-adk-agentcli agents-cli infra cicd --help

# Local interactive playground on 127.0.0.1:8080
cd workshops/google-adk-agentcli/reference_app && uv run --directory .. agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents

# Verify reference solution offline
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation/solution.py --offline
```

## Break-It

Stage 5 (`run_break_it`) strips `attribute_condition` from a temporary copy of `wif.tf` and injects a static `credentials_json` secret into `pr_checks.yaml`, verifying that both security auditors fail immediately:

```text
=== Stage 5 — Break-It (l03_2_cicd_with_workload_identity_federation) ===
[offline] Break-It verified: caught unguarded WIF pool (Missing repo-scoped 'attribute_condition' restricting assertion.repository.) and static key leak (Prohibited static 'credentials_json' detected; use keyless workload_identity_provider.).
```

## Cost and Cleanup

- **Run cost:** \$0.00 offline and plan-only (`agents-cli infra cicd` previews Terraform changes without mutating resources unless `--apply` is passed; workshop `infra/main.tf` keeps `enable_wif_cicd = false` by default). Live demos remain capped by `RunConfig(max_llm_calls=12)` and BigQuery `maximum_bytes_billed=50_000_000`.
- **Workspace cleanup:** `demo.py` runs strictly on a temporary copy of `reference_app/` and deletes it in `finally:`.
- **Cloud cleanup:** Confirm zero active ledger entries:

```bash
uv run --directory workshops/google-adk-agentcli python infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement:

1. `audit_wif_terraform(wif_tf_text: str) -> list[str]` — check WIF pool, GitHub OIDC issuer, repo-scoped `attribute_condition`, `roles/iam.workloadIdentityUser` `principalSet://` binding, and zero `google_service_account_key`.
2. `audit_github_workflow_wif(workflow_yaml: dict[str, Any]) -> list[str]` — enforce `id-token: write`, `google-github-actions/auth@v2`, `workload_identity_provider`, explicit `--deployment-target`, and zero `credentials_json`.
3. `build_infra_cicd_command(staging_project, prod_project, *, cicd_runner="github_actions", region="us-central1", apply=False) -> list[str]` — emit plan-by-default `agents-cli infra cicd` flags.

Verify with:

```bash
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l03_1: `scaffold enhance`, Container Hygiene & Single-Project Terraform](../l03_1_scaffold_enhance_and_terraform/README.md)
- **Next lesson:** [Module 04: Multi-Target Deployment](../../m04_deployment_targets/README.md) -> [Lesson l04_1: Deploy to Agent Runtime](../../m04_deployment_targets/l04_1_deploy_to_agent_runtime/README.md)
- **Companion hubs:** [Lecture 03](../../lectures/03_production_infrastructure_terraform_and_wif_cicd.md) · [Architecture 03](../../architectures/03_scaffold_enhance_terraform_and_wif_cicd_topology.md) · [Cheatsheet 03](../../cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md)

## Official Documentation

- [IAM Workload Identity Federation](https://docs.cloud.google.com/iam/docs/workload-identity-federation)
- [Best Practices for Workload Identity Federation](https://docs.cloud.google.com/iam/docs/best-practices-for-using-workload-identity-federation)
- [Workload Identity Federation with Deployment Pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)

## Go Deeper

- [Threat Model for LLM Apps](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb)
- [LLMOps Lifecycle](../../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb)
- **See Also:** [ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
