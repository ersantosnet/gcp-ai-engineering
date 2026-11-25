# Instructor Delivery Guide — Google ADK Advanced (`google-adk-advanced`)

Operational runbook, Terraform bootstrap checklist, dual pacing schedules, **Governance Studio** (`127.0.0.1:8086`) demo script, Preview dry-run strategy, live-delivery troubleshooting matrix, safe live smoke rules, and zero-orphan teardown sign-off for **Stage 3: TheLook Governed Data Agent on Gemini Enterprise Agent Platform** (`google-adk==2.15.0`).

- **Workshop home:** [`./README.md`](./README.md)
- **Prerequisite track:** [`../google-adk-intermediate/README.md`](../google-adk-intermediate/README.md)
- **Next track:** [`../google-adk-agentcli/README.md`](../google-adk-agentcli/README.md)
- **Infrastructure runbook:** [`./infra/README.md`](./infra/README.md)
- **Governance Studio:** [`./studio/README.md`](./studio/README.md)
- **Reference hubs:** [`lectures/`](./lectures/README.md) | [`architectures/`](./architectures/README.md) | [`cheatsheets/`](./cheatsheets/README.md) | [`slides/`](./slides/README.md) | [`references/`](./references/README.md)

## 1. Pre-Class Bootstrap and Google Cloud Provisioning Checklist

Complete this sequence at least 45 minutes before cohort kickoff (or deliver the entire curriculum using `--offline` in air-gapped classrooms). Never commit `.env`, `uv.lock`, `.adk/`, `*.db`, or `.adk_lab_state.json*`.

### Environment Sync, Location Split, and Dry-Run Preview

Confirm every learner configures the **global vs. regional Vertex AI split** in `.env`:
- `GOOGLE_CLOUD_LOCATION=global` for GA Gemini 3.x/4 models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) and Flex PayGo (`l03_5`).
- `GOOGLE_CLOUD_REGION=us-central1` for `gemini-3.8-live` (`l06_1`) and all regional GCP resources (Model Armor REP `modelarmor.us-central1.rep.googleapis.com`, Cloud DLP, Agent Runtime, Pub/Sub, Eventarc, Cloud Run).
- Both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, plus `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.

```bash
# 1. Sync isolated Python 3.12 virtualenv with google-adk 2.15.0 + adk-lab + google-cloud-dlp
uv sync --directory workshops/google-adk-advanced

# 2. Verify Vertex AI ADC, enabled APIs, and active GA models (masked project output)
uv run --directory workshops/google-adk-advanced python -m adk_lab.preflight

# 3. Preview Terraform and regional bootstrap actions with zero cloud calls
python3 workshops/google-adk-advanced/infra/bootstrap.py --dry-run

# 4. Provision Google Cloud resources (bootstrap.py prefers GOOGLE_CLOUD_REGION over global)
uv run --directory workshops/google-adk-advanced python infra/bootstrap.py --apply
```

### Terraform Quota Billing & Regional Bootstrap Notes

1. **Billing-project override (`L1`):** Both `provider "google"` and `provider "google-beta"` in `infra/main.tf` set `user_project_override = true` and `billing_project = var.project_id` so ADC quota attribution succeeds cleanly across Secret Manager, DLP, Eventarc, and Model Armor APIs.
2. **Regional preference:** `infra/bootstrap.py` resolves regional Terraform targets from `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` rather than `GOOGLE_CLOUD_LOCATION=global`, preventing invalid `regional-global` resource locations.
3. **Preview dry-run fallback strategy:** Preview capabilities — Skill Registry (`v1alpha` in `l03_3`), Agent Sandbox (`l03_4`), Agent Runtime `AGENT_IDENTITY` integration (`l05_1`), and Agent Gateway / NLC Semantic Governance (`l05_3`) — automatically render validated, labeled dry-run manifests when a learner's project is not allowlisted, without fabricating live API success.

### Learner Pre-Flight Readiness Matrix

Verify these five learner environment invariants during the first 15 minutes of Day 1 before launching Module 01:

| Check | Command or Artifact | Expected Pass Signal | Failure Remediation |
| :--- | :--- | :--- | :--- |
| **Python 3.12 + `uv`** | `uv run --directory workshops/google-adk-advanced python --version` | `Python 3.12.x` with `google-adk==2.15.0` | Run `uv sync --directory workshops/google-adk-advanced` (never global `pip`). |
| **ADC & Masked Preflight** | `uv run --directory workshops/google-adk-advanced python -m adk_lab.preflight` | Exit `0`, masked project ID, active APIs & GA models | Run `gcloud auth application-default login` and verify `.env` variables. |
| **Global vs. Regional Split** | Inspect local `.env` | `GOOGLE_CLOUD_LOCATION=global` and `GOOGLE_CLOUD_REGION=us-central1` | Copy `.env.example` and keep `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`. |
| **Offline CI Mode Parity** | `python3 tools/run_workshop_scripts.py --workshop google-adk-advanced` | `0 FAIL`, `0 TIMEOUT`, zero unexpected deprecations | Re-sync `adk-lab` via `uv sync` and confirm zero stale `.pyc` caches. |
| **Loopback Port Forwarding** | `adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced` | Browser reaches `http://127.0.0.1:8000` showing `m01`–`m07` | Bind `127.0.0.1` only (never `0.0.0.0`); verify VS Code SSH forward. |

