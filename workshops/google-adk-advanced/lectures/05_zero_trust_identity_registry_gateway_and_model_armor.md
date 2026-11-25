# Lecture 05 — Zero-Trust Agent Identity, Registry, Agent Gateway, Cross-Cloud AIR, and Model Armor

- **Module Alignment:** `m05_governance_and_security`
- **Lessons Covered:** `l05_1_agent_identity_and_least_privilege`, `l05_2_agent_registry_and_bindings`, `l05_3_agent_gateway_ingress_and_egress`, `l05_4_model_armor_defense_in_depth`
- **Google Cloud Services:** IAM Agent Identity (GA; Runtime Preview), Context-Aware Access (CAA — conceptual), Secret Manager, Agent Registry (`v1` GA), Agent Gateway & Semantic Governance NLC (Preview), Cross-Cloud Agent Gateway + AIR Sidecar (Preview), Regional Model Armor (`modelarmor.<REGION>.rep.googleapis.com`), Cloud DLP
- **Companion Navigation:** [Workshop README](../README.md) | [ADR 05](../architectures/05_zero_trust_identity_gateway_cross_cloud_and_model_armor_topology.md) | [Cheatsheet 05](../cheatsheets/05_identity_registry_and_agent_gateway_matrix.md) | [Cheatsheet 06](../cheatsheets/06_model_armor_layers_and_endpoints.md) | [Deck 03](../slides/03_zero_trust_governance_multimodal_and_capstone_deck.md)

## 1. Engineering Problem & Production Stakes

Putting **TheLook Governed Data Agent** in front of live customer analytics, external MCP servers, and cross-team A2A specialists collapses traditional perimeter security. Three production threat scenarios break naive agent deployments immediately:

1. **Shared Service Account Blast Radius & Bearer-Token Replay:** When ten agents share one broad Compute Engine or Cloud Run service account, a single prompt injection in a low-privilege merchandising helper grants the attacker read access to finance tables, Secret Manager credentials, and downstream APIs. Worse, bearer access tokens extracted inside a compromised proxy or tool can be replayed from outside the agent runtime unless tokens are cryptographically bound to a per-agent SPIFFE identity via **24-hour X.509 mTLS** and **RFC 9449 DPoP** proofs.
2. **Shadow MCP/A2A Sprawl and Unbounded Egress:** Without a central registry and inline network gateway, agents invoke unvetted third-party MCP servers or leak aggregated customer exports to arbitrary URLs. Engineers also routinely misconfigure Agent Gateway policies — trying to attach both Model Armor and Semantic Governance to an ingress gateway (violating the **1 `CONTENT_AUTHZ` ingress hard limit**), writing CEL syntax inside Semantic Governance policies (which accept **Natural Language Constraints [NLC] ONLY**), or attempting to retrofit `AGENT_IDENTITY` onto an already-created Reasoning Engine.
3. **Indirect Prompt Injection, Binary Attachment Bypass, and Global Endpoint `403` Failures:** Prompt-only instructions (`"Never reveal customer emails"`) fail against indirect prompt injection hidden inside PDFs, images, or database text fields. Even teams that adopt ADK `2.15.0`'s `ModelArmorPlugin` hit three operational traps: calling templates on global `modelarmor.googleapis.com` (producing `HTTP 403`), leaving two real `2.15.0` plugin gaps unaddressed (text-only screening skips `ByteDataItem` files/images, and `after_tool_callback` blocks tool output without de-identifying PII), and accidentally mutating project-wide global Floor Settings during CI smoke tests.

Module 05 replaces every simulated regex or dictionary guardrail with Google Cloud's real zero-trust control plane — while enforcing our explicit **repository blueprint rule** that **Cloud DLP de-identification runs BEFORE regional Model Armor screening**.

## 2. Core Mental Model & First Principles

### Principle 1: Non-Impersonable Per-Agent Identity (SPIFFE + Creation-Time Lock)

Traditional Google Cloud service accounts are designed for static workloads and allow broad `iam.serviceAccountTokenCreator` impersonation. **IAM Agent Identity** (GA in IAM; Preview in Vertex AI Agent Runtime) mints a dedicated, **non-impersonable SPIFFE principal** per Reasoning Engine with zero static keys and dual user+agent attribution during 3-legged OAuth (3LO):

- **Org-scoped SPIFFE URI:**
  `principal://agents.global.org-ORGANIZATION_ID.system.id.goog/resources/aiplatform/projects/PROJECT_NUMBER/locations/LOCATION/reasoningEngines/ENGINE_ID`
- **Project-scoped SPIFFE URI (projects without an Org):**
  `principal://agents.global.proj-PROJECT_NUMBER.system.id.goog/resources/aiplatform/projects/PROJECT_NUMBER/locations/LOCATION/reasoningEngines/ENGINE_ID`
- **Project Principal Set:**
  `principalSet://agents.global.org-ORGANIZATION_ID.system.id.goog/attribute.platformContainer/aiplatform/projects/PROJECT_NUMBER`

