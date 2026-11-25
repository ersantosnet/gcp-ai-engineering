# Cheatsheet 03 — Terraform, Keyless WIF CI/CD & Multi-Target Deployment Matrix

- **Verified Against:** `workshops/google-adk-agentcli/infra/{main,variables}.tf`, `google-agents-cli==1.15.0`, `google-adk==2.15.0`
- **Modules Covered:** `m03_production_infrastructure` & `m04_deployment_targets` (`l03_1`–`l04_3`)
- **Companion Navigation:** [Cheatsheets Index](./README.md) | [Lecture 03](../lectures/03_production_infrastructure_terraform_and_wif_cicd.md) | [Lecture 04](../lectures/04_deployment_targets_runtime_cloud_run_and_gke_gateway.md) | [Arch 03](../architectures/03_scaffold_enhance_terraform_and_wif_cicd_topology.md) | [Arch 04](../architectures/04_multi_target_deployment_and_gke_agent_gateway_topology.md)

## 1. Workshop Terraform Variables & L1 Billing Override (`infra/main.tf`)

Both `provider "google"` and `provider "google-beta"` set `user_project_override = true` and `billing_project = var.project_id`, while `infra/bootstrap.py` resolves regional resources from `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` (never `GOOGLE_CLOUD_LOCATION=global`).

| Variable (`infra/variables.tf`) | Default | Effect When Enabled / Set |
| :--- | :--- | :--- |
| `project_id` | *(required)* | Target GCP project (`[a-z][a-z0-9-]{4,28}[a-z0-9]`) |
| `region` | `"us-central1"` | Primary region for Agent Runtime, Cloud Run, Cloud Build, AR, and optional GKE |
| `bq_location` | `"US"` | Multi-region location for expiring `adk_workshop` & `agent_analytics` datasets |
| `manage_shared_datasets` | `true` | Creates/manages `adk_workshop` and `agent_analytics` via `modules/base` |
| `enable_wif_cicd` | `false` | Provisions `adk-agentcli-cicd-pool`, `github-oidc` provider, and `roles/iam.workloadIdentityUser` |
| `github_repository` | `"owner/repo"` | Locks WIF CEL `attribute_condition = "assertion.repository == '<owner/repo>'"` |
| `enable_gke_autopilot` | `false` | Provisions `adk-agentcli-vpc` (Private Google Access) + `adk-agentcli-autopilot` (OFF per R5) |
| `enable_budget_alert` | `false` | Provisions Cloud Billing budget (`budget_amount_usd = 25`, 50%/80%/100% alerts) |
| `force_destroy_storage` | `true` | Allows clean teardown of ephemeral workshop GCS buckets and BQ tables |

```bash
# Preview infrastructure plan with zero cloud calls
python3 workshops/google-adk-agentcli/infra/bootstrap.py --dry-run
terraform -chdir=workshops/google-adk-agentcli/infra validate

# Provision base + agentcli APIs and keyless adk-agentcli-rt SA
uv run --directory workshops/google-adk-agentcli python infra/bootstrap.py --apply
```

## 2. Keyless GitHub Actions WIF Workflow Recipe (Zero SA JSON Keys)

```yaml
name: stage4-agentcli-ci
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
  id-token: write

jobs:
  stage1-offline-gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: agents-cli lint
      - run: uv run --directory workshops/google-adk-agentcli pytest tests -q
      - run: terraform -chdir=workshops/google-adk-agentcli/infra validate

  stage2-staging-eval:
    needs: stage1-offline-gate
    if: github.event.pull_request.draft == false
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/adk-agentcli-cicd-pool/providers/github-oidc
          service_account: adk-agentcli-rt@my-project-id.iam.gserviceaccount.com
      - run: >-
          agents-cli eval run
          --dataset tests/eval/datasets/thelook_eval.json
          --config tests/eval/eval_config.yaml
          --qps 10.0
          --fail-under MULTI_TURN_TASK_SUCCESS=0.85
          --fail-under SAFETY=0.95
```

## 3. 12-Dimension Deployment Target Comparison Matrix

