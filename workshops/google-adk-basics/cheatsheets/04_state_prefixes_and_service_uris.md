# Cheatsheet 04 — State Scope Prefixes, Persistent Sessions, and Service URIs

> [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 04](../lectures/04_state_sessions_and_artifacts.md) | [Architecture 04](../architectures/04_state_firestore_sessions_and_gcs_artifacts_topology.md)

Quick-reference guide for session state isolation, dynamic instruction templating, persistent session backends, Cloud Storage artifacts, and verified ADK `2.15.0` `ServiceRegistry` URIs (`m04_state_sessions_artifacts`).

## 1. Session State Scope Prefixes

All state keys live in `tool_context.state` (writable inside tools and callbacks) and `context.state` (read-only inside `InstructionProvider`). ADK strips `temp:` keys before committing `EventActions.state_delta` to persistent storage.

| Prefix | Scope & Sharing Boundary | Persisted Across Restarts? | Typical TheLook Analyst Example |
| :--- | :--- | :---: | :--- |
| *(none)* | Current `session_id` only (`(app_name, user_id, session_id)`) | Yes | `state["last_sql_table"] = "order_items"` |
| `user:` | Shared across **all** sessions for the same `user_id` within `app_name` | Yes | `state["user:preferred_currency"] = "USD"` |
| `app:` | Shared globally across **all** users and sessions of `app_name` | Yes | `state["app:max_row_limit"] = 50` |
| `temp:` | Ephemeral scratchpad for the current invocation turn only | **No** | `state["temp:dry_run_bytes"] = 14_500_000` |

## 2. Instruction Templating and Context APIs

| Syntax / Symbol | Context / Location | Behavior & ADK `2.15.0` Gotcha |
| :--- | :--- | :--- |
| `{region}` | `LlmAgent(instruction=...)` | **Strict lookup:** raises `KeyError` at runtime if `"region"` is missing from `session.state`. |
| `{region?}` | `LlmAgent(instruction=...)` | **Optional lookup:** substitutes an empty string `""` when `"region"` is unset (safe default). |
| `{user:role?}` | `LlmAgent(instruction=...)` | Reads optional user-scoped state key cleanly before prompt construction. |
| `{artifact.policy.md}` | `LlmAgent(instruction=...)` | Injects text artifact content directly into instructions when stored via `ArtifactService`. |
| `ReadonlyContext.session.id` | `InstructionProvider(ctx)` | **Verified 2.15 path:** read `ctx.session.id` (NOT non-existent `ctx.session_id`!). |
| `ReadonlyContext.state` | `InstructionProvider(ctx)` | Read-only mapping view of merged `session`, `user:`, `app:`, and `temp:` keys. |
| `ToolContext.state` | Inside `FunctionTool` | Mutable delta-tracked dict; assignments become `EventActions.state_delta` automatically. |
| `await tool_context.save_artifact(filename, part)` | Inside `FunctionTool` | Saves a `types.Part` blob/text file to the configured `ArtifactService` and returns integer version (`0`, `1`, ...). |
| `await tool_context.load_artifact(filename, version=None)` | Inside `FunctionTool` | Loads the latest (or specific integer) version of a saved artifact as `types.Part`. |
| `await tool_context.list_artifacts()` | Inside `FunctionTool` | Lists all artifact filenames currently attached to the session (plus `user:` scoped artifacts). |

## 3. Verified ADK `2.15.0` `ServiceRegistry` URI Schemes

CLI commands (`adk run`, `adk web`, `adk api_server`, `adk deploy`) resolve `--session_service_uri`, `--artifact_service_uri`, and `--memory_service_uri` through `google.adk.cli.service_registry.get_service_registry()`.

| Service Flag | Supported URI Scheme | Target Backend | Notes & Limitations |
| :--- | :--- | :--- | :--- |
| `--session_service_uri` | `memory://` | `InMemorySessionService` | Ephemeral RAM; fastest for unit tests and stateless prototypes. |
| `--session_service_uri` | `sqlite+aiosqlite:///./sessions.db` or `sqlite://<path>` | `DatabaseSessionService` | Local async SQLite file (git-ignore `*.db` and `*.sqlite3`). |
| `--session_service_uri` | `postgresql+asyncpg://user:pass@host/db` | `DatabaseSessionService` | Production SQL persistence (such as opt-in Cloud SQL Postgres 16). |
| `--session_service_uri` | `mysql+aiomysql://user:pass@host/db` | `DatabaseSessionService` | Async MySQL via SQLAlchemy 2.x. |
| `--session_service_uri` | `agentengine://<reasoning_engine_id>` | `VertexAiSessionService` | Managed Agent Platform Sessions (covered in Advanced `l04_1`). |
| `--artifact_service_uri` | `memory://` | `InMemoryArtifactService` | Ephemeral in-memory versioned artifacts for local testing. |
| `--artifact_service_uri` | `file://<local_directory>` | `FileArtifactService` | Local filesystem artifact store (or `.adk/` when `--use_local_storage` is active). |
| `--artifact_service_uri` | `gs://<bucket_name>` | `GcsArtifactService` | Durable Cloud Storage artifact versioning (Basics default `<project>-adk-basics`). |
| `--memory_service_uri` | `memory://`, `sqlite:///<path>`, `rag://<corpus_id>`, `agentengine://<id>` | In-memory / SQLite / RAG / Memory Bank | Long-term cross-session semantic memory (Advanced `l04_2`–`l04_3`). |

> [!NOTE]
> `FirestoreSessionService` is wired in Python via `FirestoreSessionService(client=firestore.AsyncClient(...))` or custom `services.py` / `services.yaml` registration; it does not use a built-in CLI URI prefix in ADK `2.15.0`.

