# Lesson `l04_3`: Persistent Sessions (Firestore and Cloud SQL)

> **Estimated time:** 30 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline / Firestore free tier) / \$0.01–\$0.02 (live Vertex AI) | **Google Cloud services:** Vertex AI, Firestore, Cloud SQL (optional)

## Why This Matters

`InMemorySessionService` discards every conversation turn the instant a Cloud Run revision scales to zero or a worker container restarts. Legacy ADK snippets also break on ADK 2.15 in three painful ways: passing an invalid URI keyword argument instead of `db_url=` to `DatabaseSessionService`, running invalid `--db_url` flags on `adk migrate session`, and committing local `sessions.db` files into Git.

This lesson keeps `agent.py` completely decoupled from storage while persisting multi-turn TheLook analyst history across full process restarts using **`FirestoreSessionService`** (default) and optional **`DatabaseSessionService(db_url=...)`** on Cloud SQL or ephemeral SQLite.

## Learning Objectives

1. Persist conversation turns across cold `Runner` restarts with **`FirestoreSessionService(client=firestore.AsyncClient(project=..., database="adk-basics-sessions"))`**.
2. Configure optional relational persistence via **`DatabaseSessionService(db_url=...)`** and migrate legacy SQLite schemas using `adk migrate session --source_db_url ... --dest_db_url ...`.
3. Preview `agentengine://<engine_id>` managed sessions (`VertexAiSessionService`) for Vertex AI Agent Runtime deployments.
4. Track and delete live Firestore session documents cleanly via `delete_session()` and `adk_lab.ledger` without leaving `*.db` files in the repository.

## Intuition First

- **What it does:** A `BaseSessionService` externalizes the event log and scoped state map outside Python process memory so any fresh `Runner` instance can call `get_session()` and resume mid-conversation.
- **Why you care:** Separating `agent.py` from the session backend means the exact same `thelook_persistent_analyst` runs locally over temp SQLite, in workshop sandboxes over serverless Firestore Native (free tier), on Cloud SQL Postgres for SQL compliance, or on managed Agent Runtime (`agentengine://`).
- **Knob to turn:** Choose the backend matching your operational profile: `FirestoreSessionService` (zero-idle-cost serverless default), `DatabaseSessionService(db_url=...)` (relational SQL via `postgresql+asyncpg://`), or `agentengine://` (managed Agent Runtime in `google-adk-advanced`).
- **Python intuition:**
  ```python
  # illustrative
  db_client = firestore.AsyncClient(project="my-project-id", database="adk-basics-sessions")
  session_service = FirestoreSessionService(client=db_client)
  ```
- **Worked example:** Firestore Native provides 50,000 reads and 20,000 writes per day on the free tier. A 2-turn persistent session uses roughly 4 reads and 4 writes—so a 30-learner classroom running 10 sessions each consumes ~1,200 reads and ~1,200 writes (\$0.00 Firestore spend), whereas running a 24/7 Cloud SQL instance incurs hourly compute charges even while idle.
- **Go deeper:** Review durable state architectures in [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb) and [Scale on GCP ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb).

## Architecture

```mermaid
sequenceDiagram
    participant U as Analyst (Elena)
    participant R1 as Runner 1 (Process A)
    participant FS as FirestoreSessionService<br/>(adk-basics-sessions)
    participant R2 as Runner 2 (Cold Restart)
    U->>R1: Turn 1: "I own Outerwear & Coats for Q4"
    R1->>FS: create_session + append_event(user, model)
    Note over R1,R2: Process A exits — Process B boots cold
    U->>R2: Turn 2: "Which category do I own?"
    R2->>FS: get_session(session_id)
    FS-->>R2: Rehydrated events (>= 2)
    R2-->>U: "You own Outerwear & Coats for Q4"
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_state_sessions_artifacts/l04_2_dynamic_instructions/agent.py
+++ m04_state_sessions_artifacts/l04_3_persistent_sessions/agent.py
@@ -1,54 +1,23 @@
-"""Dynamic InstructionProvider reading live TheLook SLA policy text from Cloud Storage."""
+"""Backend-agnostic TheLook analyst portable across Firestore, Cloud SQL, and Agent Runtime."""
 
 from __future__ import annotations
 
 import os
-from datetime import UTC, datetime
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.readonly_context import ReadonlyContext
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-DEFAULT_POLICY_BLOB = "policies/thelook_analytics_sla.md"
-
-
-def read_policy_from_gcs(bucket_name: str, blob_name: str) -> str:
-    """Download UTF-8 policy text lazily from Google Cloud Storage at turn runtime."""
-    from google.cloud import storage
-
-    client = storage.Client()
-    return client.bucket(bucket_name).blob(blob_name).download_as_text(encoding="utf-8")
-
-
-def build_analyst_instruction(context: ReadonlyContext) -> str:
-    """Compute a turn-scoped system instruction grounded in Cloud Storage policy text."""
-    session_id = context.session.id
-    user_id = context.user_id
-    tier = str(context.state.get("analyst_tier", "Standard"))
-    now_utc = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
-
-    policy_text = context.state.get("cached_policy_text")
-    if not policy_text:
-        project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or "my-project-id"
-        bucket = (
-            str(context.state.get("app:policy_bucket") or "")
-            or os.getenv("ADK_ARTIFACTS_BUCKET")
-            or f"{project_id}-adk-basics"
-        )
-        blob_name = os.getenv("THELOOK_POLICY_BLOB", DEFAULT_POLICY_BLOB)
-        policy_text = read_policy_from_gcs(bucket, blob_name)
-
-    return (
-        f"You are the TheLook e-commerce analytics assistant.\n"
-        f"Timestamp: {now_utc} | Session: {session_id} | User: {user_id} | Tier: {tier}.\n"
-        f"Enforce the active TheLook Analytics SLA policy verbatim:\n{policy_text}\n"
-        f"Cite exact byte caps and PII restrictions when advising the analyst."
-    )
-
 
 root_agent = LlmAgent(
-    name="thelook_dynamic_policy_analyst",
+    name="thelook_persistent_analyst",
     model=DEFAULT_MODEL,
-    description="TheLook analyst whose system prompt refreshes dynamically from Cloud Storage.",
-    instruction=build_analyst_instruction,
+    description=(
+        "Stateless agent definition whose conversation memory persists across cold "
+        "restarts via FirestoreSessionService or DatabaseSessionService."
+    ),
+    instruction=(
+        "You are the TheLook e-commerce analyst supporting persistent multi-turn sessions.\n"
+        "Remember the analyst's owned product category, reporting quarter, and region from "
+        "earlier events in the session history, and answer follow-up questions concisely."
+    ),
 )
```
<!-- adk-lesson-diff:end -->

