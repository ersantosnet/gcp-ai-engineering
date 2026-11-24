# Module 04 — State, Persistent Sessions, and Cloud Storage Artifacts

> **Estimated time:** 100–120 min (4 lessons) | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.03–\$0.08 (live) | **Google Cloud services:** Vertex AI, Cloud Storage, Firestore, Cloud SQL (optional)

## Executive Overview

Stateless agents forget analyst preferences on every turn, embed brittle hard-coded policies inside Python strings, lose conversation history when a container restarts, and choke prompt context windows with raw file payloads. Module 04 upgrades the **TheLook e-commerce analyst** (`bigquery-public-data.thelook_ecommerce`) across four progressive storage planes on Google Cloud:

1. **Scoped Session State & Safe Templating (`l04_1`):** Isolate ephemeral, session, user, and application data using `session`, `user:`, `app:`, and `temp:` prefixes, `{user_name?}` optional template placeholders, and mandatory `get_session()` re-fetches after each turn.
2. **Dynamic Instructions from Cloud Storage (`l04_2`):** Replace static prompt strings with an `InstructionProvider` callable that reads `context.session.id` on `ReadonlyContext` and pulls live TheLook SLA policies from Google Cloud Storage at turn time.
3. **Persistent Sessions (`l04_3`):** Graduate from `InMemorySessionService` to **`FirestoreSessionService`** (default, backed by the named `adk-basics-sessions` Firestore Native database), contrast optional **`DatabaseSessionService(db_url=...)`** on Cloud SQL with `adk migrate session`, and preview `agentengine://` managed sessions.
4. **Versioned Artifacts on Cloud Storage (`l04_4`):** Store and version quarterly briefs and user-uploaded attachments via `GcsArtifactService`, `load_artifacts`, and `SaveFilesAsArtifactsPlugin` registered on `App(plugins=[...])`, contrasted cleanly against `GCSToolset`.

## Architecture & Data-Plane Progression

```mermaid
flowchart LR
    U["Analyst Turn<br/>(Prompt + Attachment)"] --> R["ADK 2.15 Runner + App<br/>(SaveFilesAsArtifactsPlugin)"]
    R --> IP["l04_2 InstructionProvider<br/>(context.session.id)"]
    IP --> GCS_P["Cloud Storage<br/>policies/thelook_analytics_sla.md"]
    R --> A["LlmAgent<br/>(gemini-3.8-flash)"]
    A --> ST["l04_1 ToolContext.state<br/>(session / user: / app: / temp:)"]
    ST --> SS["l04_3 SessionService<br/>Firestore (default) or Cloud SQL"]
    A --> ART["l04_4 load_artifacts<br/>GcsArtifactService (v0, v1...)"]
    ART --> GCS_A["GCS Bucket<br/>gs://my-project-id-adk-basics"]
```

## Lesson Map

| Lesson | Path | Core ADK 2.15 APIs | Google Cloud Services | Target Time |
| :--- | :--- | :--- | :--- | :---: |
| **`l04_1`** | [Session State and Templating](./l04_1_session_state_and_templating/README.md) | `ToolContext.state`, `{user_name?}`, `user:`/`app:`/`temp:`, `get_session()` | Vertex AI | 25 min |
| **`l04_2`** | [Dynamic Instructions from Cloud Storage](./l04_2_dynamic_instructions/README.md) | `InstructionProvider`, `ReadonlyContext` (`context.session.id`) | Vertex AI, Cloud Storage | 25 min |
| **`l04_3`** | [Persistent Sessions (Firestore and Cloud SQL)](./l04_3_persistent_sessions/README.md) | `FirestoreSessionService`, `DatabaseSessionService(db_url=...)`, `adk migrate session` | Vertex AI, Firestore, Cloud SQL (opt.) | 30 min |
| **`l04_4`** | [Artifacts on Cloud Storage](./l04_4_artifacts_on_cloud_storage/README.md) | `GcsArtifactService`, `load_artifacts`, `App(plugins=[SaveFilesAsArtifactsPlugin()])`, `GCSToolset` | Vertex AI, Cloud Storage | 30 min |

## Direct Artifact Index

Every lesson directory under `m04_state_sessions_artifacts/` ships a pure-Python 7-file bundle (plus `thelook_q4_brief.txt` in `l04_4`):

- `__init__.py` — Exports `agent` so `NestedAgentLoader` (`adk web`) and flat `AgentLoader` discover the lesson automatically.
- `agent.py` — Pure declarative ADK 2.15 agent (`<= 60` logical lines, zero `try`/`except`, zero offline branches).
- `demo.py` — 6-stage `adk_lab.demo` runner (`preflight`, `build`, `run`, `inspect`, `break-it`, `cleanup`).
- `exercise.py` & `solution.py` — Hands-on typed TODOs with deterministic offline verification (`--offline`).
- `offline_script.json` — Deterministic turns and `expect` assertions for CI.
- `README.md` — Intuition-first engineering guide with auto-generated `agent.py` diffs, walkthrough, Break-It forensics, and cost/cleanup commands.

## Key Engineering Invariants & Bug Fixes

