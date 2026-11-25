# Lecture 04 — Deployment Targets: Vertex AI Agent Runtime, Cloud Run & Preview GKE Agent Gateway

- **Module Alignment:** `m04_deployment_targets`
- **Lessons Covered:** `l04_1_deploy_to_agent_runtime`, `l04_2_deploy_to_cloud_run_with_triggers`, `l04_3_deploy_to_gke`
- **Google Cloud Services:** Vertex AI Agent Runtime (`us-central1`), Cloud Run, Identity-Aware Proxy (IAP), Cloud SQL, Pub/Sub OIDC Push, Secret Manager, Cloud KMS (CMEK), GKE Autopilot & Preview GKE Agent Gateway (`networking.gke.io/v1`), regional Model Armor (`ext_proc`)
- **Toolchain Baseline:** Python `3.12` + `uv` + `google-adk==2.15.0` + `google-agents-cli==1.15.0`
- **Companion Navigation:** [Workshop README](../README.md) | [Lectures Index](./README.md) | [Architecture 04](../architectures/04_multi_target_deployment_and_gke_agent_gateway_topology.md) | [Cheatsheet 03](../cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md) | [Slide Deck 02](../slides/02_terraform_wif_cicd_and_multi_target_deploy_deck.md)

## 1. Engineering Problem & Production Stakes

Deploying an AI agent to Google Cloud is rarely a one-size-fits-all choice. Even within a single organization running **TheLook Analyst**, three real-world deployment patterns coexist: interactive analyst copilots that benefit from fully managed serverless sessions, event-driven pipeline responders triggered by Pub/Sub alerts or fronted by Identity-Aware Proxy (IAP), and regulated enterprise workloads running inside private Kubernetes meshes that require L7 MCP tool authorization and inline prompt screening. Three severe production failures emerge when teams pick or misconfigure deployment targets.

### Failure Mode 1 — Compute Economics Mismatch & Idle Billing Surprise

LLM agent traffic is bursty and I/O-bound: during a 2.5-second turn, the runtime spends most of its wall-clock window waiting for Vertex AI token generation and BigQuery query results, while sitting completely idle between executive conversations. Provisioning a fixed multi-replica Kubernetes cluster for a `100,000`-turn/month internal copilot wastes `10x` the infrastructure budget compared with active-compute serverless runtimes. Conversely, deploying a latency-sensitive public webhook on scale-to-zero Cloud Run without warm instances introduces cold-start spikes during executive briefings.

### Failure Mode 2 — Container Secret Leaks, Reserved Health Paths & Regional Model Mismatch

Hardening an ADK FastAPI container for Cloud Run (absorbing legacy `deploy_00_fastapi_server` into `l04_2`) exposes three subtle operational traps that break real deployments:

1. **Baking secrets into container layers:** Failing to exclude `.env` in `.dockerignore` or copying local env files into a Docker image permanently embeds credentials inside Artifact Registry layers instead of mounting them dynamically from Secret Manager (`--secrets`).
2. **Probing reserved Cloud Run endpoints:** Cloud Run reserves internal system routes; container readiness and liveness probes must target an application-owned `/health` endpoint rather than reserved platform paths.
3. **Regional compute calling GA Gemini models:** Agent Runtime, Cloud Run, and GKE Autopilot run in `us-central1`, while GA Gemini 3.x/4 models resolve on `global`. If `reference_app/` omits explicit `Gemini(client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})`, deployments succeed but every live inference request returns `404 Model not found`.

### Failure Mode 3 — Unbounded MCP Egress & Gateway Policy Collisions on GKE

Platform teams deploying agents into GKE Autopilot often rely solely on L3/L4 NetworkPolicies, which cannot distinguish an authorized read-only MCP `tools/call` (`query_thelook_kpis`) from a dangerous mutating tool or prompt-injection payload. Adopting the **Preview GKE Agent Gateway** (`networking.gke.io/v1`) solves L7 inspection, yet teams frequently violate its cardinality limits by attaching two `CONTENT_AUTHZ` policies (both Model Armor and Semantic Governance) to the same ingress gateway or assuming deterministic ordering across egress policies.

Module 04 teaches how a single `reference_app/` deploys cleanly across **all three targets** via `agents-cli deploy` (`agents-cli==1.15.0`) while respecting container security, OIDC triggers, and GKE Agent Gateway invariants.

## 2. Core Mental Model & First Principles

Think of `agents-cli deploy` as a **manifest-driven deployment control plane** sitting above three interchangeable Google Cloud execution substrates:

```text
One Canonical reference_app/ + agents-cli-manifest.yaml
   ├── Target 1: Vertex AI Agent Runtime  -> Managed :streamQuery, VertexAiSessionService, CMEK --key, idle compute $0
   ├── Target 2: Cloud Run (FastAPI ASGI) -> Container control, --iap, Cloud SQL sessions, Pub/Sub OIDC push triggers
   └── Target 3: GKE Autopilot + Gateway  -> Custom VPC/PGA, Workload Identity, Preview GCPAgentGateway / Authz / ExtBinding
```

### Four First-Principles Multi-Target Invariants

1. **Never Pass Positional Target Subcommands:** `agents-cli deploy` reads `deployment_target` from `agents-cli-manifest.yaml` unless explicitly overridden with `-d` / `--deployment-target [agent_runtime|cloud_run|gke]`. Keeping deployment dispatch flag-driven ensures identical CI scripts promote the same application artifact across environments without branching CLI grammars.
2. **Decouple Compute Region from Model Location:** Compute containers and Reasoning Engines live regionally (`GOOGLE_CLOUD_REGION=us-central1`) near BigQuery `US` tables, Cloud SQL instances, and regional Model Armor endpoints (`modelarmor.us-central1.rep.googleapis.com`). GA Gemini inference routes explicitly to `GEMINI_MODEL_LOCATION=global`.
3. **Identity-First Zero Trust on Every Target:**
   - **Agent Runtime (`l04_1`):** Provision creation-time `--agent-identity` (which cannot be added retroactively to an existing Reasoning Engine) and optional Cloud KMS CMEK (`--key`, create-only) plus `--agent-gateway-ingress` / `--agent-gateway-egress`.
   - **Cloud Run (`l04_2`):** Protect interactive users with `--iap` (`roles/run.invoker`), protect asynchronous webhooks with Google-signed Pub/Sub OIDC push tokens (`--trigger_oidc_audience`), and set `--ingress internal-and-cloud-load-balancing` for private back-office services.
   - **GKE Autopilot (`l04_3`):** Bind Kubernetes ServiceAccounts to `adk-agentcli-rt` via Workload Identity inside custom Private Google Access VPC `adk-agentcli-vpc`, and enforce L7 MCP RBAC plus inline Model Armor via Preview `networking.gke.io/v1` CRDs.
4. **R5 Safe Validation Boundaries:** Automated workshop smoke tests deploy `reference_app/` live to **Agent Runtime (`l04_1`)** and **Cloud Run (`l04_2`)** (registering ledger entries for zero-orphan teardown), whereas **GKE Autopilot (`l04_3`)** stays off live smoke (`enable_gke_autopilot = false`) and validates deterministically through `terraform validate` and Kubernetes CRD schema dry-runs.

## 3. Intuition & One Worked Quantitative Example

Comparing deployment targets rigorously requires separating **model token spend** (identical across all three targets for the same `gemini-3.8-flash` traffic) from **hosting infrastructure cost** (which differs dramatically by active vs. idle billing models).

### Operational Cost Equations

For $N_{\text{turns}}$ monthly turns averaging $t_{\text{active}}$ seconds of active execution per turn on $v$ vCPUs and $m$ GiB RAM with $S$ GiB of persisted Sessions/Memory Bank storage:

$$H_{\text{active}} = \frac{N_{\text{turns}} \cdot t_{\text{active}}}{3600}$$

$$\text{Cost}_{\text{AgentRuntime}} = H_{\text{active}} \cdot (v \cdot r_{\text{cpu}} + m \cdot r_{\text{mem}}) + S \cdot r_{\text{storage}} + \text{Cost}_{\text{ops}}$$

### Concise Python Verification (`pricing.json` Grounded)

```python
turns, active_s = 100_000, 2.5
active_hr = (turns * active_s) / 3600.0
compute = active_hr * 1.0 * 0.085      # $0.085 / vCPU-hr (idle unbilled)
memory = active_hr * 4.0 * 0.009       # $0.009 / GiB-hr (idle unbilled)
storage = 1.5 * 0.30                   # $0.30 / GiB-month Sessions + Memory Bank
ops = (turns / 3_000_000 + turns / 1_000_000) * 0.085 + 0.003
print(f"Active={active_hr:.2f}h | Compute=\${compute:.2f} | Mem=\${memory:.2f} | Stor=\${storage:.2f} | Total=\${compute+memory+storage+ops:.2f}/mo")
```

### Worked Numerical Calculation (`100,000` Monthly TheLook Turns)

Using verified `adk_lab/pricing.json` (`2026-11-24`) rates for `100,000` turns/month averaging `2.5s` active execution per turn (`1 vCPU`, `4 GiB RAM`, `1.5 GiB` session/memory storage):

