---
marp: true
theme: default
paginate: true
---

# Google ADK Advanced — Deck 03
## Zero-Trust Governance, Multimodal Agents & Stage 3 Capstone (Modules M05–M07 + `studio/`)

- **Stage 3 Culmination:** Agent Identity, Agent Registry, Agent Gateway, Cross-Cloud AIR, Regional Model Armor + Repo DLP-First Rule, Live Voice, A2UI, Ambient Triggers, Multi-Run Eval, and **Governance Studio (`127.0.0.1:8086`)**
- **Runtime:** Python 3.12 · `uv` · `google-adk==2.15.0` · Vertex AI
- **Author:** Eri Santos (`Apache-2.0`)
- **Companions:** [Cheatsheet 05](../cheatsheets/05_identity_registry_and_agent_gateway_matrix.md) | [Cheatsheet 06](../cheatsheets/06_model_armor_layers_and_endpoints.md) | [Cheatsheet 07](../cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md)

---

## Agent Identity: SPIFFE Principals & Creation-Time Lock (`l05_1`)

- IAM Agent Identity (**GA**; Agent Runtime integration **Preview**) grants each agent a dedicated, non-impersonable SPIFFE principal with zero static keys:
  - Org: `principal://agents.global.org-ORGANIZATION_ID.system.id.goog/resources/aiplatform/projects/PROJECT_NUMBER/locations/LOCATION/reasoningEngines/ENGINE_ID`
  - Project: `principal://agents.global.proj-PROJECT_NUMBER.system.id.goog/...`
- **Creation-Time Lock:** Must set `identity_type=AGENT_IDENTITY` in SDK `v1beta1` or `.agent_engine_config.json` **at creation** — cannot be added later; recreate invalidates old IAM bindings.
- Pair `CredentialManager.register_auth_provider(GcpAuthProvider())` with `SecretManagerClient` (`roles/secretmanager.secretAccessor`) so secrets never touch disk or `.env`.

---

## Context-Aware Access: 24h X.509 mTLS & RFC 9449 DPoP (Conceptual)

*Taught conceptually (requires org-admin Context-Aware Access setup; no live lab).*

- **Auto-Rotated 24-Hour X.509 Certificate:** Provisioned and rotated automatically by Google for each `AGENT_IDENTITY` runtime.
- **mTLS Hop Protection:** Authenticates runtime connections to Google APIs and Agent Gateway cryptographically.
- **RFC 9449 DPoP Proofs Past Gateway:**
  1. Runtime signs an **authorization DPoP proof** bound to its access token.
  2. Egress Agent Gateway terminates mTLS, enforces policy, and mints a **resource DPoP proof** bound to the same agent pool key.
  3. CAA verifies both proofs match, neutralizing stolen bearer tokens past TLS termination.

---

## Google Cloud `AgentRegistry` (`v1` GA) & Auto-Registration (`l05_2`)

- **Clean Write/Read Split:** Writable `services/*` (`<= 10 KB` `agent-card.json` / `toolspec.json`) syncs read-only discovery views `agents/*`, `mcpServers/*`, and `endpoints/*`.
- **Governed Bindings (`bindings/*`):** Map source URN (`urn:agent:...`) -> target URN (`urn:mcp:...`) with `--auth-provider-binding` and least-privilege OAuth scopes.
- **Zero-Touch Auto-Registration:**
  - Vertex AI Agent Runtime: automatic.
  - Cloud Run: `--functional-type=mcp-server`.
  - GKE: annotation `registry.gke.io/functional-type: "MCP_SERVER"`.
- **ADK Client:** `AgentRegistry(project_id, location)` -> `get_remote_a2a_agent()`, `get_mcp_toolset()`, `search_agents()`, `search_mcp_servers()`.

---

## Agent Gateway: Ingress (`1`) vs. Egress (`<= 4`) & NLC Policies (`l05_3`, Preview)

| Dimension | Ingress (`CLIENT_TO_AGENT`) | Egress (`AGENT_TO_ANYWHERE`) |
| :--- | :--- | :--- |
| **Policy Hard Limit** | **Max `1` `CONTENT_AUTHZ`** (Model Armor **XOR** NLC) | **Up to `4` custom authz**, **unordered evaluation** |
| **Identity Prerequisite** | Strictly requires `identity_type="AGENT_IDENTITY"` | Strictly requires `identity_type="AGENT_IDENTITY"` |
| **Billing & Transport** | `ext_proc` `FULL_DUPLEX_STREAMED`; `15k` calls / `\$0.085` vCPU-hr | Cloud Run: `--ambient-networking --vpc-egress=all --functional-type=agent --identity-type=agent-identity` |

- **Semantic Governance (`gcloud beta ai semantic-governance-policies`):** **Natural Language Constraints (NLC) ONLY**, evaluated by an LLM (`DRY_RUN` first). **NEVER CEL** (CEL belongs to IAM UAP / `iap.resources.egressViaIAP`).

---

## Preview Cross-Cloud Agent Gateway: 3-Plane & AIR Sidecar

```mermaid
flowchart LR
    P1["Plane 1: SaaS Management<br/>Agent Registry · Model Armor<br/>IAP · WIF · Observability"] <--> P2["Plane 2: xDS Control<br/>agent-governance-cross-cloud-controller"]
    P2 -->|"xDS Policy Stream"| ENVOY["Plane 3: Satellite Envoy<br/>GCPAgentGateway (v1alpha1)"]
    P1 <-->|"WIF + SDS Certs"| AIR["AIR Sidecar<br/>(SPIFFE + mTLS)"]
    AIR <--> ENVOY
```

- Extends uniform Google Cloud agent governance to EKS, AKS, and on-prem CNCF Kubernetes clusters via `GCPAgentGateway` (`networkservices.googleapis.com/v1alpha1`) + the **Agent Identity Runtime (AIR) sidecar**.