**Critical Immutability Rule:** You MUST pass `identity_type=types.IdentityType.AGENT_IDENTITY` (Vertex SDK `v1beta1`) or `{"identity_type": "AGENT_IDENTITY"}` in `.agent_engine_config.json` **when creating the Reasoning Engine**. It cannot be added to an existing engine later, and deleting + recreating the engine mints a brand-new `ENGINE_ID` that invalidates all previous IAM grants. At creation, Google Cloud auto-provisions three minimal base roles: `roles/aiplatform.agentDefaultAccess`, `roles/aiplatform.agentContextEditor`, and `roles/serviceusage.serviceUsageConsumer`.

### Principle 2: Context-Aware Access — 24h X.509 mTLS & RFC 9449 DPoP (Conceptual Only, No Lab)

*Because Context-Aware Access (CAA) policies require organization-level administrator privileges, this cryptographic mechanism is taught conceptually in Lecture 05 and Architecture 05 with no live org-admin lab.*

By default on `AGENT_IDENTITY` runtimes, Google Cloud defends every API and gateway hop against stolen bearer tokens using three chained cryptographic proofs:
1. **Auto-Rotated 24-Hour Google-Managed X.509 Certificate:** Provisioned and rotated automatically inside the Agent Runtime with zero developer key management.
2. **Mutual TLS (mTLS) to Google APIs & Agent Gateway:** Proves runtime origin at the TLS transport layer before any HTTP payload is parsed.
3. **Dual RFC 9449 DPoP Proofs Past the Gateway:** When traffic passes through an Egress Agent Gateway (which terminates mTLS to inspect payloads), the runtime attaches an **authorization DPoP proof** bound to its access token, and the gateway mints a **resource DPoP proof** signed against the same agent pool key. Context-Aware Access verifies both proofs match before authorizing the downstream Google API call — rendering a stolen token useless outside the gateway path. Emergency diagnostic opt-out variables (`GOOGLE_API_ENABLE_RUNTIME_BOUND_TOKEN=false`, `GOOGLE_API_PREVENT_AGENT_TOKEN_SHARING_FOR_GCP_SERVICES=False`) exist but must never be disabled in production.

### Principle 3: Asymmetric Gateway Topology (`1` Ingress vs. `<= 4` Unordered Egress) & Cross-Cloud AIR

**Agent Gateway (Preview)** splits agent governance cleanly into two asymmetric planes using Envoy `ext_proc` (`FULL_DUPLEX_STREAMED`), scaling up to `5,000` registered resources per gateway and strictly requiring `identity_type="AGENT_IDENTITY"` inside `agent_gateway_config`:

- **Ingress (`CLIENT_TO_AGENT`):** Enforces at most **1 `CONTENT_AUTHZ` policy** (`streamQuery`). Therefore, **Model Armor and Semantic Governance CANNOT share an ingress gateway** (Model Armor XOR NLC). Place low-latency Model Armor on ingress to block prompt injection immediately.
- **Egress (`AGENT_TO_ANYWHERE`):** Supports **up to 4 custom authz policies** evaluated in **no guaranteed order** (combining IAP/IAM Unified Access Policy CEL rules `iap.resources.egressViaIAP`, Agent Registry bindings, Model Armor, and **NLC-only** Semantic Governance). Because evaluation order is not guaranteed, every egress policy must be commutative and fail-closed.
- **Preview Cross-Cloud Agent Gateway (3-Plane + AIR Sidecar):** Extends identical policies to EKS, AKS, and on-prem CNCF Kubernetes via (1) Google Cloud SaaS Management Plane (Agent Registry, Model Armor, IAP, WIF, Observability), (2) Cross-Cloud xDS Control Plane (`agent-governance-cross-cloud-controller`), and (3) Satellite Data Plane deploying `GCPAgentGateway` (`networkservices.googleapis.com/v1alpha1`) Envoy proxies paired with the **Agent Identity Runtime (AIR) sidecar** brokering SPIFFE identities, mTLS, and SDS TLS certificates over Workload Identity Federation.

### Principle 4: Repository DLP-Before-Model-Armor Rule & Regional Endpoints

> [!IMPORTANT]
> **Explicit Repository Blueprint Rule:** Executing **Cloud DLP de-identification BEFORE regional Model Armor screening** is a **repository engineering standard** (NOT an official Model Armor API requirement). This order guarantees raw customer PII is masked before hitting Model Armor logs, tool-output blocks, or LLM synthesis, and cleanly closes ADK `2.15.0`'s tool-output de-identification gap.

Simultaneously enforce strict **Model Armor endpoint separation**:
- **Regional REP (`modelarmor.<LOCATION>.rep.googleapis.com`):** Required for **ALL** template CRUD and `SanitizeUserPrompt` / `SanitizeModelResponse` calls. Inside a VPC, route via **Private Service Connect (PSC)** (Private Google Access produces `404` / TLS errors).
- **Global (`modelarmor.googleapis.com`):** Reserved **EXCLUSIVELY** for project/folder/org Floor Settings (calling templates or sanitize on global returns `HTTP 403`). Floor Settings govern `GOOGLE_MCP_SERVER` (locked to filter `v1`) and mutate the entire project — **never mutate global Floor Settings in `--live-gcp` smoke runs**.

## 3. Intuition & One Worked Quantitative Example