### Mandatory Google Cloud APIs and Least-Privilege IAM (`infra/main.tf`)

Every API and role below mirrors `workshops/google-adk-advanced/infra/main.tf` and `workshops/google-adk-shared/infra/modules/base/`. The runtime service account `adk-advanced-rt` is **keyless** (zero static JSON keys exported).

| Google Cloud API | Least-Privilege Role (`infra/main.tf`) | Provisioned Resource / Workshop Purpose |
| :--- | :--- | :--- |
| `aiplatform.googleapis.com` | `roles/aiplatform.user` | Vertex AI Gemini models (`global` & `gemini-3.8-live` regional), Context Cache, Agent Runtime Sessions, Memory Bank, RAG Engine |
| `bigquery.googleapis.com` | `roles/bigquery.jobUser`, `roles/bigquery.dataEditor` | `bigquery-public-data.thelook_ecommerce` queries, 7-day expiring `adk_workshop` & `agent_analytics` (`agent_events`) datasets, Data Agents |
| `storage.googleapis.com` | `roles/storage.objectAdmin` | UBLA + PAP enforced GCS bucket `<project>-adk-advanced` (7-day lifecycle; uploads synthetic `data/thelook_policies/*.md` for RAG) |
| `serviceusage.googleapis.com` | `roles/serviceusage.serviceUsageConsumer` | Quota project billing (`user_project_override = true`) and preflight verification |
| `artifactregistry.googleapis.com` | `roles/artifactregistry.writer` | Shared Artifact Registry repository for Cloud Run A2A/MCP/Sandbox deployments |
| `modelarmor.googleapis.com` | `roles/modelarmor.user` | Regional Model Armor templates on `modelarmor.<REGION>.rep.googleapis.com` (never mutates global floor settings in smoke) |
| `dlp.googleapis.com` | `roles/dlp.user` | Cloud DLP inspect and de-identify templates backing the repository DLP-before-Model-Armor blueprint rule |
| `secretmanager.googleapis.com` | `roles/secretmanager.secretAccessor` | Placeholder secret `adk-thelook-demo-secret` for `SecretManagerClient` (`l05_1`) |
| `pubsub.googleapis.com` | `roles/pubsub.publisher`, `roles/pubsub.subscriber` | Topic `adk-thelook-ambient-events` & subscription (24h retention, 30s ack) for ambient OIDC push triggers (`l06_3`) |
| `eventarc.googleapis.com` | `roles/eventarc.publisher` | Regional Eventarc bus for ambient agent triggers (`l06_3`) |
| `run.googleapis.com` | Deployer / Cloud Run Invoker | Cloud Run OpenAPI target (`l02_1`), FastMCP server (`l02_2`), A2A server (`l02_3`), and Cloud Run Sandbox (`l03_4`) |
| `agentregistry.googleapis.com` | Registry Viewer / Editor | `AgentRegistry` (`v1`) agent/MCP discovery and bindings (`l02_4`, `l05_2`) |
| `networkservices.googleapis.com` | Network Services Admin (Preview) | Agent Gateway ingress/egress manifests (`l05_3`, dry-run safe when non-allowlisted) |
| `networksecurity.googleapis.com` | Network Security Admin (Preview) | Service Extensions / Authz policies paired with Agent Gateway (`l05_3`) |
| `spanner.googleapis.com` *(Optional)* | Spanner Database Reader (`enable_spanner=false`) | Optional `l04_5` (`FREE_INSTANCE` trial default when enabled; strictly excluded from `tests/live_smoke.txt`) |