- **Optional Templating (`{key?}`):** Unprefixed `{user_name}` raises `KeyError` when a fresh `adk web` session starts without initial state. Always append `?` (`{user_name?}`, `{preferred_category?}`) for optional placeholders.
- **Fresh Session Re-Fetch (`get_session()`):** `SessionService.create_session()` returns a snapshot at creation time. Always call `await session_service.get_session(...)` after `runner.run_async(...)` to inspect committed `state` and `events`.
- **Verified `ReadonlyContext` Session ID:** ADK 2.15 exposes `context.session.id` (not `context.session_id`).
- **Firestore Named Database Constructor:** `FirestoreSessionService` accepts `client=firestore.AsyncClient(project=..., database="adk-basics-sessions")` rather than a `database=` keyword argument.
- **`DatabaseSessionService(db_url=...)` & `adk migrate session`:** Use `db_url` (never `db_uri`) and `--source_db_url` / `--dest_db_url` when migrating legacy SQLite databases.
- **Warning-Free Plugins on `App`:** Register `SaveFilesAsArtifactsPlugin()` on `App(name=..., root_agent=..., plugins=[...])`, never on deprecated `Runner(plugins=...)`.

## Storage Plane Decision Matrix

Choose the right ADK 2.15 storage mechanism based on data lifetime, sharing boundary, and payload size:

| Storage Plane | API / Prefix | Lifetime & Scope | Google Cloud Backend | Ideal TheLook Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **Turn Scratchpad** | `temp:<key>` | Single invocation only (discarded after turn) | In-process memory | Intermediate tool calculations or raw SQL snippets |
| **Session State** | `<key>` (no prefix) | Single conversation session | Active `SessionService` | Active filter window, current analyst question context |
| **User State** | `user:<key>` | Cross-session per `user_id` | Active `SessionService` | Preferred currency (`USD`), default category watchlist |
| **App State** | `app:<key>` | Shared across all users of an app | Active `SessionService` | Warehouse schema version, global SLA thresholds |
| **Durable Sessions** | `FirestoreSessionService` | Persistent multi-process event + state log | Firestore Native (`adk-basics-sessions`) | Serverless session continuity without managing SQL pools |
| **Relational Sessions** | `DatabaseSessionService(db_url=...)` | Persistent ACID SQL schema | Cloud SQL Postgres (optional) or SQLite | Regulated SQL audit trails and `adk migrate session` upgrades |
| **Versioned Artifacts** | `GcsArtifactService` + `load_artifacts` | Versioned binary/text blobs (`v0`, `v1`...) | Cloud Storage (`ADK_ARTIFACTS_BUCKET`) | Quarterly briefs, CSV exports, user-uploaded attachments |
| **Raw Bucket Ops** | `GCSToolset` | General bucket/object inspection | Cloud Storage | Listing or reading arbitrary buckets outside ADK artifact versioning |

## Prerequisites & Environment Variables

Before running live M04 demos against Google Cloud, confirm Terraform outputs from `workshops/google-adk-basics/infra/` and verify `.env` sets:

- `GOOGLE_CLOUD_PROJECT` — Your target Google Cloud project ID (neutral placeholder `my-project-id` in `.env.example`).
- `GOOGLE_CLOUD_LOCATION=global` — Vertex AI endpoint for `gemini-3.8-flash` inference; `GOOGLE_CLOUD_REGION=us-central1` for regional Firestore and GCS resources.
- `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` — Dual environment flags for zero ADK 2.15 deprecation warnings.
- `FIRESTORE_DATABASE_ID=adk-basics-sessions` and `ADK_ARTIFACTS_BUCKET=<project-id>-adk-basics` — Provisioned by `infra/bootstrap.py`.

## Companion Reference Hubs

- **Theoretical Lecture:** [Lecture 04 — State, Sessions, and Artifacts](../lectures/04_state_sessions_and_artifacts.md)
- **Architecture ADR:** [Architecture 04 — State, Firestore Sessions, and GCS Artifacts Topology](../architectures/04_state_firestore_sessions_and_gcs_artifacts_topology.md)
- **Production Cheatsheet:** [Cheatsheet 04 — State Prefixes and Service URIs](../cheatsheets/04_state_prefixes_and_service_uris.md)
- **Presentation Slides:** [Deck 02 — Tools, State, Sessions, and Artifacts](../slides/02_tools_state_sessions_and_artifacts_deck.md)

## Quickstart Run Commands

```bash
# Deterministic offline verification across all four M04 lessons
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_1_session_state_and_templating/demo.py --offline
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_2_dynamic_instructions/demo.py --offline
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_3_persistent_sessions/demo.py --offline
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage/demo.py --offline

# Live Google Cloud execution (Vertex AI + GCS + Firestore; auto-cleans via adk_lab.ledger)
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_3_persistent_sessions/demo.py

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Module Production Checklist

- [ ] Every optional state placeholder uses `{key?}` so cold `adk web` sessions never raise `KeyError`.
- [ ] All `InstructionProvider` callables access `context.session.id` and keep GCS downloads lazy (zero import-time cloud calls).
- [ ] Live Firestore session runs purge temporary documents (`delete_session()` + `adk_lab.ledger`) and never commit `*.db` SQLite files.
- [ ] Artifact plugins attach to `App(plugins=[...])` with `ADK_ARTIFACTS_BUCKET` aligned to Terraform output (`<project>-adk-basics`) and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
