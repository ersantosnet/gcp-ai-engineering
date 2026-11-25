# Lesson 5.5 — Stage 4 Capstone: Production Ops Console

**Estimated Time:** 45 minutes | **Level:** Production / Advanced Ops | **Measured Live Cost:** ~$0.01 (1 live TheLook turn + in-process Ops Console & readiness audit) | **GCP Services:** Vertex AI Agent Runtime, Cloud Run, Cloud Trace, BigQuery (`agent_events`), Cloud Billing Exports, Ops Console (`127.0.0.1:8087`)

## Why This Matters

Shipping a reliable enterprise AI agent requires connecting every lifecycle stage into a single verifiable operational plane: a clean `reference_app/` loaded via ADK's `NestedAgentLoader`, hardened multi-target deployments, canonical evaluation quality gates, privacy-first Cloud Trace and `agent_events` telemetry, accurate FinOps attribution (including `unattributed` spend), and a unified **Production Ops Console** (`console/` on `127.0.0.1:8087`). This Stage 4 Capstone verifies all five production planes end-to-end and grades your implementation automatically with a hardened 100-point `grade.py`.

## Learning Objectives

By completing this capstone, you will be able to:

1. Verify `reference_app/` discovery via `NestedAgentLoader`, Cloud Run container hardening, and GKE dry-run / Preview GKE Agent Gateway manifests programmatically.
2. Validate canonical `eval_cases`, exact 17-metric OOTB configurations, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and `agent_events` `APPROX_QUANTILES` SQL in one pipeline.
3. Roll up Detailed JSON and Preview FOCUS CSV billing exports (preserving `unattributed` spend) and prove zero-orphan `adk_lab.ledger` -> `teardown_owner` cleanup.
4. Launch and probe the **Production Ops Console** (`console/app.py`, built on `get_fast_api_app` at `http://127.0.0.1:8087`) across all HTML and JSON routes with zero native browser dialogs.

## Intuition First

A production readiness gate must verify real behavior, not hardcoded checkboxes. That is why `grade.py` actively feeds broken temporary workspaces (a Dockerfile copying `.env`, a legacy `trajectory_match` eval file, a broken `GROUP BY latency_ms` SQL query, and randomized billing rows) into your verifier functions to prove they inspect actual artifacts and compute genuine totals.

```python
# Stage 4 Capstone 100-point rubric breakdown (5 planes x 20 points)
rubric_points = {"R1_deploy_loader": 20, "R2_eval": 20, "R3_observability": 20, "R4_finops_ledger": 20, "R5_ops_console": 20}
passing_score = sum(rubric_points.values())  # 100/100 required to PASS
```

## Architecture

```mermaid
flowchart TB
    RefApp["reference_app/ (TheLook Analyst)<br/>NestedAgentLoader + Dockerfile + eval_config.json"]
    Console["Production Ops Console (console/app.py)<br/>get_fast_api_app on 127.0.0.1:8087"]
    R1["/deployments & /api/deployments<br/>Agent Runtime | Cloud Run | GKE Dry-Run"]
    R2["/evals & /api/evals<br/>17 OOTB Metrics + OnlineEvaluatorService"]
    R3["/traces & /api/traces<br/>Cloud Trace Links + agent_events P95"]
    R4["/costs & /api/costs<br/>Detailed JSON + Preview FOCUS CSV"]
    Grader["l05_5/grade.py (100-Point Anti-Cheater Grader)<br/>Real Probes + Negative Fixtures + Ledger Round-Trip"]

    RefApp --> Console
    Console --> R1
    Console --> R2
    Console --> R3
    Console --> R4
    RefApp --> Grader
    Console --> Grader
```

## What Changed

Lesson 5.5 unifies Modules 01–05 into the final Stage 4 Capstone deliverable:

- **Ops Console (`workshops/google-adk-agentcli/console/`):** Built atop ADK 2.15 `get_fast_api_app(...)` (leaving `bind_host=None` inside `create_app()` for in-process ASGI probing via `httpx.ASGITransport` / Starlette `TestClient` while binding `127.0.0.1:8087` in `uvicorn.run`), exposing `/health`, `/`, `/deployments`, `/evals`, `/traces`, `/costs`, `/api/*`, and `/list-apps` with accessible inline `role="status"` and `role="alert"` banners.
- **Anti-cheater `grade.py`:** Fails closed (`rc=2`) in live mode without credentials, supports cross-directory `--target` shorthands (`solution`, `exercise`, explicit path), runs negative probe workspaces against R1–R3, tests dynamic billing math + real `ADK_LAB_LEDGER_PATH` round-trips in R4, and executes a live in-process ASGI probe (`httpx.ASGITransport`) in R5.