## 2. Complete Reference Hub Matrix

Distribute these companion links at cohort start so learners have theory, ADRs, copy-paste syntax, slides, and verified official documentation alongside every lab:

| Hub Directory | Artifacts Included | Facilitation Use |
| :--- | :--- | :--- |
| [`lectures/`](./lectures/README.md) | [`01`](./lectures/01_custom_base_agents_durable_resumability_and_hitl.md), [`02`](./lectures/02_enterprise_protocols_openapi_mcp_server_and_a2a.md), [`03`](./lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md), [`04`](./lectures/04_agent_runtime_sessions_memory_bank_rag_and_data_agents.md), [`05`](./lectures/05_zero_trust_identity_registry_gateway_and_model_armor.md), [`06`](./lectures/06_live_voice_generative_ui_and_ambient_event_agents.md), [`07`](./lectures/07_agent_evaluation_stage3_capstone_and_governance_studio.md) | Pre-read / post-class textbook chapters embedding all seven dual-panel PNG charts (`assets/01_*.png`..`07_*.png`) |
| [`architectures/`](./architectures/README.md) | [`00`](./architectures/00_advanced_track_blueprint.md), [`01`](./architectures/01_custom_base_agent_and_durable_resumability_topology.md), [`02`](./architectures/02_openapi_mcp_server_and_a2a_federation_topology.md), [`03`](./architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md), [`04`](./architectures/04_runtime_sessions_memory_bank_rag_and_spanner_topology.md), [`05`](./architectures/05_zero_trust_identity_gateway_cross_cloud_and_model_armor_topology.md), [`06`](./architectures/06_live_voice_a2ui_and_ambient_triggers_topology.md), [`07`](./architectures/07_evaluation_stage3_capstone_and_governance_studio_topology.md) | System topology reviews, Cross-Cloud AIR & SPIFFE/mTLS/DPoP whiteboard discussions, and ADR sign-offs |
| [`cheatsheets/`](./cheatsheets/README.md) | [`01`](./cheatsheets/01_app_runconfig_resumability_and_base_agent.md), [`02`](./cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md), [`03`](./cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md), [`04`](./cheatsheets/04_agent_runtime_service_uris_and_knowledge_backends.md), [`05`](./cheatsheets/05_identity_registry_and_agent_gateway_matrix.md), [`06`](./cheatsheets/06_model_armor_layers_and_endpoints.md), [`07`](./cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md) | Keep open beside the IDE during `exercise.py` coding blocks |
| [`slides/`](./slides/README.md) | [`Deck 01`](./slides/01_durable_agents_and_enterprise_protocols_deck.md), [`Deck 02`](./slides/02_context_plugins_sandboxes_and_knowledge_backends_deck.md), [`Deck 03`](./slides/03_zero_trust_governance_multimodal_and_capstone_deck.md) | Projected instructor decks (`12` slides each; exportable via Marp CLI) |
| [`references/`](./references/README.md) | [`references/README.md`](./references/README.md) | Complete module-grouped official ADK `2.15.0`, A2A, Agent Skills, and Google Cloud reference catalog |

## 3. Dual Delivery Schedules

### Option A — 2-Day Standard Schedule (`13–15 Hours`, Full 26-Lesson Cohort + Studio)

