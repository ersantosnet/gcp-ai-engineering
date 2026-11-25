# Architecture 00 — Google ADK Agents CLI Stage 4 Track Blueprint

- **Scope:** Full Stage 4 Production Lifecycle (`workshops/google-adk-agentcli/`)
- **Toolchain Baseline:** Python `3.12` + `uv` + `google-adk==2.15.0` + `google-agents-cli==1.15.0` + `adk-lab==0.1.0`
- **Running Scenario:** **TheLook Analyst** Stage 4 Production Lifecycle over `bigquery-public-data.thelook_ecommerce`
- **Companion Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architectures Index](./README.md) | [Lectures](../lectures/README.md) | [Cheatsheets](../cheatsheets/README.md)

## Architectural Context & Constraints

Stage 4 of the Google ADK curriculum shifts focus from building isolated Python agents (Stages 1–3) to operating a real production agent lifecycle from specification through continuous optimization, multi-target deployment, enterprise publishing, distributed observability, and FinOps cost governance. Rather than duplicating 16 diverging copies of `agent.py`, **Google ADK Agents CLI** maintains **one canonical `reference_app/`** generated with `agents-cli scaffold create` and evolved through `agents-cli scaffold enhance`. Each lesson (`m01_spec_driven_scaffolding/l01_1` through `m05_publish_observe_operate/l05_5`) drives `agents-cli==1.15.0` against an isolated temporary copy of `reference_app/`, preventing cross-lesson mutation while validating real manifest, Terraform, container, and evaluation artifacts.

Four platform constraints govern the entire track:

1. **Vertex AI Global vs. Regional Location Split:** GA Gemini 3.x and Gemini 4 models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) resolve on `GOOGLE_CLOUD_LOCATION=global`, whereas regional GCP infrastructure (Vertex AI Agent Runtime, Cloud Run, GKE Autopilot, Artifact Registry, Cloud Build, BigQuery regional jobs, IAM, and `gemini-3.8-live`) pins `GOOGLE_CLOUD_REGION=us-central1`. Deployed `reference_app/` agents explicitly pass `Gemini(model=..., client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})` so regional compute runtimes invoke the global Gemini endpoint without regional routing errors.
2. **Terraform L1 User-Project Billing Override:** Enterprise and Argolis projects enforce ADC quota billing attribution. Both `provider "google"` and `provider "google-beta"` in `infra/main.tf` configure `user_project_override = true` and `billing_project = var.project_id`, and `infra/bootstrap.py` resolves regional Terraform targets from `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` rather than `GOOGLE_CLOUD_LOCATION=global`.
3. **Live-by-Default Execution with Strict Offline Isolation:** Every `demo.py` defaults to live Google Cloud execution and fails closed with exit code `2` when ADC or a non-placeholder `GOOGLE_CLOUD_PROJECT` is missing. Deterministic `--offline` CI mode injects `adk_lab.offline.ScriptedLlm` v2 (`cached_content_token_count == 0`) and nine `adk_lab.fakes` service stand-ins that refuse to load unless `--offline` is explicitly active.
4. **Zero-Orphan Ledger & R5 Safe Smoke Defaults:** Every ephemeral live deployment registers an `owner_tag` inside `.adk_lab_state.json` under `fcntl.flock` locking for deterministic 10-category teardown (`infra/teardown.py`). High-impact resources (`l04_3` GKE Autopilot and `l05_1` Gemini Enterprise publish) remain off the automated live smoke list and validate via `terraform validate` and dry-run paths.

## Primary System Topology

