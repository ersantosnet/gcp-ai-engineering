# Architecture 04 — State, Firestore Sessions, and Cloud Storage Artifacts Topology

> [Architectures Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lecture 04](../lectures/04_state_sessions_and_artifacts.md) | [Cheatsheet 04](../cheatsheets/04_state_prefixes_and_service_uris.md)

## 1. Architectural Context and Design Mandate

Module 04 (`m04_state_sessions_artifacts`, Lessons `l04_1`–`l04_4`) transitions the **TheLook Analyst** from stateless, in-memory development runs to **durable, multi-session, artifact-producing enterprise agents** backed by Google Cloud Firestore and Cloud Storage.

Five concrete architectural decisions govern Module 04:
1. **Explicit Four-Scope State Isolation:** Separate ephemeral scratch values (`temp:`), single-conversation working state (unprefixed), cross-session analyst preferences (`user:`), and application-wide flags (`app:`).
2. **Safe Templating & Dynamic Policies:** Always use optional `{key?}` placeholders when keys may be unset, read session IDs via `context.session.id` inside `InstructionProvider`, and load changing business policies from Cloud Storage at turn time without redeploying code.
3. **Serverless Firestore as the Default Persistent Session Store:** Provision a named Firestore Native database (`adk-basics-sessions`, `enable_firestore = true`) wired via `FirestoreSessionService(client=firestore.AsyncClient(project=..., database="adk-basics-sessions"))`, keeping Cloud SQL Postgres 16 (`DatabaseSessionService(db_url=...)`) opt-in so workshops stay inside Firestore's free tier.
4. **Always Re-Fetch Sessions Post-Turn:** Call `await session_service.get_session(...)` after `runner.run_async()` rather than reading the stale `Session` object returned by `create_session()`.
5. **Clear Boundary Between `GcsArtifactService` and `GCSToolset`:** Use `GcsArtifactService` + `load_artifacts` + `SaveFilesAsArtifactsPlugin` for session-scoped versioned files, and `GCSToolset` for general bucket browsing.

## 2. Primary System Topology

```mermaid
flowchart TB
    subgraph AGENT["Agent Turn Execution (m04)"]
        IP["InstructionProvider(ReadonlyContext)<br/>(context.session.id + GCS Policy)"]
        LLM["LlmAgent ({key?} Templating)<br/>+ load_artifacts Tool"]
        TC["ToolContext<br/>(state deltas + save_artifact)"]
        APP["App(plugins=[SaveFilesAsArtifactsPlugin()])"]
        IP --> LLM --> TC
        APP --> LLM
    end

    subgraph SESSIONS["Session Persistence Plane (l04_3)"]
        MEM["InMemorySessionService<br/>(Dev & --offline CI)"]
        FS[("FirestoreSessionService (Default)<br/>Named DB: adk-basics-sessions")]
        SQL[("DatabaseSessionService(db_url=...)<br/>Opt-In Cloud SQL Postgres 16")]
        VAE[("VertexAiSessionService<br/>agentengine:// (Advanced l04_1)")]
    end

    subgraph STORAGE["Cloud Storage Plane (l04_2, l04_4)"]
        ART[("GcsArtifactService<br/>gs://project-adk-basics/ (Versioned)")]
        GCST["GCSToolset<br/>(General Bucket Read / List)"]
        POL[("GCS Policy Blobs<br/>policies/thelook_analytics_sla.md")]
        GCST --> POL
    end

    TC -->|"append_event(state_delta)"| MEM
    TC -->|"append_event(state_delta)"| FS
    TC -->|"append_event(state_delta)"| SQL
    TC -->|"append_event(state_delta)"| VAE
    TC -->|"save_artifact / load_artifact"| ART
    IP -->|"Dynamic Read"| POL
```

## 3. Execution and Control-Plane Sequence