| Session Block | Duration | Deck & Modules | Hands-On Labs & Conceptual Walkthroughs | Checkpoint Gate |
| :--- | :---: | :--- | :--- | :--- |
| **Day 1 AM — Setup & M01** | `2.0 h` | Setup + Deck 01 (`M01`) | `preflight`, `bootstrap`, `l01_1`–`l01_3` | Cascade saves `86.0%` vs. all-Argon; Turn 2 payload HITL resumes after restart |
| **Day 1 Mid — M02** | `2.0 h` | Deck 01 (`M02`) | `l02_1`–`l02_4` (+ prose review of `APIHubToolset` & deprecated `ApiRegistry`) | `OpenAPIToolset` SSRF guard blocks loopback; `to_a2a` card resolved via `AgentRegistry` |
| **Day 1 PM — M03** | `2.0 h` | Deck 02 (`M03`) | `l03_1`–`l03_5` (+ PT `10:1` vs. `20:1` & `ToolCallIntegrityPlugin` lecture) | Real cached tokens measured; `agent_events` written; `trafficType` checked |
| **Day 1 Late — M04** | `1.5 h` | Deck 02 (`M04`) | `l04_1`–`l04_4` (assign optional `l04_5` Spanner as self-paced extension) | `agentengine://` session persists; Memory Bank preloads profiles; Data Agent read-only |
| **Day 2 AM — M05** | `2.5 h` | Deck 03 (`M05`) | `l05_1`–`l05_4` + conceptual SPIFFE/24h X.509/mTLS/DPoP & Cross-Cloud AIR | Regional Model Armor + DLP-first repo rule verified; ingress `1` vs. egress `4` limits clear |
| **Day 2 Mid — M06** | `1.5 h` | Deck 03 (`M06`) | `l06_1`–`l06_3` | Prerecorded WAV streamed via `LiveRequestQueue`; `UiWidget` rendered; OIDC push verified |
| **Day 2 PM — M07, Studio & Teardown** | `2.5 h` | Deck 03 (`M07`, `studio/`) | `l07_1`, Capstone `l07_2` + `grade.py`, Governance Studio `:8086` demo, `teardown.py` | `grade.py --offline --target solution.py` -> `100/100`; `test_studio.py` passes; `0` active ledger entries |

### Option B — 1-Day Express Schedule (`8.0 Hours`, Principal / Staff Track)

Prioritize high-impact live demos in class and assign remaining labs as self-paced exercises:

1. **09:00–10:15 (`1.25 h`) — Preflight, M01 & M02 Core:** `preflight`, `l01_1`, `l01_2`, `l02_3` (`to_a2a`), `l02_4` (`AgentRegistry` -> `RemoteA2aAgent`). Self-paced: `l01_3`, `l02_1`, `l02_2`.
2. **10:30–12:15 (`1.75 h`) — M03 & M04 Core:** `l03_1` (caching/compaction), `l03_2` (`agent_events` + `ToolCallIntegrityPlugin` overview), `l03_5` (Flex/Priority PayGo + PT `10:1`/`20:1`), `l04_1`–`l04_2` (Sessions & Memory Bank). Self-paced: `l03_3`, `l03_4`, `l04_3`–`l04_5`.
3. **13:15–15:15 (`2.00 h`) — M05 Zero-Trust Governance:** `l05_1` (`AGENT_IDENTITY` + `SecretManagerClient`), `l05_3` (Agent Gateway ingress/egress & NLC dry-run + Cross-Cloud AIR & SPIFFE/DPoP walkthrough), `l05_4` (regional `ModelArmorPlugin` + 2-gap callback + DLP-first repo rule). Self-paced: `l05_2`.
4. **15:30–17:30 (`2.00 h`) — M06, Stage 3 Capstone, Governance Studio & Teardown:** `l06_3` (ambient OIDC triggers), Capstone `l07_2` + `grade.py`, live **Governance Studio (`127.0.0.1:8086`)** walkthrough, and mandatory `infra/teardown.py --dry-run` sign-off. Self-paced: `l06_1`, `l06_2`, `l07_1`.

## 4. Governance Studio (`studio/` on `127.0.0.1:8086`) Live Demo Script

Governance Studio wraps the Stage 3 capstone (`l07_2_capstone_governed_data_agent`) using ADK's `get_fast_api_app(..., web=False, host="127.0.0.1", port=8086)`. Follow this 10-minute facilitation script:

1. **Pre-demo automated check:** Run `workshops/google-adk-advanced/.venv/bin/pytest workshops/google-adk-advanced/tests/test_studio.py -q` to confirm `/health`, `/`, `/policies`, `/identity`, `/events`, zero non-loopback bindings, and zero native browser dialogs (`alert`/`confirm`/`prompt`).
2. **Launch strictly on loopback (auto-forwarded by VS Code Remote SSH on Cloudtop):**
   ```bash
   ADK_OFFLINE=1 uv run --directory workshops/google-adk-advanced python -m studio.app
   ```
   Open `http://127.0.0.1:8086` in the browser (never bind `0.0.0.0`).