### Operational Sizing Rule: Per-Turn Security Latency & Gateway Callout Cost

Teams often worry that stacking five zero-trust security controls will destroy either user responsiveness or unit economics. Computing the exact latency sum and Agent Gateway compute rate (`15,000` calls per `\$0.085` vCPU-hr from `adk_lab/pricing.json`, `2026-11-24`) shows why defense-in-depth is astonishingly affordable:

```python
def gateway_cost_usd(num_calls: int, vcpu_hr_usd: float = 0.085, calls_per_vcpu_hr: int = 15_000) -> float:
    """Compute Agent Gateway callout compute spend in USD."""
    return (num_calls / calls_per_vcpu_hr) * vcpu_hr_usd
```

For deeper guardrail architecture and evaluation principles, consult [`learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb`](../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb) as well as [`workshops/model-armor/04_framework_integrations_vertex_adk_langchain/README.md`](../../model-armor/04_framework_integrations_vertex_adk_langchain/README.md) and [`workshops/model-armor/05_platform_and_edge_integrations/README.md`](../../model-armor/05_platform_and_edge_integrations/README.md).

### Worked Numerical Calculation (5-Layer Zero-Trust Turn Budget)

Evaluate a single governed TheLook analyst turn traversing all five security controls:

1. **Per-Turn Added Security Latency Breakdown:**
   - Agent Gateway `ext_proc` (`FULL_DUPLEX_STREAMED`) hop: **`15 ms`**
   - Cloud DLP de-identification (repository blueprint rule, `after_tool` / pre-screen): **`18 ms`**
   - Regional Model Armor `SanitizeUserPrompt` (`modelarmor.us-central1.rep.googleapis.com`): **`42 ms`**
   - Regional Model Armor `SanitizeModelResponse`: **`40 ms`**
   - Egress NLC Semantic Governance intent check (LLM-evaluated natural-language constraint): **`135 ms`**
   - **Total Added Security Latency:** `15 + 18 + 42 + 40 + 135` = **`250 ms`** (`0.25 s` — well below the `1.2 s`–`2.5 s` analytical LLM + BigQuery turn latency!).
2. **Agent Gateway Callout Cost Scaling (`15,000` calls per `\$0.085` vCPU-hr):**
   - Per **`1,000` governed turns:** `(1,000 / 15,000) * 0.085` = **`\$0.00567`** (~**`\$0.0057 / 1,000` turns** — well under one cent!).
   - Per **`100,000` governed turns:** `(100,000 / 15,000) * 0.085` = **`\$0.57`**.
   - Per **`500,000` governed turns:** `(500,000 / 15,000) * 0.085` = **`\$2.83`**.

The engineering conclusion is clear: deterministic Model Armor and Cloud DLP add only `~100 ms` total, NLC Semantic Governance adds `~135 ms` strictly on high-risk egress calls, and Agent Gateway compute costs `< \$0.01` per `1,000` turns.

![Module 05: Zero-Trust Defense-in-Depth Latency Breakdown and Agent Gateway Cost Profile](../assets/05_defense_in_depth_guardrail_latency_and_gateway_cost.png)

## 4. ADK `2.15.0` Internals & API Surface

### 4.1 Identity, Secrets & Registry (`l05_1`–`l05_2`)

| Component | Exact ADK `2.15.0` Import / CLI | Contract & Key Methods |
| :--- | :--- | :--- |
| **`GcpAuthProvider` & Scheme** | `google.adk.integrations.agent_identity` + `CredentialManager` | Register once via `CredentialManager.register_auth_provider(GcpAuthProvider())`; pair with `GcpAuthProviderScheme` |
| **`SecretManagerClient`** | `google.adk.integrations.secret_manager` | Retrieves versioned secrets at runtime (`roles/secretmanager.secretAccessor`); raises `ValueError` on conflicting dual credentials |
| **`AgentRegistry`** | `google.adk.integrations.agent_registry` | `(project_id, location)` -> `get_remote_a2a_agent()`, `get_mcp_toolset()`, `search_agents()`, `search_mcp_servers()`; writable `services/*` (`<= 10 KB`) syncs read-only `agents/*`, `mcpServers/*`, `endpoints/*`; `bindings/*` map source URN -> target URN + `--auth-provider-binding` + scopes |
| **Auto-Registration Flags** | Cloud Run & GKE | Cloud Run: `--functional-type=mcp-server`; GKE Service annotation: `registry.gke.io/functional-type: "MCP_SERVER"`; Agent Runtime: automatic zero-touch |

### 4.2 Agent Gateway & Semantic Governance (`l05_3`, Preview)

- **Reasoning Engine Attachment:** Configure `agent_gateway_config` (`client_to_agent_config.agent_gateway` and `agent_to_anywhere_config.agent_gateway`) via Vertex SDK `client.runtimes.create`, Terraform `google_vertex_ai_reasoning_engine` (`google-beta`), or REST `PATCH` — strictly requires `identity_type="AGENT_IDENTITY"`.
- **Cloud Run Egress Routing (Limited Preview):**
  `gcloud run deploy --ambient-networking --vpc-egress=all --functional-type=agent --identity-type=agent-identity` injects an Envoy sidecar routing outbound traffic through Secure Web Proxy (SWP) and `EgressRouting`.
