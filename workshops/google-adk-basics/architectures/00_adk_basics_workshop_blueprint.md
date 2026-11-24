# Architecture 00 — Google ADK Basics Workshop Blueprint

> [Architectures Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Infrastructure Runbook](../infra/README.md) | [Lectures](../lectures/README.md)

## 1. Architectural Context and Design Mandate

**Google ADK Basics** (`workshops/google-adk-basics/`) serves as Stage 1 of the four-stage **TheLook Analyst** curriculum over `bigquery-public-data.thelook_ecommerce`. Its architecture enforces four non-negotiable engineering mandates derived from production Google Cloud deployments:

1. **Pure-Python Package Parity (Zero Notebooks):** Every lesson is an importable Python directory using valid Python identifiers (`mNN_slug/lNN_M_slug`) so ADK `2.15.0`'s `NestedAgentLoader` and `adk web` discover all 23 lessons from the workshop root with zero translation debt.
2. **Live-by-Default Execution with Deterministic `--offline` CI:** Every lesson executes against real Vertex AI, BigQuery, Firestore, Cloud Storage, Cloud Run, and Agent Runtime APIs by default. Missing ADC or placeholder project IDs fail fast with exit code `2` rather than silently mocking responses. Passing `--offline` explicitly enables `adk_lab.offline.ScriptedLlm` v2 and `adk_lab.fakes` (\$0.00 cost) for CI and air-gapped classrooms.
3. **Declarative Simplicity Budget:** Lesson `agent.py` files stay concise (`<= 60` logical lines; `<= 150` for Capstone `l06_4`) with zero `try`/`except` blocks, zero offline branches, and lazy cloud client instantiation.
4. **Org-Policy-Compliant IaC and Zero-Orphan Teardown:** Terraform (`infra/main.tf` calling `../../google-adk-shared/infra/modules/base`) enforces Uniform Bucket-Level Access, Public Access Prevention, keyless runtime service accounts, 7-day storage/table TTLs, and an `fcntl`-locked teardown ledger (`.adk_lab_state.json`).

## 2. Primary System Topology

```mermaid
flowchart TB
    subgraph L1["Layer 1: Reference Hubs (Zero agent.py or __init__.py)"]
        LEC["lectures/ (6 Chapters + 6 PNG Charts)"]
        ARC["architectures/ (Blueprint + 6 ADRs)"]
        CHT["cheatsheets/ (6 Quick-Ref Sheets)"]
        SLD["slides/ (3 Marp Decks)"]
        REF["references/README.md & INSTRUCTOR_GUIDE.md"]
    end

    subgraph L2["Layer 2: Shared Runtime & IaC Foundation"]
        LAB["adk_lab Editable Package<br/>(config, preflight, demo, offline, fakes, ledger, teardown)"]
        TFB["google-adk-shared/infra/modules/base<br/>(UBLA Bucket, BQ Datasets, AR, Keyless SA)"]
        TFL["google-adk-basics/infra/<br/>(Firestore DB + Opt-In Search & Cloud SQL)"]
        TFB --> TFL
    end

    subgraph L3["Layer 3: Pure-Python Curriculum (m00_setup + 6 Modules / 23 Lessons)"]
        M0["m00_setup/verify_environment.py"]
        M1["m01_agent_foundations (l01_1..l01_4)"]
        M2["m02_structured_contracts (l02_1..l02_2)"]
        M3["m03_tools_on_google_cloud (l03_1..l03_5)"]
        M4["m04_state_sessions_artifacts (l04_1..l04_4)"]
        M5["m05_model_context_protocol (l05_1..l05_4)"]
        M6["m06_config_testing_and_first_deploy (l06_1..l06_4 Capstone)"]
        M0 --> M1 --> M2 --> M3 --> M4 --> M5 --> M6
    end

    L1 -.->|"Grounds & Documents"| L3
    LAB --> L3
    TFL -->|"Provisions GCP Resources"| L3
```

## 3. Execution and Control-Plane Sequence

Every lesson `demo.py` invokes `adk_lab.demo.run_lesson_demo(...)` with explicit CLI `argv`, running a uniform 6-stage lifecycle with guaranteed `finally` ledger cleanup.

