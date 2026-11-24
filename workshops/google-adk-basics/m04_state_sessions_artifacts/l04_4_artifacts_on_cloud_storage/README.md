# Lesson `l04_4`: Artifacts on Cloud Storage

> **Estimated time:** 30 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, Cloud Storage

## Why This Matters

Stuffing quarterly PDFs, CSV exports, or executive briefs directly into `session.state` bloats every subsequent LLM prompt, drives up input token spend on every turn, and hits document-size limits in Firestore. Meanwhile, attaching `SaveFilesAsArtifactsPlugin` through deprecated `Runner(plugins=[...])` triggers deprecation warnings in ADK 2.15.

This lesson teaches versioned binary and text storage via **`GcsArtifactService`**, on-demand retrieval via **`load_artifacts`**, automatic attachment capture via **`App(plugins=[SaveFilesAsArtifactsPlugin()])`**, and when to use **`GCSToolset`** instead.

## Learning Objectives

1. Stage and retrieve versioned documents (`v0`, `v1`, ...) through `GcsArtifactService(bucket_name=...)` and `load_artifacts`.
2. Register `SaveFilesAsArtifactsPlugin()` cleanly on **`App(name=..., root_agent=..., plugins=[...])`** with zero `DeprecationWarning`s.
3. Contrast Runner-managed artifacts (`GcsArtifactService` + `load_artifacts`) against model-callable bucket operations (`GCSToolset` from `google.adk.integrations.gcs`).
4. Clean up live Cloud Storage artifact prefixes reliably through `adk_lab.ledger` and Stage 6 `teardown_owner`.

## Intuition First

- **What it does:** An `ArtifactService` stores large files as versioned `google.genai.types.Part` blobs scoped to `(app_name, user_id, session_id, filename)` (or user-scoped `user:<filename>`). Only small metadata pointers sit in session history until the model calls `load_artifacts`.
- **Why you care:** A 50 KB quarterly brief is only loaded into model context on the single turn where the analyst asks about margin targets—not re-billed on 20 unrelated follow-up turns.
- **Knob to turn:** Choose **`GcsArtifactService` + `load_artifacts`** for user uploads, generated reports, and session-scoped files; choose **`GCSToolset`** (`google.adk.integrations.gcs`) when the model must browse arbitrary shared enterprise buckets or manage objects directly (noting `storage_tool.get_bucket` is deprecated in favor of `GCSAdminToolset`).
- **Python intuition:**
  ```python
  # illustrative
  app = App(name="l04_4_artifacts_on_cloud_storage", root_agent=root_agent, plugins=[SaveFilesAsArtifactsPlugin()])
  ```