- **Semantic Governance (`gcloud beta ai semantic-governance-policies create`):** Accepts **Natural Language Constraints (NLC) ONLY** evaluated by an LLM (`ALLOW` / `DENY`). Always roll out in `--mode=DRY_RUN` first to audit false positives. Never pass CEL syntax here (CEL belongs to IAM Unified Access Policies / `iap.resources.egressViaIAP`).

### 4.3 `ModelArmorPlugin`, `ModelArmorConfig`, and the Two Verified `2.15.0` Gaps (`l05_4`)

Import BOTH classes from **`google.adk.integrations.model_armor`** (`CL-169`, NOT `google.adk.plugins`):
- **`ModelArmorConfig` (`extra='forbid'`) exact 8 fields:**
  `prompt_template_name`, `response_template_name`, `tool_output_template_name`, `input_blocked_message`, `output_blocked_message`, `tool_output_blocked_message`, `block_on_screening_failure=True`, `deidentify_sensitive_data=False`.
- **Exact Two ADK `2.15.0` Plugin Gaps Closed by `l05_4`'s Compact Callback:**
  1. **Gap 1 (Text-Only Screening):** `_filter_screenable_value` skips `bytes`, `bytearray`, `memoryview`, `types.Blob`, and `types.FileData`. `l05_4`'s callback screens binary uploads via `ByteDataItem` with explicit `byteDataType`, enforcing `69 B <= size <= 4 MB`, `65,536`-token extracted text ceiling (`< 3` words yields `NO_MATCH_FOUND`), and restricting `IMAGE` screening (Preview) strictly to `us` and `eu` multi-regions (`1` image per request).
  2. **Gap 2 (Tool Output Blocks Without De-Identification):** `after_tool_callback` blocks tool output (`{"error": tool_output_blocked_message}`) instead of redacting PII. `l05_4`'s callback runs **Cloud DLP de-identification first** (repository blueprint rule) and aggregates redacted findings strictly via live overlay `L2`:
     `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` (NEVER `s.count`).
- **SDP Basic vs. Advanced inside Model Armor:** `SdpBasicConfig` is inspect-only over built-in infoTypes; `SdpAdvancedConfig` pairs `inspectTemplate` + `deidentifyTemplate` (`0.5 MB` limit; direct REST returns `deidentifyResult.data.text` for text only, whereas inline Agent Platform / Gemini Enterprise blocks rather than redacting).

## 5. Google Cloud Reference Architecture & Dataflow

```mermaid
flowchart LR
    CALLER["External Caller"] --> IGW["Ingress Agent Gateway (CLIENT_TO_AGENT)<br/>Max 1 CONTENT_AUTHZ: Model Armor XOR NLC"]
    IGW --> RT["Vertex AI Agent Runtime (us-central1)<br/>identity_type=AGENT_IDENTITY (Creation-Time Lock)<br/>SPIFFE ID + 24h X.509 mTLS + SecretManagerClient"]

    subgraph AppLayer["In-Process Defense-in-Depth (l05_4)"]
        DLP["1. Cloud DLP De-ID (Repo Blueprint Rule)<br/>L2 sum(r.count in transformation_summaries)"]
        MA["2. ModelArmorPlugin + 2-Gap Callback<br/>modelarmor.us-central1.rep.googleapis.com (PSC)<br/>ByteDataItem (69B-4MB, IMAGE us/eu)"]
    end

    RT --> DLP
    DLP --> MA
    MA --> EGW["Egress Agent Gateway (AGENT_TO_ANYWHERE)<br/>Max 4 Custom Authz (Unordered Eval)<br/>IAP/UAP CEL + Registry + Model Armor + NLC"]
    REG["Agent Registry (v1)<br/>services/* -> bindings/*"] -.-> EGW
    EGW --> DOWN["MCP Servers · A2A Specialists · Google APIs"]
```

### Conceptual SPIFFE, 24h X.509 mTLS & RFC 9449 DPoP Sequence (No Org-Admin Lab)

```mermaid
sequenceDiagram
    participant RT as Agent Runtime (AGENT_IDENTITY)
    participant EGW as Egress Agent Gateway (ext_proc)
    participant POL as Registry + Model Armor + NLC (DRY_RUN / ENFORCE)
    participant CAA as Context-Aware Access (CAA)
    participant API as Downstream Protected API

    RT->>RT: Auto-rotate 24h X.509 cert + sign Auth DPoP proof bound to token
    RT->>EGW: mTLS handshake + HTTP request carrying Auth DPoP proof
    EGW->>POL: Evaluate up to 4 unordered egress policies
    POL-->>EGW: ALLOW verdict
    EGW->>EGW: Mint Gateway Resource DPoP proof against agent pool key
    EGW->>CAA: Forward request with both Auth DPoP + Resource DPoP proofs
    CAA->>CAA: Verify both proofs match SPIFFE agent identity pool key
    CAA->>API: Authorize least-privilege call
    API-->>RT: Tool output -> Cloud DLP (repo rule) -> Regional Model Armor
```