1. **Vertex AI Agent Runtime (Idle Time Unbilled):**
   - Active compute hours: `100,000 × 2.5 / 3,600 = 69.44` active hours/month.
   - Compute: `69.44 hr × 1 vCPU × \$0.085/vCPU-hr = \$5.90`.
   - Memory: `69.44 hr × 4 GiB × \$0.009/GiB-hr = \$2.50`.
   - Sessions & Memory Bank storage: `1.5 GiB × \$0.30/GiB-mo = \$0.45`.
   - Session read/write & gateway ops metering (`3M` reads / `1M` writes per vCPU-hr): `~\$0.014`.
   - **Total Agent Runtime hosting cost:** **`\$8.87 / month`** (excluding Gemini token spend).
2. **Cloud Run (`us-central1`):**
   - **Scale-to-zero (`--min-instances 0`, `1.15.0` default) + micro Cloud SQL session store:** `~\$20 / month` (low idle compute, occasional 1–2s container cold starts).
   - **Warm baseline (`--min-instances 1`, 730 idle instance-hours/mo):** `~\$42 / month` (eliminates cold starts for executive dashboards).
3. **GKE Autopilot (2-Replica HA Baseline + Preview Agent Gateway):**
   - Two always-on HA Autopilot pods + regional Gateway load balancing: **`~\$80–\$110 / month`** baseline before scaling out past `250k` turns/month.
   - **Preview GKE Agent Gateway Latency Tax:** Adding `GCPAuthzPolicy` (MCP RBAC) and `GCPExtensionBinding` (regional Model Armor `ext_proc`) adds roughly `+55 ms` p50 (`890 -> 945 ms`) and `+150 ms` p95 (`1,580 -> 1,730 ms`) — a modest latency budget in exchange for centralized zero-trust L7 governance.

![Module 04 Multi-Target Monthly Infrastructure Cost and Preview GKE Agent Gateway Latency](../assets/04_deployment_targets_cost_latency_and_scaling_profile.png)

For deeper first-principles scaling economics across Google Cloud serving runtimes, see [`learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb`](../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) and [`demos/adk-langchain-a2a/README.md`](../../../demos/adk-langchain-a2a/README.md).

## 4. ADK `2.15.0` & Agents CLI `1.15.0` Internals

Every `agents-cli deploy` option, Cloud Run trigger contract, and Kubernetes CRD below was verified against `google-agents-cli==1.15.0` and `google-adk==2.15.0`.

### 4.1 Complete `agents-cli==1.15.0` `deploy` Flag Reference

| Category | Verified `agents-cli==1.15.0` Flags | Operational Contract |
| :--- | :--- | :--- |
| **Target & Metadata** | `-d`/`--deployment-target [agent_runtime\|cloud_run\|gke]`, `--project`, `--region`, `--service-name` (not GKE), `--cluster-name` (GKE), `--framework`, `--image`, `--build-args` | Overrides `agents-cli-manifest.yaml` when specified; writes `deployment_metadata.json` for downstream `publish gemini` |
| **Identity & Encryption** | `--agent-identity` / `--no-agent-identity`, `--service-account`, **`--key`** (Cloud KMS CMEK for Agent Runtime, create-only!), `--iap`, **`--ingress [all\|internal\|internal-and-cloud-load-balancing]`** | Enables creation-time Agent Identity, customer-managed encryption keys, and private/IAP ingress boundaries |
| **Gateway & Private Network** | **`--agent-gateway-ingress`**, **`--agent-gateway-egress`**, `--network-attachment`, `--dns-peering-domain` (use `'my-internal.corp.example.com.'`), `--dns-peering-project`, `--dns-peering-network` | Attaches Agent Runtime to Vertex AI Agent Gateway and private PSC network attachments |
| **Config & Label Mutation** | `--secrets` / `--update-secrets` / `--remove-secrets` / `--clear-secrets`; `--env-vars` / `--update-env-vars` / `--remove-env-vars` / `--clear-env-vars`; **`--labels` / `--update-labels` / `--remove-labels` / `--clear-labels`** | Granular non-destructive updates for Secret Manager mounts, env vars, and FinOps billing labels |
| **Scaling & Lifecycle** | `--port`, `--memory` (`4Gi`), `--cpu` (`1`), **`--min-instances` (`0`)**, `--max-instances` (`10`), `--concurrency` (`8`), **`--timeout [1<=x<=3600]`**, `-n`/`--dry-run`, **`--skip-preflight`**, `--update-only`, `--list`, `--no-wait`, `--status`, `-i`/`--interactive`, `--no-confirm-project` | Async deploy monitoring via `--no-wait` + `--status`; scale-to-zero `--min-instances 0` default protects dev budgets |