3. **Walkthrough View 1 (`/policies` — Policy Decisions per Turn):** Submit a prompt containing synthetic PII (`alice@example.com`) and a prompt-injection probe through the interactive turn-screening form. Point out the inline `<div role="status">` banner showing Cloud DLP de-identification running **before** regional Model Armor screening (explicitly calling out the repository blueprint rule) and confirming `floor_settings_mutated: false`.
4. **Walkthrough View 2 (`/identity` — Identity & Registry Bindings):** Inspect the SPIFFE principal pattern (`principal://agents.global.org-ORGANIZATION_ID.system.id.goog/...`), creation-time `AGENT_IDENTITY` lock, and Agent Registry source-to-target URN bindings (`urn:agent:...` -> `urn:mcp:...`).
5. **Walkthrough View 3 (`/events` — `agent_events` Timeline):** Inspect turn-by-turn latency and event-type rows matching the 17-column `BigQueryAgentAnalyticsPlugin` schema, confirming `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` keeps raw message content out of default telemetry spans.

## 5. Live-Delivery Troubleshooting Matrix

Keep this 10-row diagnostic matrix handy during classroom delivery to resolve ADK `2.15.0` and live Google Cloud issues immediately:

| # | Observed Error / Warning | Root Cause | Immediate Instructor Fix |
| :-: | :--- | :--- | :--- |
| **1** | `RunConfig.service_tier="flex"` silently ignored on `l03_5` | `service_tier` applies ONLY on the interactions API path; `generate_content` ignores it | Pass HTTP headers `X-Vertex-AI-LLM-Shared-Request-Type: flex` (+ `X-Vertex-AI-LLM-Request-Type: shared`), set `GOOGLE_CLOUD_LOCATION=global`, use `gemini-3.8-flash` (not `gemini-4-argon`), and assert `trafficType == "ON_DEMAND_FLEX"`. |
| **2** | HTTP `403` calling Model Armor templates or sanitize (`l05_4`) | Learner pointed client at global `modelarmor.googleapis.com` instead of regional REP | Switch `api_endpoint` to `modelarmor.<REGION>.rep.googleapis.com` (and use Private Service Connect inside VPCs); reserve global `modelarmor.googleapis.com` exclusively for Floor Settings. |
| **3** | Agent Gateway rejects `agent_gateway_config` attachment (`l05_3`) | Reasoning Engine was created without `identity_type=AGENT_IDENTITY` | Recreate the Reasoning Engine with `identity_type=types.IdentityType.AGENT_IDENTITY` at creation time (cannot be retrofitted) and re-grant IAM bindings to the new SPIFFE ID. |
| **4** | Ingress gateway rejects second `CONTENT_AUTHZ` policy (`l05_3`) | `CLIENT_TO_AGENT` ingress allows at most **1** `CONTENT_AUTHZ` policy (Model Armor XOR NLC Semantic Governance) | Keep Model Armor on ingress and move NLC Semantic Governance to `AGENT_TO_ANYWHERE` egress (up to 4 custom authz policies in unordered evaluation). |
| **5** | `DeprecationWarning` on startup or import | Missing `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`, legacy `google.adk.tools.bigquery`, `Runner(plugins=...)`, or deprecated `ApiRegistry` (`CL-172`) | Set both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`; import `google.adk.integrations.bigquery` and `AgentRegistry`; attach plugins on `App(plugins=[...])`. |
| **6** | `OpenAPIToolset` blocks local mock Cloud Run server (`l02_1`) | ADK `2.15.0` defaults `allow_private_network_access=False` as an SSRF guard | Keep `False` in production; enable `allow_private_network_access=True` ONLY when targeting a controlled local loopback mock during lab testing. |
| **7** | `ImportError` importing `EventsCompactionConfig` or `ModelArmorPlugin` | Wrong submodule import path in ADK `2.15.0` | Import `EventsCompactionConfig` from `google.adk.apps.app` and `ModelArmorPlugin` / `ModelArmorConfig` from `google.adk.integrations.model_armor`. |
| **8** | DLP finding count `AttributeError` (`s.count`) or BigQuery MCP `403` | Reading non-existent `s.count` on DLP summary (`L2`) or passing `bigquery-public-data` as `projectId` (`L3`) | Aggregate via `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` and pass `GOOGLE_CLOUD_PROJECT` as `projectId` for managed BigQuery MCP calls. |
| **9** | Multi-branch / tool+schema demo aborts early (`L4`) or Terraform quota error (`L1`) | `RunConfig(max_llm_calls)` set too low (`< 20`), or Terraform missing billing override | Set `max_llm_calls >= 20` on multi-agent/tool+schema flows and confirm `user_project_override = true` + `billing_project = var.project_id` on both `google` and `google-beta` providers. |
| **10** | `OfflineModeRequiredError` or Spanner smoke refusal | Running without ADC and without `--offline`, or adding `l04_5` to `tests/live_smoke.txt` | Authenticate via `gcloud auth application-default login` (or pass `--offline`); keep `enable_spanner = false` and keep `l04_5` off `tests/live_smoke.txt`. |

## 6. Module-by-Module Facilitation Notes and Checkpoint Criteria

Use these talking points and lab exit criteria to pace each module cleanly across the two-day cohort:

1. **Module 01 (`m01_advanced_agents_and_durable_orchestration`, `l01_1`–`l01_3`):**
   - *Key teaching emphasis:* Contrast subclassing `BaseAgent._run_async_impl` against wrapping an `LlmAgent` prompt; walk through the 10,000-query cascade calculation (`\$25.13` blended vs. `\$180.00` all-Argon = `86.0%` savings); show why `App(resumability_config=ResumabilityConfig(is_resumable=True))` is required before cross-restart resume works.
   - *Checkpoint:* Learners observe Flash-Lite -> Flash -> Argon routing (`l01_1`), survive a simulated container restart (`l01_2`), and complete both Turn 1 pause and Turn 2 structured payload `FunctionResponse` resume (`l01_3`).
2. **Module 02 (`m02_protocols_openapi_mcp_a2a`, `l02_1`–`l02_4`):**
   - *Key teaching emphasis:* Highlight ADK `2.15.0`'s SSRF guard (`allow_private_network_access=False`), cover `APIHubToolset` and deprecated `ApiRegistry` (`CL-172` -> `AgentRegistry`) **in prose only** (never importing `ApiRegistry` in live labs), explain `to_mcp_server()`'s `_reap_orphaned_sessions()` cleanup, and show `to_a2a()` + `AgentCardBuilder` + `adk generate_agent_card --create-file` on Cloud Run.
   - *Checkpoint:* Learners confirm `OpenAPIToolset` attaches an OIDC ID token via `header_provider` (`l02_1`), `to_mcp_server` loads cleanly under `adk web` (`l02_2`), and `RemoteA2aAgent` resolves the specialist card through `AgentRegistry` (`l02_3`–`l02_4`).
3. **Module 03 (`m03_context_engineering_and_extensibility`, `l03_1`–`l03_5`):**
   - *Key teaching emphasis:* Emphasize real measured cached tokens (`ContextCacheConfig` + `EventsCompactionConfig` from `google.adk.apps.app`), walk through **Provisioned Throughput cached-token burndown (`10:1` / `0.1` on Gemini 3.x vs. `20:1` / `0.05` on Gemini 4 Argon)**, introduce `ToolCallIntegrityPlugin` (ADK `2.15.0` HMAC-SHA256 function-call signing) alongside `BigQueryAgentAnalyticsPlugin` -> `agent_events`, and highlight the `RunConfig.service_tier` (interactions-only) vs. PayGo HTTP header trap (`X-Vertex-AI-LLM-Shared-Request-Type: flex` + `global` endpoint + `trafficType` assertion).
   - *Checkpoint:* Learners inspect `agent_events` rows (`l03_2`), validate Skill Registry scan policies (`l03_3`), compare `AgentEngineSandboxCodeExecutor` vs. `CloudRunSandboxCodeExecutor` (`l03_4`), and verify `ON_DEMAND_FLEX` / `ON_DEMAND_PRIORITY` headers (`l03_5`).
4. **Module 04 (`m04_state_memory_and_knowledge`, `l04_1`–`l04_5`):**
   - *Key teaching emphasis:* Distinguish session state (`VertexAiSessionService`, `agentengine://`) from cross-session semantic memories and typed profiles (`VertexAiMemoryBankService`, `PreloadMemoryTool`, `LoadMemoryTool`, `VertexAiLoadProfilesTool` from `google.adk.tools.vertex_ai_load_profiles_tool`), ground policies with `VertexAiRagRetrieval`, enforce read-only `DataAgentToolset` (`enable_data_agent_modification=False`, `max_query_result_rows=50`), and explain why optional `l04_5` (`SpannerToolset` + `SpannerToolSettings` + `gemini-embedding-2`) remains opt-in and off `live_smoke.txt`.
   - *Checkpoint:* Learners verify session reload across runner instances (`l04_1`), cross-session Memory Bank recall (`l04_2`), policy chunk retrieval (`l04_3`), and read-only BigQuery Data Agent queries (`l04_4`).