```mermaid
sequenceDiagram
    participant Caller as Caller / demo.py
    participant Runner as Runner + App
    participant FS as FirestoreSessionService
    participant GCS as GcsArtifactService
    participant Tool as Analyst Report Tool

    Caller->>FS: await create_session(app_name, user_id)
    FS-->>Caller: Initial Session Snapshot (state={})
    Caller->>Runner: run_async(user_id, session_id, "Generate Q4 Outerwear brief")
    Runner->>Tool: save_executive_brief(tool_context)
    Tool->>Tool: tool_context.state["user:last_category"] = "Outerwear"
    Tool->>Tool: tool_context.state["temp:scratch_rows"] = 42
    Tool->>GCS: await tool_context.save_artifact("brief.md", part)
    GCS-->>Tool: version = 0
    Runner->>FS: append_event(state_delta excluding temp:, artifact_delta={"brief.md": 0})
    Runner-->>Caller: yield final Event (event.is_final_response() == True)
    Note over Caller,FS: Do NOT inspect initial session.state - always re-fetch!
    Caller->>FS: await get_session(app_name, user_id, session_id)
    FS-->>Caller: Fresh Session (user:last_category="Outerwear", temp: stripped)
    Caller->>GCS: await load_artifact(app_name, user_id, session_id, "brief.md")
    GCS-->>Caller: Version 0 Markdown brief
```

## 4. Service-to-Module and Component Contract Matrix

### State Scope & Persistence Contract

| Prefix | Scope | Survives Restart? | Stripped Before Storage? | Lesson |
| :--- | :--- | :---: | :---: | :---: |
| *(none)* | Single `session_id` | Yes | No | `l04_1` |
| `user:` | All sessions for `user_id` | Yes | No | `l04_1`, `l04_3` |
| `app:` | All users of `app_name` | Yes | No | `l04_1` |
| `temp:` | Single invocation turn only | **No** | **Yes** | `l04_1` |

### Session Backend Decision Matrix

| Backend | Constructor / URI | Default in Basics | Typical Latency | Cost Profile |
| :--- | :--- | :---: | :---: | :--- |
| **`InMemorySessionService`** | `memory://` | `--offline` / pytest | `~1 ms` | \$0.00 (volatile RAM) |
| **`FirestoreSessionService`** | `FirestoreSessionService(client=firestore.AsyncClient(database="adk-basics-sessions"))` | **Live Default** | `~28 ms` | Free tier covers `50k` reads + `20k` writes/day |
| **`DatabaseSessionService`** | `DatabaseSessionService(db_url="postgresql+asyncpg://...")` | Opt-In (`enable_cloud_sql = false`) | `~18 ms` | Hourly Cloud SQL `db-f1-micro` billing |
| **`VertexAiSessionService`** | `agentengine://<id>` | Preview / Advanced `l04_1` | `~42 ms` | \$0.30/GiB-month storage until purged |

## 5. Architectural Trade-Offs and Anti-Patterns

- **Trade-Off — Firestore Native vs. Cloud SQL Postgres 16:** Firestore requires zero VPC connectors, scales to zero with zero idle hourly cost, and accommodates a 30-learner cohort inside `24%` of daily free reads and `45%` of free writes (`12,000` reads / `9,000` writes). Choose `DatabaseSessionService(db_url=...)` on Cloud SQL when existing enterprise workloads require relational SQL joins or strict SQLAlchemy transaction tooling.
- **Trade-Off — `GcsArtifactService` vs. `GCSToolset`:** `GcsArtifactService` automatically versions (`v0`, `v1`, ...) and namespaces blobs per `(app_name, user_id, session_id)`, preventing cross-user leaks. `GCSToolset` is broader and suited only for reading shared read-only reference buckets.
- **Anti-Pattern 1 — Passing `database=` to `FirestoreSessionService`:** ADK `2.15.0` takes `client=firestore.AsyncClient(project=..., database=...)` and raises `TypeError` on an unknown `database=` keyword.
- **Anti-Pattern 2 — Passing `db_uri=` to `DatabaseSessionService`:** The canonical `2.15.0` keyword is `db_url=`.
- **Anti-Pattern 3 — Unoptional `{key}` in Instructions:** Referencing `{region}` before a tool populates it crashes with `KeyError`; use `{region?}`.
- **Anti-Pattern 4 — Reading `context.session_id`:** `ReadonlyContext` exposes `context.session.id`, not `context.session_id`.