### 4.2 Target 1 — Vertex AI Agent Runtime (`:streamQuery` & Underlying `adk deploy agent_engine`)

When `deployment_target: agent_runtime`, `agents-cli deploy` packages `reference_app/`, uploads the wheel/bundle, and provisions a Vertex AI Reasoning Engine in `us-central1` exposing `:streamQuery` (with managed `VertexAiSessionService` and optional `VertexAiMemoryBankService`). Under the hood, core `adk deploy agent_engine` enables OpenTelemetry Cloud Trace via `--otel_to_cloud` (never the legacy underscore trace flag!), `--service_account`, and `--extra_packages`. Remember two hard creation-time constraints: both `--agent-identity` (`identity_type=AGENT_IDENTITY`) and `--key` (Cloud KMS CMEK) **must be set when creating the engine** — neither can be retrofitted onto an existing engine in place.

### 4.3 Target 2 — Cloud Run Hardened ASGI, IAP & Pub/Sub OIDC Push (`l04_2`)

Absorbing legacy `workshops/google-adk-advanced/deploy_00_fastapi_server/`, `l04_2` runs ADK inside an ASGI FastAPI server created by `google.adk.cli.fast_api.get_fast_api_app(..., otel_to_cloud=True)`:

- **Container & Health Endpoint:** Expose a custom `GET /health` endpoint returning `{"status": "ok"}` (never reserved Cloud Run health paths), bind `$PORT` inside the container, exclude `.env` in `.dockerignore`, and mount runtime secrets exclusively via `--secrets`.
- **Sessions:** Attach Cloud SQL (`--session_service_uri`) or Firestore for durable multi-instance session state so scale-out replicas share conversation history cleanly.
- **Zero-Trust Human & Event Ingress:**
  - Interactive users authenticate through Identity-Aware Proxy (`--iap`) backed by `roles/run.invoker`.
  - Event-driven analytics alerts arrive via Google-signed Pub/Sub OIDC push subscriptions targeting `/apps/{app}/trigger/pubsub`, configured with `--trigger_sources pubsub --trigger_oidc_audience https://<service-url>` so unauthenticated HTTP callers are rejected before touching the agent loop.

### 4.4 Target 3 — GKE Autopilot & Preview GKE Agent Gateway CRDs (`networking.gke.io/v1`)

In `workshops/google-adk-agentcli/infra/main.tf`, setting `enable_gke_autopilot = true` (off by default per R5) provisions an Org-Policy-compliant VPC (`adk-agentcli-vpc`), Private Google Access subnet (`10.40.0.0/20`) with secondary pod (`10.41.0.0/16`) and service (`10.42.0.0/20`) CIDR ranges, and regional GKE Autopilot cluster `adk-agentcli-autopilot`.

On top of Kubernetes Gateway API (`gateway.networking.k8s.io/v1`), the **Preview GKE Agent Gateway** introduces three CRDs in API group **`networking.gke.io/v1`**:

1. **`GCPAgentGateway`:** Targets a standard Kubernetes `Gateway` (`targetRef`) and upgrades its data plane to inspect agent protocols (A2A, MCP, ADK streaming).
2. **`GCPAuthzPolicy`:** Enforces L7 identity authorization and fine-grained MCP tool RBAC (`tools/list`, specific `tools/call` allowlists). On **egress** gateways, up to **4** custom authorization policies may be attached, and they are evaluated in **no guaranteed order** — write each egress policy to be order-independent.
3. **`GCPExtensionBinding`:** Connects `GCPAgentGateway` to external content-inspection extensions such as regional Model Armor (`producerExtension: "modelarmor.us-central1.rep.googleapis.com"`) using Envoy `ext_proc` with `processingMode: FULL_DUPLEX_STREAMED`. On **ingress** gateways, at most **1** `CONTENT_AUTHZ` policy is allowed — meaning **Model Armor and Semantic Governance cannot share the same ingress gateway** (choose one on ingress, and place complementary checks on egress or inside `ModelArmorPlugin`).

## 5. Google Cloud Reference Architecture & Dataflow

The diagrams below contrast the unified `agents-cli deploy` control plane across all three hosting targets and trace an inbound MCP/HTTPS request traversing the Preview GKE Agent Gateway before reaching a GKE Autopilot pod.