```mermaid
flowchart TD
    subgraph S1["Prior Track Stages"]
        P3["Stage 1-3: Basics, Intermediate, Advanced<br/>(TheLook Analyst + ADK 2.15.0)"]
    end

    subgraph S4["Stage 4: workshops/google-adk-agentcli/"]
        REF["Single Committed reference_app/<br/>agents-cli-manifest.yaml + app/agent.py"]
        M1["M01: Spec, Open Agent Skills & Inner Loop<br/>(l01_1 .. l01_3)"]
        M2["M02: Quality Flywheel, 17 Metrics & GEPA<br/>(l02_1 .. l02_3)"]
        M3["M03: scaffold enhance, Terraform & WIF CI/CD<br/>(l03_1 .. l03_2)"]
        M4["M04: Deploy Targets & Preview GKE Gateway<br/>(l04_1 .. l04_3)"]
        M5["M05: Publish, Trace/BQ, Online Eval & FinOps<br/>(l05_1 .. l05_5)"]
        CON["Ops Console (console/)<br/>get_fast_api_app on 127.0.0.1:8087"]
    end

    subgraph INFRA["Shared Foundation & Cloud Planes"]
        TF["infra/main.tf + google-adk-shared/infra/modules/base<br/>(user_project_override + keyless adk-agentcli-rt SA)"]
        GLB["Vertex AI Global Endpoint<br/>(gemini-3.8-flash / gemini-3.5-flash-lite / gemini-4-argon)"]
        REG["Regional GCP Services (us-central1)<br/>Agent Runtime, Cloud Run, GKE, BQ, Trace, Registry"]
        LED["adk_lab.ledger (.adk_lab_state.json)<br/>fcntl.flock + 10-Category Teardown"]
    end

    P3 --> REF
    REF --> M1 --> M2 --> M3 --> M4 --> M5 --> CON
    TF --> REG
    M1 --> GLB
    M2 --> GLB
    M3 --> TF
    M4 --> REG
    M5 --> REG
    M4 --> LED
    M5 --> LED
    REG --> CON
```

## Execution Sequence

```mermaid
sequenceDiagram
    participant Dev as Engineer / CI Runner
    participant Demo as Lesson demo.py (6-Stage Harness)
    participant Tmp as Temp Copy of reference_app/
    participant Lab as adk_lab (Preflight / Fakes / Ledger)
    participant GCP as Google Cloud (global + us-central1)

    Dev->>Demo: Invoke demo.py (live default) or demo.py --offline
    alt Live Default Mode
        Demo->>Lab: Stage 1 preflight (ADC, APIs, model resolution)
        Lab-->>Demo: Masked project ID or fail-closed exit code 2
        Demo->>Tmp: Stage 2 copy reference_app/ to isolated tempdir
        Demo->>GCP: Stage 3 execute agents-cli 1.15.0 workflow
        GCP-->>Demo: Real deployment / eval / agent_events telemetry
        Demo->>Lab: Record owner_tag in fcntl-locked .adk_lab_state.json
        Demo->>Demo: Stage 4 inspect events, tokens, USD & Stage 5 break-it
        Demo->>GCP: Stage 6 teardown_owner (unless --keep set)
    else Offline CI Mode (--offline)
        Demo->>Lab: Activate ADK_OFFLINE=1 + ScriptedLlm v2 + adk_lab.fakes
        Demo->>Tmp: Copy reference_app/ and validate manifests/schemas/flags
        Lab-->>Demo: Deterministic [offline] assertions ($0.00 cost)
        Demo->>Demo: Stage 5 break-it negative checks + Stage 6 tempdir cleanup
    end
```

## Module-to-Google Cloud Service Matrix

| Module | Lessons | Primary `agents-cli==1.15.0` Commands | Google Cloud Services | Execution Default |
| :--- | :--- | :--- | :--- | :--- |
| **M01** | `l01_1`–`l01_3` | `setup`, `info`, `scaffold create`, `playground`, `run`, `lint` | Vertex AI (`global`), BigQuery, ADC | Live + `--offline` |
| **M02** | `l02_1`–`l02_3` | `eval metric list`, `eval run --fail-under`, `eval compare`, `eval dataset synthesize`, `eval analyze`, `eval optimize`, `eval submit` | Gen AI Evaluation Service, Cloud Storage, Vertex AI | Live (budget-capped) + `--offline` |
| **M03** | `l03_1`–`l03_2` | `scaffold enhance --dry-run` / `--from-adk-project`, `scaffold upgrade`, `infra single-project`, `infra cicd` | Terraform, IAM WIF Pool, Cloud Build, Artifact Registry | `terraform validate` + `--dry-run` |
| **M04** | `l04_1`–`l04_3` | `deploy` (`-d agent_runtime\|cloud_run\|gke`), `--status`, `--no-wait`, `--iap`, `--key`, `--agent-gateway-*` | Agent Runtime, Cloud Run, Cloud SQL, Pub/Sub OIDC, IAP, GKE Autopilot + Preview Agent Gateway | `l04_1`/`l04_2` live; `l04_3` TF/dry-run |
| **M05** | `l05_1`–`l05_5` | `publish gemini --gemini-app-id` (alias `publish gemini-enterprise`), `--registration-type`, `--agent-card-url` | Gemini Enterprise, Agent Registry, Cloud Trace, BigQuery `agent_events`, Online Eval, Cloud Billing Export | `l05_2`/`l05_5` live; `l05_1` dry-run; `l05_4` synthetic/live |
| **`console/`** | Ops Console | `get_fast_api_app` bound strictly to `127.0.0.1:8087` | Agent Runtime status, Eval JSON, Cloud Trace links, Billing Export / synthetic `data/` | `tests/test_console.py` + local web UI |