```mermaid
sequenceDiagram
    participant Dev as Learner or CI
    participant Demo as Lesson demo.py
    participant Lab as adk_lab.demo + preflight
    participant GCP as Vertex AI / GCP Services
    participant Ledger as fcntl Ledger (.adk_lab_state.json)

    Dev->>Demo: python demo.py [--offline] [--keep]
    Demo->>Lab: Stage 1 Preflight (check ADC, APIs, models)
    alt Live Mode Missing ADC or Project
        Lab-->>Dev: Exit Code 2 with setup commands (no fake fallback)
    else Valid Live Mode or Explicit --offline
        Lab->>Demo: Stage 2 Build (agent.py or ScriptedLlm + fakes)
        Demo->>GCP: Stage 3 Run (Runner + RunConfig max_llm_calls)
        GCP-->>Lab: Event stream + usage_metadata
        Lab-->>Dev: Stage 4 Inspect (event table, state, pricing.json USD)
        Demo->>Lab: Stage 5 Break-It (controlled guardrail failure demo)
        Lab-->>Dev: Printed diagnostic proving guardrail worked
        Lab->>Ledger: Stage 6 finally: acquire flock & inspect owner_tag
        alt --keep NOT set
            Lab->>GCP: Delete tracked ephemeral resources
            Lab->>Ledger: Remove cleaned entries & release flock
        else --keep set
            Lab-->>Dev: Retain resources for inspection (run infra/teardown.py later)
        end
    end
```

## 4. Service-to-Module and Component Contract Matrix

### Live vs. `--offline` Execution Contract

| Dimension | Live Mode (Default) | `--offline` Mode (Explicit CI Flag) |
| :--- | :--- | :--- |
| **Trigger** | `python demo.py` (no flag) | `python demo.py --offline` |
| **LLM Backend** | Real Vertex AI Gemini (`gemini-3.8-flash` via dual enterprise env) | `adk_lab.offline.ScriptedLlm` v2 driven by `offline_script.json` (`0` fake cache tokens) |
| **GCP Data Services** | Real BigQuery, Firestore, GCS, Cloud Run, Managed MCP, Agent Runtime | `adk_lab.fakes` (explicitly refuses to load without `--offline`, prefixes output `[offline]`) |
| **Missing Credentials** | Hard exit code `2` with actionable ADC setup guidance | Succeeds deterministically with zero network calls (\$0.00) |
| **Assertions** | Live response non-empty + Stage 5 Break-It check | Enforces `offline_script.json` `expect` assertions (tools, state keys, substrings) |

### Module-to-Google-Cloud and Terraform Resource Map

| Module | Google Cloud Services Exercised | Provisioning Source (`infra/main.tf` + `base/main.tf`) |
| :--- | :--- | :--- |
| `m00_setup` | Service Usage, IAM ADC, Vertex AI Model Resolution | `google_project_service.apis`, keyless SA `adk-basics-rt` |
| `m01_agent_foundations` | Vertex AI Gemini (`gemini-3.8-flash`), Billing Labels | `aiplatform.googleapis.com`, `roles/aiplatform.user` |
| `m02_structured_contracts` | BigQuery Row-Shaped Pydantic Contracts | Local Pydantic v2 + Vertex AI `set_model_response` |
| `m03_tools_on_google_cloud` | BigQuery (`thelook_ecommerce`), Knowledge Catalog, Vertex AI Search (opt-in), Gemini Code Exec | `bigquery.googleapis.com`, `adk_workshop` dataset (7d TTL), opt-in `thelook-policies-ds` |
| `m04_state_sessions_artifacts` | Cloud Storage (`<project>-adk-basics`), Firestore Native (`adk-basics-sessions`), Cloud SQL (opt-in) | `google_storage_bucket.artifacts` (UBLA+PAP+7d TTL), `google_firestore_database.sessions` |
| `m05_model_context_protocol` | Cloud Run Streamable HTTP MCP, Managed BigQuery MCP (`roles/mcp.toolUser`), MCP Toolbox | `run.googleapis.com`, `roles/mcp.toolUser` on runtime SA & `active_principal_member` |
| `m06_config_testing_and_first_deploy` | Vertex AI Agent Runtime, Cloud Build, Artifact Registry, Cloud Trace | `cloudbuild.googleapis.com`, `artifactregistry.googleapis.com`, `agent_analytics` dataset |

## 5. Architectural Trade-Offs and Anti-Patterns