```mermaid
flowchart TD
    CMD["agents-cli deploy (1.15.0)<br/>Reads agents-cli-manifest.yaml or -d target<br/>--update-labels --secrets --no-wait --status"]

    subgraph RT["Target 1: Vertex AI Agent Runtime (us-central1)"]
        RT_ENG["Reasoning Engine (:streamQuery)<br/>--agent-identity & --key (CMEK)"]
        RT_MEM["VertexAiSessionService + Memory Bank<br/>Idle Compute $0 | Storage $0.30/GiB-mo"]
        RT_GW["--agent-gateway-ingress / --agent-gateway-egress"]
    end

    subgraph CR["Target 2: Cloud Run (us-central1)"]
        CR_AUTH["IAP (--iap) & Pub/Sub OIDC Push<br/>/apps/thelook/trigger/pubsub"]
        CR_SVC["Hardened FastAPI ASGI Container<br/>GET /health | zero .env in image"]
        CR_DB["Cloud SQL Sessions + Secret Manager"]
    end

    subgraph GKE["Target 3: GKE Autopilot + Preview Agent Gateway"]
        GKE_GW["Gateway + GCPAgentGateway<br/>(networking.gke.io/v1, Preview)"]
        GKE_POL["GCPAuthzPolicy (MCP RBAC, <=4 egress)<br/>GCPExtensionBinding (Model Armor, max 1 ingress)"]
        GKE_POD["GKE Autopilot Pod (Custom VPC + PGA)<br/>Workload Identity -> adk-agentcli-rt"]
    end

    GLB["Vertex AI Global (gemini-3.8-flash)<br/>+ BigQuery (thelook_ecommerce)"]

    CMD --> RT_ENG
    CMD --> CR_SVC
    CMD --> GKE_POD
    RT_GW --> RT_ENG --> RT_MEM
    RT_ENG --> GLB
    CR_AUTH --> CR_SVC --> CR_DB
    CR_SVC --> GLB
    GKE_GW --> GKE_POL --> GKE_POD --> GLB
```

```mermaid
sequenceDiagram
    participant Caller as Authenticated Client / MCP Host
    participant GW as GKE Gateway + GCPAgentGateway (Preview)
    participant RBAC as GCPAuthzPolicy (L7 MCP Tool RBAC)
    participant MA as GCPExtensionBinding -> Model Armor (ext_proc)
    participant Pod as GKE Autopilot Pod (reference_app/)
    participant VTX as Vertex AI (global) & BigQuery

    Caller->>GW: POST /mcp tools/call (query_thelook_kpis)
    GW->>RBAC: Verify caller JWT & allowed MCP method/tool
    alt Tool not in allowedTools
        RBAC-->>Caller: HTTP 403 Denied at Gateway (zero pod load)
    else Tool allowed
        GW->>MA: Stream payload via ext_proc FULL_DUPLEX_STREAMED
        alt Prompt injection detected
            MA-->>Caller: HTTP 403 Blocked by regional Model Armor
        else Payload clean
            GW->>Pod: Forward verified call to reference_app/
            Pod->>VTX: Execute read-only BigQuery SQL + generate_content (global)
            VTX-->>Pod: Grounded KPI response
            Pod-->>Caller: Stream final response with OTel trace headers
        end
    end
```

## 6. Annotated Production Walkthrough

Module 04 delivers three progressive deployment lessons (`l04_1`, `l04_2`, `l04_3`) driving `reference_app/` across Agent Runtime, Cloud Run, and GKE Autopilot + Preview GKE Agent Gateway.

### 6.1 Lesson `l04_1` — Deploying to Vertex AI Agent Runtime (`--no-wait`, `--status`, CMEK & Ledger)

Deploy `reference_app/` to Vertex AI Agent Runtime in `us-central1` with FinOps labels and non-blocking async monitoring, then smoke-test the deployed endpoint and confirm teardown registration:

```bash
# 1. Deploy to Agent Runtime (target from agents-cli-manifest.yaml or explicit -d)
agents-cli deploy -d agent_runtime \
  --region us-central1 \
  --agent-identity \
  --update-labels workshop=google-adk,stage=4,target=runtime \
  --no-wait

# 2. Poll asynchronous deployment status and list active deployments
agents-cli deploy --status
agents-cli deploy --list

# 3. Optional create-only CMEK & private DNS peering flags (safe RFC placeholder!)
agents-cli deploy -d agent_runtime --region us-central1 \
  --key "projects/my-project-id/locations/us-central1/keyRings/adk/cryptoKeys/runtime" \
  --dns-peering-domain "my-internal.corp.example.com." \
  --dry-run
```

Verify the deployed Reasoning Engine via `agents-cli run --url ... --mode adk` or `l04_1/demo.py` (which records the engine in `.adk_lab_state.json` under its `owner_tag` and purges engine + Sessions/Memory Bank storage during Stage 6 cleanup).

### 6.2 Lesson `l04_2` — Hardened Cloud Run Container, `/health`, IAP & Pub/Sub OIDC Trigger