### Preview Cross-Cloud Agent Gateway 3-Plane & AIR Sidecar Dataflow

```mermaid
flowchart TD
    subgraph ManagementPlane["Plane 1: Google Cloud SaaS Management Plane"]
        SAAS["Agent Registry (v1) · Regional Model Armor · IAP<br/>Workload Identity Federation (WIF) · Cloud Observability"]
    end

    subgraph ControlPlane["Plane 2: Cross-Cloud xDS Control Plane"]
        XDS["agent-governance-cross-cloud-controller<br/>Compiles Registry &amp; Policy State into xDS Streams"]
    end

    subgraph SatellitePlane["Plane 3: Satellite Data Plane (EKS / AKS / On-Prem CNCF K8s)"]
        GW["GCPAgentGateway (networkservices.googleapis.com/v1alpha1)<br/>Satellite Envoy Proxy"]
        AIR["Agent Identity Runtime (AIR) Sidecar<br/>WIF Token Exchange -> SPIFFE Identity, mTLS &amp; SDS Certs"]
        AGENT["Remote Multi-Cloud Agent Pod"]
    end

    SAAS <--> XDS
    XDS -->|"xDS Config Stream"| GW
    SAAS <-->|"WIF Exchange"| AIR
    AIR <-->|"SDS mTLS Certs"| GW
    AGENT <--> GW
```

## 6. Annotated Production Code Walkthrough

### 6.1 Creation-Time `AGENT_IDENTITY`, `GcpAuthProvider` & `SecretManagerClient` (`l05_1`–`l05_2`)

```python
from google.adk.auth.credential_manager import CredentialManager
from google.adk.integrations.agent_identity import GcpAuthProvider
from google.adk.integrations.agent_registry import AgentRegistry
from google.adk.integrations.secret_manager import SecretManagerClient

# Register Google Agent Identity provider once at process startup
CredentialManager.register_auth_provider(GcpAuthProvider())

# Fetch versioned runtime token without static keys or committed .env secrets
secret_client = SecretManagerClient()
api_secret = secret_client.get_secret(
    "projects/PROJECT_ID/locations/global/secrets/adk-thelook-demo-secret/versions/latest"
)

# Resolve governed MCP toolsets & remote A2A specialists via Agent Registry (v1)
registry = AgentRegistry(project_id=project_id, location="us-central1")
governed_mcp = registry.get_mcp_toolset(mcp_server_name="thelook-bq-mcp")
governed_a2a = registry.get_remote_a2a_agent(agent_name="thelook-margin-specialist")
```

### 6.2 Regional `ModelArmorPlugin` + Two-Gap Callback & Repository DLP-First Rule (`l05_4`)

```python
from google.adk.apps import App
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.cloud import modelarmor_v1

# Regional REP endpoint ONLY for templates & sanitization (NEVER global modelarmor.googleapis.com!)
regional_ma_client = modelarmor_v1.ModelArmorClient(
    client_options={"api_endpoint": f"modelarmor.{region}.rep.googleapis.com"}
)

# Repository Blueprint Rule (NOT an official Model Armor API requirement):
# De-identify PII via Cloud DLP FIRST, counting findings cleanly via L2:
def aggregate_dlp_findings(dlp_response) -> int:
    return sum(
        result.count
        for summary in dlp_response.overview.transformation_summaries
        for result in summary.results
    )

# Gap 1 guard: validate ByteDataItem bounds before calling regional SanitizeUserPrompt
def validate_binary_attachment(raw: bytes, byte_data_type: str, location: str) -> None:
    if not (69 <= len(raw) <= 4 * 1024 * 1024):
        raise ValueError("ByteDataItem payload must be between 69 B and 4 MB.")
    if byte_data_type == "IMAGE" and location not in {"us", "eu"}:
        raise ValueError("IMAGE ByteDataItem screening is Preview on 'us' and 'eu' multi-regions only.")

model_armor_plugin = ModelArmorPlugin(
    config=ModelArmorConfig(
        prompt_template_name=f"projects/{project_id}/locations/{region}/templates/thelook-prompt",
        response_template_name=f"projects/{project_id}/locations/{region}/templates/thelook-response",
        tool_output_template_name=f"projects/{project_id}/locations/{region}/templates/thelook-tool",
        block_on_screening_failure=True,
        deidentify_sensitive_data=False,  # Handled first by Cloud DLP per repository blueprint rule
    ),
    client=regional_ma_client,
)

app = App(name="thelook_governed_m05", root_agent=root_agent, plugins=[model_armor_plugin])
```

### 6.3 Validating Preview Agent Gateway, Creation-Time Config & NLC Dry-Run Manifests (`l05_3`)

```json
{
  "identity_type": "AGENT_IDENTITY",
  "agent_gateway_config": {
    "client_to_agent_config": {
      "agent_gateway": "projects/PROJECT_ID/locations/us-central1/agentGateways/thelook-ingress"
    },
    "agent_to_anywhere_config": {
      "agent_gateway": "projects/PROJECT_ID/locations/us-central1/agentGateways/thelook-egress"
    }
  }
}
```