## Key Trade-Offs & Alternatives Matrix

| Decision | Chosen Pattern (`google-adk-agentcli`) | Rejected Alternative | Rationale |
| :--- | :--- | :--- | :--- |
| **Lesson app topology** | Single committed `reference_app/` copied to a temp dir per lesson | 16 duplicated per-lesson `agent.py` trees | Prevents drift across 16 lifecycle lessons and mirrors how teams maintain one Git repo through scaffold, eval, enhance, deploy, and observe. |
| **Offline CI execution** | `ScriptedLlm` v2 + `adk_lab.fakes` refusing live mode | Silent fallback inside `except` blocks | Guarantees live runs never masquerade as passing on fake data and keeps CI spend strictly `\$0.00`. |
| **Provisioning identity** | Keyless `adk-agentcli-rt` SA + WIF OIDC (`enable_wif_cicd`) | Static downloadable SA JSON keys | Complies with Google Cloud Org Policies (`iam.disableServiceAccountKeyCreation`) and eliminates long-lived secret leakage. |
| **High-cost smoke targets** | R5 Safe Defaults (`l04_3` GKE & `l05_1` Publish dry-run) | Provisioning live GKE cluster in CI | Keeps full live smoke cost `<\$2.50` and avoids 10+ minute cluster teardown wait times. |

## Production Guardrails & Anti-Patterns

- **Privacy-First Span Defaults:** Every `.env.example` sets `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` so legacy ADK spans log `"{}"` rather than prompt/response PII; OTel GenAI spans default to `NO_CONTENT`.
- **10-Category Teardown Discipline:** Idle Agent Runtime compute is unbilled, but Sessions and Memory Bank storage bill `\$0.30/GiB-month` until purged. `adk_lab.teardown` cleans Reasoning Engines, Sessions/Memory Bank, Cloud Run services, Pub/Sub topics/subscriptions, Eventarc triggers, Model Armor templates, Agent Registry entries, context caches, GCS object prefixes, BigQuery tables, Firestore docs, and Spanner instances.
- **Anti-Patterns Rejected by Repository Gates:** Never commit `.env`, `uv.lock`, `.adk/`, `*.db`, or `.adk_lab_state.json*`; never bind local UIs to `0.0.0.0`; never copy `.env` into Dockerfiles or expose reserved Cloud Run health endpoints; never use legacy positional deploy targets or fabricated eval metric keys.

## Org-Policy Terraform Foundation (`infra/main.tf` + `modules/base`)

Every cloud resource provisioned by this workshop obeys Google Cloud Organization Policies (`iam.disableServiceAccountKeyCreation`, Uniform Bucket-Level Access, and Public Access Prevention) and pins `user_project_override = true` plus `billing_project = var.project_id` on both `provider "google"` and `provider "google-beta"`.

