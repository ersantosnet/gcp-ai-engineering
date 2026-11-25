# ADR 00 — Google ADK Advanced Master Track Blueprint

- **Scope:** Workshop-wide architecture (`workshops/google-adk-advanced/`, Modules `m01`–`m07`, 26 pure-Python lessons, `studio/` Governance Studio on `127.0.0.1:8086`, `infra/`, `tests/`, and 23 legacy moved-to stubs)
- **Runtime Baseline:** Python 3.12 · `uv` · `google-adk==2.15.0` · `adk-lab==0.1.0` · Vertex AI (`GOOGLE_CLOUD_LOCATION=global` for GA Gemini 3.x/4 models; `GOOGLE_CLOUD_REGION=us-central1` for `gemini-3.8-live` and regional GCP services)
- **Companions:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [References](../references/README.md)

## 1. Architectural Context and Scope

**Google ADK Advanced** delivers Stage 3 of the four-workshop **TheLook Analyst** track over `bigquery-public-data.thelook_ecommerce` — evolving from Stage 2's guarded daily KPI workflow (`../google-adk-intermediate/README.md`) into a production **Governed Data Agent** running on **Gemini Enterprise Agent Platform** and inspected through the local **Governance Studio** (`127.0.0.1:8086`). Every engineering constraint reflects real ADK `2.15.0` and live Google Cloud invariants verified against the repository's six-gate verification harness (`tools/verify_workshop.py`):

- **Identifier-safe pure-Python topology:** All 26 lessons live under `mNN_slug/lNN_M_slug` (zero `.ipynb` notebooks) so `adk web` (`NestedAgentLoader`) loads every lesson cleanly without import-time credentials while automatically ignoring Hub directories (`lectures/`, `architectures/`, `cheatsheets/`, `slides/`, `references/`, `assets/`).
- **Strict live-vs-offline separation:** Live mode is the default (`demo.py`); missing ADC or project variables fail fast with exit code `2` and actionable setup instructions. Deterministic CI mode (`--offline`) uses `adk_lab.offline.ScriptedLlm` v2 (`cached_content_token_count == 0`) and nine `adk_lab.fakes` stand-ins that **refuse to load** if `--offline` is absent.
- **Global vs. regional endpoint separation:** GA Gemini 3.x/4 models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) target `GOOGLE_CLOUD_LOCATION=global` (and deployed `agent.py` wrappers pin `client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")}`), whereas `gemini-3.8-live` and regional infrastructure (Model Armor REP `modelarmor.us-central1.rep.googleapis.com`, Cloud DLP, Agent Runtime, Pub/Sub, Eventarc, Cloud Run, optional Spanner) target `GOOGLE_CLOUD_REGION=us-central1`.
- **Safe-default live verification:** `tests/live_smoke.txt` tests regional Model Armor templates only (never mutating project-wide global floor settings), excludes optional Spanner `l04_5`, and falls back to tested labeled dry-runs for non-allowlisted Preview features (`l03_3`, `l03_4`, `l05_1` runtime integration, `l05_3`).

## 2. Primary System Topology

```mermaid
flowchart TD
    subgraph L1["Layer 1: Reference Hubs & Visual Assets"]
        HUB["lectures/ (7) · architectures/ (8)<br/>cheatsheets/ (7) · slides/ (3)<br/>references/README.md · assets/ (7 PNGs)"]
    end

    subgraph L2["Layer 2: Shared Foundation, IaC & Governance Studio"]
        LAB["adk_lab Package (google-adk-shared)<br/>config · preflight · ScriptedLlm v2 · 9 fakes<br/>demo harness · pricing.json · flock ledger · teardown"]
        INFRA["infra/main.tf -> shared base module<br/>user_project_override=true + billing_project<br/>UBLA/PAP 7d GCS · 7d BQ · Keyless SA · DLP · Pub/Sub · Eventarc"]
        STUDIO["Governance Studio (studio/app.py)<br/>get_fast_api_app on 127.0.0.1:8086<br/>/policies · /identity · /events · /health"]
    end

    subgraph L3["Layer 3: 7 Curriculum Modules (26 Lessons) + 23 Legacy Stubs"]
        M12["M01 Durable BaseAgent (l01_1..l01_3)<br/>M02 OpenAPI, MCP & A2A (l02_1..l02_4)"]
        M34["M03 Context, Plugins, Sandbox & PayGo (l03_1..l03_5)<br/>M04 Sessions, Memory Bank, RAG, Data Agents & opt. Spanner (l04_1..l04_5)"]
        M57["M05 Identity, Registry, Gateway & Model Armor (l05_1..l05_4)<br/>M06 Live Voice, A2UI & Ambient Triggers (l06_1..l06_3)<br/>M07 AgentEvaluator & Stage 3 Capstone (l07_1..l07_2)"]
        STUBS["23 Legacy Folders<br/>README.md-only moved-to pointers<br/>(4 cross-workshop / replaced)"]
    end

    HUB --> M12
    HUB --> M34
    HUB --> M57
    LAB --> M12
    LAB --> M34
    LAB --> M57
    INFRA --> M34
    INFRA --> M57
    M57 --> STUDIO
    STUBS -.-> M12
    STUBS -.-> M57
```