| Design Choice | Chosen Approach | Rejected Alternative | Rationale |
| :--- | :--- | :--- | :--- |
| **Lesson Format** | Pure Python (`agent.py` + `demo.py` + `exercise.py`) | Jupyter `.ipynb` notebooks | Notebooks break `NestedAgentLoader` discovery and obscure production packaging. |
| **Default Session Store** | `FirestoreSessionService` (`adk-basics-sessions`) | Always-on Cloud SQL Postgres 16 | Firestore fits comfortably in the daily free tier (`50k` reads / `20k` writes); Cloud SQL bills hourly and stays opt-in (`enable_cloud_sql = false`). |
| **Offline Isolation** | Explicit `--offline` flag + `adk_lab.fakes` guard | Silent `except` fallback inside `agent.py` | Silent fallbacks mask broken credentials and IAM grants during live workshops. |
| **Parallel Cleanup** | `fcntl.flock` ledger keyed by `owner_tag` | Global delete-all script | Prevents parallel learners or CI jobs sharing a project from deleting each other's resources. |

**Anti-Patterns Enforced by Automated Gates:**
- Placing `agent.py`, `__init__.py`, or `root_agent.yaml` inside `lectures/`, `architectures/`, `cheatsheets/`, `slides/`, `references/`, or `assets/` (pollutes `adk web` dropdown).
- Importing `adk_lab.offline` or calling `bigquery.Client()` at import time inside `agent.py`.
- Leaving legacy non-`README.md` files inside the 18 moved-to stub folders.

## 6. Security, Org-Policy, and Cost Guardrails

- **Keyless Authentication Only:** Terraform provisions zero service account JSON keys (`adk-basics-rt` uses Workload Identity / GCP runtime identity; learners use `gcloud auth application-default login`).
- **Storage Hardening:** `<project>-adk-basics` enforces `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, and a 7-day lifecycle deletion rule.
- **Telemetry Privacy:** `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` is the default across `.env.example` and `adk_lab.config`.
- **Runaway Spend Protection:** Every lesson caps `RunConfig(max_llm_calls=<=12)`, enforces BigQuery `maximum_bytes_billed=50 MiB`, and tracks ephemeral engines/sessions in `.adk_lab_state.json` so `infra/teardown.py` purges Agent Runtime session storage (\$0.30/GiB-month) deterministically.

## 7. Verification Gates and Operational Readiness Contract

Every pull request and instructor pre-class check validates `workshops/google-adk-basics/` across six deterministic verification gates in `tools/verify_workshop.py`:

| Verification Gate | Enforcement Scope | Blocking Pass Criterion |
| :---: | :--- | :--- |
| **Gate 1: Static Hygiene** | All `.md`, `.py`, `.tf`, `.yaml` files | Zero retired model IDs or display names, zero corp markers, zero real project IDs or 12-digit project numbers, zero prose URL tallies. |
| **Gate 2: Notebook Gate** | Pure-Python ADK profile | Confirms `0` `.ipynb` files in the ADK track (all execution runs via `demo.py` and `adk web`). |
| **Gate 3: Links & Markdown** | `tools/check_markdown.py` & `check_links.py` | Zero broken relative links or PNG image paths, zero malformed Mermaid blocks, escaped `\$` currency, clean GFM tables. |
| **Gate 4: ADK Gold Standard** | Hubs, bundles, `AgentLoader`, AST lint, URL manifest | All 23 lessons load via `NestedAgentLoader`, `agent.py <= 60` logical lines (`<= 150` capstone), Eri Santos Apache-2.0 headers, 100% `data/adk_docs_urls.json` coverage, 18 clean moved-to stubs. |
| **Gate 5: Offline Execution** | `tools/run_workshop_scripts.py` + `pytest` | `0 FAIL`, `0 TIMEOUT` across all `demo.py --offline`, `solution.py --offline`, `grade.py --offline`, and `exercise.py` stubs. |
| **Gate 6: Live Smoke & Zero Deprecations** | `--live-gcp` curated smoke (`tests/live_smoke.txt`) | Zero ADK `DeprecationWarning` emissions, all curated live lessons succeed, and `infra/teardown.py --dry-run` leaves `0` active ledger entries. |

### Exact Pre-Class Validation Sequence

```bash
python3 workshops/google-adk-basics/infra/bootstrap.py --dry-run
python3 tools/verify_workshop.py google-adk-basics --strict-docs
python3 tools/run_workshop_scripts.py --workshop google-adk-basics
workshops/google-adk-basics/.venv/bin/pytest workshops/google-adk-basics/tests -q
python3 workshops/google-adk-basics/infra/teardown.py --dry-run
```

## 8. Official Documentation References

- [Google ADK Documentation](https://adk.dev/)
- [ADK 2.0 Architecture and Migration Overview](https://adk.dev/2.0/)
- [ADK Get Started on Google Cloud](https://adk.dev/get-started/google-cloud/)
- [Google Cloud Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials)
- [ADK Runtime Overview](https://adk.dev/runtime/)
- [Agent Platform Runtime Quickstart for ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk)
