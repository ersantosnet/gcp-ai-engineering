# Lesson 4.2 — Deploy to Cloud Run with Triggers and IAP

**Estimated Time:** 40 minutes | **Level:** Production / Advanced Ops | **Measured Live Cost:** ~$0.01 (ASGI/OIDC probe & Cloud Run API check) | **GCP Services:** Cloud Run, Identity-Aware Proxy (IAP), Pub/Sub OIDC Push, Secret Manager, Cloud SQL, BigQuery

## Why This Matters

When an enterprise team needs custom HTTP or Server-Sent Events (SSE) endpoints, fine-grained Identity-Aware Proxy (`--iap`) user access control, Cloud SQL PostgreSQL session persistence, or asynchronous Pub/Sub OIDC push triggers alongside an ADK agent, **Cloud Run** is the ideal deployment target. This lesson absorbs the custom FastAPI ASGI microservice pattern (formerly in `google-adk-advanced/deploy_00_fastapi_server`) and upgrades it onto ADK 2.15's `get_fast_api_app(..., trigger_sources=["pubsub"], ...)` and `agents-cli 1.15.0`.

## Learning Objectives

By completing this lesson, you will be able to:

1. Wrap `reference_app/` in a hardened FastAPI ASGI server exposing `GET /health`, `POST /sessions`, `POST /chat` (SSE streaming), and ADK's real `POST /apps/{app_name}/trigger/pubsub` OIDC push route.
2. Audit `Dockerfile` and `.dockerignore` before Cloud Build runs to block embedded `.env` secrets, Cloud Run-reserved health probe paths, and accidental prompt span capture.
3. Construct an `agents-cli 1.15.0` Cloud Run deployment command wiring Secret Manager (`--secrets SESSION_SERVICE_URI=...`), `--iap`, `--ingress internal-and-cloud-load-balancing`, and `--agent-identity`.
4. Verify unauthenticated Pub/Sub push rejection (`401`) and SSE streaming in-process with `httpx.ASGITransport`.

## Intuition First

Cloud Run runs stateless HTTP containers that scale to zero when idle (`--min-instances 0`) and fan out concurrently (`--concurrency 8`). Two security mistakes routinely break or expose production Cloud Run agent containers:

1. **Baking secrets into the image:** Copying a local `.env` file into the container image embeds credentials into Artifact Registry layers. Always exclude `.env` in `.dockerignore` and mount runtime secrets with `--secrets`.
2. **Colliding with reserved routes:** Cloud Run reserves the legacy `healthz` URL path internally. Always serve application liveness and readiness checks on `GET /health`.

```python
# Cloud Run request-based memory sizing intuition
concurrency_per_instance = 8
memory_gib_per_instance = 4
memory_per_concurrent_turn_mb = (memory_gib_per_instance * 1024) // concurrency_per_instance  # 512 MB/turn
```

## Architecture

```mermaid
flowchart LR
    User["Authenticated User / Browser"]
    PubSub["Cloud Pub/Sub Push Subscription<br/>OIDC Bearer Token (roles/run.invoker)"]
    IAP["Identity-Aware Proxy (--iap)<br/>Ingress: internal-and-cloud-load-balancing"]
    CR["Cloud Run Service (uvicorn ASGI)<br/>GET /health | POST /sessions | POST /chat (SSE)<br/>POST /apps/app/trigger/pubsub"]
    SM["Secret Manager (--secrets)<br/>SESSION_SERVICE_URI -> Cloud SQL PostgreSQL"]
    Gemini["Vertex AI Gemini (global)<br/>gemini-3.8-flash"]
    BQ["BigQuery (thelook_ecommerce)"]

    User --> IAP --> CR
    PubSub --> CR
    SM --> CR
    CR --> Gemini
    CR --> BQ
```

## What Changed

Compared to Lesson 4.1 (managed Vertex AI Agent Runtime), Lesson 4.2 shifts to self-contained container hosting on Cloud Run:

- **Absorbed ASGI & SSE layer:** Upgrades the standalone `FastAPI()` wrapper into `create_server_app(...)` built on `get_fast_api_app(..., trigger_sources=["pubsub"], trigger_auth_verifier=...)`, keeping `bind_host=None` for in-process ASGI probing (`httpx.ASGITransport` / Starlette `TestClient`) while binding `127.0.0.1` locally.
- **Pre-deploy hardening gate:** `audit_cloud_run_bundle()` verifies zero embedded `.env` copies, explicit `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, `.dockerignore` hygiene, `/health` probing, and IAP/OIDC authentication before calling Cloud Build.
- **Event-driven push trigger:** Verifies unauthenticated `POST /apps/{app}/trigger/pubsub` calls return HTTP `401` rather than executing the agent openly.

## Code Walkthrough

### 1. Hardened FastAPI ASGI + SSE + Pub/Sub Trigger Factory (`demo.py`)

```python
def create_server_app(
    *,
    agents_dir: Path,
    agent_name: str,
    runner: InMemoryRunner,
    run_config: RunConfig,
    oidc_expected_token: str = "valid-oidc-bearer-demo",
) -> FastAPI:
    ...
