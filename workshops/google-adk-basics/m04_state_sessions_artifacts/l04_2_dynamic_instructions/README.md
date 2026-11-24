# Lesson `l04_2`: Dynamic Instructions from Cloud Storage

> **Estimated time:** 25 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI, Cloud Storage

## Why This Matters

Hard-coding corporate analytics policies, BigQuery byte caps, or PII redaction rules inside Python string literals forces a full container rebuild and redeploy every time compliance updates a sentence. Legacy ADK snippets also frequently read `context.session_id` on `ReadonlyContext`—an attribute that does not exist in ADK 2.15 and triggers `AttributeError` at runtime.

This lesson replaces static prompt strings with a callable `InstructionProvider` that reads `context.session.id` accurately and fetches the live **TheLook Analytics SLA** policy directly from Google Cloud Storage at turn time.

## Learning Objectives

1. Supply an `InstructionProvider` callable (`Callable[[ReadonlyContext], str]`) to `LlmAgent(instruction=...)` so system prompts compute dynamically per turn.
2. Read session metadata safely through ADK 2.15's verified `ReadonlyContext` properties (`context.session.id`, `context.user_id`, and `context.state`).
3. Load live Markdown policy text lazily from Google Cloud Storage inside the provider with zero network calls at module import time (`AgentLoader`-safe).
4. Clean up temporary live GCS demo prefixes automatically through `adk_lab.ledger` and Stage 6 `teardown_owner`.

## Intuition First

- **What it does:** Instead of storing a static string on `LlmAgent.instruction`, you pass a Python function `build_analyst_instruction(context: ReadonlyContext) -> str` that ADK invokes right before assembling each LLM request.
- **Why you care:** Governance teams can edit `gs://<project>-adk-basics/policies/thelook_analytics_sla.md` in Cloud Storage and every active analyst session adopts the updated SLA on the next turn without redeploying agent code.
- **Knob to turn:** Keep Cloud Storage client creation lazy inside `read_policy_from_gcs()` (never at module top level) and optionally cache turn-scoped text in session state (`cached_policy_text`) to avoid redundant GCS Class B reads on rapid multi-turn chats.
- **Python intuition:**
  ```python
  # illustrative
  def build_prompt(session_id: str, tier: str, policy: str) -> str:
      return f"Session {session_id} ({tier}) — Follow policy:\n{policy}"
  ```