Structure the Cloud Run `Dockerfile` using a multi-stage `uv` binary copy, strict `.dockerignore` hygiene (excluding `.env`, `.venv/`, `.adk/`, `.git/`, and tests), and a safe `/health` ASGI probe:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY pyproject.toml ./
COPY app ./app
RUN uv sync --no-dev
EXPOSE 8080
CMD ["uv", "run", "python", "-m", "app.server"]
```

Pair the Dockerfile with an explicit `.dockerignore` file so local secrets and caches can never slip into the build context:

```text
.env
.env.*
!.env.example
.venv/
.adk/
.git/
__pycache__/
*.db
.adk_lab_state.json*
```

Inside Cloud Run containers, `app/server.py` reads the Cloud Run `PORT` environment variable (`8080` default) and binds for container ingress, while every local developer workstation server (`agents-cli playground`, `adk web`, Ops Console `:8087`) binds strictly to `127.0.0.1` for safe Cloudtop VS Code port forwarding.

Equally useful when troubleshooting lower-level Cloud Run flags is the direct `adk deploy` equivalent with OpenTelemetry Cloud Trace enabled:

```bash
adk deploy cloud_run \
  --project "$GOOGLE_CLOUD_PROJECT" \
  --region us-central1 \
  --otel_to_cloud \
  --session_service_uri "$CLOUD_SQL_SESSION_URI" \
  reference_app/app -- --no-allow-unauthenticated
```

Expose `/health` on the ADK ASGI app built with `get_fast_api_app(..., otel_to_cloud=True)`:

```python
from fastapi import FastAPI
from google.adk.cli.fast_api import get_fast_api_app

app: FastAPI = get_fast_api_app(agents_dir=".", web=False, otel_to_cloud=True)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "thelook-analyst"}
```

Deploy with IAP, Secret Manager mounts, scale-to-zero dev safety, and Pub/Sub OIDC push triggers:

```bash
agents-cli deploy -d cloud_run \
  --region us-central1 \
  --iap \
  --ingress internal-and-cloud-load-balancing \
  --min-instances 0 --max-instances 10 --concurrency 8 --timeout 300 \
  --secrets THELOOK_POLICY_TOKEN=thelook-policy-token:latest \
  --update-labels workshop=google-adk,stage=4,target=cloud_run

# Configure authenticated Pub/Sub OIDC push delivery to ADK's trigger route
gcloud pubsub subscriptions create thelook-kpi-alerts-push \
  --topic thelook-kpi-alerts \
  --push-endpoint "https://thelook-analyst-us-central1.run.app/apps/thelook_analyst/trigger/pubsub" \
  --push-auth-service-account "adk-agentcli-rt@my-project-id.iam.gserviceaccount.com" \
  --push-auth-token-audience "https://thelook-analyst-us-central1.run.app"
```

### 6.3 Lesson `l04_3` — GKE Autopilot & Preview GKE Agent Gateway CRDs (Terraform + Dry-Run)

Per R5 safe defaults, validate GKE Autopilot infrastructure and Preview `networking.gke.io/v1` manifests offline without provisioning a live cluster:

```bash
# 1. Validate GKE Autopilot VPC/subnet/cluster HCL offline
terraform -chdir=workshops/google-adk-agentcli/infra validate

# 2. Preview agents-cli GKE deployment plan with zero cloud mutations
agents-cli deploy -d gke --region us-central1 \
  --cluster-name adk-agentcli-autopilot --dry-run

# 3. Standard GKE rollout inspection and safe rollback commands (for live clusters)
kubectl rollout status deployment/thelook-analyst -n adk-agents
kubectl rollout undo deployment/thelook-analyst -n adk-agents
```

Inspect the three Preview GKE Agent Gateway CRDs validated in `l04_3`:

```yaml
apiVersion: networking.gke.io/v1
kind: GCPAgentGateway
metadata:
  name: thelook-agent-gateway
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: Gateway
    name: thelook-external-gw
---
apiVersion: networking.gke.io/v1
kind: GCPAuthzPolicy
metadata:
  name: thelook-mcp-rbac
spec:
  targetRef:
    group: networking.gke.io
    kind: GCPAgentGateway
    name: thelook-agent-gateway
  rules:
    - mcp:
        methods: ["tools/list", "tools/call"]
        allowedTools: ["query_thelook_kpis", "list_thelook_categories"]
---
apiVersion: networking.gke.io/v1
kind: GCPExtensionBinding
metadata:
  name: thelook-model-armor-ingress
spec:
  targetRef:
    group: networking.gke.io
    kind: GCPAgentGateway
    name: thelook-agent-gateway
  producerExtension: "modelarmor.us-central1.rep.googleapis.com"
  processingMode: FULL_DUPLEX_STREAMED