| Dimension | Vertex AI Agent Runtime | Cloud Run | GKE Autopilot + Preview Agent Gateway |
| :--- | :--- | :--- | :--- |
| **`agents-cli deploy` target** | `-d agent_runtime` | `-d cloud_run` | `-d gke --cluster-name adk-agentcli-autopilot` |
| **Underlying `adk` CLI** | `adk deploy agent_engine --otel_to_cloud` | `adk deploy cloud_run --otel_to_cloud` | `adk deploy gke --otel_to_cloud` |
| **Managed sessions** | Native `VertexAiSessionService` + Memory Bank | Cloud SQL (`--session_service_uri`) or Firestore | Externalized Cloud SQL / Firestore / Agent Runtime |
| **Scaling model** | Serverless active-turn scaling (idle unbilled) | Scale-to-zero (`--min-instances 0`) or warm (`>= 1`) | Horizontal Pod Autoscaler + Autopilot node scaling |
| **Monthly cost @ `100k` turns** | `\$8.87/mo` (`2.5s` active, `1 vCPU`, `4 GiB`) | `~\$20/mo` (scale-to-zero) / `~\$42/mo` (warm) | `~\$80–\$110/mo` (2-replica HA baseline) |
| **Caller identity** | `--agent-identity` (set on creation) | `--iap`, IAM `roles/run.invoker`, `--cloud-run-identity-default agent_identity` | Workload Identity + `GCPAuthzPolicy` L7 RBAC |
| **Event triggers** | API / scheduled callers | Native Pub/Sub OIDC push `/apps/{app}/trigger/pubsub` | Pub/Sub consumer pods / Gateway API |
| **CMEK & private egress** | `--key`, `--network-attachment`, `--dns-peering-domain` | Direct VPC egress + `--ingress internal` | Native Custom VPC + Private Google Access |
| **Inline guardrails** | `--agent-gateway-ingress` / `--agent-gateway-egress` | App-level `ModelArmorPlugin` / Cloud DLP | `GCPExtensionBinding` -> Model Armor `ext_proc` (Preview) |
| **Protocol endpoints** | `:streamQuery` + ADK / A2A | FastAPI ASGI (`get_fast_api_app`) + A2A card | Kubernetes `Gateway` + A2A / MCP L7 routing |
| **Async deploy monitoring** | `--no-wait` + `--status` + `--list` | `--no-wait` + `--status` + `--timeout` | `kubectl rollout status` / rollback revision |
| **R5 Workshop Smoke** | **Live (`l04_1`)** | **Live (`l04_2`)** | **Terraform + CRD dry-run only (`l04_3`)** |

## 4. Cloud Run Container Security & Trigger Hardening Checklist

- **Never Bake Secrets into Images:** Keep `.env` inside `.dockerignore` and never copy `.env` in any `Dockerfile`; inject secrets strictly via `agents-cli deploy -d cloud_run --secrets KEY=SECRET_NAME:latest`.
- **Safe Health Probe Path:** Expose `GET /health` in FastAPI ASGI apps (`get_fast_api_app`) and Dockerfiles — never use reserved Cloud Run health paths.
- **Explicit Global Model Binding:** Set `GOOGLE_CLOUD_REGION=us-central1` for Cloud Run while keeping `GEMINI_MODEL_LOCATION=global` inside `Gemini(model=..., client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})`.
- **Zero-Trust Human & Event Ingress:** Use `--iap` for authenticated human UI access, `--ingress internal-and-cloud-load-balancing` for private APIs, `roles/run.invoker` for service callers, and `--trigger_sources pubsub --trigger_oidc_audience https://<service-url>` for Google-signed Pub/Sub push delivery to `/apps/{app}/trigger/pubsub`.

## 5. Preview GKE Agent Gateway CRD Reference (`networking.gke.io/v1`)

| CRD Kind | Limits & Cardinality | Purpose |
| :--- | :--- | :--- |
| **`GCPAgentGateway`** | 1 binding per `gateway.networking.k8s.io/v1` `Gateway` | Upgrades standard GKE Gateway into an Agent Gateway |
| **`GCPAuthzPolicy`** | Egress: up to **4** custom authz policies (evaluated in **unordered** sequence) | Enforces L7 caller identity and fine-grained MCP `tools/list` & `tools/call` RBAC |
| **`GCPExtensionBinding`** | Ingress: max **1** `CONTENT_AUTHZ` policy (Model Armor **XOR** Semantic Governance) | Streams traffic (`ext_proc`, `FULL_DUPLEX_STREAMED`) through `modelarmor.us-central1.rep.googleapis.com` |

```yaml
apiVersion: networking.gke.io/v1
kind: GCPAuthzPolicy
metadata:
  name: thelook-mcp-tool-rbac
spec:
  targetRef:
    group: networking.gke.io
    kind: GCPAgentGateway
    name: thelook-agent-gateway
  rules:
    - mcp:
        methods: ["tools/list", "tools/call"]
        allowedTools: ["query_thelook_kpis", "list_thelook_categories"]
```

## 6. Copy-Pasteable Multi-Target `agents-cli deploy` Commands (`1.15.0`)

```bash
# Target 1: Vertex AI Agent Runtime (active-compute billing, Agent Identity, optional CMEK)
agents-cli deploy -d agent_runtime --region us-central1 \
  --agent-identity --update-labels workshop=google-adk,target=runtime --no-wait
agents-cli deploy --status

# Target 2: Cloud Run (IAP human auth, Secret Manager, private ingress, safe /health probe)
agents-cli deploy -d cloud_run --region us-central1 \
  --iap --min-instances 0 --max-instances 10 --timeout 300 \
  --secrets THELOOK_POLICY_TOKEN=thelook-policy-token:latest \
  --update-labels workshop=google-adk,target=cloud_run

# Target 3: GKE Autopilot (validated via --dry-run per R5 safe workshop defaults)
agents-cli deploy -d gke --region us-central1 \
  --cluster-name adk-agentcli-autopilot --dry-run
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
