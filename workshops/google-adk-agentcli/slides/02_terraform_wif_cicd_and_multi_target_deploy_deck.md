---
marp: true
theme: default
paginate: true
---

# Google ADK Agents CLI — Deck 02
## Production Infrastructure, Keyless WIF CI/CD & Multi-Target Deployment

- **Track:** Stage 4 — **TheLook Analyst** Production Lifecycle (`bigquery-public-data.thelook_ecommerce`)
- **Modules Covered:** M03 (`l03_1`–`l03_2`) & M04 (`l04_1`–`l04_3`)
- **Pinned Toolchain:** Python `3.12` · `google-adk==2.15.0` · `google-agents-cli==1.15.0` · Terraform `>= 1.5`
- **Author:** Eri Santos (`Apache-2.0`)

---

## The Prototype-to-Production Gap

- Most agent prototypes stall before production for three engineering reasons:
  1. **Destructive promotion:** Bolting on Dockerfiles, Terraform, and CI workflows overwrites custom `agent.py` code.
  2. **Blocked credentials:** Static service account JSON keys fail Google Cloud Org Policy `iam.disableServiceAccountKeyCreation`.
  3. **Target lock-in:** Hardcoding one compute runtime prevents moving between Agent Runtime, Cloud Run, and GKE Autopilot.
- **Stage 4 Remedy:** Non-destructive `scaffold enhance` / 3-way `scaffold upgrade`, keyless WIF OIDC, and manifest-driven `agents-cli deploy`.

---

## `scaffold enhance` & 3-Way `scaffold upgrade` (`1.15.0`)

- Preview every added infrastructure artifact before touching disk:

```bash
agents-cli scaffold enhance . --dry-run \
  -d agent_runtime --cicd-runner github_actions --bq-analytics
```

- **Key `agents-cli==1.15.0` Capabilities:**
  - `--from-adk-project`: stamps a minimal `agents-cli-manifest.yaml` onto an existing standalone ADK project without regenerating templates.
  - Preserves custom `app/agent.py` and `tests/eval/` unless `--force` is passed.
  - `agents-cli scaffold upgrade . --dry-run` performs a **3-way merge** (old template, new template, local edits) to pull upstream security fixes safely.

---

## Org-Policy Terraform Foundation (`infra/main.tf` + `modules/base`)

- **Terraform L1 Billing Override:** Both `provider "google"` and `provider "google-beta"` set `user_project_override = true` and `billing_project = var.project_id`, while `infra/bootstrap.py` reads `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` (never `GOOGLE_CLOUD_LOCATION=global`).
- **Base Module (`google-adk-shared/infra/modules/base/`):**
  - 11 core APIs, UBLA + PAP enforced GCS bucket (`7-day` lifecycle), expiring `adk_workshop` & `agent_analytics` BQ datasets, Artifact Registry, keyless `adk-agentcli-rt` SA.
- **AgentCLI Root Extras:** `cloudbuild`, `run`, `iap`, `agentregistry`, `iamcredentials`, `sts` APIs + `artifactregistry.writer`, `cloudbuild.builds.builder`, `run.developer`.
- **Safe Toggles (all `false` by default):** `enable_wif_cicd`, `enable_gke_autopilot`, `enable_budget_alert`.

---

## Keyless Workload Identity Federation (`agents-cli infra cicd`)

- `agents-cli infra single-project` and `agents-cli infra cicd` run `terraform plan` by default and require `--apply` to mutate cloud state.
- **Keyless OIDC Exchange Flow:**
  1. GitHub Actions requests an OIDC JWT (`permissions: id-token: write`).
  2. Google Cloud STS validates the JWT against `google_iam_workload_identity_pool_provider` (`github-oidc`).
  3. CEL **`attribute_condition = "assertion.repository == '<owner/repo>'"`** blocks forked or external repos.
  4. IAM Credentials issues a **1-hour impersonated token** for `adk-agentcli-rt` — **zero static JSON keys**.

---

## Two-Stage PR Gating: `80.0%` CI Evaluation Spend Reduction

- **Stage 1 (Every Commit Push — `\$0.00` Offline):**
  - `agents-cli lint` + `pytest --offline` + `terraform validate`.
  - Catches syntax, schema, static guard, and HCL regressions in seconds.
- **Stage 2 (PR Merge Gate — Staging Live Eval):**
  - Authenticates via WIF OIDC and runs `agents-cli eval run --qps 10 --fail-under MULTI_TURN_TASK_SUCCESS=0.85`.
- **Worked Math (`25` PRs/week × `5` pushes/PR × `\$0.291`/eval run):**
  - Live eval on every push: `125 × \$0.291 = \$36.38/week`.
  - Two-stage PR gating: `25 × \$0.291 = \$7.28/week` -> **`80.0%` spend reduction**.

---

## Unified `agents-cli deploy` (`1.15.0`) & 3-Target Decision Matrix

- Reads `deployment_target` from `agents-cli-manifest.yaml` or accepts `-d [agent_runtime|cloud_run|gke]` (never positional target names!).
- **`1.15.0` Governance & Ops Flags:** `--key` (Cloud KMS CMEK), `--agent-gateway-ingress`, `--agent-gateway-egress`, `--ingress`, `--agent-identity`/`--no-agent-identity`, `--update-labels`, `--timeout [1..3600]`, `--skip-preflight`, `--no-wait`, `--status`.