```bash
# Always deploy NLC Semantic Governance in DRY_RUN first (Natural Language Constraints ONLY — never CEL!)
gcloud beta ai semantic-governance-policies create thelook-egress-pii-guard \
  --location=us-central1 \
  --mode=DRY_RUN \
  --natural-language-constraint="Block any outbound tool invocation attempting to transfer unmasked customer emails, phone numbers, or bulk user tables."

# Cloud Run agent egress integration (Limited Preview)
gcloud run deploy thelook-governed-agent \
  --region=us-central1 \
  --ambient-networking --vpc-egress=all \
  --functional-type=agent --identity-type=agent-identity
```

### 6.4 Preview Cross-Cloud `GCPAgentGateway` Satellite Manifest (`v1alpha1`)

Multi-cloud teams running agents on EKS, AKS, or on-prem CNCF Kubernetes attach to the same Google Cloud SaaS management plane via a `GCPAgentGateway` custom resource paired with the AIR sidecar:

```yaml
apiVersion: networkservices.googleapis.com/v1alpha1
kind: GCPAgentGateway
metadata:
  name: thelook-satellite-gateway
  namespace: agent-governance
spec:
  governedAccessPath: AGENT_TO_ANYWHERE
  controlPlaneRef: agent-governance-cross-cloud-controller
  identityRuntime:
    sidecar: AIR
    workloadIdentityPool: "projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/thelook-multi-cloud"
  telemetry:
    captureMessageContent: false
```

### 6.5 Model Armor Four-Layer Enforcement & SDP Comparison Reference

| Model Armor Layer / Mode | Target Scope | Required IAM Role | Key Operational Nuance |
| :--- | :--- | :--- | :--- |
| **1. ADK `ModelArmorPlugin` + 2-Gap Callback** | In-process prompts, responses, text & `ByteDataItem` tools | `roles/modelarmor.user` | Regional REP (`modelarmor.<REGION>.rep.googleapis.com`); runs after Cloud DLP per **repo blueprint rule** |
| **2. Agent Gateway Service Extension** | Network `ext_proc` on `CLIENT_TO_AGENT` (`streamQuery`) or `AGENT_TO_ANYWHERE` (MCP/A2A) | `roles/modelarmor.calloutUser` | Shares single ingress `CONTENT_AUTHZ` slot (Model Armor XOR NLC) |
| **3. Managed MCP Floor Settings** | `GOOGLE_MCP_SERVER` | `roles/modelarmor.floorSettingsAdmin` | Global `modelarmor.googleapis.com` **ONLY**; locked to filter `v1`; **never mutated in live smoke** |
| **4. Vertex AI Inline `generateContent`** | Direct model endpoint calls | `roles/aiplatform.user` | Precedence: **Explicit Template > Floor Setting > Default** |
| **`SdpBasicConfig` vs. `SdpAdvancedConfig`** | Model Armor built-in SDP | `roles/dlp.user` | Basic = inspect-only fixed infoTypes; Advanced = `inspectTemplate` + `deidentifyTemplate` (`0.5 MB` limit; direct REST returns `deidentifyResult.data.text` for text only, inline Agent Platform blocks instead of redacting) |

### 6.6 Agent Registry (`v1`) Registration, Bindings & M05 Least-Privilege IAM Matrix

Registering a service in `services/*` (`<= 10 KB` `agent-card.json` or `toolspec.json`) automatically populates read-only discovery collections (`agents/*`, `mcpServers/*`, `endpoints/*`). Explicit `bindings/*` entries authorize a source agent URN to call a target MCP/A2A URN with least-privilege OAuth scopes:

```bash
# 1. Auto-register a Cloud Run MCP server in Agent Registry (v1)
gcloud run deploy thelook-bq-mcp \
  --region=us-central1 \
  --functional-type=mcp-server \
  --no-allow-unauthenticated

# 2. Annotate a GKE Service for zero-touch Agent Registry MCP discovery
kubectl annotate service thelook-mcp-svc \
  'registry.gke.io/functional-type=MCP_SERVER' \
  --namespace=agent-governance

# 3. Inspect Agent Registry bindings mapping source agent URN -> target MCP URN
# Source URN format: urn:agent:google-cloud:us-central1:thelook-stage3-agent
# Target URN format: urn:mcp:google-cloud:us-central1:thelook-bq-mcp
```

**Complete M05 Least-Privilege IAM Role Matrix (Zero Static SA JSON Keys):**

| Security Component | Principal Type | Least-Privilege Role | Scope / Constraint |
| :--- | :--- | :--- | :--- |
| **Agent Runtime Base** | SPIFFE `AGENT_IDENTITY` | `roles/aiplatform.agentDefaultAccess`, `roles/aiplatform.agentContextEditor`, `roles/serviceusage.serviceUsageConsumer` | Auto-provisioned at engine creation |
| **Secret Retrieval (`l05_1`)** | Runtime SA / `AGENT_IDENTITY` | `roles/secretmanager.secretAccessor` | Bound strictly to individual secret resource |
| **In-Process Model Armor (`l05_4`)** | Runtime SA / `AGENT_IDENTITY` | `roles/modelarmor.user` | Regional templates on `modelarmor.<REGION>.rep.googleapis.com` |
| **Gateway Service Extension (`l05_3`)** | Gateway Service Agent | `roles/modelarmor.calloutUser` | Attached to `CLIENT_TO_AGENT` or `AGENT_TO_ANYWHERE` |
| **Floor Settings (Opt-In Only)** | Security Admin (Human) | `roles/modelarmor.floorSettingsAdmin` | Global `modelarmor.googleapis.com` ONLY — never granted to CI smoke runner |
| **Cloud DLP Redaction (`l05_4`)** | Runtime SA / `AGENT_IDENTITY` | `roles/dlp.user` | Runs before Model Armor per repository blueprint rule |

