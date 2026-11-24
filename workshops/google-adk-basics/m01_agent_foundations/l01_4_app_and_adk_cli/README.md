# Lesson `l01_4`: Packaging with `App` and the ADK CLI

> **Estimated time:** 20–25 min | **Level:** Beginner (L100–L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Passing a bare `root_agent` directly to `Runner` works for a single demo, but ADK 2.15 moves application-wide capabilities—plugins (`SaveFilesAsArtifactsPlugin`, `ModelArmorPlugin`), context caching, event compaction, and resumability—onto the `google.adk.apps.App` container (deprecating `Runner(plugins=...)`). At the same time, local developer workflows rely on `adk run`, `adk web`, and `adk api_server`, where two common misunderstandings cause security and git-hygiene incidents:

1. Confusing `adk telemetry disable` (which toggles anonymous ADK CLI usage analytics) with OpenTelemetry prompt-content privacy (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`).
2. Committing local `.adk/` SQLite/artifact caches or binding local dev servers to all interfaces instead of loopback `127.0.0.1`.

This lesson wraps the TheLook analyst inside an ADK `App` container, verifies clean `InMemoryRunner(app=app)` execution, and maps every core `adk` CLI command you will use across the workshop.

## Learning Objectives

1. Package `root_agent` inside `google.adk.apps.App(name=..., root_agent=...)` and run it via `InMemoryRunner(app=app)`.
2. Operate `adk run`, `adk web`, and `adk api_server` safely on loopback (`127.0.0.1:8000`) while controlling local `.adk/` persistence via `--use_local_storage` and `--no_use_local_storage`.
3. Distinguish `adk telemetry status` / `adk telemetry disable` (CLI analytics) from `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` (OpenTelemetry span privacy).
4. Explain why ADK 2.15 `NestedAgentLoader` requires Python-identifier module and lesson directories (`mNN_slug/lNN_M_slug`).

## 🧠 Intuition First

- **What it does:** `App` is the deployment and runtime envelope around your `root_agent`. Think of `LlmAgent` as the business logic and `App` as the container that attaches cross-cutting infrastructure (plugins, caching, compaction, resumability) consumed identically by `InMemoryRunner(app=app)`, `adk web`, `adk api_server`, and Vertex AI Agent Runtime.
- **Why you care:** Standardizing on `App` in Module 01 avoids refactors later when you add `SaveFilesAsArtifactsPlugin` in Module 04 or `ModelArmorPlugin` in the Advanced workshop, and eliminates `Runner(plugins=...)` deprecation warnings.
- **Knob to turn:** Use `--no_use_local_storage` on `adk web` or `adk api_server` for ephemeral, stateless local runs; use `--use_local_storage` (the default) when you want local SQLite sessions and artifacts persisted under `.adk/` (git-ignored).
- **Python intuition:**
  ```python
  # illustrative
  # NestedAgentLoader splits folder paths into dotted Python module identifiers:
  dotted_name = ".".join(["m01_agent_foundations", "l01_4_app_and_adk_cli"])
  assert all(part.isidentifier() for part in dotted_name.split("."))
  ```
- **Worked example:** When you start `adk web --host 127.0.0.1 --port 8000 .` inside `workshops/google-adk-basics`, `NestedAgentLoader` walks valid identifier directories (`m01_agent_foundations/l01_4_app_and_adk_cli`), skips `m00_setup/` (no `agent.py`), skips legacy stub folders (no `agent.py`), and exposes `m01_agent_foundations.l01_4_app_and_adk_cli` in the Web UI dropdown while storing local dev sessions under `.adk/`.
- **Go deeper:** Explore how ADK apps scale to managed cloud endpoints in [`learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb`](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) and [`learning/16-agents-and-tool-use/README.md`](../../../../learning/16-agents-and-tool-use/README.md).

## Architecture

```mermaid
flowchart TB
    CLI["ADK CLI Surfaces<br/>(adk run / adk web / adk api_server)"] --> Loader["NestedAgentLoader<br/>(Validates mNN_slug.lNN_M_slug)"]
    Loader --> AppBox["App: l01_4_app_and_adk_cli<br/>(Container for root_agent + plugins)"]
    AppBox --> Agent["LlmAgent: thelook_analyst"]
    CLI --> Store["Local .adk/ Storage<br/>(SQLite Sessions + Local Artifacts, git-ignored)"]
    CLI --> Telemetry["adk telemetry status/disable<br/>(Anonymous CLI Usage Only)"]
    AppBox --> OTel["OTel Trace Privacy<br/>(ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false)"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_agent_foundations/l01_3_generation_config_and_labels/agent.py
+++ m01_agent_foundations/l01_4_app_and_adk_cli/agent.py
@@ -1,3 +1,3 @@
-"""TheLook analyst configured with deterministic GenerateContentConfig and billing labels."""
+"""TheLook analyst packaged as an ADK 2.15 App for CLI, Web UI, and API Server."""
 
 from __future__ import annotations
@@ -6,38 +6,27 @@
 
 from google.adk.agents import LlmAgent
+from google.adk.apps import App
 from google.genai import types
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 
-ANALYST_GEN_CONFIG = types.GenerateContentConfig(
-    temperature=0.1,
-    top_p=0.9,
-    max_output_tokens=256,
-    thinking_config=types.ThinkingConfig(thinking_budget=0),
-    safety_settings=[
-        types.SafetySetting(
-            category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
-            threshold=types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
-        ),
-    ],
-    labels={
-        "workshop": "google-adk",
-        "module": "m01",
-        "lesson": "l01_3",
-        "scenario": "thelook_analyst",
-    },
-)
-
 root_agent = LlmAgent(
     name="thelook_analyst",
     model=DEFAULT_MODEL,
-    description=(
-        "Deterministic TheLook e-commerce analyst configured with low-temperature "
-        "sampling, thinking budget controls, safety settings, and Vertex AI billing labels."
+    description="TheLook e-commerce analyst packaged inside an ADK App container.",
+    instruction=(
+        "You are the TheLook e-commerce analyst running inside an ADK App. "
+        "Explain how App, adk run, adk web, adk api_server, and .adk/ local "
+        "storage work together during local development."
     ),
-    instruction=(
-        "You are the TheLook e-commerce analyst. Give concise, factual executive "
-        "answers in at most two sentences with deterministic terminology."
+    generate_content_config=types.GenerateContentConfig(
+        temperature=0.1,
+        max_output_tokens=256,
+        labels={"workshop": "google-adk", "module": "m01", "lesson": "l01_4"},
     ),
-    generate_content_config=ANALYST_GEN_CONFIG,
 )
+
+app = App(
+    name="l01_4_app_and_adk_cli",
+    root_agent=root_agent,
+)
```
<!-- adk-lesson-diff:end -->

- Imports `App` from `google.adk.apps` and exports `app = App(name="l01_4_app_and_adk_cli", root_agent=root_agent)` alongside `root_agent`.
- Updates `demo.py`'s `build_target` to return `lesson_agent.app`, exercising `InMemoryRunner(app=app)` cleanly with zero deprecation warnings.
- Replaces the legacy standalone CLI scaffolding doc with verified ADK 2.15 `adk run`, `adk web`, `adk api_server`, `.adk/` storage, and `adk telemetry` guidance.

## Code Walkthrough

### 1. Exporting Both `root_agent` and `app` (`agent.py`)

Exporting `app` wrapped around `root_agent` lets both `adk web` (`AgentLoader` / `NestedAgentLoader`) and programmatic `InMemoryRunner(app=app)` consume the exact same application envelope:

```python
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.genai import types

root_agent = LlmAgent(
    name="thelook_analyst",
    model=DEFAULT_MODEL,
    description="TheLook e-commerce analyst packaged inside an ADK App container.",
    instruction=(
        "You are the TheLook e-commerce analyst running inside an ADK App. "
        "Explain how App, adk run, adk web, adk api_server, and .adk/ local "
        "storage work together during local development."
    ),
    generate_content_config=types.GenerateContentConfig(
        temperature=0.1,
        max_output_tokens=256,
        labels={"workshop": "google-adk", "module": "m01", "lesson": "l01_4"},
    ),
)

app = App(
    name="l01_4_app_and_adk_cli",
    root_agent=root_agent,
)
```

### 2. Core ADK 2.15 Local CLI Commands

| Command | Purpose | Privacy / Storage Control |
| :--- | :--- | :--- |
| `adk run m01_agent_foundations/l01_4_app_and_adk_cli` | Interactive terminal chat loop | Ephemeral unless session service URI is passed |
| `adk web --host 127.0.0.1 --port 8000 .` | Browser UI with event inspector and trace view | `--use_local_storage` writes `.adk/`; pass `--no_use_local_storage` for RAM only |
| `adk api_server --host 127.0.0.1 --port 8000 .` | Local FastAPI HTTP/SSE server for app integration | Loopback binding required on Cloudtop/local dev |
| `adk telemetry status` / `adk telemetry disable` | Inspect or disable anonymous ADK CLI usage metrics | Separate from `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` |

For production scaffolding and lifecycle automation (`agents-cli`), see the companion [`workshops/google-adk-agentcli/README.md`](../../../google-adk-agentcli/README.md) workshop (Module 01).

## Run It

```bash
# Live default (runs App through InMemoryRunner(app=app) on Vertex AI)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_4_app_and_adk_cli/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_4_app_and_adk_cli/demo.py --offline

# Interactive ADK Web UI (loopback only; VS Code forwards localhost:8000 automatically)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .

# Inspect CLI analytics setting (independent of OpenTelemetry span capture)
uv run --directory workshops/google-adk-basics adk telemetry status
```

## Break-It

Stage 5 (`break_it`) verifies two real loader/container failure modes:

1. **Invalid `App.name` (`"01.4-bad-app"`):** `App` rejects names that are not valid Python identifiers (dots, hyphens, or leading digits) with `ValidationError`/`ValueError`.
2. **Digit-leading folder paths (`01_agent_foundations/01_1_hello`):** `NestedAgentLoader` maps directory paths into dotted Python package names; digit-leading folder names break imports. That is why every curriculum directory follows `mNN_slug/lNN_M_slug`.

## Cost and Cleanup

- **LLM Call Guardrail:** `RunConfig(max_llm_calls=12)` with `max_output_tokens=256`. One turn on `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output) costs under \$0.01 live and \$0.00 offline.
- **Local Storage Hygiene:** `.adk/` directories created by `adk web` / `adk api_server` are git-ignored and should never be committed. Audit cloud ledger resources via `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement:

1. `package_as_app(app_name: str, agent: LlmAgent) -> App`: enforce Python-identifier `app_name` and return an ADK `App`.
2. `build_local_cli_commands(lesson_rel_path, host="127.0.0.1", port=8000) -> dict[str, str]`: enforce loopback-only `host` and unprivileged port bounds (`1024..65535`).

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_4_app_and_adk_cli/exercise.py

# Reference solution verification (deterministic offline check)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_4_app_and_adk_cli/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l01_3`: Generation Config, Thinking, Safety, and Billing Labels](../l01_3_generation_config_and_labels/README.md)
- **Next Lesson:** [Lesson `l02_1`: Structured Output Contracts (`output_schema` and `output_key`)](../../m02_structured_contracts/l02_1_output_schema_and_output_key/README.md)
- **Module Overview:** [Module 01 — Agent Foundations on Vertex AI](../README.md)

## Official Documentation

- [ADK Apps](https://adk.dev/apps/)
- [ADK Command-Line Interface](https://adk.dev/runtime/command-line/)
- [ADK Web Interface](https://adk.dev/runtime/web-interface/)
- [ADK API Server](https://adk.dev/runtime/api-server/)
- [ADK CLI Reference](https://adk.dev/api-reference/cli/)
- [ADK Installation Guide](https://adk.dev/get-started/installation/)
- [ADK Python Quickstart](https://adk.dev/get-started/python/)

## Go Deeper

- [Scale on GCP: ADK and Agent Runtime (`learning/16`)](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Agents and Tool Use Curriculum (`learning/16`)](../../../../learning/16-agents-and-tool-use/README.md)
- **See Also:** [Google ADK Agent CLI Workshop](../../../google-adk-agentcli/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