## 3. Runtime Control and Data Sequence

Every lesson executes through the uniform 6-stage `adk_lab.demo` lifecycle paired with `fcntl.flock` ledger registration and ordered 10-category teardown:

```mermaid
sequenceDiagram
    participant Dev as Learner / CI Runner
    participant Demo as adk_lab.demo (6 Stages)
    participant Auth as adk_lab.preflight / fakes
    participant GCP as Vertex AI & Regional GCP
    participant Ledger as fcntl.flock Ledger (.adk_lab_state.json)
    participant Tear as adk_lab.teardown (10 Categories)

    Dev->>Demo: python demo.py (live default) OR demo.py --offline
    alt Live Mode (No --offline flag)
        Demo->>Auth: Stage 1 preflight (ADC, masked project, APIs, models)
        alt Missing ADC or placeholder project
            Auth-->>Dev: Exit code 2 + remediation instructions (zero fake fallback)
        else Valid credentials
            Demo->>GCP: Stage 2-3 build + run with RunConfig(max_llm_calls >= 20)
            Demo->>Ledger: Acquire flock + record ephemeral resource under owner_tag
            GCP-->>Demo: Events (checked via event.is_final_response()) + usage
            Demo->>Demo: Stage 4-5 inspect cost (90d pricing check) + break-it
        end
    else Offline CI Mode (--offline)
        Demo->>Auth: Load ScriptedLlm v2 + adk_lab.fakes (refuses live mode)
        Demo->>Demo: Assert offline_script.json expectations ($0.00 cost)
    end
    Demo->>Tear: Stage 6 finally: teardown_owner(owner_tag) unless --keep
    Tear->>Ledger: Lock ledger + filter strictly by owner_tag
    Tear->>GCP: Delete engines, purge Sessions & Memory Bank ($0.30/GiB-mo), templates, caches
    Tear-->>Dev: Sanitized teardown summary (0 orphaned resources)
```

## 4. Component, IAM, and Service Contract Table

| Layer / Component | Canonical Path or Package | Contract & Live-GCP Verification Overlay |
| :--- | :--- | :--- |
| **Shared Helper Package** | `workshops/google-adk-shared/adk_lab/` | Editable `adk-lab==0.1.0` via `[tool.uv.sources]`; `sanitizer.py` masks project IDs, 12-digit numbers, SA emails, and tokens before stdout |
| **Terraform Foundation (`L1`)** | `infra/main.tf` + `../../google-adk-shared/infra/modules/base` | Both `google` and `google-beta` providers declare `user_project_override = true` and `billing_project = var.project_id`; `bootstrap.py` prefers `GOOGLE_CLOUD_REGION` over `GOOGLE_CLOUD_LOCATION=global` |
| **DLP Counting (`L2`)** | `l05_4` & `l07_2` DLP callback | Aggregate finding counts via `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` (never `s.count`) |
| **BigQuery MCP (`L3`)** | Cross-track managed BigQuery MCP calls | Always instruct model to pass `GOOGLE_CLOUD_PROJECT` as `projectId` (never `bigquery-public-data`) |
| **Workflow Call Ceiling (`L4`)** | `RunConfig(max_llm_calls=...)` | Set `max_llm_calls >= 20` on multi-branch or tool+schema flows so legitimate loops complete while runaway spend stays bounded |
| **DLP-First Blueprint Rule** | `l05_4`, `l07_2`, `studio/` | Cloud DLP PII de-identification runs BEFORE regional Model Armor screening — explicitly labeled as a **repository blueprint rule** |
| **Governance Studio** | `studio/app.py` (`127.0.0.1:8086`) | `get_fast_api_app(..., web=False, host="127.0.0.1", port=8086)` leaving `bind_host=None` for Starlette `TestClient` while `uvicorn` binds loopback strictly; zero native browser dialogs |
| **Verification Suite** | `tests/` + `tools/verify_workshop.py` | Loads all 26 lessons via `AgentLoader`, asserts Preview dry-run manifests, tests Studio routes (`/health`, `/`, `/policies`, `/identity`, `/events`), enforces `live_smoke.txt` exclusions |

## 5. Trade-Offs and Anti-Patterns

| Design Choice | Rationale | Anti-Pattern Eliminated |
| :--- | :--- | :--- |
| **Pure Python (`demo.py` + `agent.py`) with 0 `.ipynb`** | Matches `adk web` `NestedAgentLoader` discovery, keeps `agent.py <= 60` logical lines (`<= 150` capstone), and allows deterministic AST linting | Legacy dual-entry `agent_noweb.py` bloat and broken notebook cell state |
| **Fail-closed `adk_lab.fakes` (`OfflineModeRequiredError`)** | Guarantees learners never mistake a mocked offline response for live Google Cloud governance | Legacy `has_api_key = True` and `except` blocks printing simulated success |
| **Per-lesson `owner_tag` + `fcntl.flock` ledger** | Allows parallel workers and multi-terminal cohorts to create and delete resources without clobbering sibling state | Uncoordinated cleanup scripts or orphaned Agent Runtime engines |
| **Explicit global vs. regional env separation** | Enables `gemini-3.8-flash` / `gemini-4-argon` / Flex PayGo on `global` while keeping Model Armor REP, `gemini-3.8-live`, and Agent Runtime on `us-central1` | Single-variable location collision breaking Terraform `regional-global` or Flex PayGo |