| Terraform Layer | Provisioned Resources | Default Toggle | Security & Cost Control |
| :--- | :--- | :---: | :--- |
| **`modules/base`** | 11 core APIs (`serviceusage`, `aiplatform`, `bigquery`, `bigquerystorage`, `storage`, `artifactregistry`, `logging`, `monitoring`, `cloudtrace`, `iam`, `cloudresourcemanager`), UBLA+PAP GCS bucket (`7d` lifecycle), expiring `adk_workshop` & `agent_analytics` BQ datasets, Artifact Registry repo, keyless `adk-agentcli-rt` SA | Enabled | Zero static SA keys; `workshop = "google-adk"` labels; `force_destroy_storage = true` for clean teardown |
| **`agentcli` Root** | `cloudbuild`, `run`, `iap`, `agentregistry`, `iamcredentials`, `sts` APIs; grants `artifactregistry.writer`, `cloudbuild.builds.builder`, `run.developer` to `adk-agentcli-rt` | Enabled | Least-privilege runtime SA scoped strictly to Stage 4 build/deploy workflows |
| **WIF CI/CD** | `google_iam_workload_identity_pool` (`adk-agentcli-cicd-pool`), `github-oidc` provider, `roles/iam.workloadIdentityUser` | `enable_wif_cicd = false` | CEL `attribute_condition = "assertion.repository == '<owner/repo>'"` blocks cross-repo impersonation |
| **GKE Autopilot** | Custom VPC (`adk-agentcli-vpc`), Private Google Access subnet (`10.40.0.0/20`), secondary pod/service ranges, regional Autopilot cluster (`adk-agentcli-autopilot`) | `enable_gke_autopilot = false` | Validated offline via `terraform validate` and Kubernetes CRD dry-run per R5 safe defaults |
| **Billing Budget** | Cloud Billing project budget alert (`50%` / `80%` / `100%`, default `\$25`) | `enable_budget_alert = false` | Optional spend guardrail when Billing Account IAM is available |

## R5 Live-GCP Safe Smoke Defaults & Spend Guardrails

| Guardrail | Automated Smoke Policy | Rationale |
| :--- | :--- | :--- |
| **Live Deploy Targets** | `l04_1` (Agent Runtime) and `l04_2` (Cloud Run) deploy `reference_app/` live, query endpoints, and record ledger entries | Exercises real deployment, `:streamQuery`, `/health`, and `agent_events` ingestion in `< 10` minutes |
| **GKE Autopilot (`l04_3`)** | Excluded from `tests/live_smoke.txt`; validated via `terraform validate` and Preview CRD dry-run | Avoids `~\$80–\$110/mo` HA cluster baseline and slow node-pool provisioning in CI |
| **Gemini Enterprise Publish (`l05_1`)** | Excluded from `tests/live_smoke.txt`; validated via offline/dry-run CLI assertions | Prevents mutating shared Gemini Enterprise applications during automated runs |
| **Per-Run Guardrails** | `RunConfig(max_llm_calls=12)`, BigQuery `maximum_bytes_billed >= 10 MB`, `pricing.json` 90-day staleness warning | Bounds single-learner full-track live spend to `<\$2.50` (`\$0.00` offline) |
| **Quota Serialization** | Deploy-heavy smoke steps run sequentially rather than concurrently | Stays well below the `90 QPM` standard Agent Runtime quota ceiling |

## Reference Hub Structure & Depth Contract

- **Lectures (`lectures/01_..05_*.md`):** Five 9-section textbook chapters (`>= 450` lines each) with worked operational math, embedded headless `matplotlib` charts (`assets/01_..05_*.png`), and worked self-check Q&A.
- **Architectures (`architectures/00_..05_*.md`):** This master blueprint (`>= 150` lines) plus five module ADRs (`>= 140` lines each) pairing `flowchart` and `sequenceDiagram` Mermaid views.
- **Cheatsheets (`cheatsheets/01_..05_*.md`):** Five quick-reference sheets (`>= 120` lines each) grounded verbatim in `agents-cli==1.15.0` and `google-adk==2.15.0`.
- **Slide Decks (`slides/01_..03_*.md`):** Three 12-slide Marp decks (`>= 140` lines each) ready for HTML/PDF export.
- **References & Instructor Guide:** `references/README.md` covering every URL in `data/adk_docs_urls.json` plus `INSTRUCTOR_GUIDE.md` (`>= 220` lines) with 2-day and 1-day delivery schedules.

## Official Documentation References

- [ADK Agents CLI Getting Started](https://adk.dev/get-started/agents-cli/)
- [ADK Deploy Agent Runtime with Agents CLI](https://adk.dev/deploy/agent-runtime/agents-cli/)
- [Create an ADK Agent on Agent Runtime](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/create-an-adk-agent)
- [Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials)
- [Agent Platform Pricing](https://docs.cloud.google.com/gemini-enterprise-agent-platform/pricing)
- [Agent Platform Quotas & Limits](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/agent-quotas)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