```

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Symptom / Error Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- |
| `agents-cli deploy` rejects command syntax with unknown argument error | Caller passed a positional target name instead of `-d` / `--deployment-target` | Read target from `agents-cli-manifest.yaml` or pass `-d agent_runtime`, `-d cloud_run`, or `-d gke` |
| Cloud Run probe returns `404` or platform intercept error on startup | Container or app registered a reserved Cloud Run health route | Serve `GET /health` on your FastAPI app and configure probes against `/health` |
| Static guard fails on Dockerfile or secrets leak into Artifact Registry | Container build copies `.env` into image layers | Exclude `.env` in `.dockerignore`, never copy `.env` in Dockerfiles, and pass `--secrets` |
| Agent Runtime update fails when attempting to add `--agent-identity` or `--key` | Both Agent Identity and Cloud KMS CMEK are create-only attributes on Reasoning Engines | Provision a fresh Reasoning Engine with `--agent-identity` and `--key` at creation time, shift traffic, and tear down the old engine |
| Preview GKE Agent Gateway ingress reconciliation fails with policy limit error | Both Model Armor and Semantic Governance were attached to ingress (exceeds max `1` `CONTENT_AUTHZ`) | Keep at most `1` `CONTENT_AUTHZ` policy on ingress (Model Armor XOR Semantic Governance) and place complementary checks on egress or inside `ModelArmorPlugin` |
| Egress `GCPAuthzPolicy` behavior appears nondeterministic under multiple policies | Egress supports up to `4` custom authz policies evaluated in unordered sequence | Make all egress policies commutative/order-independent so any deny short-circuits safely |
| Pub/Sub push trigger returns `401 Unauthorized` at Cloud Run | Push subscription OIDC audience does not match the Cloud Run service URL or lacks `roles/run.invoker` | Pass `--trigger_oidc_audience https://<cloud-run-url>` and grant `roles/run.invoker` to the push SA |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Evaluation Criterion | Vertex AI Agent Runtime | Cloud Run | GKE Autopilot + Preview Agent Gateway |
| :--- | :--- | :--- | :--- |
| **Best Workload Fit** | Interactive enterprise copilots, managed sessions & Memory Bank | Event-driven webhooks, IAP portals, custom ASGI & Cloud SQL | Regulated multi-agent meshes, private VPC, MCP L7 RBAC |
| **Hosting Cost @ `100k` turns/mo** | `\$8.87/mo` (idle unbilled) | `~\$20/mo` (zero-scale) / `~\$42/mo` (warm) | `~\$80–\$110/mo` (2-replica HA) |
| **Cold Start Latency** | Managed serverless warm pool | `1–2s` at `--min-instances 0`; `0ms` at `>= 1` | `0ms` (always-on replicas) |
| **L7 Security Boundary** | Agent Identity + Vertex Agent Gateway | IAP + `roles/run.invoker` + Pub/Sub OIDC | `GCPAgentGateway` + `GCPAuthzPolicy` + `GCPExtensionBinding` |
| **R5 Automated Smoke Status** | **Live smoke (`l04_1`)** | **Live smoke (`l04_2`)** | **Terraform + CRD dry-run only (`l04_3`)** |

### Mandatory Security & Cost Guardrails for Module 04

- **Serialize Deploy-Heavy Live Tests:** Because standard Agent Runtime quota allows `90 QPM` (`10 QPM` Express), run `l04_1` and `l04_2` live deploys sequentially in smoke runs.
- **Tag Every Deployment Forward-Only:** Always attach `--update-labels workshop=google-adk,target=<target>` at deployment time so Cloud Billing Detailed and FOCUS exports attribute infrastructure cost from minute one.
- **Purge Ephemeral Deployments Immediately:** Verify `python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run` returns `0` active entries after live runs so warm Cloud Run instances and `\$0.30/GiB-month` Agent Runtime session storage never linger.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Question 1 — Scaling Infrastructure Economics to `500,000` Monthly Turns
Using the `adk_lab/pricing.json` rates (`\$0.085/vCPU-hr`, `\$0.009/GiB-hr`, `\$0.30/GiB-mo`), compute the monthly Agent Runtime infrastructure cost for `500,000` TheLook turns (`2.5s` active/turn, `1 vCPU`, `4 GiB RAM`, `4.0 GiB` storage, `\$0.07` ops). How does it compare with a `~\$95/mo` 2-replica GKE Autopilot baseline?

<details>
<summary>Worked Solution</summary>