```

Inside `create_server_app(...)`:
- Calls `get_fast_api_app(..., trigger_sources=["pubsub"], trigger_auth_verifier=_verify_oidc_bearer, use_local_storage=False, host="127.0.0.1", port=8080)`.
- Replaces the default health route with an explicit `GET /health` endpoint reporting `status: "healthy"`, `agent`, and `capture_spans`.
- Exposes `POST /sessions` and `POST /chat` returning `StreamingResponse(..., media_type="text/event-stream")` with structured JSON SSE events (`tool_call`, `tool_response`, `message`, `done`), calling `event.is_final_response()` properly as a method.

### 2. Cloud Run Bundle Audit & CLI Builder (`solution.py`)

```python
def audit_cloud_run_bundle(
    dockerfile_text: str,
    dockerignore_text: str,
    health_path: str,
    *,
    iap_enabled: bool,
    oidc_audience: str,
) -> list[str]:
    ...
```

`build_cloud_run_deploy_command(...)` generates a verified `agents-cli 1.15.0` invocation using `--deployment-target cloud_run`, `--ingress internal-and-cloud-load-balancing`, `--secrets SESSION_SERVICE_URI=...`, `--agent-identity`, `--iap`, and `--update-env-vars ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false,...`.

## Run It

### Offline Mode (Zero Cloud Calls)

```bash
uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers/demo.py --offline
```

### Live Run (Google Cloud `us-central1` + `global` Gemini)

```bash
GOOGLE_CLOUD_PROJECT=my-real-project GOOGLE_CLOUD_REGION=us-central1 \
  uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers/demo.py
```

Run the ASGI API locally on loopback for manual curl testing:

```bash
uv run --directory workshops/google-adk-agentcli/reference_app uvicorn app.fast_api_app:app --host 127.0.0.1 --port 8080
```

## Break-It

Stage 5 (`run_break_it`) deliberately constructs an insecure bundle that embeds a secret `.env` file in its Dockerfile, omits `.env` from `.dockerignore`, configures a Cloud Run-reserved health path, and disables both IAP and OIDC verification. Calling `audit_cloud_run_bundle(...)` blocks deployment by returning all four actionable violations before Cloud Build ever runs.

## Cost and Cleanup

- **Request-Based Billing:** Setting `--min-instances 0` keeps idle Cloud Run compute at zero USD between requests; active request execution bills per vCPU-second and GiB-second in `us-central1`.
- **Ledger Tracking:** When full Cloud Run deployment is opted in via `ADK_LIVE_DEPLOY=1`, Stage 3 registers `cloud_run_service` in `adk_lab.ledger` before deploying, and Stage 6 deletes it automatically unless `--keep` is set.
- **Verify Clean State:**

```bash
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement both `audit_cloud_run_bundle(...)` and `build_cloud_run_deploy_command(...)` so insecure container bundles are blocked and compliant deployments emit verified `agents-cli 1.15.0` Cloud Run flags.

### Solution & Verification

```bash
uv run --directory workshops/google-adk-agentcli python m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson 4.1 — Deploy to Vertex AI Agent Runtime](../l04_1_deploy_to_agent_runtime/README.md).
- **Next Lesson:** [Lesson 4.3 — Deploy to GKE Autopilot and Preview Agent Gateway](../l04_3_deploy_to_gke/README.md).

## Official Documentation

- [ADK Deploy to Cloud Run](https://adk.dev/deploy/cloud-run/)
- [Cloud Run: Build and Deploy ADK AI Agents](https://docs.cloud.google.com/run/docs/ai/build-and-deploy-ai-agents/deploy-adk-agent)
- [Enable Identity-Aware Proxy (IAP) for Cloud Run](https://docs.cloud.google.com/iap/docs/enabling-cloud-run)
- [Cloud Pub/Sub Authenticated Push Subscriptions](https://docs.cloud.google.com/pubsub/docs/push)

## Go Deeper

- [ADK + LangChain A2A Microservice Demo](../../../../demos/adk-langchain-a2a/README.md)
- [Scale on GCP: ADK and Agent Runtime (Notebook)](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Lecture 04 — Deployment Targets](../../lectures/04_deployment_targets_runtime_cloud_run_and_gke_gateway.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