### 6.7 Provisioned Cloud DLP Templates (`infra/main.tf`) & Zero-Trust Audit Checklist (`l05_1`–`l05_4`)

Our Terraform foundation provisions the regional Cloud DLP inspect and de-identify templates (`us-central1`) that back `l05_4` and Capstone `l07_2`'s repository DLP-before-Model-Armor rule:

```hcl
# Regional Cloud DLP de-identify template backing the repository DLP-first blueprint rule
resource "google_data_loss_prevention_deidentify_template" "thelook_pii" {
  parent       = "projects/${var.project_id}/locations/${var.region}"
  template_id  = "adk-advanced-pii-deid"
  display_name = "ADK Advanced TheLook PII De-Identification"
  deidentify_config {
    info_type_transformations {
      transformations {
        primitive_transformation {
          replace_with_info_type_config {}
        }
      }
    }
  }
}
```

- Confirm `.agent_engine_config.json` sets `"identity_type": "AGENT_IDENTITY"` before engine creation (and verify SPIFFE URI uses `PROJECT_NUMBER` / `ORGANIZATION_ID` placeholders in tracked docs).
- Confirm `CLIENT_TO_AGENT` ingress attaches at most **1 `CONTENT_AUTHZ`** policy and `AGENT_TO_ANYWHERE` egress attaches at most **4** commutative policies with NLC policies deployed in `DRY_RUN` first.
- Confirm `tests/live_smoke.txt` tests regional Model Armor templates only and leaves `floor_settings_mutated == False`.
- Confirm Cloud DLP finding counts use `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` (`L2`).

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Failure Mode | Symptom Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- | :--- |
| **`HTTP 403` on Model Armor templates (`l05_4` Break-It)** | `PermissionDenied` on `CreateTemplate` / `SanitizeUserPrompt` | Pointed client at global `modelarmor.googleapis.com` | Use regional `modelarmor.<LOCATION>.rep.googleapis.com` (and PSC inside VPCs) |
| **`ImportError` on `ModelArmorPlugin` (`CL-169`)** | `cannot import name 'ModelArmorPlugin' from 'google.adk.plugins'` | Wrong module path | Import from `google.adk.integrations.model_armor` |
| **DLP `AttributeError: 'TransformationSummary' has no attribute 'count'` (`L2`)** | Crash inside DLP `after_tool_callback` | Accessed `s.count` instead of iterating `s.results` | Aggregate with `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` |
| **Gateway rejects second ingress policy (`l05_3` Break-It)** | Validation failure on `CLIENT_TO_AGENT` import | Attached both Model Armor and NLC Semantic Governance on ingress | Keep max `1` `CONTENT_AUTHZ` on ingress (Model Armor); move NLC to `AGENT_TO_ANYWHERE` egress (`<= 4` unordered) |
| **Semantic Governance rejects CEL rule (`l05_3` Break-It)** | Invalid constraint syntax | Supplied CEL expression instead of Natural Language Constraint | Write plain English NLC for Semantic Governance; put CEL in IAM UAP / IAP |
| **Cannot attach `agent_gateway_config` (`l05_1` Break-It)** | Runtime rejects gateway binding | Reasoning Engine created without `identity_type=AGENT_IDENTITY` | Recreate engine with `identity_type=AGENT_IDENTITY` at creation and re-apply IAM grants |
| **IMAGE `ByteDataItem` fails in `us-central1`** | Regional API rejects `IMAGE` media type | `IMAGE` screening is Preview on `us` and `eu` multi-regions only | Route image attachments to `us` or `eu` regional REP endpoint (`1` image/req, `69 B`–`4 MB`) |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Security Requirement | Primary Control Plane | Complementing App Layer | Mandatory Guardrail |
| :--- | :--- | :--- | :--- |
| **Eliminate static SA keys & impersonation** | IAM `AGENT_IDENTITY` (SPIFFE + 24h X.509 mTLS + DPoP) | `GcpAuthProvider` + `SecretManagerClient` | Declare `AGENT_IDENTITY` at engine creation |
| **Block inbound prompt injection** | Ingress Agent Gateway (`CLIENT_TO_AGENT`, `1` `CONTENT_AUTHZ`) | Regional `ModelArmorPlugin` (`block_on_screening_failure=True`) | Never mutate global Floor Settings in smoke |
| **Redact PII in tool outputs & attachments** | Regional Cloud DLP templates (`infra/main.tf`) | Two-gap callback (**DLP-before-Model-Armor repo rule**) | Aggregate via `L2` nested `s.results` sum |
| **Govern multi-cloud agent egress** | Preview Cross-Cloud 3-Plane Gateway + **AIR Sidecar** | `AgentRegistry` (`v1`) bindings + NLC (`DRY_RUN` first) | Assume unordered evaluation across up to `4` egress policies |