## 6. Security, Org-Policy, and Cost Guardrails

- **Org-Policy compliant IaC:** GCS buckets enforce uniform bucket-level access (UBLA), public access prevention (PAP), and 7-day object lifecycle expiration; BigQuery datasets (`adk_workshop`, `agent_analytics`) enforce 7-day default table expiration; runtime SA `adk-advanced-rt` is **keyless** (zero exported SA JSON keys).
- **Trace privacy by default:** `.env.example` sets `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` so raw prompts and tool outputs are excluded from default OTel spans.
- **Hidden storage cost elimination:** Idle Agent Runtime compute is unbilled, but Sessions and Memory Bank storage cost `\$0.30/GiB-month` until purged. `adk_lab.teardown` deletes sessions, memories, regional Model Armor templates, caches, Pub/Sub, Eventarc, Cloud Run, and Reasoning Engines in dependency-safe priority order (10–140).
- **Safe-default smoke boundary:** Project-wide global Model Armor floor settings are never mutated in smoke tests, and optional Spanner (`enable_spanner = false`) stays off `tests/live_smoke.txt`.

### Module-to-Service and Dry-Run Execution Matrix

| Module | Primary Google Cloud Services | Default Live Location | Preview Dry-Run Behavior | Teardown Ledger Category |
| :--- | :--- | :---: | :--- | :--- |
| **M01** | Vertex AI Gemini (`3.5-flash-lite`, `3.8-flash`, `4-argon`), Agent Runtime Sessions, BigQuery | `global` models / `us-central1` sessions | N/A (all GA) | Reasoning Engines, Sessions |
| **M02** | Cloud Run (OpenAPI, FastMCP, A2A), Agent Registry (`v1`), IAM OIDC | `us-central1` | N/A (all GA) | Cloud Run services, Registry entries |
| **M03** | Vertex AI Context Cache, BigQuery `agent_events`, Skill Registry (`v1alpha`), Agent Sandbox, Cloud Run Sandbox, PayGo Tiers | `global` PayGo / `us-central1` BQ & Sandbox | `l03_3` & `l03_4` emit labeled dry-run manifests when non-allowlisted | Context caches, BQ tables, Cloud Run |
| **M04** | Agent Runtime Sessions, Memory Bank, RAG Engine, Conversational Analytics Data Agents, Optional Spanner + `gemini-embedding-2` | `us-central1` (embeddings `global`) | N/A (`l04_5` optional D10 off live smoke) | Sessions/Memory purge (`\$0.30/GiB-mo`), RAG, Spanner |
| **M05** | IAM Agent Identity, Secret Manager, Agent Registry (`v1`), Agent Gateway, NLC Semantic Governance, Regional Model Armor, Cloud DLP | `us-central1` (`modelarmor.us-central1.rep.googleapis.com`) | `l05_1` runtime config & `l05_3` Gateway/NLC validate dry-run manifests | Regional Model Armor templates, Registry bindings |
| **M06** | Gemini Live API (`gemini-3.8-live`), MCP Widget Provider (`adk web`), Pub/Sub, Eventarc, Cloud Run | `us-central1` (Live API is regional!) | N/A (all GA) | Pub/Sub, Eventarc triggers, Cloud Run |
| **M07 + `studio/`** | Vertex AI Gen AI Eval (`AgentEvaluator`), Stage 3 Governed Capstone, Governance Studio (`127.0.0.1:8086`) | `global` models / `us-central1` platform | Inherits safe regional/dry-run defaults | Full 10-category `teardown_owner` sweep |

### Blueprint Verification Commands

```bash
# 1. Validate Terraform root (user_project_override = true + billing_project on both providers)
terraform -chdir=workshops/google-adk-advanced/infra validate
python3 workshops/google-adk-advanced/infra/bootstrap.py --dry-run

# 2. Run all offline scripts, AgentLoader (26 lessons), Preview manifests & Governance Studio tests
python3 tools/run_workshop_scripts.py --workshop google-adk-advanced
workshops/google-adk-advanced/.venv/bin/pytest workshops/google-adk-advanced/tests -q

# 3. Verify strict docs, URL manifest, zero retired models & zero active teardown ledger entries
python3 tools/verify_workshop.py google-adk-advanced --strict-docs
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## 7. Official Documentation References

- [ADK Runtime RunConfig Reference](https://adk.dev/runtime/runconfig/)
- [ADK Plugins Guide](https://adk.dev/plugins/)
- [Agent Runtime Sessions with ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sessions/manage-with-adk)
- [Google Cloud Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)
- [IAM Agent Identity Overview](https://docs.cloud.google.com/iam/docs/agent-identity-overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