| Dimension | Agent Runtime | Cloud Run | GKE Autopilot + Gateway |
| :--- | :--- | :--- | :--- |
| **Managed Sessions** | Native (`VertexAiSessionService`) | Cloud SQL / Firestore | Externalized |
| **Idle Compute Cost** | **`\$0.00`** (active turns only) | `\$0` (`--min-instances 0`) | 2-replica HA baseline |
| **Event Triggers** | API callers | Native Pub/Sub OIDC push | K8s / Gateway ingress |
| **Best Fit** | Enterprise copilots | Custom ASGI, IAP, webhooks | Private VPC + MCP L7 mesh |

---

## Target 1: Vertex AI Agent Runtime (`l04_1`)

- Exposes `:streamQuery`, binds `VertexAiSessionService` and `VertexAiMemoryBankService`, and supports creation-time `--agent-identity` and Cloud KMS `--key`.
- Deployed `reference_app/` binds `Gemini(model=..., client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})` so `us-central1` engines invoke GA Gemini 3.x/4 cleanly on `global`.
- **Worked Monthly Infrastructure Math (`100,000` turns, `2.5s` active/turn = `69.44` hr, `1 vCPU`, `4 GiB RAM`):**
  - Compute (`69.44 × \$0.085`): `\$5.90` + Memory (`69.44 × 4 × \$0.009`): `\$2.50`.
  - Storage (`1.5 GiB × \$0.30`): `\$0.45` + Session Ops: `\$0.014` = **`\$8.87/month`** (idle unbilled).

---

## Target 2: Cloud Run, IAP, Pub/Sub OIDC & Container Hardening (`l04_2`)

- Absorbs legacy `deploy_00_fastapi_server` into a hardened ASGI FastAPI container (`get_fast_api_app`):
  - **Secrets:** Keep `.env` in `.dockerignore`; never copy `.env` into images; mount secrets via `--secrets`.
  - **Health Check:** Expose `GET /health` (never reserved Cloud Run health endpoints).
  - **Human Auth:** Enable `--iap` + `roles/run.invoker` for zero-trust access.
  - **Event Triggers:** Configure Google-signed Pub/Sub OIDC push delivery to `/apps/{app}/trigger/pubsub` using `--trigger_oidc_audience`.
- Scale-to-zero (`--min-instances 0`, `1.15.0` default) saves idle spend in dev; set `--min-instances 1` (`~\$42/mo`) for latency-sensitive prod.

---

## Target 3: GKE Autopilot & Preview GKE Agent Gateway CRDs (`l04_3`)

- Org-Policy GKE Autopilot runs on custom VPC `adk-agentcli-vpc` with Private Google Access and Workload Identity (`~\$80–\$110/mo` 2-replica HA baseline).
- **Preview GKE Agent Gateway (`networking.gke.io/v1`):**
  1. **`GCPAgentGateway`:** Promotes a `gateway.networking.k8s.io/v1` `Gateway` into an agent-aware proxy.
  2. **`GCPAuthzPolicy`:** Enforces L7 caller identity and MCP `tools/list` & `tools/call` RBAC (egress supports up to **4** unordered custom authz policies).
  3. **`GCPExtensionBinding`:** Streams traffic (`ext_proc`, `FULL_DUPLEX_STREAMED`) through regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`; ingress allows max **1** `CONTENT_AUTHZ` policy: Model Armor **XOR** Semantic Governance).

---

## Break-It Forensics & R5 Safe Validation Defaults

- **Common Break-It Traps Diagnosed in M03–M04:**
  - Missing `user_project_override = true` causing Terraform quota errors in Argolis/Enterprise projects.
  - Missing CEL `attribute_condition` on WIF pool exposing SA impersonation to any GitHub repo.
  - Baking `.env` into Docker images or probing reserved Cloud Run health paths instead of `/health`.
  - Attaching both Model Armor and Semantic Governance to the same ingress GKE Agent Gateway.
- **Mandatory R5 Safe Defaults:**
  - `l04_1` (Agent Runtime) and `l04_2` (Cloud Run) run in `--live-gcp` smoke with automatic `adk_lab.teardown`.
  - **`l04_3` (GKE Autopilot) stays OFF live smoke** (`enable_gke_autopilot = false`) — validated via `terraform validate` and Preview CRD dry-runs.

---

## Hands-On Lab Map (`l03_1`–`l04_3`) & Key Takeaways

- **M03 Labs:** `l03_1_scaffold_enhance_and_terraform` -> `l03_2_cicd_with_workload_identity_federation`
- **M04 Labs:** `l04_1_deploy_to_agent_runtime` -> `l04_2_deploy_to_cloud_run_with_triggers` -> `l04_3_deploy_to_gke`
- **Three Takeaways for Deck 02:**
  1. Promote prototypes in-place with `scaffold enhance --dry-run` / `--from-adk-project` and sync updates via 3-way `scaffold upgrade`.
  2. Eliminate static JSON keys with WIF OIDC (`assertion.repository`) and cut CI eval spend `80.0%` via two-stage PR gating.
  3. Deploy one `reference_app/` across Agent Runtime (`\$8.87/mo`), hardened Cloud Run (IAP + Pub/Sub OIDC), and GKE Autopilot + Preview Agent Gateway CRDs.

<!-- License: Apache-2.0 | Copyright 2026 Eri Santos -->