- **Safe Live Smoke Enforcement:** `tests/live_smoke.txt` tests regional Model Armor templates (`l05_4`) tracked in `adk_lab.ledger` and torn down immediately — **zero** global floor-setting mutations and **zero** live org-admin CAA changes.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Review Questions

1. **Gateway Policy Architecture:** Your security architect wants BOTH Model Armor prompt-injection filtering AND an NLC Semantic Governance policy enforcing data-residency intent on your agent's ingress gateway (`CLIENT_TO_AGENT`). Why will deployment fail, and how do you redesign it?

<details>
<summary>Worked Solution</summary>

`CLIENT_TO_AGENT` ingress gateways allow at most **`1` `CONTENT_AUTHZ` policy** (Model Armor **XOR** Semantic Governance). Keep deterministic Model Armor on ingress to block prompt injection immediately (`~42 ms`), and attach NLC Semantic Governance (alongside IAP/UAP CEL and Agent Registry bindings — up to `4` policies evaluated in unordered fashion) on the `AGENT_TO_ANYWHERE` egress gateway.

</details>

2. **DPoP Past the Gateway:** Once an Egress Agent Gateway terminates mTLS to inspect outbound tool calls, how does Context-Aware Access still prevent a stolen bearer token from being replayed?

<details>
<summary>Worked Solution</summary>

Using **RFC 9449 DPoP**: the `AGENT_IDENTITY` runtime signs an **authorization DPoP proof** bound to the access token, and the Egress Agent Gateway mints a **resource DPoP proof** bound to the same agent pool key. Context-Aware Access verifies both DPoP proofs cryptographically against the agent pool key before granting access to the downstream API.

</details>

3. **Model Armor Endpoint & Two-Gap Forensics:** An engineer sees `HTTP 403` when calling `SanitizeUserPrompt` on `modelarmor.googleapis.com`, and notices that after fixing the endpoint, customer emails inside BigQuery tool outputs cause tool errors instead of redacted summaries. Explain both fixes.

<details>
<summary>Worked Solution</summary>

1. Global `modelarmor.googleapis.com` is exclusively for Floor Settings — switch all template and sanitize calls to regional `modelarmor.<LOCATION>.rep.googleapis.com` (routed over PSC inside VPCs).
2. ADK `2.15.0`'s `ModelArmorPlugin` blocks tool outputs rather than de-identifying them (and skips binary `ByteDataItem`s). Attach `l05_4`'s two-gap callback to run Cloud DLP de-identification **before** regional Model Armor (explicitly documented as our repository blueprint rule) and aggregate DLP counts via `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)`.

</details>

4. **Creation-Time Identity Lock:** An ops engineer deploys a Reasoning Engine without `identity_type=AGENT_IDENTITY`, grants IAM roles to its default SA, and tries to patch `agent_gateway_config` onto the running engine. What happens?

<details>
<summary>Worked Solution</summary>

Attachment fails because `agent_gateway_config` strictly requires `identity_type="AGENT_IDENTITY"`, and `AGENT_IDENTITY` cannot be added retroactively to an existing Reasoning Engine. You must recreate the engine with `identity_type=AGENT_IDENTITY` from the start and grant least-privilege IAM roles to the newly minted SPIFFE `principal://` URI.

</details>

### Official References & Go Deeper

- [ADK Agent Identity Integration](https://adk.dev/integrations/agent-identity/)
- [IAM Agent Identity Overview](https://docs.cloud.google.com/iam/docs/agent-identity-overview)
- [Context-Aware Access for Agent Security](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security)
- [ADK Secret Manager Integration](https://adk.dev/integrations/secret-manager/)
- [Google Cloud Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [Agent Registry: Manage Bindings](https://docs.cloud.google.com/agent-registry/manage-bindings)
- [Agent Gateway Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/agent-gateway-overview)
- [Set Up Agent Gateway](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-agent-gateway)
- [Cross-Cloud Agent Gateway Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agents/governance/agent-gateway-cross-cloud/overview)
- [Configure Semantic Governance Policies](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/policies/configure-semantic-governance)
- [ADK Model Armor Integration](https://adk.dev/integrations/model-armor/)
- [Model Armor: Sanitize Prompts and Responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)
- [Model Armor: Configure Floor Settings](https://docs.cloud.google.com/model-armor/configure-floor-settings)
- [Model Armor and Agent Gateway Integration](https://docs.cloud.google.com/model-armor/model-armor-agent-gateway-integration)
- **Sibling Workshop Deep Dives:** [`workshops/model-armor/04_framework_integrations_vertex_adk_langchain/README.md`](../../model-armor/04_framework_integrations_vertex_adk_langchain/README.md) · [`workshops/model-armor/05_platform_and_edge_integrations/README.md`](../../model-armor/05_platform_and_edge_integrations/README.md)
- **First-Principles Learning Track:** [`learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb`](../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
