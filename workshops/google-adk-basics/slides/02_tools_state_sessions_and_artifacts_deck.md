---
marp: true
theme: default
paginate: true
---

# Google ADK Basics — Deck 02
## Tools, Grounding, State, Sessions, and Artifacts (`m03`, `m04`)

- **Scope:** Lessons `l03_1`–`l03_5` (Google Cloud Tooling) and `l04_1`–`l04_4` (State & Storage)
- **Dataset:** `bigquery-public-data.thelook_ecommerce` + synthetic TheLook policies in `data/`
- **Companions:** [Lecture 03](../lectures/03_tools_and_grounding_on_google_cloud.md) · [Lecture 04](../lectures/04_state_sessions_and_artifacts.md) · [Cheatsheet 03](../cheatsheets/03_tool_type_decision_matrix.md) · [Cheatsheet 04](../cheatsheets/04_state_prefixes_and_service_uris.md)

---

## Typed `FunctionTool` Design Over `thelook_ecommerce` (`l03_1`)

Replace brittle unauthenticated external APIs with governed Google Cloud data tools:

- **Schema generation:** ADK inspects Python type annotations and Google-style docstrings to build Gemini tool declarations automatically.
- **Lazy client creation:** Instantiate `bigquery.Client()` inside the tool function—never at module import time—so `AgentLoader` succeeds offline.
- **Structured error dicts:** Return `{"status": "error", "error_code": ..., "message": ...}` instead of crashing the event loop.
- **Cost cap inside every query:** Always configure `bigquery.QueryJobConfig(maximum_bytes_billed=52_428_800)` (`50 MiB`).

---

## `BigQueryToolset` Guardrails (`l03_2`)

Always import from the canonical ADK `2.15.0` integration path (never deprecated `google.adk.tools.bigquery`):

```python
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode

bq_toolset = BigQueryToolset(
    credentials_config=None,
    bigquery_tool_config=BigQueryToolConfig(
        write_mode=WriteMode.BLOCKED,
        maximum_bytes_billed=50 * 1024 * 1024,  # >= 10,485,760 B (10 MiB exact floor)
        max_query_result_rows=50,
        location="US",
        application_name="adk_basics_thelook",
    ),
)
```

- **Read-only guarantee:** `WriteMode.BLOCKED` stops DDL/DML client-side.
- **Project alignment rule:** Leave `default_project_id=None` when querying `bigquery-public-data` under your `compute_project_id`.

---

## `AgentTool` Delegation and ADK `2.15.0` Plugin Rule (`l03_3`)

Wrap focused specialist `LlmAgent`s as callable tools without surrendering root control:

- **Hub-and-spoke clarity:** Parent analyst decides when to invoke the SQL specialist and formats the final executive response.
- **Zero-warning ADK `2.15.0` constructor:**
  ```python
  AgentTool(agent=sql_specialist, include_plugins=False)
  ```
  Passing `include_plugins=False` prevents ADK's internal `_NestedRunner` from triggering `runners.py:376` deprecation warnings.
- **Control knobs:** Use `skip_summarization` when returning verbatim specialist payloads, and keep `description` crisp so routing stays accurate.

---

## Public `google_search` vs. Enterprise `VertexAiSearchTool` (`l03_4`)

Match your grounding tool to data sensitivity and citation needs:

| Capability | `google_search` | `VertexAiSearchTool` |
| :--- | :--- | :--- |
| **Corpus** | Public web index | Private Discovery Engine data store (`thelook-policies-ds`) |
| **Grounding Metadata** | Public web source URLs & snippets | Internal document URIs & policy passages |
| **Multi-Tool Mixing** | Isolate in specialist `AgentTool` | Supports `bypass_multi_tools_limit=True` |
| **Cost / Provisioning** | Per-request grounding fee | Opt-in Terraform `enable_vertex_ai_search = true` |

- Always verify grounding citations rather than trusting unverified memory for policy return windows or shipping fees.

---

## Deterministic Analytics with `BuiltInCodeExecutor` (`l03_5`)

Never ask a language model to do mental arithmetic on revenue margins or cohort ratios:

- **Attach directly to `LlmAgent`:** `LlmAgent(..., code_executor=BuiltInCodeExecutor())` executes generated Python inside Vertex AI's managed Gemini code runtime.
- **Exact calculations:** Ideal for YoY growth rates, weighted average order values, and sanity checks over BigQuery query results.
- **ADK `2.15.0` deprecation note:** `VertexAiCodeExecutor` is deprecated and not taught here—for isolated container sandboxes over larger files, advance to `google-adk-advanced` (`l03_4` `AgentEngineSandboxCodeExecutor` and `CloudRunSandboxCodeExecutor`).

---

## Session State Scopes and `{key?}` Templating (`l04_1`)

Isolate operational state cleanly across four namespaces:

| Prefix | Sharing Boundary | Persisted? | TheLook Example |
| :--- | :--- | :---: | :--- |
| *(none)* | Current `session_id` | Yes | `state["active_category"] = "Outerwear"` |
| `user:` | All sessions for `user_id` | Yes | `state["user:currency"] = "USD"` |
| `app:` | All users of `app_name` | Yes | `state["app:max_rows"] = 50` |
| `temp:` | Current invocation turn only | **No** | `state["temp:dry_run_bytes"] = 14_500_000` |

- **Critical templating rule:** `{region}` raises `KeyError` when unset; always use optional `{region?}` unless a key is guaranteed pre-seeded.

---

## Dynamic Instructions from Cloud Storage (`l04_2`)

Compute turn-aware system prompts dynamically using an `InstructionProvider` callable:

```python
from google.adk.agents.readonly_context import ReadonlyContext

def load_policy_instruction(ctx: ReadonlyContext) -> str:
    session_id = ctx.session.id  # Verified 2.15 attribute (NOT ctx.session_id)
    tier = ctx.state.get("user:analyst_tier", "standard")
    policy_text = fetch_policy_from_gcs(tier)
    return f"[Session {session_id}] Enforce TheLook policy:\n{policy_text}"
```

- **Why dynamic?** Policy changes published to `gs://<project>-adk-basics/policies/` take effect on the very next turn without redeploying agent code.
- **Key fix:** Always read `ctx.session.id` on `ReadonlyContext`.

---

## Persistent Sessions: Firestore Default vs. Cloud SQL vs. Agent Runtime (`l04_3`)

Choose session durability based on scale, budget, and operational ownership:

```mermaid
flowchart LR
    R["ADK Runner"] --> F["FirestoreSessionService<br/>adk-basics-sessions (Default Free Tier)"]
    R --> D["DatabaseSessionService(db_url=...)<br/>Cloud SQL Postgres 16 (Opt-In)"]
    R --> V["VertexAiSessionService<br/>agentengine:// (Advanced l04_1)"]
```

- **Basics default (`FirestoreSessionService`):** Pass `client=firestore.AsyncClient(project=..., database="adk-basics-sessions")` (no `database=` kwarg on the service). A 30-learner cohort uses `~24%` of daily free reads and `~45%` of free writes.
- **SQL option (`DatabaseSessionService`):** Uses `db_url=...` (never `db_uri=`) and `adk migrate session --source_db_url ... --dest_db_url ...`.

---

## Stale Session Re-Fetch and Cloud Storage Artifacts (`l04_4`)

Two patterns every production ADK engineer must internalize:

1. **Always re-fetch updated sessions:**
   ```python
   updated = await session_service.get_session(
       app_name=app.name, user_id=user_id, session_id=session.id
   )
   ```
   The initial `Session` object returned by `create_session()` does not refresh automatically after `run_async()`.
2. **Versioned artifacts (`GcsArtifactService` + `load_artifacts` + `SaveFilesAsArtifactsPlugin`):**
   - Stores session-scoped files (`v0`, `v1`, ...) in `gs://<project>-adk-basics`.
   - Attach `SaveFilesAsArtifactsPlugin()` on `App(plugins=[...])`.
   - Contrast with **`GCSToolset`**, which targets general bucket browsing rather than session-versioned artifacts.

---

## Stage 5 Break-It Forensics (`m03` and `m04`)

| Lesson | Controlled Break-It Trigger | Observed Signal & Guardrail |
| :--- | :--- | :--- |
| `l03_1` / `l03_2` | `maximum_bytes_billed=5_000_000` (`< 10 MiB`) or `250 MiB` `CROSS JOIN` | Pydantic `ValidationError` at construction or BigQuery pre-execution block (\$0.00 billed). |
| `l03_2` | Attempting `DROP TABLE` / `INSERT` via `BigQueryToolset` | Blocked client-side by `WriteMode.BLOCKED`. |
| `l04_1` | Referencing `{missing_key}` without `?` | `KeyError` during instruction rendering—fixed with `{missing_key?}`. |
| `l04_2` | Accessing non-existent `ctx.session_id` | `AttributeError`—fixed with `ctx.session.id`. |
| `l04_3` | Inspecting initial `session.state` instead of `await get_session()` | Stale empty state snapshot—fixed by re-fetching from Firestore. |

---

## Hands-On Checkpoints and Free-Tier Cost Summary

Verify before moving to Deck 03 (`m05` and `m06`):

1. Run `l03_1`–`l03_5` live and `--offline`; confirm BigQuery `thelook_ecommerce` queries stay under `50 MiB` (`< \$0.0001/query`).
2. Run `l04_1`–`l04_4` live against Firestore `adk-basics-sessions` and `gs://<project>-adk-basics`; confirm Stage 6 cleans up test artifacts.
3. Run `python3 workshops/google-adk-basics/infra/teardown.py --dry-run` to confirm zero orphaned documents or blobs.

**Next Deck:** [Deck 03 — MCP, Declarative Config, Testing, and First Deploy](./03_mcp_config_testing_and_first_deploy_deck.md)
