# Lecture 04 — Session State, Dynamic Instructions, Persistent Sessions, and Cloud Storage Artifacts

> [Lectures Index](./README.md) | [Workshop README](../README.md) | [Architecture 04](../architectures/04_state_firestore_sessions_and_gcs_artifacts_topology.md) | [Cheatsheet 04](../cheatsheets/04_state_prefixes_and_service_uris.md) | [Slide Deck 02](../slides/02_tools_state_sessions_and_artifacts_deck.md)

**Module Covered:** `m04_state_sessions_artifacts` (`l04_1_session_state_and_templating`, `l04_2_dynamic_instructions`, `l04_3_persistent_sessions`, `l04_4_artifacts_on_cloud_storage`)

## 1. Engineering Problem and Production Stakes

Once **TheLook Analyst** can run read-only BigQuery queries and emit typed JSON rows, four stateful enterprise requirements arrive immediately on Day 2 of real usage:

1. **Process Restarts Wipe In-Memory Conversations:** `InMemorySessionService` stores every conversation strictly in Python process RAM. The moment a Cloud Run revision autoscales to zero, a container restarts, or a learner reopens a session tomorrow morning, all conversation history, analyst preferences (`user:currency`, `user:region`), and intermediate `output_key` findings vanish permanently.
2. **Stale Snapshots and Fragile Prompt Templates:** Three subtle ADK runtime traps caught dozens of developers in earlier workshops:
   - Putting `{region}` inside `LlmAgent(instruction=...)` crashes with `KeyError` on turn 1 before any tool populates `"region"`—whereas optional `{region?}` handles unset keys safely.
   - Accessing `context.session_id` inside an `InstructionProvider` raises `AttributeError` because ADK `2.15.0`'s `ReadonlyContext` exposes `context.session.id`.
   - Inspecting `session.state` on the initial `Session` variable returned by `create_session()` after `runner.run_async()` reads a stale snapshot; callers must re-fetch via `await session_service.get_session(...)`.
3. **Hardcoded Prompts Cannot Track Living Business Policies:** Merchandising teams update quarterly margin targets, regional holiday calendars, and VIP refund thresholds weekly. Baking those policies directly into Python string literals inside `agent.py` forces a full CI/CD release every time finance edits a single paragraph. Loading policy text dynamically from Google Cloud Storage inside an `InstructionProvider` lets policies update instantaneously with zero code redeployment.
4. **Stuffing Multi-Megabyte Files into Prompt History:** Analysts regularly upload CSV extracts, quarterly PDFs, or request generated Markdown executive briefs. Dumping raw 500 KB files directly into chat messages bloats prompt token costs on every subsequent turn and quickly blows past context budgets. Separating binary/text files into versioned **Artifacts** (`GcsArtifactService` + `load_artifacts` + `SaveFilesAsArtifactsPlugin`) keeps conversation history lean while preserving durable, auditable file versions (`v0`, `v1`, ...).

Module 04 solves all four operational problems cleanly across `l04_1` through `l04_4` using Firestore Native (`adk-basics-sessions`), opt-in Cloud SQL Postgres 16, and org-policy-hardened Cloud Storage (`gs://<project>-adk-basics`).

## 2. Core Mental Model and First Principles

ADK `2.15.0` models agent memory and storage across **three orthogonal planes**:

| Plane | ADK Abstraction | Storage Unit | Lifetime & Sharing Scope |
| :--- | :--- | :--- | :--- |
| **1. Structured State** | `ToolContext.state` / `EventActions.state_delta` | JSON-serializable key-value map | Scoped by prefix: session (unprefixed), `user:`, `app:`, or ephemeral `temp:` |
| **2. Conversation Log** | `BaseSessionService` (`FirestoreSessionService`, `DatabaseSessionService`, `VertexAiSessionService`) | Ordered `Session` + `Event` history | Durable across restarts (`(app_name, user_id, session_id)`) |
| **3. Versioned Files** | `BaseArtifactService` (`GcsArtifactService`) + `load_artifacts` | Versioned `types.Part` blobs (`v0`, `v1`, ...) | Session- or `user:`-scoped blobs in Cloud Storage, loaded into context only on demand |

### The Four State Scope Prefixes

Every state mutation inside a tool (`tool_context.state["key"] = value`) is recorded by ADK as an entry inside `EventActions.state_delta` and committed atomically when `SessionService.append_event()` succeeds:

1. **Session Scope (no prefix, e.g., `state["active_category"] = "Outerwear"`):** Isolated strictly to the current `(app_name, user_id, session_id)`. Ideal for active filters, pagination cursors, and `output_key` results.
2. **User Scope (`user:`, e.g., `state["user:preferred_currency"] = "USD"`):** Persisted across **all** sessions belonging to the same `user_id` inside `app_name`. When an analyst opens a fresh session tomorrow, their saved preferences load automatically.
3. **Application Scope (`app:`, e.g., `state["app:policy_version"] = "2026-Q4"`):** Shared globally across **every** user and session of `app_name`. Ideal for read-mostly feature flags and global policy tags.
4. **Temporary Turn Scope (`temp:`, e.g., `state["temp:raw_dry_run_bytes"] = 14_500_000`):** Alive only during the current invocation turn (for passing intermediate values between tools or workflow nodes) and **stripped automatically** before `SessionService` commits to disk—never inflating Firestore or SQL storage.

### `GcsArtifactService` vs. `GCSToolset` Mental Boundary

Do not confuse ADK's two Cloud Storage abstractions:
- **`GcsArtifactService`** manages **conversation-scoped, versioned artifacts** (`app_name / user_id / session_id / filename / version`). Tools save files via `await tool_context.save_artifact("brief.md", part)`, users upload files automatically via `App(plugins=[SaveFilesAsArtifactsPlugin()])`, and Gemini inspects files on demand through the `load_artifacts` tool.
- **`GCSToolset`** (`google.adk.integrations.gcs`) exposes general-purpose bucket inspection and object reading across shared GCS buckets (e.g., reading reference data feeds outside a user's private session folder).

## 3. Intuition and Worked Quantitative Example

### Operational Intuition: Why Firestore Native Is the Default Basics Session Store

Choosing a persistent session backend is an operational trade-off among **idle hourly cost**, **VPC networking complexity**, **read/write latency**, and **free-tier headroom**:

| Backend | Idle Hourly Cost | VPC / Auth Setup | Typical Round-Trip Latency | Basics Role |
| :--- | :---: | :--- | :---: | :--- |
| `InMemorySessionService` | \$0.00 | None | `~1 ms` | Unit tests & `--offline` CI |
| **`FirestoreSessionService`** | **\$0.00** (serverless free tier) | Keyless ADC / SA IAM only | `~28 ms` | **Default persistent backend** (`adk-basics-sessions`) |
| `DatabaseSessionService` (Cloud SQL) | Hourly instance billing (`db-f1-micro`) | SQL Auth / Cloud SQL Proxy | `~18 ms` | Opt-in (`enable_cloud_sql = false`) |
| `VertexAiSessionService` | \$0.00 idle compute / \$0.30/GiB-mo storage | Agent Runtime resource ID | `~42 ms` | Previewed here; full lab in Advanced `l04_1` |

### 4-Line Python Firestore Free-Tier Sizing Rule

Google Cloud Firestore Native includes **50,000 document reads**, **20,000 document writes**, and **1 GiB storage** per day in its free tier (`us-central1` / `nam5`):

```python
def firestore_free_tier_pct(learners: int, turns_per_learner: int, reads_per_turn: int = 4, writes_per_turn: int = 3) -> tuple[float, float]:
    reads_pct = (learners * turns_per_learner * reads_per_turn / 50_000) * 100.0
    writes_pct = (learners * turns_per_learner * writes_per_turn / 20_000) * 100.0
    return round(reads_pct, 1), round(writes_pct, 1)
```

### Worked Numerical Example: 30-Learner Live Workshop Cohort on Firestore Native

Suppose you deliver a full live classroom session of **Google ADK Basics** to **30 learners** sharing a workshop environment (or measure aggregate load across a team of 30 analysts). Each learner executes **10 multi-turn persistent sessions** across `l04_3` and capstone tests, totaling `300` multi-turn session cycles (modeled at ~`10` turns per user day, averaging **4 Firestore reads** and **3 Firestore writes** per turn to fetch session state, append user/model events, and re-fetch updated snapshots):

1. **Daily Firestore Document Reads:**
   - `30 learners * 10 turns * 4 reads/turn * 10 session bursts = 12,000` reads/day across intensive cohort practice (or `1,200` reads for a single 10-turn lab).
   - Free-tier utilization at `12,000` reads: `12,000 / 50,000 = 24.0%` of the daily free tier (**76% headroom remaining**).
2. **Daily Firestore Document Writes:**
   - `30 learners * 10 turns * 3 writes/turn * 10 bursts = 9,000` writes/day.
   - Free-tier utilization at `9,000` writes: `9,000 / 20,000 = 45.0%` of the daily free tier (**55% headroom remaining**).
3. **Storage & Cleanup Comparison:**
   - Each 10-turn JSON event document averages ~`15 KiB`; `300` sessions occupy ~`4.5 MiB` (`< 0.5%` of Firestore's `1 GiB` free storage), and Stage 6 deletes workshop test sessions automatically.
   - Contrast with leaving an opt-in Cloud SQL `db-f1-micro` instance running 24/7 for a month (~`\$7.67`–`\$10.00/month` even when completely idle) or leaving unpurged Agent Runtime Sessions storage (`\$0.30 / GiB-month`).

**Operational Decision:** Defaulting `enable_firestore = true` with a dedicated named database `adk-basics-sessions` gives every learner authentic, zero-VPC, persistent cloud session storage inside the free tier while keeping Cloud SQL opt-in (`enable_cloud_sql = false`).

![Module 04 Persistent Session Backends and Firestore Free-Tier Headroom](../assets/04_session_backend_latency_and_storage_profile.png)

*Figure 4.1: 30-learner cohort Firestore Native read/write utilization against daily free-tier limits (left) and round-trip latency / cost profiles across ADK `2.15.0` session backends (right).*

## 4. ADK 2.15.0 Internals and API Surface

### 4.1 Verified ADK `2.15.0` Constructors and Critical Parameter Fixes

Every constructor below was inspected directly in ADK `2.15.0` source code during Phase 0 and Phase 1 exploration:

| Symbol & Canonical Import | Exact ADK `2.15.0` Signature | Legacy Trap Fixed in Phase 1 |
| :--- | :--- | :--- |
| `FirestoreSessionService` (`google.adk.integrations.firestore`) | `FirestoreSessionService(client: Optional[firestore.AsyncClient] = None, root_collection: Optional[str] = None)` | Does **not** accept `database=`! Pass `firestore.AsyncClient(project=..., database="adk-basics-sessions")` (`CL-174`, requires direct dep `google-cloud-firestore`). |
| `DatabaseSessionService` (`google.adk.sessions`) | `DatabaseSessionService(db_url: Optional[str] = None, db_engine: Optional[AsyncEngine] = None, **kwargs)` | Parameter is **`db_url`**—passing legacy `db_uri=` is absorbed by `**kwargs` and raises `ValueError: Exactly one of 'db_url' or 'db_engine' must be provided.` (**Phase 1 Fix #4**). |
| `GcsArtifactService` (`google.adk.artifacts`) | `GcsArtifactService(bucket_name: str, **kwargs)` | Bucket must align with Terraform's `<project>-adk-basics` via `ADK_ARTIFACTS_BUCKET`. |
| `SaveFilesAsArtifactsPlugin` (`google.adk.plugins`) | `SaveFilesAsArtifactsPlugin(attach_file_reference: bool = True)` | Must be attached on `App(plugins=[...])`, never `Runner(plugins=...)`. |
| `load_artifacts` (`google.adk.tools`) | Pre-instantiated `LoadArtifactsTool` singleton | Pass `tools=[load_artifacts]` (no parentheses needed when using the singleton). |
| `ReadonlyContext` (`google.adk.agents.readonly_context`) | `ctx.session.id`, `ctx.state`, `ctx.invocation_id`, `ctx.agent_name` | Session ID lives on **`ctx.session.id`**, never `ctx.session_id` (**Phase 1 Fix #8**). |

### 4.2 Verified Instruction Templating Rules (`Phase 1 Fix #9`)

ADK's `inject_session_state()` processor scans `LlmAgent.instruction` for `{...}` placeholders on every turn before sending the system prompt to Gemini:
- `{key}` (**strict**): Looks up `state["key"]` and raises `KeyError` immediately if absent. Use only when initial state guarantees the key exists.
- `{key?}` (**optional**): Looks up `state["key"]` and substitutes `""` cleanly when absent. **Always prefer `{key?}`** for progressive analyst preferences (`{user:region?}`, `{active_category?}`).
- `{artifact.policy_brief.md}`: Loads the latest saved text artifact named `policy_brief.md` directly into the prompt.

### 4.3 Verified `ServiceRegistry` URI Schemes (`adk run` / `adk web` / `adk deploy`)

When launching agents from the ADK CLI, pass standard URI schemes resolved by `google.adk.cli.service_registry.get_service_registry()`:

- **Sessions (`--session_service_uri`):** `memory://`, `sqlite+aiosqlite:///./sessions.db`, `postgresql+asyncpg://...`, `mysql+aiomysql://...`, `agentengine://<id>`.
- **Artifacts (`--artifact_service_uri`):** `memory://`, `file:///tmp/adk_artifacts`, `gs://<bucket_name>`.
- **Memory (`--memory_service_uri`):** `memory://`, `sqlite:///<path>`, `rag://<rag_corpus_id>`, `agentengine://<id>`.
- **Schema Migration CLI:** `adk migrate session --source_db_url <old_url> --dest_db_url <new_url>` (**Phase 1 Fix #5**).

### 4.4 Mandatory Post-Turn Session Re-Fetch (`Phase 1 Fix #10`)

When `runner.run_async()` executes against `FirestoreSessionService`, `DatabaseSessionService`, or `VertexAiSessionService`, state deltas are written directly to the remote backend through `append_event()`. The local Python `Session` instance captured earlier from `await session_service.create_session(...)` is **not** mutated in place. Always call:

```python
fresh_session = await session_service.get_session(
    app_name=app.name,
    user_id=user_id,
    session_id=session.id,
)
```

before asserting or displaying committed `state` keys!

### 4.5 Firestore Document Hierarchy and GCS Object Path Layout

Understanding the exact on-disk layout in Firestore Native and Cloud Storage makes debugging live runs effortless:

```text
Firestore Database: adk-basics-sessions
└── apps/{app_name}
    ├── state (app: global keys)
    └── users/{user_id}
        ├── state (user: cross-session keys)
        └── sessions/{session_id}
            ├── state (session-scoped keys; temp: keys never written)
            └── events/{event_id} (append-only Event documents)

Cloud Storage Bucket: gs://<project>-adk-basics/ (UBLA + PAP + 7-day TTL)
└── {app_name}/{user_id}/{session_id}/{filename}/
    ├── 0  (initial version saved by tool_context.save_artifact)
    └── 1  (updated version after revision turn)
```

Notice how `delete_session()` inside `FirestoreSessionService` removes both the `events` subcollection and the parent session document, while leaving `users/{user_id}` state intact unless explicitly purged.

## 5. Google Cloud Reference Architecture and Dataflow

```mermaid
flowchart TB
    subgraph TURN["Agent Turn Runtime (m04)"]
        IP["InstructionProvider(ReadonlyContext)<br/>(ctx.session.id + Live GCS Policy)"]
        AGT["LlmAgent ({user:region?} + load_artifacts)"]
        PLG["App(plugins=[SaveFilesAsArtifactsPlugin()])"]
        TC["ToolContext<br/>(state deltas + save_artifact / load_artifact)"]
        IP --> AGT --> TC
        PLG --> AGT
    end

    subgraph SESS["Persistent Session Backends (l04_3)"]
        FS[("Firestore Native (Default)<br/>DB: adk-basics-sessions")]
        SQL[("Cloud SQL Postgres 16 (Opt-In)<br/>DatabaseSessionService(db_url=...)")]
        AE[("Agent Runtime Sessions<br/>agentengine:// (Advanced l04_1)")]
    end

    subgraph GCS["Cloud Storage Plane (l04_2, l04_4)"]
        ART[("GcsArtifactService<br/>gs://project-adk-basics (UBLA+PAP+7d TTL)")]
        GCST["GCSToolset<br/>(General Bucket Inspection)"]
        POL[("Policy Object<br/>policies/thelook_analytics_sla.md")]
        GCST --> POL
    end

    TC -->|"append_event(state_delta sans temp:)"| FS
    TC -->|"append_event (opt-in)"| SQL
    TC -->|"append_event (preview)"| AE
    TC -->|"save_artifact (v0, v1...)"| ART
    IP -->|"Dynamic Policy Load"| POL
```

### State Commit, Re-Fetch, and Artifact Versioning Sequence (`l04_1`–`l04_4`)

```mermaid
sequenceDiagram
    participant Caller as Caller / demo.py
    participant Runner as Runner (App + SaveFilesAsArtifactsPlugin)
    participant FS as FirestoreSessionService
    participant GCS as GcsArtifactService
    participant Tool as Executive Brief Tool

    Caller->>FS: await create_session(app_name, user_id)
    FS-->>Caller: Initial Session Snapshot (state={})
    Caller->>Runner: Turn 1: "Set region to US and save Outerwear brief"
    Runner->>Tool: record_brief(tool_context)
    Tool->>Tool: state["user:region"] = "US"
    Tool->>Tool: state["temp:scratch_count"] = 128
    Tool->>GCS: await save_artifact("outerwear_brief.md", part)
    GCS-->>Tool: version 0 stored in gs://project-adk-basics
    Runner->>FS: append_event(state_delta={"user:region": "US"}, artifact_delta={"outerwear_brief.md": 0})
    Note over FS: temp:scratch_count stripped before Firestore write
    Runner-->>Caller: Final Event (event.is_final_response() == True)
    Caller->>FS: await get_session(app_name, user_id, session_id)
    FS-->>Caller: Fresh Session (user:region="US", temp: absent)
    Caller->>GCS: await load_artifact(..., "outerwear_brief.md")
    GCS-->>Caller: Version 0 Markdown brief
```

### Module 04 Lesson Progression Map

| Lesson Directory | Legacy Source | Core API & GCP Service | Stage 5 Break-It Exercise |
| :--- | :--- | :--- | :--- |
| `l04_1_session_state_and_templating` | `state_00_session_state` | `session` / `user:` / `app:` / `temp:` scopes, `{key?}`, `get_session()` re-fetch | Strict `{missing_key}` triggers `KeyError`; fixed with `{missing_key?}` |
| `l04_2_dynamic_instructions` | `instruction_00_dynamic_callable` | `InstructionProvider(ReadonlyContext)`, `ctx.session.id`, GCS policy read | Reading non-existent `ctx.session_id` raises `AttributeError` |
| `l04_3_persistent_sessions` | `sessions_00_database` | `FirestoreSessionService(client=AsyncClient(database=...))`, `DatabaseSessionService(db_url=...)`, `adk migrate session` | Stale `create_session()` snapshot vs. fresh `get_session()`; invalid `db_uri=` `ValueError` |
| `l04_4_artifacts_on_cloud_storage` | `artifacts_00_session_artifacts` | `GcsArtifactService`, `load_artifacts`, `SaveFilesAsArtifactsPlugin`, vs `GCSToolset` | Requesting nonexistent artifact version returns `None` cleanly |

## 6. Annotated Production Code Walkthrough

### 6.1 Scoped State Mutation and Safe `{key?}` Templating (`l04_1`)

```python
import os
from typing import Any
from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext

def set_analyst_preferences(region: str, category: str, tool_context: ToolContext) -> dict[str, Any]:
    """Persist analyst preferences across scopes and emit a turn-only scratch value."""
    tool_context.state["user:region"] = region.upper()
    tool_context.state["active_category"] = category
    tool_context.state["app:policy_version"] = "2026-Q4"
    tool_context.state["temp:working_note"] = f"evaluated:{region}:{category}"
    return {
        "status": "ok",
        "saved_scopes": ["user:region", "active_category", "app:policy_version"],
        "ephemeral": "temp:working_note",
    }

root_agent = LlmAgent(
    name="thelook_stateful_analyst",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    # Optional {key?} prevents KeyError on turn 1 before set_analyst_preferences runs
    instruction=(
        "You are the TheLook Analyst. Active region: {user:region?}. "
        "Active category: {active_category?}. Policy version: {app:policy_version?}. "
        "Call set_analyst_preferences when the user specifies a region or category."
    ),
    tools=[set_analyst_preferences],
)
```

### 6.2 Dynamic `InstructionProvider` Reading GCS Policy (`l04_2`)

```python
import os
from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext

def load_thelook_policy_instruction(ctx: ReadonlyContext) -> str:
    """Build turn-specific instructions using ctx.session.id and GCS policy content."""
    session_id = ctx.session.id  # Correct 2.15 attribute (never ctx.session_id)
    region = ctx.state.get("user:region", "US")
    policy_text = ctx.state.get(
        "app:gcs_policy_text",
        "Report completed revenue in USD and never expose customer email addresses.",
    )
    return (
        f"Session ID: {session_id} | Region: {region}\n"
        f"Enforce the active TheLook governance policy verbatim:\n{policy_text}"
    )

root_agent = LlmAgent(
    name="thelook_policy_aware_analyst",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction=load_thelook_policy_instruction,
)
```

### 6.3 Persistent Firestore Sessions + GCS Artifacts + Ledger Cleanup (`l04_3` & `l04_4`)

```python
import os
from google.adk.apps import App
from google.adk.artifacts import GcsArtifactService
from google.adk.integrations.firestore import FirestoreSessionService
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.runners import Runner
from google.adk.tools import ToolContext, load_artifacts
from google.cloud import firestore
from google.genai import types

async def save_executive_brief(title: str, markdown_body: str, tool_context: ToolContext) -> dict:
    """Save a versioned Markdown brief into GcsArtifactService."""
    filename = f"{title.lower().replace(' ', '_')}.md"
    part = types.Part.from_bytes(data=markdown_body.encode("utf-8"), mime_type="text/markdown")
    version = await tool_context.save_artifact(filename=filename, artifact=part)
    return {"status": "ok", "filename": filename, "version": version}

def create_persistent_runner(root_agent) -> tuple[Runner, FirestoreSessionService, GcsArtifactService]:
    project_id = os.environ["GOOGLE_CLOUD_PROJECT"]
    db_id = os.getenv("FIRESTORE_DATABASE_ID", "adk-basics-sessions")
    bucket = os.getenv("ADK_ARTIFACTS_BUCKET") or f"{project_id}-adk-basics"

    # Pass named database via firestore.AsyncClient (no database= kwarg on FirestoreSessionService)
    fs_client = firestore.AsyncClient(project=project_id, database=db_id)
    session_service = FirestoreSessionService(client=fs_client, root_collection=None)
    artifact_service = GcsArtifactService(bucket_name=bucket)

    app = App(
        name="thelook_persistent_app",
        root_agent=root_agent,
        plugins=[SaveFilesAsArtifactsPlugin(attach_file_reference=True)],
    )
    runner = Runner(
        app=app,
        session_service=session_service,
        artifact_service=artifact_service,
    )
    return runner, session_service, artifact_service
```

### 6.4 Opt-In Cloud SQL (`DatabaseSessionService`), Migration CLI, and `GCSToolset` Contrast

When an enterprise team standardizes on Cloud SQL Postgres 16 (`enable_cloud_sql = true` in `infra/variables.tf`), swap only the session service constructor—using **`db_url=`** (never `db_uri=`)—without changing a single line of `agent.py`:

```python
from google.adk.integrations.gcs import GCSToolset
from google.adk.sessions import DatabaseSessionService

# Opt-in SQL persistence via async SQLAlchemy driver (never db_uri=)
sql_sessions = DatabaseSessionService(
    db_url="postgresql+asyncpg://adk_user:SECRET@127.0.0.1:5432/adk_sessions"
)

# Contrast: GCSToolset browses general buckets; GcsArtifactService versions session files
bucket_browser_toolset = GCSToolset()
```

```bash
# Verified ADK 2.15.0 session database migration flags (Phase 1 Fix #5)
uv run --directory workshops/google-adk-basics adk migrate session \
  --source_db_url "sqlite+aiosqlite:///tmp/legacy_sessions.db" \
  --dest_db_url "sqlite+aiosqlite:///tmp/upgraded_sessions.db"
```

## 7. Failure Modes, Forensics, and Break-It Diagnostics

| Failure Mode | Trigger (Stage 5 Break-It) | Forensic Symptom | Verified ADK `2.15.0` Fix |
| :--- | :--- | :--- | :--- |
| **Missing Key in Template (`l04_1`)** | Instruction contains `{region}` before any tool sets `"region"`. | `KeyError: 'Context variable not found: region'` | Use optional `{region?}` syntax in `instruction`. |
| **Wrong `ReadonlyContext` Attribute (`l04_2`)** | Reading `ctx.session_id` inside `InstructionProvider`. | `AttributeError: 'ReadonlyContext' object has no attribute 'session_id'` | Read `ctx.session.id` instead. |
| **Stale Session Snapshot (`l04_3`)** | Printing `session.state` from the variable returned by `create_session()`. | Empty `{}` dict even after tools mutated state. | Call `fresh = await session_service.get_session(...)` after `run_async()`. |
| **Invalid `FirestoreSessionService(database=...)`** | Passing `database="adk-basics-sessions"` directly to service constructor. | `TypeError: unexpected keyword argument 'database'` | Construct `firestore.AsyncClient(project=pid, database=db_id)` and pass `client=...`. |
| **Legacy `DatabaseSessionService(db_uri=...)`** | Copying outdated snippets using `db_uri=` (absorbed by `**kwargs`). | `ValueError: Exactly one of 'db_url' or 'db_engine' must be provided.` | Use `DatabaseSessionService(db_url=...)` and `adk migrate session --source_db_url/--dest_db_url`. |
| **GCS Bucket Name Mismatch (`l04_4`)** | Defaulting to `{project}-adk-artifacts` when Terraform provisioned `{project}-adk-basics`. | `404 NotFound` on `save_artifact()`. | Set `ADK_ARTIFACTS_BUCKET=<project>-adk-basics` in `.env` and align fallback in code. |
| **Leftover SQLite Files (`sessions.db`)** | Running local SQLite demos inside tracked directories. | Untracked `.db` files fail stub cleanliness checks. | Write local SQLite files to `tempfile.gettempdir()` and keep `*.db` in `.gitignore`. |

### 7.2 Forensic Inspection: `SaveFilesAsArtifactsPlugin` and Ledger Tracking

When a user uploads a quarterly CSV extract in `l04_4`, attaching `SaveFilesAsArtifactsPlugin(attach_file_reference=True)` on `App` intercepts binary user parts **before** Gemini sees them, stores the raw bytes in `GcsArtifactService`, and replaces the inline blob with a lightweight text pointer:

```text
[User Upload: q4_outerwear_extract.csv (420 KB)]
  -> SaveFilesAsArtifactsPlugin intercepts inline Part
  -> Writes version 0 to gs://<project>-adk-basics/<app>/<user>/<session>/q4_outerwear_extract.csv/0
  -> Injects compact reference into prompt (~25 tokens instead of ~110,000 raw CSV tokens!)
  -> Agent calls load_artifacts(["q4_outerwear_extract.csv"]) only when needed
```

During Stage 6 cleanup in `l04_3` and `l04_4`, `adk_lab.ledger` writes an `fcntl`-locked record into `.adk_lab_state.json` so `infra/teardown.py` can delete every tracked session document and GCS prefix even if a learner runs with `--keep`:

```json
{
  "owner_tag": "l04_3_persistent_sessions",
  "kind": "firestore_session_doc",
  "resource_id": "thelook_persistent_app/analyst_01/sess_20261124",
  "metadata": {
    "project_id": "my-project-id",
    "database": "adk-basics-sessions"
  }
}
```

## 8. Architectural Decision Matrix, Security, and Cost Controls

### Persistence Decision Matrix

| Requirement | Recommended Service | Key Configuration Detail |
| :--- | :--- | :--- |
| Fast CI tests & local offline runs | `InMemorySessionService` + `InMemoryArtifactService` | Zero latency, zero cost, auto-wired by `InMemoryRunner`. |
| Serverless workshop & moderate multi-user traffic | `FirestoreSessionService` (`adk-basics-sessions`) | Named DB via `firestore.AsyncClient`; stays inside `50k`/`20k` daily free tier. |
| Relational SQL audit / existing Cloud SQL estate | `DatabaseSessionService(db_url=...)` | Opt-in Terraform `enable_cloud_sql = true` (Postgres 16 `db-f1-micro`). |
| Managed enterprise sessions + long-term Memory Bank | `VertexAiSessionService` (`agentengine://`) | Covered deeply in `google-adk-advanced` (`l04_1` & `l04_2`). |
| Session-versioned user uploads & generated briefs | `GcsArtifactService` + `SaveFilesAsArtifactsPlugin` | Org-policy-compliant bucket `<project>-adk-basics` (`UBLA` + `PAP` + 7d TTL). |
| Shared cross-bucket data exploration | `GCSToolset` (`google.adk.integrations.gcs`) | Grant least-privilege read roles on target buckets only. |

### Security and Cost Controls

1. **Org-Policy Storage Compliance:** `workshops/google-adk-shared/infra/modules/base/main.tf` creates `<project>-adk-basics` with `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, and a 7-day lifecycle auto-delete rule.
2. **Ephemeral `temp:` Discipline:** Store raw intermediate payloads under `temp:` keys so large diagnostic buffers never consume Firestore document size limits (`1 MiB` max doc size) or persist sensitive scratch data.
3. **Deterministic Session & Artifact Teardown:** Every live `l04_3` and `l04_4` run calls `delete_session()` / deletes test artifact prefixes in Stage 6 and registers resources in `adk_lab.ledger` so `infra/teardown.py` guarantees zero orphaned Firestore docs or GCS objects.

## 9. Self-Check Review Questions and Official References

**Q1.** What happens to `tool_context.state["temp:raw_sql_plan"]` versus `tool_context.state["user:currency"]` after `Runner.run_async()` commits an event to `FirestoreSessionService`?

<details>
<summary>Worked Solution</summary>

`user:currency` is persisted to Firestore under the user's namespace and automatically reappears in every future session for that `user_id` within `app_name`. `temp:raw_sql_plan` lives only for the current invocation turn and is stripped before Firestore writes occur, so it never persists across turns.
</details>

**Q2.** You configure Terraform with a named Firestore Native database `adk-basics-sessions`. Why does `FirestoreSessionService(database="adk-basics-sessions")` fail, and what is the verified ADK `2.15.0` constructor call?

<details>
<summary>Worked Solution</summary>

In ADK `2.15.0`, `FirestoreSessionService.__init__` accepts `(client: Optional[firestore.AsyncClient] = None, root_collection: Optional[str] = None)`—not a `database=` keyword. Construct `fs_client = firestore.AsyncClient(project=project_id, database="adk-basics-sessions")` and pass `FirestoreSessionService(client=fs_client)`.
</details>

**Q3.** Inside a dynamic `InstructionProvider(ctx: ReadonlyContext)`, you want to log the active session ID and inject an optional `user:region` preference into a prompt template safely. Which two exact syntaxes should you use?

<details>
<summary>Worked Solution</summary>

1. Read the session ID via **`ctx.session.id`** (never `ctx.session_id`).
2. Use **`{user:region?}`** (with the trailing `?`) in string instructions or `ctx.state.get("user:region", "US")` in Python callables so missing keys never raise `KeyError`.
</details>

**Q4.** How do `GcsArtifactService` + `load_artifacts` differ from `GCSToolset`, and when should you choose each?

<details>
<summary>Worked Solution</summary>

`GcsArtifactService` manages versioned (`v0`, `v1`, ...), automatically namespaced files tied to a specific `(app_name, user_id, session_id)`—ideal for generated executive reports and user uploads handled by `SaveFilesAsArtifactsPlugin`. `GCSToolset` performs general-purpose object listing and reading across arbitrary GCS buckets—ideal for inspecting shared reference buckets outside a private session namespace.
</details>

**Q5.** A learner runs a 30-participant classroom day averaging `12,000` Firestore reads and `9,000` Firestore writes. Does this exceed Firestore Native's daily free tier, and why does `infra/variables.tf` disable `enable_cloud_sql` by default?

<details>
<summary>Worked Solution</summary>

No—`12,000 / 50,000 = 24%` of daily free reads and `9,000 / 20,000 = 45%` of daily free writes, leaving ample headroom at \$0.00 cost. `enable_cloud_sql` defaults to `false` because even a small `db-f1-micro` Postgres instance bills continuously by the hour while running, making Firestore Native far cheaper and simpler for workshops.
</details>

### Official Documentation and Companion Curriculum Links

- **Official ADK Docs:**
  - [ADK Sessions Overview](https://adk.dev/sessions/)
  - [ADK Session Lifecycle and Services](https://adk.dev/sessions/session/)
  - [ADK Session State and Scope Prefixes](https://adk.dev/sessions/state/)
  - [ADK FirestoreSessionService Integration](https://adk.dev/integrations/firestore-session-service/)
  - [ADK Artifacts and GcsArtifactService Guide](https://adk.dev/artifacts/)
  - [ADK Google Cloud Storage (GCSToolset) Integration](https://adk.dev/integrations/gcs/)
- **Companion Workshop & Curriculum Links:**
  - [Architecture 04 — State, Firestore Sessions, and GCS Artifacts Topology](../architectures/04_state_firestore_sessions_and_gcs_artifacts_topology.md)
  - [Cheatsheet 04 — State Prefixes and Service URIs](../cheatsheets/04_state_prefixes_and_service_uris.md)
  - [Agents and Tool Use Curriculum](../../../learning/16-agents-and-tool-use/README.md)
  - [Prompt and Context Engineering](../../../learning/12-prompt-and-context-engineering/README.md)