- **Worked example:** Omitting a 4,000-token quarterly brief from 15 unrelated turns avoids `60,000` unnecessary input tokens per session (`~\$0.045` saved per session on `gemini-3.8-flash`), while GCS Standard storage for that 16 KB file costs less than `\$0.000001/month` (and Terraform expires workshop objects automatically after 7 days).
- **Go deeper:** Review context and artifact boundaries in [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Analyst Message +<br/>Inline File Upload"] --> APP["ADK App<br/>(SaveFilesAsArtifactsPlugin)"]
    APP -->|"Auto-saves upload v0"| GCS["GcsArtifactService<br/>gs://my-project-id-adk-basics/<br/>l04_4_artifacts_on_cloud_storage/"]
    APP --> A["thelook_artifact_analyst<br/>(gemini-3.8-flash)"]
    A -->|"Calls load_artifacts"| GCS
    GCS -->|"Returns thelook_q4_brief.txt"| A
    A --> OUT["Grounded Q4 Margin (42.5%)<br/>& Shipping ($75.00) Report"]
```

### `GcsArtifactService` vs. `GCSToolset` Decision Matrix

| Dimension | `GcsArtifactService` + `load_artifacts` | `GCSToolset` (`google.adk.integrations.gcs`) |
| :--- | :--- | :--- |
| **Primary Use Case** | Versioned session/user files, inline uploads, agent-generated charts & briefs | General enterprise bucket inspection, reading/writing arbitrary GCS object paths |
| **Versioning** | Built-in monotonic revisions (`v0`, `v1`, `v2`) | Object path / GCS bucket versioning policy |
| **Access Boundary** | Scoped automatically to `(app_name, user_id, session_id)` | Controlled by IAM permissions and explicit tool arguments |

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_state_sessions_artifacts/l04_3_persistent_sessions/agent.py
+++ m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage/agent.py
@@ -1,3 +1,3 @@
-"""Backend-agnostic TheLook analyst portable across Firestore, Cloud SQL, and Agent Runtime."""
+"""TheLook document analyst using load_artifacts and SaveFilesAsArtifactsPlugin on App."""
 
 from __future__ import annotations
@@ -6,18 +6,26 @@
 
 from google.adk.agents import LlmAgent
+from google.adk.apps import App
+from google.adk.plugins import SaveFilesAsArtifactsPlugin
+from google.adk.tools import load_artifacts
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 
 root_agent = LlmAgent(
-    name="thelook_persistent_analyst",
+    name="thelook_artifact_analyst",
     model=DEFAULT_MODEL,
-    description=(
-        "Stateless agent definition whose conversation memory persists across cold "
-        "restarts via FirestoreSessionService or DatabaseSessionService."
+    description="TheLook analyst loading versioned GCS briefs via load_artifacts and App plugins.",
+    instruction=(
+        "You are the TheLook document analyst.\n"
+        "Always call `load_artifacts` to inspect staged quarterly briefs or user-uploaded "
+        "attachments before answering target-margin, shipping, or SLA questions.\n"
+        "Quote exact percentages and dollar thresholds verbatim from the loaded artifact."
     ),
-    instruction=(
-        "You are the TheLook e-commerce analyst supporting persistent multi-turn sessions.\n"
-        "Remember the analyst's owned product category, reporting quarter, and region from "
-        "earlier events in the session history, and answer follow-up questions concisely."
-    ),
+    tools=[load_artifacts],
 )
+
+app = App(
+    name="l04_4_artifacts_on_cloud_storage",
+    root_agent=root_agent,
+    plugins=[SaveFilesAsArtifactsPlugin()],
+)
```
<!-- adk-lesson-diff:end -->

- Adds `load_artifacts` to `root_agent.tools` so the model pulls staged briefs on demand.
- Exports **`app = App(name="l04_4_artifacts_on_cloud_storage", root_agent=root_agent, plugins=[SaveFilesAsArtifactsPlugin()])`** so inline user file uploads save automatically as versioned artifacts without deprecated `Runner(plugins=...)`.

## Code Walkthrough

`agent.py` exports both `root_agent` and `app`, matching ADK 2.15's `App` plugin container pattern:

```python
root_agent = LlmAgent(
    name="thelook_artifact_analyst",
    model=DEFAULT_MODEL,
    description="TheLook analyst loading versioned GCS briefs via load_artifacts and App plugins.",
    instruction=(
        "You are the TheLook document analyst.\n"
        "Always call `load_artifacts` to inspect staged quarterly briefs or user-uploaded "
        "attachments before answering target-margin, shipping, or SLA questions.\n"
        "Quote exact percentages and dollar thresholds verbatim from the loaded artifact."
    ),
    tools=[load_artifacts],
)

app = App(
    name="l04_4_artifacts_on_cloud_storage",
    root_agent=root_agent,
    plugins=[SaveFilesAsArtifactsPlugin()],
)
```

In `demo.py`, `run_artifact_lifecycle` stages `thelook_q4_brief.txt` (`v0`) via `artifact_service.save_artifact(...)`, attaches an inline `types.Part.from_bytes(...)` file addendum to Turn 1 so `SaveFilesAsArtifactsPlugin` automatically saves a second artifact, and asserts `len(keys) >= 2`. Live runs target `GcsArtifactService(bucket_name=bucket)` where `bucket` resolves `ADK_ARTIFACTS_BUCKET` or `f"{cfg.project_id}-adk-basics"`.

## Run It

```bash
# Live default (Vertex AI + GcsArtifactService; auto-cleans GCS prefix in Stage 6)
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage/demo.py

# Deterministic offline CI mode (InMemoryArtifactService + FakeGcsClient mirror)
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it` in `demo.py`) verifies two production boundaries:

1. Requesting a missing artifact (`nonexistent_brief.txt`) via `artifact_service.load_artifact(...)` returns `None` cleanly instead of crashing the runner.
2. Constructing `App(plugins=[SaveFilesAsArtifactsPlugin()])` + `Runner(app=...)` inside `warnings.catch_warnings()` emits **0 `DeprecationWarning`s**, contrasting with deprecated `Runner(plugins=[...])`.

## Cost and Cleanup

- **Guardrails:** `RunConfig(max_llm_calls=12)` caps Vertex AI turns (`gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output).
- **Cloud cleanup:** Live runs record `gcs_prefix` `gs://<project>-adk-basics/l04_4_artifacts_on_cloud_storage/` under `owner_tag="basics:l04_4"` and delete uploaded artifact objects automatically in Stage 6 unless `--keep` is passed (plus Terraform's 7-day lifecycle rule acts as a safety net).
- **Audit command:** `python3 workshops/google-adk-basics/infra/teardown.py --dry-run`.

## Exercise

Open `exercise.py` and implement `create_artifact_app(agent)` and `stage_and_list_artifacts()` to verify `SaveFilesAsArtifactsPlugin` registration on `App` and monotonic versioning (`v0` -> `v1`).

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l04_3`: Persistent Sessions (Firestore and Cloud SQL)](../l04_3_persistent_sessions/README.md)
- **Next:** [Lesson `l05_1`: Local MCP over Stdio](../../m05_model_context_protocol/l05_1_local_mcp_stdio/README.md)
- **Module Home:** [Module 04 — State, Sessions, and Artifacts](../README.md)

## Official Documentation

- [ADK Artifacts and GcsArtifactService Guide](https://adk.dev/artifacts/)
- [ADK Google Cloud Storage (GCSToolset) Integration](https://adk.dev/integrations/gcs/)
- [ADK App Container and Plugins Guide](https://adk.dev/apps/)

## Go Deeper

- [Memory and State Notebook](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Agents and Tool Use Curriculum](../../../../learning/16-agents-and-tool-use/README.md)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