## 6. Security, Org-Policy, and Cost Guardrails

- **Org-Policy Bucket Controls:** Terraform configures `<project>-adk-basics` with `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, and a 7-day automatic object deletion rule.
- **Bucket Naming Alignment:** `.env.example` sets `ADK_ARTIFACTS_BUCKET=<project>-adk-basics` to match `infra/main.tf` (`workshop_short_name = "basics"`), preventing bucket-not-found errors during live smoke runs.
- **Firestore Cleanup in Ledger:** `l04_3` calls `await session_service.delete_session(...)` and records `firestore_session_doc` entries in `adk_lab.ledger` (with `project_id` and `database`) so no orphaned session documents accumulate.
- **Keyless Storage Access:** Both Firestore (`roles/datastore.user`) and GCS (`roles/storage.objectUser` scoped to `<project>-adk-basics`) authenticate strictly via ADC or the keyless `adk-basics-rt` service account.

## 7. Reference Persistence Wiring Contract and Verification Criteria

The verified Module 04 runtime attaches `SaveFilesAsArtifactsPlugin` on `App`, passes a named-database `firestore.AsyncClient` to `FirestoreSessionService`, and re-fetches sessions via `get_session()`:

```python
import os
from google.adk.apps import App
from google.adk.artifacts import GcsArtifactService
from google.adk.integrations.firestore import FirestoreSessionService
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.runners import Runner
from google.cloud import firestore

def build_persistent_runner(root_agent) -> Runner:
    project_id = os.environ["GOOGLE_CLOUD_PROJECT"]
    db_id = os.getenv("FIRESTORE_DATABASE_ID", "adk-basics-sessions")
    bucket_name = os.getenv("ADK_ARTIFACTS_BUCKET") or f"{project_id}-adk-basics"

    session_service = FirestoreSessionService(
        client=firestore.AsyncClient(project=project_id, database=db_id),
        root_collection=None,
    )
    artifact_service = GcsArtifactService(bucket_name=bucket_name)
    app = App(
        name="thelook_stateful_analyst",
        root_agent=root_agent,
        plugins=[SaveFilesAsArtifactsPlugin(attach_file_reference=True)],
    )
    return Runner(
        app=app,
        session_service=session_service,
        artifact_service=artifact_service,
    )
```

### Module 04 Acceptance Assertions

- `l04_1` verifies `session`, `user:`, and `app:` keys persist across `get_session()` while `temp:` keys disappear at turn end, and `{missing_key?}` avoids `KeyError`.
- `l04_2` reads `ctx.session.id` cleanly on `ReadonlyContext` and fetches TheLook policy content from GCS (or `adk_lab.fakes` under `--offline`).
- `l04_3` persists sessions into `adk-basics-sessions`, deletes test sessions in Stage 6, and documents `DatabaseSessionService(db_url=...)` + `adk migrate session --source_db_url/--dest_db_url`.
- `l04_4` creates and reloads versioned GCS artifacts via `GcsArtifactService` and `load_artifacts` while cleaning up blobs via `adk_lab.ledger`.

## 8. Official Documentation References

- [ADK Sessions Overview](https://adk.dev/sessions/)
- [ADK Session Lifecycle and Services](https://adk.dev/sessions/session/)
- [ADK Session State and Scope Prefixes](https://adk.dev/sessions/state/)
- [ADK FirestoreSessionService Integration](https://adk.dev/integrations/firestore-session-service/)
- [ADK Artifacts and GcsArtifactService Guide](https://adk.dev/artifacts/)
- [ADK Google Cloud Storage (GCSToolset) Integration](https://adk.dev/integrations/gcs/)