- **Worked example:** Downloading a 2 KB policy file from GCS costs \$0.004 per 10,000 Class B operations (effectively \$0.0000004 per turn). Even 1,000 analyst turns add less than \$0.0004 in GCS read cost while saving engineering hours on policy redeploys.
- **Go deeper:** Review dynamic context assembly in [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Analyst Prompt<br/>(Lead Analyst)"] --> R["ADK 2.15 Runner"]
    R --> IP["build_analyst_instruction<br/>(ReadonlyContext: context.session.id)"]
    IP --> GCS["Cloud Storage Bucket<br/>gs://my-project-id-adk-basics/<br/>policies/thelook_analytics_sla.md"]
    GCS --> IP
    IP --> A["thelook_dynamic_policy_analyst<br/>(gemini-3.8-flash)"]
    A --> OUT["Policy-Grounded Response<br/>(<= 100 MB cap, 0 raw PII)"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_state_sessions_artifacts/l04_1_session_state_and_templating/agent.py
+++ m04_state_sessions_artifacts/l04_2_dynamic_instructions/agent.py
@@ -1,45 +1,54 @@
-"""TheLook analyst demonstrating session, user:, app:, and temp: state scopes with {key?}."""
+"""Dynamic InstructionProvider reading live TheLook SLA policy text from Cloud Storage."""
 
 from __future__ import annotations
 
 import os
+from datetime import UTC, datetime
 
 from google.adk.agents import LlmAgent
-from google.adk.tools import ToolContext
+from google.adk.agents.readonly_context import ReadonlyContext
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"
+DEFAULT_POLICY_BLOB = "policies/thelook_analytics_sla.md"
 
 
-def set_analyst_preferences(
-    category: str,
-    currency: str,
-    tool_context: ToolContext,
-) -> dict[str, str]:
-    """Persist TheLook focus category and currency across ADK state scopes."""
-    tool_context.state["preferred_category"] = category
-    tool_context.state["user:preferred_category"] = category
-    tool_context.state["user:currency"] = currency
-    tool_context.state["app:thelook_dataset"] = THELOOK_DATASET
-    tool_context.state["temp:last_filter_category"] = category
-    return {
-        "status": "updated",
-        "category": category,
-        "currency": currency,
-        "scopes": "session,user,app,temp",
-    }
+def read_policy_from_gcs(bucket_name: str, blob_name: str) -> str:
+    """Download UTF-8 policy text lazily from Google Cloud Storage at turn runtime."""
+    from google.cloud import storage
+
+    client = storage.Client()
+    return client.bucket(bucket_name).blob(blob_name).download_as_text(encoding="utf-8")
+
+
+def build_analyst_instruction(context: ReadonlyContext) -> str:
+    """Compute a turn-scoped system instruction grounded in Cloud Storage policy text."""
+    session_id = context.session.id
+    user_id = context.user_id
+    tier = str(context.state.get("analyst_tier", "Standard"))
+    now_utc = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
+
+    policy_text = context.state.get("cached_policy_text")
+    if not policy_text:
+        project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or "my-project-id"
+        bucket = (
+            str(context.state.get("app:policy_bucket") or "")
+            or os.getenv("ADK_ARTIFACTS_BUCKET")
+            or f"{project_id}-adk-basics"
+        )
+        blob_name = os.getenv("THELOOK_POLICY_BLOB", DEFAULT_POLICY_BLOB)
+        policy_text = read_policy_from_gcs(bucket, blob_name)
+
+    return (
+        f"You are the TheLook e-commerce analytics assistant.\n"
+        f"Timestamp: {now_utc} | Session: {session_id} | User: {user_id} | Tier: {tier}.\n"
+        f"Enforce the active TheLook Analytics SLA policy verbatim:\n{policy_text}\n"
+        f"Cite exact byte caps and PII restrictions when advising the analyst."
+    )
 
 
 root_agent = LlmAgent(
-    name="thelook_stateful_analyst",
+    name="thelook_dynamic_policy_analyst",
     model=DEFAULT_MODEL,
-    description="TheLook analyst tracking preferences across session, user:, app:, and temp: scopes.",
-    instruction=(
-        "You are the TheLook e-commerce analyst assisting {user_name?}.\n"
-        "Active category focus: {preferred_category?}.\n"
-        "Preferred currency: {user:currency?}.\n"
-        "When the analyst updates their focus category or currency, call "
-        "`set_analyst_preferences` and confirm the updated scopes concisely."
-    ),
-    tools=[set_analyst_preferences],
+    description="TheLook analyst whose system prompt refreshes dynamically from Cloud Storage.",
+    instruction=build_analyst_instruction,
 )
```
<!-- adk-lesson-diff:end -->

- Replaces the static templated `instruction` string from `l04_1` with the `build_analyst_instruction(context: ReadonlyContext)` callable.
- Adds `read_policy_from_gcs(bucket_name, blob_name)` with lazy `google.cloud.storage.Client()` instantiation so `NestedAgentLoader` imports cleanly offline.
- Fixes legacy `context.session_id` calls to ADK 2.15's verified `context.session.id`.

## Code Walkthrough

`read_policy_from_gcs` imports `google.cloud.storage` lazily so importing `agent.py` never requires live ADC credentials:

```python
def read_policy_from_gcs(bucket_name: str, blob_name: str) -> str:
    """Download UTF-8 policy text lazily from Google Cloud Storage at turn runtime."""
    from google.cloud import storage

    client = storage.Client()
    return client.bucket(bucket_name).blob(blob_name).download_as_text(encoding="utf-8")
```

`build_analyst_instruction` reads `context.session.id`, `context.user_id`, and `context.state`, then fetches live GCS policy text whenever `cached_policy_text` is absent:

```python
def build_analyst_instruction(context: ReadonlyContext) -> str:
    """Compute a turn-scoped system instruction grounded in Cloud Storage policy text."""
    session_id = context.session.id
    user_id = context.user_id
    tier = str(context.state.get("analyst_tier", "Standard"))
    now_utc = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    policy_text = context.state.get("cached_policy_text")
    if not policy_text:
        project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or "my-project-id"
        bucket = (
            str(context.state.get("app:policy_bucket") or "")
            or os.getenv("ADK_ARTIFACTS_BUCKET")
            or f"{project_id}-adk-basics"
        )
        blob_name = os.getenv("THELOOK_POLICY_BLOB", DEFAULT_POLICY_BLOB)
        policy_text = read_policy_from_gcs(bucket, blob_name)

    return (
        f"You are the TheLook e-commerce analytics assistant.\n"
        f"Timestamp: {now_utc} | Session: {session_id} | User: {user_id} | Tier: {tier}.\n"
        f"Enforce the active TheLook Analytics SLA policy verbatim:\n{policy_text}\n"
        f"Cite exact byte caps and PII restrictions when advising the analyst."
    )
```

In `demo.py`, `--offline` mode downloads `policies/thelook_analytics_sla.md` from `FakeGcsClient` (which prefixes every line with `[offline]` and refuses live execution), while live mode uploads `data/thelook_policies/thelook_analytics_sla.md` to `gs://<project>-adk-basics/l04_2_demo/`, records the `gcs_prefix` in `adk_lab.ledger`, executes a real GCS read inside `build_analyst_instruction`, and deletes the demo prefix in Stage 6.

## Run It

```bash
# Live default (Vertex AI + Cloud Storage; auto-cleans l04_2_demo/ prefix in Stage 6)
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_2_dynamic_instructions/demo.py

# Deterministic offline CI mode (FakeGcsClient + ScriptedLlm, zero cloud calls)
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_2_dynamic_instructions/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it` in `demo.py`) verifies two concrete production failure modes:

1. `hasattr(ReadonlyContext, "session_id")` is `False`—calling legacy `context.session_id` raises `AttributeError` at turn runtime. Always use `context.session.id`.
2. Requesting `policies/does_not_exist.md` raises `FileNotFoundError` (offline `FakeGcsClient`) or `google.api_core.exceptions.NotFound` (live GCS) immediately instead of silently proceeding without a compliance policy.

## Cost and Cleanup

- **Guardrails:** `RunConfig(max_llm_calls=12)` caps Vertex AI turns (`gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output).
- **Cloud cleanup:** Live runs record `gcs_prefix` `gs://<project>-adk-basics/l04_2_demo/` under `owner_tag="basics:l04_2"` and purge those objects automatically in Stage 6 unless `--keep` is passed.
- **Audit command:** `python3 workshops/google-adk-basics/infra/teardown.py --dry-run`.

## Exercise

Open `exercise.py` and implement `format_turn_instruction(context, policy_text)` so it reads `context.session.id`, defaults `analyst_tier` to `"Standard"`, and raises `ValueError` on empty policy text.

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_2_dynamic_instructions/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_2_dynamic_instructions/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l04_1`: Session State and Templating](../l04_1_session_state_and_templating/README.md)
- **Next:** [Lesson `l04_3`: Persistent Sessions (Firestore and Cloud SQL)](../l04_3_persistent_sessions/README.md)
- **Module Home:** [Module 04 — State, Sessions, and Artifacts](../README.md)

## Official Documentation

- [ADK LlmAgent Guide](https://adk.dev/agents/llm-agents/)
- [ADK Session State and Scope Prefixes](https://adk.dev/sessions/state/)
- [ADK Google Cloud Storage (GCSToolset) Integration](https://adk.dev/integrations/gcs/)

## Go Deeper

- [Memory and State Notebook](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Agents and Tool Use Curriculum](../../../../learning/16-agents-and-tool-use/README.md)
- **See Also:** [ADK Context Caching Demo](../../../../demos/adk-context-caching/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
