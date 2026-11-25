# Module 04 — Multi-Target Deployment (`m04_deployment_targets`)

Module 04 takes the single committed Stage 4 production application (`../reference_app/`, **TheLook Analyst**) from local verification and CI/CD infrastructure (Module 03) onto Google Cloud's three production runtime targets using `agents-cli 1.15.0`. Every lesson operates on a fresh temporary copy of `reference_app/` inside `tempfile.TemporaryDirectory()` so the committed baseline remains immutable while learners deploy, harden, and validate each target.

## Why Multi-Target Deployment Matters

Production AI teams rarely run every agent on a single compute substrate:

- **Vertex AI Agent Runtime (`l04_1`)** fits teams that want managed active-only compute, native Agent Platform Sessions and Memory Bank integration, create-time Agent Identity (`--agent-identity`), optional Cloud KMS CMEK (`--key`), and direct `:streamQuery` invocation without maintaining container runtimes.
- **Cloud Run (`l04_2`)** fits teams that need custom FastAPI ASGI routes (`GET /health`, `POST /sessions`, `POST /chat` SSE), Identity-Aware Proxy (`--iap`) zero-trust browser/service authentication, Cloud SQL PostgreSQL session persistence via Secret Manager (`--secrets`), and Pub/Sub OIDC push triggers (`/apps/{app}/trigger/pubsub`).
- **GKE Autopilot + Preview GKE Agent Gateway (`l04_3`)** fits platform teams standardizing on Kubernetes Workload Identity (`iam.gke.io/gcp-service-account`), rolling revisions with instant `kubectl rollout undo`, and Layer-7 Gateway API governance (`GCPAgentGateway`, `GCPAuthzPolicy`, `GCPExtensionBinding` -> regional Model Armor).

## Module Architecture & Target Selection

```mermaid
flowchart LR
    RefApp["reference_app/ (Single Source of Truth)<br/>agents-cli-manifest.yaml + app/agent.py"]
    CLI["agents-cli 1.15.0 deploy<br/>--deployment-target & --update-env-vars"]
    AR["l04_1: Vertex AI Agent Runtime<br/>Managed :streamQuery + Sessions + CMEK (--key)"]
    CR["l04_2: Cloud Run + Triggers + IAP<br/>FastAPI ASGI + /health + Pub/Sub OIDC + Cloud SQL"]
    GKE["l04_3: GKE Autopilot + Preview Gateway<br/>Workload Identity + GCPAgentGateway CRDs (Dry-Run)"]
    Ledger["adk_lab.ledger (.adk_lab_state.json)<br/>Owner-Scoped Teardown"]

    RefApp --> CLI
    CLI --> AR
    CLI --> CR
    CLI --> GKE
    AR --> Ledger
    CR --> Ledger
```

## Target Comparison Matrix

| Dimension | Vertex AI Agent Runtime (`l04_1`) | Cloud Run (`l04_2`) | GKE Autopilot + Agent Gateway (`l04_3`) |
| :--- | :--- | :--- | :--- |
| **`agents-cli 1.15.0` target** | `--deployment-target agent_runtime` | `--deployment-target cloud_run` | `--deployment-target gke --dry-run` |
| **Compute & scaling model** | Managed active-only compute (`0.085 USD/vCPU-hr`), zero idle billing | Request-based containers (`--min-instances 0`, `--concurrency 8`) | Autopilot pods (`replicas: 2`, rolling updates + `kubectl rollout undo`) |
| **Identity & secrets** | `--agent-identity`, `--key` (CMEK on create), `--secrets` | Keyless SA or Agent Identity, `--iap`, Secret Manager `--secrets` | Workload Identity (`iam.gke.io/gcp-service-account`) + `GCPAuthzPolicy` |
| **Ingress / Egress governance** | `--agent-gateway-ingress`, `--agent-gateway-egress`, `--network-attachment` | `--ingress internal-and-cloud-load-balancing`, `--iap`, Pub/Sub OIDC | Preview `networking.gke.io/v1`: `GCPAgentGateway`, `GCPAuthzPolicy`, `GCPExtensionBinding` |
| **Session persistence** | Managed Agent Platform Sessions (`agentengine://`) | Cloud SQL PostgreSQL via `--secrets` (`postgresql+asyncpg://`) | Cloud SQL / Agent Platform Sessions |
| **Health & container hygiene** | Managed platform readiness | Multi-stage `uv` container, zero embedded `.env`, `GET /health` | Non-root `securityContext`, `readOnlyRootFilesystem`, `/health` probes |
| **R5 Live Smoke Policy** | **Included** on `tests/live_smoke.txt` (real GCP API check; full deploy opt-in via `ADK_LIVE_DEPLOY=1`) | **Included** on `tests/live_smoke.txt` (ASGI/OIDC probe + real Cloud Run API check) | **Excluded** from live smoke (`enable_gke_autopilot = false`; Terraform + dry-run YAML validation only) |

## Global vs Regional Endpoint Split

Every Module 04 target enforces the same Vertex AI routing discipline:

| Workload Plane | Environment Variable | Value | Rationale |
| :--- | :--- | :--- | :--- |
| **Gemini 3.x / 4 Publisher Models** | `GEMINI_MODEL_LOCATION` / `GOOGLE_CLOUD_LOCATION` | `global` | `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, and `gemini-embedding-2` serve on the global endpoint |
| **Regional Runtime & Infrastructure** | `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` | `us-central1` | Agent Runtime Reasoning Engines, Cloud Run services, Artifact Registry, GKE Autopilot, and regional Model Armor require a concrete region |
| **Trace Privacy Guardrail** | `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` | `false` | Prevents raw prompts and responses from being recorded in legacy ADK-owned Cloud Trace spans |

## Lessons in Module 04

| # | Lesson | Core Capabilities & Guardrails | Companion Artifacts |
| :-: | :--- | :--- | :--- |
| 4.1 | [Deploy to Vertex AI Agent Runtime](l04_1_deploy_to_agent_runtime/README.md) | `agents-cli deploy --deployment-target agent_runtime`, `--no-wait`, `--status`, `--list`, `--agent-identity`, `--key`, `--agent-gateway-ingress/egress`, `--update-env-vars ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, ledger registration before polling | `demo.py`, `exercise.py`, `solution.py`, `offline_script.json` |
| 4.2 | [Deploy to Cloud Run with Triggers and IAP](l04_2_deploy_to_cloud_run_with_triggers/README.md) | Absorbs custom FastAPI ASGI + SSE wrapper (`GET /health`, `POST /sessions`, `POST /chat`), hardened multi-stage `Dockerfile` (zero embedded `.env`, zero reserved health paths), Cloud SQL sessions, Pub/Sub OIDC push `/apps/{app}/trigger/pubsub`, and `--iap` | `demo.py`, `exercise.py`, `solution.py`, `offline_script.json` |
| 4.3 | [Deploy to GKE Autopilot and Preview Agent Gateway](l04_3_deploy_to_gke/README.md) | Workload Identity `ServiceAccount` + `Deployment` (`/health` probes, non-root `securityContext`), rolling update & rollback plan, `enable_gke_autopilot = false` check, Preview `GCPAgentGateway` / `GCPAuthzPolicy` / `GCPExtensionBinding` -> regional Model Armor | `demo.py`, `exercise.py`, `solution.py`, `offline_script.json`, `../infra/manifests/*.yaml` |

## Companion Reference Hubs

- **Deep-Dive Lecture:** [Lecture 04 — Deployment Targets: Agent Runtime, Cloud Run, and GKE Agent Gateway](../lectures/04_deployment_targets_runtime_cloud_run_and_gke_gateway.md)
- **Architecture Decision Record:** [Architecture 04 — Multi-Target Deployment and GKE Agent Gateway Topology](../architectures/04_multi_target_deployment_and_gke_agent_gateway_topology.md)
- **Quick Reference Cheatsheet:** [Cheatsheet 03 — Terraform, WIF CI/CD, and Deployment Targets](../cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md)
- **Instructor Slide Deck:** [Deck 02 — Terraform, WIF CI/CD, and Multi-Target Deployment](../slides/02_terraform_wif_cicd_and_multi_target_deploy_deck.md)
- **Official Documentation Index:** [Workshop References](../references/README.md)
- **Infrastructure & Preview Manifests:** [Infra Runbook](../infra/README.md)

## Prerequisites & Pre-Deployment Guardrails

Before deploying to any cloud runtime in Module 04, verify four baseline requirements:

1. **Bootstrap Regional Foundation:** Run `python3 workshops/google-adk-agentcli/infra/bootstrap.py --dry-run` (or `--apply` for live GCP) so Artifact Registry, Cloud Build IAM, and the keyless runtime SA (`adk-agentcli-rt`) exist in `us-central1`.
2. **Verify `reference_app/` Cleanliness:** Confirm `workshops/google-adk-agentcli/reference_app/` contains no `.env` file and passes `NestedAgentLoader` discovery cleanly under `ADK_OFFLINE=1`.
3. **Lock Privacy Defaults:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT` in every target environment configuration.
4. **Record Resources Before Polling:** Always write an `adk_lab.ledger` entry before polling live cloud deploy operations so Stage 6 teardown removes every ephemeral Reasoning Engine or Cloud Run service cleanly.

## Quick Offline Verification

```bash
uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_1_deploy_to_agent_runtime/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_3_deploy_to_gke/demo.py --offline
```

## Module Completion Checklist

- [ ] Built and validated an `agents-cli 1.15.0` Agent Runtime deploy plan with `--deployment-target agent_runtime`, `--agent-identity`, and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
- [ ] Verified the hardened Cloud Run FastAPI ASGI service (`GET /health`, `POST /sessions`, `POST /chat` SSE, and Pub/Sub OIDC push trigger) with zero embedded `.env` files.
- [ ] Validated both GKE Autopilot Workload Identity and Preview GKE Agent Gateway manifests (`<= 1` ingress `CONTENT_AUTHZ`, `<= 4` egress policies, regional Model Armor) without provisioning a live GKE cluster.
- [ ] Confirmed `infra/teardown.py --dry-run` reports zero active ledger resources after every live run.

## Next Module

Proceed to [Module 05 — Publish, Observe, and Operate](../m05_publish_observe_operate/README.md) to register your deployed agent with Gemini (`agents-cli publish gemini`), instrument Cloud Trace and BigQuery `agent_events`, monitor quality online, and launch the Stage 4 Ops Console.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