## 4. Persistent Session and Artifact Constructors (`2.15.0` Verified)

| Class & Import Path | Exact ADK `2.15.0` Constructor Signature | Critical Gotcha |
| :--- | :--- | :--- |
| `FirestoreSessionService` (`google.adk.integrations.firestore`) | `FirestoreSessionService(client=firestore.AsyncClient(project=pid, database="adk-basics-sessions"), root_collection=None)` | Does **not** accept a `database=` kwarg directly; pass a configured `firestore.AsyncClient`! Requires direct dep `google-cloud-firestore`. |
| `DatabaseSessionService` (`google.adk.sessions`) | `DatabaseSessionService(db_url="postgresql+asyncpg://...", **kwargs)` | Parameter name is **`db_url`** (NEVER `db_uri`!). |
| `GcsArtifactService` (`google.adk.artifacts`) | `GcsArtifactService(bucket_name=f"{project_id}-adk-basics")` | Bucket must exist with `roles/storage.objectUser` on the caller/runtime SA; align with `ADK_ARTIFACTS_BUCKET`. |
| `SaveFilesAsArtifactsPlugin` (`google.adk.plugins`) | `App(name=..., root_agent=..., plugins=[SaveFilesAsArtifactsPlugin(attach_file_reference=True)])` | Attach on `App(plugins=[...])`, never on `Runner(plugins=[...])`. |

## 5. Copy-Pasteable Firestore Session + GCS Artifact `Runner` and Re-Fetch Pattern

```python
import os
from google.adk.apps import App
from google.adk.artifacts import GcsArtifactService
from google.adk.integrations.firestore import FirestoreSessionService
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.runners import Runner
from google.cloud import firestore
from google.genai import types

async def run_persistent_turn(root_agent, user_id: str, prompt: str) -> dict:
    project_id = os.environ["GOOGLE_CLOUD_PROJECT"]
    db_id = os.getenv("FIRESTORE_DATABASE_ID", "adk-basics-sessions")
    bucket = os.getenv("ADK_ARTIFACTS_BUCKET") or f"{project_id}-adk-basics"

    fs_client = firestore.AsyncClient(project=project_id, database=db_id)
    session_service = FirestoreSessionService(client=fs_client)
    artifact_service = GcsArtifactService(bucket_name=bucket)

    app = App(
        name="thelook_persistent_analyst",
        root_agent=root_agent,
        plugins=[SaveFilesAsArtifactsPlugin(attach_file_reference=True)],
    )
    runner = Runner(
        app=app,
        session_service=session_service,
        artifact_service=artifact_service,
    )
    session = await session_service.create_session(app_name=app.name, user_id=user_id)
    msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])

    async for event in runner.run_async(user_id=user_id, session_id=session.id, new_message=msg):
        if event.is_final_response():
            pass

    # Re-fetch from Firestore; the initial `session` object is a stale snapshot!
    updated = await session_service.get_session(
        app_name=app.name, user_id=user_id, session_id=session.id
    )
    return dict(updated.state if updated else {})
```

## 6. `GcsArtifactService` vs. `GCSToolset` Decision Matrix (`l04_4`)

| Dimension | `GcsArtifactService` + `load_artifacts` | `GCSToolset` (`google.adk.integrations.gcs`) |
| :--- | :--- | :--- |
| **Primary Job** | Versioned session/user files (`v0`, `v1`, ...) produced or uploaded during a conversation. | General-purpose object storage exploration across arbitrary GCS buckets and prefixes. |
| **Scoping Path** | Automatically namespaced by `app_name / user_id / session_id / filename / version`. | Explicit `bucket_name` and object prefix parameters chosen per tool call. |
| **User Uploads** | Handled automatically when `SaveFilesAsArtifactsPlugin` is attached to `App`. | Requires explicit upload or read tool calls. |
| **Model Context Injection** | On-demand via `load_artifacts` or `{artifact.<filename>}` templating. | Tool returns JSON metadata or text snippets directly into `FunctionResponse`. |
| **Workshop Usage** | Persisting generated TheLook CSV/Markdown executive reports in `l04_4` & `l06_4`. | Reading shared reference policy files or inspecting bucket inventories in `l04_2` & `l04_4`. |

## 7. Dynamic `InstructionProvider` Snippet (`ReadonlyContext`)

Always access the session ID through `ctx.session.id` (never `ctx.session_id`), and return a deterministic string computed from state or Cloud Storage policy documents:

```python
from google.adk.agents.readonly_context import ReadonlyContext

def build_analyst_instruction(ctx: ReadonlyContext) -> str:
    """Compute per-turn instructions safely from session metadata and state."""
    session_id = ctx.session.id
    region = ctx.state.get("user:region", "US")
    policy_version = ctx.state.get("app:policy_version", "v1")
    return (
        f"You are the TheLook Analyst serving session {session_id} for region {region}. "
        f"Enforce retail analytics policy {policy_version} and return concise KPI summaries."
    )
```

## Official References

- [ADK Sessions Overview](https://adk.dev/sessions/)
- [ADK Session Lifecycle and Services](https://adk.dev/sessions/session/)
- [ADK Session State and Scope Prefixes](https://adk.dev/sessions/state/)
- [ADK FirestoreSessionService Integration](https://adk.dev/integrations/firestore-session-service/)
- [ADK Artifacts and GcsArtifactService Guide](https://adk.dev/artifacts/)
- [ADK Google Cloud Storage (GCSToolset) Integration](https://adk.dev/integrations/gcs/)