- **Active hours:** `500,000 × 2.5 / 3,600 = 347.22` active hours/month.
- **Compute:** `347.22 × \$0.085 = \$29.51`.
- **Memory:** `347.22 × 4 × \$0.009 = \$12.50`.
- **Storage + Ops:** `4.0 × \$0.30 = \$1.20` + `\$0.07` = `\$1.27`.
- **Total Agent Runtime cost:** `\$29.51 + \$12.50 + \$1.27 = \$43.28 / month` — still less than half of the `~\$95/month` 2-replica GKE Autopilot baseline because idle gaps between turns remain completely unbilled.

</details>

### Question 2 — Why Can't Model Armor and Semantic Governance Share an Ingress GKE Agent Gateway?
An architect tries to bind both a regional Model Armor `GCPExtensionBinding` and a Semantic Governance policy onto the same ingress `GCPAgentGateway`. Why does reconciliation fail, and how do you layer both controls cleanly?

<details>
<summary>Worked Solution</summary>

Preview GKE Agent Gateway enforces a hard limit of **at most 1 `CONTENT_AUTHZ` policy on ingress** (Model Armor XOR Semantic Governance). To achieve defense-in-depth without violating the ingress limit, attach regional Model Armor (`GCPExtensionBinding` via `ext_proc`) on ingress while enforcing MCP tool allowlists via `GCPAuthzPolicy` and running complementary outbound or application-level controls on egress (up to 4 unordered custom authz policies) or inside ADK's `ModelArmorPlugin` + Cloud DLP `after_tool_callback`.

</details>

### Question 3 — Create-Only Attributes on Vertex AI Agent Runtime
Your team deployed a staging Reasoning Engine without `--key` or `--agent-identity`, and security review now mandates both Cloud KMS CMEK and IAM Agent Identity before launch. Can you run `agents-cli deploy --update-only --agent-identity --key ...` in place?

<details>
<summary>Worked Solution</summary>

No. Both `--agent-identity` (`identity_type=AGENT_IDENTITY`) and `--key` (Cloud KMS CMEK) are **creation-only** attributes on Vertex AI Agent Runtime. You must provision a new Reasoning Engine with `--agent-identity` and `--key` set from creation, verify it with `agents-cli run --url ... --mode adk`, update callers/Gemini Enterprise registration, and tear down the old engine via `adk_lab.teardown`.

</details>

### Question 4 — Hardening a Cloud Run ADK Endpoint for Pub/Sub Alerts
List three concrete security and reliability checks required when deploying `reference_app/` to Cloud Run (`l04_2`) to receive asynchronous Pub/Sub alerts.

<details>
<summary>Worked Solution</summary>

1. Exclude `.env` in `.dockerignore` (never copy `.env` in the Dockerfile) and inject secrets via Secret Manager (`--secrets`).
2. Expose an application-owned `GET /health` endpoint (never reserved Cloud Run health paths) on the FastAPI ASGI app (`get_fast_api_app(..., otel_to_cloud=True)`).
3. Configure Google-signed Pub/Sub OIDC push delivery to `/apps/{app}/trigger/pubsub` with `--trigger_oidc_audience` matching the Cloud Run URL and grant `roles/run.invoker` strictly to the push service account.

</details>

### Official Documentation & Companion Links

- [ADK Deployment Overview](https://adk.dev/deploy/)
- [ADK Deploy to Agent Runtime](https://adk.dev/deploy/agent-runtime/)
- [ADK Deploy Agent Runtime with Agents CLI](https://adk.dev/deploy/agent-runtime/agents-cli/)
- [ADK Deploy Agent Runtime Reference](https://adk.dev/deploy/agent-runtime/deploy/)
- [ADK Test Deployed Agent Runtime](https://adk.dev/deploy/agent-runtime/test/)
- [ADK Deploy to Cloud Run](https://adk.dev/deploy/cloud-run/)
- [ADK Deploy to GKE](https://adk.dev/deploy/gke/)
- [Cloud Run Deploy ADK Agent Guide](https://docs.cloud.google.com/run/docs/ai/build-and-deploy-ai-agents/deploy-adk-agent)
- [Enabling IAP on Cloud Run](https://docs.cloud.google.com/iap/docs/enabling-cloud-run)
- [Pub/Sub Push Subscriptions](https://docs.cloud.google.com/pubsub/docs/push)
- [GKE Agent Workloads Concepts](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/machine-learning/agent-workloads)
- [GKE Agent Gateway Overview (Preview)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/gke-overview)
- [Set Up GKE Agent Gateway Ingress (Preview)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-gke-ingress)
- [Set Up GKE Agent Gateway Egress (Preview)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-gke-egress)
- **Go Deeper:** [`learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb`](../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) · [`demos/adk-langchain-a2a/README.md`](../../../demos/adk-langchain-a2a/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