---

## Model Armor Defense-in-Depth & Repository DLP-First Rule (`l05_4`)

- **Endpoint Rule:** Regional `modelarmor.<REGION>.rep.googleapis.com` (PSC required in VPC) for **ALL** templates & sanitize calls; global `modelarmor.googleapis.com` **exclusively** for Floor Settings (HTTP `403` on templates; **NEVER mutated in live smoke**).
- **ADK `2.15.0` `ModelArmorPlugin`** (`google.adk.integrations.model_armor`, `CL-169`) + **Two-Gap Callback:**
  1. **Gap 1:** Plugin screens text only -> callback screens `ByteDataItem` (`69 B`–`4 MB`, `65,536` tokens, `< 3` words `NO_MATCH_FOUND`, `IMAGE` Preview `us`/`eu` only).
  2. **Gap 2:** Plugin blocks tool outputs without redacting -> callback runs Cloud DLP de-id (`L2` count: `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)`).
- **Explicit Blueprint Label:** Running **Cloud DLP before Model Armor** is a **repository blueprint rule**, not an official Model Armor API requirement.

---

## Live Voice (`gemini-3.8-live`) & Generative UI (`UiWidget`) (`l06_1`–`l06_2`)

- **Bidirectional Live Voice (`l06_1`):**
  - `LiveRequestQueue` + `Runner.run_live()` + `StreamingMode.BIDI` streaming `16 kHz` PCM WAV (`data/thelook_voice_query.wav`) to **regional `gemini-3.8-live`** (`GOOGLE_CLOUD_REGION=us-central1`, NOT `global`).
  - 5-minute voice briefing economics (`25` audio tok/s): `\$0.0225` input audio (`\$3/1M`) + `\$0.0900` output audio (`\$12/1M`) = **`\$0.1125`** audio subtotal; enable `context_window_compression`.
- **Generative UI / A2UI (`l06_2`):**
  - Emit declarative `UiWidget(id, provider="mcp", payload={"resource_uri": "ui://...", ...})` via `tool_context.render_ui_widget()` for safe native rendering in `adk web`.

---

## Ambient Event-Driven Agents: Pub/Sub & Eventarc OIDC Push (`l06_3`)

- Turn headless TheLook anomaly triage agents into secure webhook services on Cloud Run or `adk api_server`:
  ```bash
  adk api_server --host 127.0.0.1 --port 8000 \
    --trigger_sources pubsub,eventarc \
    --trigger_oidc_audience "https://thelook-ambient-service.run.app" \
    --trigger_oidc_service_accounts "pubsub-invoker@your-gcp-project-id.iam.gserviceaccount.com"
  ```
- Exposes `POST /apps/{app_name}/trigger/pubsub` and `/trigger/eventarc`.
- Fails closed: missing OIDC verifier raises `ValueError` at startup; unauthenticated requests return **`HTTP 401`** before touching the LLM.

---

## Systematic Evaluation: `AgentEvaluator` & `MultiRunConfig` (`l07_1`)

- Use strictly public ADK `2.15.0` evaluation APIs (`AgentEvaluator` + `MultiRunConfig`) — never private internal evaluator facades.
- **Why Single-Run CI Flakes:** At `85%` true pass rate over `20` golden cases:
  - `num_runs=1`: 95% CI half-width = `±15.6 pp` (`~\$0.10`).
  - **`num_runs=5`**: 95% CI half-width shrinks **`2.24x`** to `±7.0 pp` for **`~\$0.51`** per release candidate on `gemini-3.8-flash`.
- Gate releases on both `tool_trajectory_avg_score` and rubric criteria with `max_crashed_runs=0`.

---

## Stage 3 Capstone (`l07_2`) & Governance Studio (`studio/` `:8086`)

- **Stage 3 Capstone (`l07_2`):** Combines Agent Runtime, `AGENT_IDENTITY`, Memory Bank, read-only BigQuery, Cloud DLP (repo rule) + regional `ModelArmorPlugin`, A2A specialist, `ToolCallIntegrityPlugin`, and `BigQueryAgentAnalyticsPlugin` -> `agent_events`, graded by anti-cheater `grade.py` (`100/100`).
- **Governance Studio (`studio/app.py` via `get_fast_api_app` on `127.0.0.1:8086`):**
  1. **`/policies`:** Turn-by-turn DLP-first & regional Model Armor verdicts (`floor_settings_mutated: false`).
  2. **`/identity`:** SPIFFE principal URI, creation-time lock & Agent Registry bindings.
  3. **`/events`:** 17-column `agent_events` timeline (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`).
- Tested via `tests/test_studio.py` (`/health`, `bind_host=None` for `TestClient`, `0` native browser dialogs).

---

## Zero-Orphan Teardown Sign-Off & Stage 4 Handoff

- **Mandatory End-of-Cohort Checklist:**
  1. Run `uv run --directory workshops/google-adk-advanced python infra/teardown.py` (purges Sessions & Memory Bank `\$0.30/GiB-month` storage, regional Model Armor templates, caches, and engines).
  2. Confirm `python3 workshops/google-adk-advanced/infra/teardown.py --dry-run` reports **`0` active entries**.
  3. Run `terraform -chdir=workshops/google-adk-advanced/infra destroy` when retiring the workshop project.
- **Next Stage in the ADK Track:** Proceed to [**Google ADK Agents CLI (`workshops/google-adk-agentcli/`)**](../../google-adk-agentcli/README.md) for spec-driven scaffolding, GEPA optimization, CI/CD, multi-target deploy (Agent Runtime, Cloud Run, GKE), and Ops Console (`:8087`).

*Copyright 2026 Eri Santos (`Apache-2.0`).*
