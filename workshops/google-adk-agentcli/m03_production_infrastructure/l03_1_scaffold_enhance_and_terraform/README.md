# Lesson l03_1: `scaffold enhance`, Container Hygiene & Single-Project Terraform

> **Estimated time:** 40–50 minutes | **Level:** Advanced | **Measured cost:** \$0.00 offline / dry-run, < \$0.01 live plan | **Google Cloud services:** Artifact Registry, Cloud Storage, BigQuery, IAM, Terraform

## Why This Matters

Moving an agent from local prototype to production breaks most teams in three predictable places: running `agents-cli scaffold enhance` from the wrong working directory (overwriting files outside the target app), baking local `.env` files or broken non-ASGI entrypoints into a `Dockerfile`, or provisioning storage buckets and service accounts that violate enterprise Org Policies (missing Uniform Bucket-Level Access, missing Public Access Prevention, or creating static JSON keys).

`agents-cli==1.15.0` addresses prototype promotion with `scaffold enhance . --dry-run` (plus `--from-adk-project` for existing ADK repos), 3-way template updates via `scaffold upgrade --dry-run`, and plan-by-default single-project Terraform via `agents-cli infra single-project`.

> [!WARNING]
> **`agents-cli scaffold enhance` always mutates `os.getcwd()`.** Always `cd` into your target project directory (or pass `cwd=temp_project_dir` and `HOME=temp_home` in automation) before running `agents-cli scaffold enhance . --dry-run`. Never run it from the repository root.

## Learning Objectives

After completing this lesson, you will be able to:

1. Preview prototype upgrades safely using `agents-cli scaffold enhance . --dry-run`, `--from-adk-project`, and `agents-cli scaffold upgrade --dry-run` inside an isolated working directory.
2. Audit `Dockerfile` and `.dockerignore` to guarantee ASGI `app.fast_api_app:app`, `/health` probing, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and zero local secret inclusion.
3. Verify single-project Terraform (`deployment/terraform/single-project/`) for `user_project_override = true`, `billing_project`, keyless service accounts, UBLA + PAP storage with 7-day lifecycle expiration, and tracked `vars/env.tfvars.example`.
4. Preview the workshop's shared infrastructure bootstrap cleanly via `infra/bootstrap.py --dry-run` with zero cloud calls.

## Intuition First

Container context bloat and accidental secret leakage happen when `.dockerignore` is omitted. Excluding `.venv/`, `.adk/`, `tests/`, and `.env` cuts image build context size by over 95% and keeps credentials completely outside Docker build layers:

```python
unfiltered_mb = 420.0   # .venv (380 MB) + tests/artifacts (38 MB) + app (2 MB)
filtered_mb = 2.0       # pyproject.toml + README.md + app/
reduction_pct = 100.0 * (unfiltered_mb - filtered_mb) / unfiltered_mb  # 99.52%
```

Pairing `.dockerignore` with plan-by-default Terraform (`agents-cli infra single-project`, applying only when `--apply` is passed) ensures every infrastructure change is inspectable before cloud resources are created. See [LLMOps Lifecycle](../../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb).

## Architecture

```mermaid
flowchart TB
    TMP["Temp Copy of reference_app/<br/>cwd = project_dir, HOME = temp_home"] --> ENH["agents-cli scaffold enhance . --dry-run<br/>& scaffold upgrade --dry-run"]
    TMP --> HYG["Container Hygiene Auditor<br/>app.fast_api_app:app + /health + .dockerignore"]
    TMP --> TF["Single-Project Terraform Audit<br/>Keyless SA + UBLA/PAP + billing_project"]
    BOOT["infra/bootstrap.py --dry-run"] --> PLAN["Zero-Cloud Plan JSON<br/>us-central1 defaults"]
```

## What Changed

From Module 02 (evaluated prototype) to Module 03 (`l03_1`), `reference_app/` adds production container packaging and single-project Terraform templates:

```diff
--- m02_evaluated_prototype
+++ workshops/google-adk-agentcli/reference_app
@@ -0,0 +1,6 @@
+Dockerfile                                    # ASGI app.fast_api_app:app, /health, no secret copy
+.dockerignore                                 # Excludes .env, .venv/, .adk/, tests/, deployment/
+app/fast_api_app.py                           # get_fast_api_app(..., bind_host=None) + GET /health
+deployment/terraform/single-project/*.tf      # user_project_override, keyless SA, UBLA+PAP GCS
+deployment/terraform/single-project/vars/env.tfvars.example
```

## Code Walkthrough