- Decouples `agent.py` completely from GCS or database imports so the identical `LlmAgent` works seamlessly across `InMemorySessionService`, `FirestoreSessionService`, `DatabaseSessionService`, and `VertexAiSessionService`.
- Moves all persistence backend wiring (`FirestoreSessionService` live, `FakeFirestoreClient` + temp-dir `DatabaseSessionService(db_url=...)` offline) into `demo.py`.

## Code Walkthrough

`agent.py` stays pure and backend-agnostic:

```python
root_agent = LlmAgent(
    name="thelook_persistent_analyst",
    model=DEFAULT_MODEL,
    description=(
        "Stateless agent definition whose conversation memory persists across cold "
        "restarts via FirestoreSessionService or DatabaseSessionService."
    ),
    instruction=(
        "You are the TheLook e-commerce analyst supporting persistent multi-turn sessions.\n"
        "Remember the analyst's owned product category, reporting quarter, and region from "
        "earlier events in the session history, and answer follow-up questions concisely."
    ),
)
```

In `demo.py`, live mode passes a named `firestore.AsyncClient` directly into `FirestoreSessionService(client=...)` (because ADK 2.15's constructor accepts `client=` and `root_collection=`, not `database=`):

```python
# illustrative
client_1 = firestore.AsyncClient(project=cfg.project_id, database="adk-basics-sessions")
svc_1 = FirestoreSessionService(client=client_1)
```

When migrating an existing SQLite database to the current ADK 2.15 relational schema, always use the verified `--source_db_url` and `--dest_db_url` CLI flags:

```bash
# Valid ADK 2.15 migration flags (never --db_url)
uv run --directory workshops/google-adk-basics adk migrate session \
  --source_db_url sqlite:///legacy.db \
  --dest_db_url sqlite:///migrated.db
```

For managed production sessions on Vertex AI Agent Runtime (`agentengine://<engine_id>`), continue to `google-adk-advanced` (`m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions`).

## Run It

```bash
# Live default (FirestoreSessionService against named database `adk-basics-sessions`)
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_3_persistent_sessions/demo.py

# Deterministic offline CI mode (FakeFirestoreClient + temp-dir SQLite cold restart)
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_3_persistent_sessions/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it` in `demo.py`) calls `DatabaseSessionService(connection_uri="sqlite+aiosqlite:///:memory:")` using an unrecognized URI keyword argument. Because ADK 2.15's signature accepts `(self, db_url=None, db_engine=None, **kwargs)`, `connection_uri` is ignored as an extra kwarg and ADK immediately raises:

`ValueError: Exactly one of 'db_url' or 'db_engine' must be provided.`

**Remediation:** Always pass `db_url=...` (e.g., `postgresql+asyncpg://...` or a temporary `sqlite+aiosqlite:///...` path outside the repo).

## Cost and Cleanup

- **Guardrails:** `RunConfig(max_llm_calls=12)` caps model calls (`gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output). Firestore Native stays within the daily free tier (50k reads / 20k writes).
- **Cloud cleanup:** Live runs record `firestore_session_doc` under `owner_tag="basics:l04_3"`, call `await svc_2.delete_session(...)` (purging both session docs and `events` subcollections) unless `--keep` is set, and leave zero `*.db` files inside the workshop.
- **Audit command:** `python3 workshops/google-adk-basics/infra/teardown.py --dry-run`.

## Exercise

Open `exercise.py` and implement `build_session_service(backend, ...)` and `verify_sqlite_cold_restart()` inside a temporary directory so zero `sessions.db` files ever touch the repo.

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_3_persistent_sessions/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_3_persistent_sessions/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l04_2`: Dynamic Instructions from Cloud Storage](../l04_2_dynamic_instructions/README.md)
- **Next:** [Lesson `l04_4`: Artifacts on Cloud Storage](../l04_4_artifacts_on_cloud_storage/README.md)
- **Module Home:** [Module 04 — State, Sessions, and Artifacts](../README.md)

## Official Documentation

- [ADK FirestoreSessionService Integration](https://adk.dev/integrations/firestore-session-service/)
- [ADK Sessions Overview](https://adk.dev/sessions/)
- [ADK Session Lifecycle and Services](https://adk.dev/sessions/session/)

## Go Deeper

- [Memory and State Notebook](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Scale on GCP ADK and Agent Runtime Notebook](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- **See Also:** [Google ADK Advanced Workshop](../../../google-adk-advanced/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