5. **Module 05 (`m05_governance_and_security`, `l05_1`–`l05_4`):**
   - *Key teaching emphasis:* Walk through the **creation-time `AGENT_IDENTITY` lock** and conceptual **SPIFFE / 24-hour X.509 mTLS / RFC 9449 DPoP** flow (explicitly explaining why org-admin CAA is taught conceptually with no lab); contrast **Ingress (`CLIENT_TO_AGENT`, max 1 `CONTENT_AUTHZ`: Model Armor XOR NLC Semantic Governance)** vs. **Egress (`AGENT_TO_ANYWHERE`, up to 4 unordered custom authz policies)**; present the Preview **Cross-Cloud Agent Gateway 3-plane + AIR sidecar** architecture; and verify ADK `2.15.0` `ModelArmorPlugin` plus the two-gap callback (`ByteDataItem` + tool-output DLP) while labeling **Cloud DLP before Model Armor** explicitly as a **repository blueprint rule**.
   - *Checkpoint:* Learners validate `GcpAuthProvider` + `SecretManagerClient` (`l05_1`), `AgentRegistry` bindings (`l05_2`), NLC-only `DRY_RUN` gateway manifests rejecting CEL (`l05_3`), and regional Model Armor prompt/response/tool-output screening (`l05_4`).