## Code Walkthrough

### 1. Stage 4 Readiness Verifier (`solution.py`)

```python
def build_production_readiness_bundle(
    workshop_dir: Path,
    *,
    offline: bool = True,
) -> dict[str, Any]:
    ...
```

### 2. Hardened 5-Rubric Grader (`grade.py`)

```python
def grade_target(target_path: Path, *, offline: bool = False) -> dict[str, Any]:
    ...
```

The five 20-point rubrics in `grade.py`:
- **R1 (`20 pts`):** `NestedAgentLoader` matches real `reference_app/` agents, Dockerfile & GKE dry-run clean, and negative broken workspace rejected.
- **R2 (`20 pts`):** Canonical `eval_cases` and OOTB metrics pass, and negative `trajectory_match` workspace rejected.
- **R3 (`20 pts`):** `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, `--otel_to_cloud`, ADK 2.15 spans, and `agent_events` `APPROX_QUANTILES` SQL pass, while broken SQL rejected.
- **R4 (`20 pts`):** Dynamic billing math (including `unattributed`) matches exact floats and real `ADK_LAB_LEDGER_PATH` round-trip leaves `remaining_active == 0`.
- **R5 (`20 pts`):** Ops Console in-process ASGI probe (`httpx.ASGITransport`) returns HTTP `200` on all 11 routes, `404` on reserved paths, inline banners present, and zero native dialogs.

## Run It

### Launch Ops Console Locally (Loopback `127.0.0.1:8087`)

```bash
uv run --directory workshops/google-adk-agentcli python -m console.app --host 127.0.0.1 --port 8087
```

### Offline Demo & Capstone Grader

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_5_capstone_production_ops_console/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_5_capstone_production_ops_console/grade.py --offline
```

### Live Run (Google Cloud `us-central1` + `global` Gemini)

```bash
GOOGLE_CLOUD_PROJECT=my-real-project GOOGLE_CLOUD_REGION=us-central1 \
  uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_5_capstone_production_ops_console/demo.py
```

## Break-It

Stage 5 (`run_break_it`) runs `grade.py` directly against uncompleted `exercise.py` (`--target exercise.py`) and proves the grader catches every unimplemented check, scoring `0/100` (`FAIL`) with exit code `1`. Even a synthetic 15-line cheater returning hardcoded `"PASS"` dicts fails R1–R4 negative and dynamic probes and exits `1`.

## Cost and Cleanup

- **Bounded Capstone Spend:** Offline runs cost `0.00 USD`; live smoke executes one bounded TheLook query over `bigquery-public-data.thelook_ecommerce` under `maximum_bytes_billed=50_000_000` and verifies isolated dry-run ledger teardown (`remaining_active == 0`).
- **Verify Clean State:**

```bash
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `verify_deployment_and_loader`, `verify_eval_and_observability`, `compute_finops_and_ledger_hygiene`, and `build_production_readiness_bundle`, then grade your work until `grade.py --offline --target exercise.py` scores `100/100`.

### Solution & Verification

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_5_capstone_production_ops_console/solution.py --offline
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_5_capstone_production_ops_console/grade.py --offline --target solution.py
```

## Builds On and Next

- **Builds On:** [Lesson 5.4 — FinOps Billing Exports and Teardown](../l05_4_finops_and_teardown/README.md) and [Ops Console Runbook](../../console/README.md).
- **Workshop Complete:** Review the [Google ADK Agents CLI Workshop Home](../../README.md) and [Workshop References](../../references/README.md).

## Official Documentation

- [ADK Deployment Overview](https://adk.dev/deploy/)
- [ADK Observability Overview](https://adk.dev/observability/)
- [Agent Platform Pricing](https://docs.cloud.google.com/gemini-enterprise-agent-platform/pricing)
- [ADK Web Interface & FastAPI Server](https://adk.dev/runtime/web-interface/)

## Go Deeper

- [LLMOps Production Lifecycle (Notebook)](../../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb)
- [Ops Console Runbook (`127.0.0.1:8087`)](../../console/README.md)
- [Architecture 05 — Publish, Observability, Online Eval, FinOps, and Ops Console](../../architectures/05_publish_observability_online_eval_finops_and_console_topology.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