`demo.py` validates both container hygiene and single-project Terraform invariants before invoking `agents-cli scaffold upgrade --dry-run` (with `cwd=workspace.project_dir`) and `infra/bootstrap.py --dry-run`:

```python
def audit_container_hygiene(dockerfile_text: str, dockerignore_text: str) -> list[str]:
    ...

def build_scaffold_enhance_command(
    *,
    deployment_target: str = "agent_runtime",
    cicd_runner: str = "github_actions",
    region: str = "us-central1",
    dry_run: bool = True,
) -> list[str]:
    ...

def audit_single_project_terraform(tf_dir: Path) -> list[str]:
    ...
```

Inside `reference_app/app/fast_api_app.py`, the ASGI wrapper passes `bind_host=None` for clean `TestClient` execution and exposes `GET /health`:

```python
@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "thelook-analyst",
        "agent": "app",
    }
```

## Run It

```bash
# Live default (preflight + scaffold upgrade dry-run + container/Terraform audit + bootstrap dry-run)
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/demo.py

# Deterministic offline CI run
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/demo.py --offline

# Preview workshop infra bootstrap plan directly (zero cloud calls)
uv run --directory workshops/google-adk-agentcli python infra/bootstrap.py --dry-run

# Local interactive playground on 127.0.0.1:8080
cd workshops/google-adk-agentcli/reference_app && uv run --directory .. agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents

# Verify reference solution offline
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/solution.py --offline
```

## Break-It

Stage 5 (`run_break_it`) mutates a temporary copy of `Dockerfile` to replace `app.fast_api_app:app` with non-ASGI `agent:root_agent` and strips `.env` from `.dockerignore`, proving `audit_container_hygiene()` catches both defects immediately:

```text
=== Stage 5 — Break-It (l03_1_scaffold_enhance_and_terraform) ===
[offline] Break-It verified: container hygiene gate caught 2 defect(s): Dockerfile must launch ASGI app 'app.fast_api_app:app' (never non-ASGI agent object).; .dockerignore is missing required exclusion '.env'.
```

## Cost and Cleanup

- **Run cost:** \$0.00 offline and dry-run (`scaffold upgrade --dry-run`, `infra single-project` plan mode, and `infra/bootstrap.py --dry-run` make zero billable cloud mutations). Any live runs keep `RunConfig(max_llm_calls=12)` and BigQuery `maximum_bytes_billed=50_000_000`.
- **Workspace cleanup:** `demo.py` operates strictly on `tempfile.mkdtemp()` copies and cleans them up in `finally:`.
- **Cloud cleanup:** Confirm zero active ledger entries:

```bash
uv run --directory workshops/google-adk-agentcli python infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement:

1. `audit_container_hygiene(dockerfile_text: str, dockerignore_text: str) -> list[str]` — enforce `app.fast_api_app:app`, `/health`, zero secret copy, and `.dockerignore` exclusions (`.env`, `.venv/`, `.adk/`).
2. `build_scaffold_enhance_command(*, deployment_target="agent_runtime", cicd_runner="github_actions", region="us-central1", dry_run=True) -> list[str]` — emit canonical `agents-cli scaffold enhance .` flags.
3. `audit_single_project_terraform(tf_dir: Path) -> list[str]` — verify keyless SA, UBLA+PAP storage, `user_project_override = true`, `billing_project`, and `vars/env.tfvars.example`.

Verify with:

```bash
uv run --directory workshops/google-adk-agentcli python m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l02_3: Prompt & Skill Optimization with GEPA](../../m02_quality_flywheel/l02_3_optimize_with_gepa/README.md) and [Module 03 Overview](../README.md)
- **Next lesson:** [Lesson l03_2: Keyless CI/CD with Workload Identity Federation](../l03_2_cicd_with_workload_identity_federation/README.md)
- **Companion hubs:** [Lecture 03](../../lectures/03_production_infrastructure_terraform_and_wif_cicd.md) · [Architecture 03](../../architectures/03_scaffold_enhance_terraform_and_wif_cicd_topology.md) · [Cheatsheet 03](../../cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md)

## Official Documentation

- [ADK Deployment Overview](https://adk.dev/deploy/)
- [Deploy to Agent Runtime with Agents CLI](https://adk.dev/deploy/agent-runtime/agents-cli/)
- [Deploy to Agent Runtime](https://adk.dev/deploy/agent-runtime/deploy/)

## Go Deeper

- [LLMOps Lifecycle](../../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb)
- [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- **See Also:** [ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