6. **Module 06 (`m06_multimodal_and_event_driven_agents`, `l06_1`–`l06_3`):**
   - *Key teaching emphasis:* Highlight why `gemini-3.8-live` runs regionally (`GOOGLE_CLOUD_REGION=us-central1`) rather than on `global`, walk through the 5-minute voice cost split (`\$0.0225` input audio + `\$0.0900` output audio), demonstrate `UiWidget(provider="mcp")` rendering in `adk web`, and verify OIDC JWT audience validation on `/apps/{app_name}/trigger/*`.
   - *Checkpoint:* Learners stream `data/thelook_voice_query.wav` through `LiveRequestQueue` (`l06_1`), render a declarative KPI widget (`l06_2`), and verify `200` authenticated vs. `401` unauthenticated Pub/Sub and Eventarc push triggers (`l06_3`).
7. **Module 07 (`m07_quality_and_capstone`, `l07_1`–`l07_2`) and Governance Studio (`studio/`):**
   - *Key teaching emphasis:* Show why `MultiRunConfig(num_runs=5)` cuts 95% confidence-interval width by `2.24x` for `~\$0.51` per release candidate on `gemini-3.8-flash` (avoiding private internal evaluator classes); have learners run `grade.py --offline --target exercise.py` first (`< 100`, `exit 1`) before completing the Stage 3 capstone and running Governance Studio on `127.0.0.1:8086`.
   - *Checkpoint:* `grade.py --offline --target solution.py` scores `100/100` (`exit 0`), `tests/test_studio.py` passes, and all three Studio views render cleanly.

## 7. Preview Feature Dry-Run Strategy

Four advanced lessons touch Google Cloud **Preview** or **Limited Preview** surfaces that require allowlisting on customer projects. Never skip these lessons in class — use the deterministic dry-run contract below:

| Lesson | Preview Surface | Behavior When Project Is Not Allowlisted | Automated Verification Test |
| :--- | :--- | :--- | :--- |
| `l03_3` | Agent Registry Skills (`v1alpha`) & scan policies | Renders valid ZIP/YAML skill bundle + `ENABLED_BLOCKING` scan manifest with `[dry-run]` label | `tests/test_preview_manifests.py` |
| `l03_4` | `AgentEngineSandboxCodeExecutor` (gVisor) | Falls back to labeled dry-run manifest; learners can still run GA `CloudRunSandboxCodeExecutor` | `tests/test_preview_manifests.py` |
| `l05_1` | Agent Runtime `AGENT_IDENTITY` integration (IAM GA) | Validates `.agent_engine_config.json` creation-time lock + runs GA `SecretManagerClient` live | `tests/test_preview_manifests.py` |
| `l05_3` | Agent Gateway (`CLIENT_TO_AGENT` / `AGENT_TO_ANYWHERE`) & NLC Semantic Governance | Validates `ext_proc` `FULL_DUPLEX_STREAMED`, ingress `<= 1` / egress `<= 4` bounds, NLC-only `DRY_RUN` rejecting CEL | `tests/test_preview_manifests.py` |

## 8. Safe Live Smoke Guardrails, Cost Bounds, and Teardown Sign-Off

### Mandatory Safe-Default Live Smoke Rules

1. **Regional Model Armor templates ONLY:** `l05_4` creates and tears down ephemeral regional templates on `modelarmor.<REGION>.rep.googleapis.com`. **NEVER** mutate project-wide global Model Armor floor settings during classroom or CI live smoke runs.
2. **Spanner excluded from live smoke:** Optional lesson `l04_5_spanner_operational_data_and_vector_search` stays off `tests/live_smoke.txt` and `enable_spanner = false` in `infra/variables.tf`.
3. **Preview dry-run resilience:** `l03_3`, `l03_4`, and `l05_3` degrade to validated, labeled dry-run manifests when allowlist entitlements are absent.
4. **Quota pacing:** Serialize deploy-heavy live smoke tests (`l04_1`, `l04_2`, `l07_2`) to stay comfortably below the 90 QPM Agent Runtime control-plane quota.

### Cost Bounds and Teardown Sign-Off

- **Offline classroom / CI:** `\$0.00` (`ScriptedLlm` v2 + `adk_lab.fakes` strictly guarded behind `--offline`).
- **Live single-learner full run:** `<\$3.50` protected by `RunConfig(max_llm_calls >= 20)` on multi-branch flows, BigQuery `maximum_bytes_billed` (`>= 10 MB`), 7-day auto-expiring buckets/datasets, and `adk_lab.usage` 90-day pricing staleness warnings (`pricing.json` retrieved `2026-11-24`).
- **Hidden storage cost warning:** Idle Agent Runtime compute is unbilled, but **Sessions and Memory Bank storage incur `\$0.30/GiB-month` until explicitly purged**. Always complete every teardown and verification step before dismissing the cohort:

```bash
# 1. Execute safe-default live smoke suite (optional instructor verification)
python3 tools/verify_workshop.py google-adk-advanced --live-gcp

# 2. Tear down all ledger-tracked ephemeral resources (engines, sessions, memories, templates, caches)
uv run --directory workshops/google-adk-advanced python infra/teardown.py

# 3. Verify zero active ledger entries remain
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run

# 4. Destroy shared workshop Terraform resources when the cohort concludes
terraform -chdir=workshops/google-adk-advanced/infra destroy

# 5. Export all three Marp instructor slide decks to HTML or PDF before class
npx @marp-team/marp-cli@latest workshops/google-adk-advanced/slides/01_durable_agents_and_enterprise_protocols_deck.md --pdf
npx @marp-team/marp-cli@latest workshops/google-adk-advanced/slides/02_context_plugins_sandboxes_and_knowledge_backends_deck.md --pdf
npx @marp-team/marp-cli@latest workshops/google-adk-advanced/slides/03_zero_trust_governance_multimodal_and_capstone_deck.md --pdf
```

### Cohort Sign-Off Checklist

- [ ] `python3 tools/verify_workshop.py google-adk-advanced --strict-docs` passes with zero errors.
- [ ] `workshops/google-adk-advanced/.venv/bin/pytest workshops/google-adk-advanced/tests -q` passes (all 26 lessons load via `AgentLoader`, Preview manifests validate, and `test_studio.py` passes).
- [ ] `python3 workshops/google-adk-advanced/infra/teardown.py --dry-run` reports `0` active ledger entries and all Sessions / Memory Bank storage is purged.
- [ ] No learner committed `.env`, `uv.lock`, `.adk/`, `*.db`, or `.adk_lab_state.json*`.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).

