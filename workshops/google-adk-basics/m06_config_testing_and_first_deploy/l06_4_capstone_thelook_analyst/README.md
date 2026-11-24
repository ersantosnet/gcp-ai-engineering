# Lesson `l06_4`: Capstone Stage 1 — TheLook Analyst

> **Estimated time:** 40 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.03–\$0.08 (live incl. deploy + teardown) | **Google Cloud services:** Vertex AI, BigQuery, Cloud Storage, Agent Runtime

## Why This Matters

Real production agents do not isolate tools, state, artifacts, and deployment into separate scripts—they compose every guardrail into one cohesive, deployable application. **Capstone Stage 1** unites all six modules of `google-adk-basics` into a single standalone **TheLook e-commerce analyst** (`l06_4_capstone_thelook_analyst`) verified by an automated **5 × 20 = 100-point grader (`grade.py`)**.

## Learning Objectives

1. Combine non-deprecated `BigQueryToolset` (`google.adk.integrations.bigquery`, `WriteMode.BLOCKED`, `maximum_bytes_billed=100_000_000`), scoped session state (`record_analyst_focus` + `{user:favorite_category?}`), and versioned GCS artifacts (`load_artifacts` + `App(plugins=[SaveFilesAsArtifactsPlugin()])`) inside one standalone `agent.py`.
2. Verify cross-session `user:`/`app:` state persistence, `temp:` eviction, and cold-session `{key?}` safety.
3. Prove read-only (`DROP TABLE`) and cost-cap (`CROSS JOIN`) guardrails trigger deterministically in Stage 5 Break-It.
4. Deploy cleanly to Vertex AI Agent Runtime (`--python_version 3.12 --otel_to_cloud`), pass `grade.py --offline` with `100 / 100` (`PASS`), and confirm `0` orphaned ledger entries after teardown.

## Intuition First

- **What it does:** A single `App(name="l06_4_capstone_thelook_analyst", root_agent=root_agent, plugins=[SaveFilesAsArtifactsPlugin()])` coordinates read-only BigQuery analytics, scoped analyst memory, and versioned executive brief retrieval—while staying 100% free of `adk_lab` imports so it deploys straight to Agent Runtime.
- **Why you care:** Every production guardrail from Modules 01–06 reinforces the others: `WriteMode.BLOCKED` protects the warehouse, `maximum_bytes_billed` caps scan bills, `{key?}` prevents cold-start crashes, `SaveFilesAsArtifactsPlugin` keeps uploads out of prompt bloat, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` protects trace privacy, and `adk_lab.teardown` prevents idle `\$0.30/GiB-month` storage leaks.
- **Knob to turn:** Adjust `BQ_TOOL_CONFIG.maximum_bytes_billed` (`>= 10_485_760` bytes) and `RunConfig(max_llm_calls=12)` to set a hard per-session budget ceiling before promoting an agent to production.
- **Python intuition:**
  ```python
  # illustrative
  app = App(name="l06_4_capstone_thelook_analyst", root_agent=root_agent, plugins=[SaveFilesAsArtifactsPlugin()])
  ```
- **Worked example:** One live Capstone Stage 1 session combines ~3,000 Gemini Flash tokens (`\$0.003`), a 14.5 MiB BigQuery scan (`\$0.00009`), 1 GCS artifact load (`< \$0.00001`), and ~30s of active Agent Runtime compute (`\$0.0016`)—totaling under `\$0.01` per session when torn down cleanly!
- **Go deeper:** Review end-to-end production architecture in [Scale on GCP ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb).

## Architecture

```mermaid
flowchart LR
    U["Analyst Request"] --> APP["Capstone App<br/>l06_4_capstone_thelook_analyst<br/>(SaveFilesAsArtifactsPlugin)"]
    APP --> A["thelook_capstone_stage1_analyst<br/>(gemini-3.8-flash, temperature=0.1)"]
    A --> ST["record_analyst_focus<br/>(session / user: / app: / temp:)"]
    A --> BQ["BigQueryToolset<br/>WriteMode.BLOCKED<br/>maximum_bytes_billed=100 MB"]
    A --> ART["load_artifacts<br/>GcsArtifactService<br/>thelook_executive_brief.txt"]
    BQ --> TL["bigquery-public-data.<br/>thelook_ecommerce"]
    APP --> AR["adk deploy agent_engine<br/>(--python_version 3.12 --otel_to_cloud)"]
    AR --> TD["adk_lab.teardown<br/>(0 active ledger entries)"]
```

### Automated 100-Point Capstone Grading Rubric (`grade.py`)

| Rubric | Points | Automated Verification Criteria |
| :---: | :---: | :--- |
| **R1** | 20 | Standalone `agent.py` (`<= 150` logical lines, 0 `try`/`except`, 0 `adk_lab`/offline tokens), `google.adk.integrations.bigquery`, `WriteMode.BLOCKED`, `maximum_bytes_billed >= 10 MiB`, `App(plugins=[SaveFilesAsArtifactsPlugin()])`. |
| **R2** | 20 | Cross-session `user:favorite_category` & `app:scenario_stage` persistence, `temp:last_focus_turn` eviction, and cold empty-state `{key?}` safety. |
| **R3** | 20 | `load_artifacts` invoked on `thelook_executive_brief.txt`, `SaveFilesAsArtifactsPlugin` registered on `App`, staged artifact keys verified. |
| **R4** | 20 | Break-It guardrails: `DROP TABLE` blocked (`PermissionError`) and oversized `CROSS JOIN` rejected (`ValueError`). |
| **R5** | 20 | `adk deploy agent_engine --otel_to_cloud --python_version 3.12` (0 deprecated flags), `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and isolated temp-ledger teardown `remaining_active == 0`. |

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime/agent.py
+++ m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/agent.py
@@ -1,3 +1,3 @@
-"""Standalone TheLook runtime analyst packaged for `adk deploy agent_engine`."""
+"""Capstone Stage 1: Standalone deployable TheLook Analyst on ADK 2.15."""
 
 from __future__ import annotations
@@ -6,49 +6,75 @@
 
 from google.adk.agents import LlmAgent
+from google.adk.apps import App
+from google.adk.integrations.bigquery import BigQueryToolset
+from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
 from google.adk.models import Gemini
+from google.adk.plugins import SaveFilesAsArtifactsPlugin
+from google.adk.tools import ToolContext, load_artifacts
+from google.genai import types
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 MODEL_LOCATION = os.getenv("GEMINI_MODEL_LOCATION", "global").strip().lower() or "global"
 
-THELOOK_SLAS: dict[str, dict[str, str]] = {
-    "margin": {
-        "metric": "gross_margin",
-        "target": "42.5%",
-        "policy": "Minimum blended Q4 gross margin across core TheLook apparel categories.",
-    },
-    "returns": {
-        "metric": "return_rate",
-        "target": "<= 11.0%",
-        "policy": "30-day return window for unworn items; refunds above $500 require supervisor approval.",
-    },
-    "bigquery": {
-        "metric": "maximum_bytes_billed",
-        "target": "<= 100 MB",
-        "policy": "Read-only analyst queries cap scanned bytes per query with WriteMode.BLOCKED.",
-    },
-}
+BQ_TOOL_CONFIG = BigQueryToolConfig(
+    write_mode=WriteMode.BLOCKED,
+    maximum_bytes_billed=100_000_000,
+    max_query_result_rows=20,
+    application_name="thelook_analyst_stage1",
+    compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
+    location="US",
+    job_labels={"workshop": "google-adk", "module": "m06", "lesson": "l06_4"},
+)
+
+bigquery_toolset = BigQueryToolset(
+    bigquery_tool_config=BQ_TOOL_CONFIG,
+    tool_filter=["list_table_ids", "get_table_info", "execute_sql"],
+)
 
 
-def summarize_thelook_sla(metric: str = "margin") -> dict[str, str]:
-    """Return the official Stage 1 TheLook SLA rule for `margin`, `returns`, or `bigquery`."""
-    key = metric.strip().lower()
-    if key in THELOOK_SLAS:
-        return dict(THELOOK_SLAS[key])
+def record_analyst_focus(
+    category: str,
+    metric: str,
+    tool_context: ToolContext,
+) -> dict[str, str]:
+    """Persist analyst focus across session, user:, app:, and temp: state scopes."""
+    tool_context.state["active_metric"] = metric
+    tool_context.state["user:favorite_category"] = category
+    tool_context.state["app:scenario_stage"] = "stage_1_basics"
+    tool_context.state["temp:last_focus_turn"] = f"{category}:{metric}"
     return {
-        "metric": key,
-        "error": f"Unknown SLA metric {metric!r}",
-        "supported": ", ".join(sorted(THELOOK_SLAS)),
+        "status": "recorded",
+        "category": category,
+        "metric": metric,
+        "stage": "stage_1_basics",
     }
 
 
 root_agent = LlmAgent(
-    name="thelook_runtime_analyst",
+    name="thelook_capstone_stage1_analyst",
     model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
-    description="Standalone TheLook SLA analyst deployable directly to Vertex AI Agent Runtime.",
+    description=(
+        "Stage 1 Capstone TheLook analyst combining read-only BigQueryToolset, scoped "
+        "state templating, and versioned GCS artifacts."
+    ),
     instruction=(
-        "You are the deployed TheLook SLA analyst running on Vertex AI Agent Runtime.\n"
-        "Call `summarize_thelook_sla` for margin, returns, or BigQuery cost questions and "
-        "cite the exact target concisely."
+        "You are the Stage 1 Capstone TheLook e-commerce analyst.\n"
+        "Favorite category: {user:favorite_category?} | Active metric: {active_metric?}.\n"
+        "1. Call `record_analyst_focus` to save the analyst's category and metric focus.\n"
+        "2. Query `bigquery-public-data.thelook_ecommerce` strictly read-only via BigQuery tools.\n"
+        "3. Call `load_artifacts` to cross-check staged executive briefs before answering.\n"
+        "Report exact figures concisely without exposing customer PII."
     ),
-    tools=[summarize_thelook_sla],
+    tools=[record_analyst_focus, bigquery_toolset, load_artifacts],
+    generate_content_config=types.GenerateContentConfig(
+        temperature=0.1,
+        max_output_tokens=512,
+        labels={"workshop": "google-adk", "module": "m06", "lesson": "l06_4"},
+    ),
 )
+
+app = App(
+    name="l06_4_capstone_thelook_analyst",
+    root_agent=root_agent,
+    plugins=[SaveFilesAsArtifactsPlugin()],
+)
```
<!-- adk-lesson-diff:end -->

- Integrates `BigQueryToolset` (`google.adk.integrations.bigquery`), `record_analyst_focus` (`ToolContext`), `load_artifacts`, and `App(plugins=[SaveFilesAsArtifactsPlugin()])` into the standalone deployable `Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION})` agent pattern inherited from `l06_3`.
- Adds `grade.py` implementing all five 20-point automated rubrics (`R1`–`R5`).

## Code Walkthrough

`agent.py` stays pure, standalone (zero `adk_lab` imports), and well under the 150-line capstone simplicity budget:

```python
BQ_TOOL_CONFIG = BigQueryToolConfig(
    write_mode=WriteMode.BLOCKED,
    maximum_bytes_billed=100_000_000,
    max_query_result_rows=20,
    application_name="thelook_analyst_stage1",
    compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
    location="US",
    job_labels={"workshop": "google-adk", "module": "m06", "lesson": "l06_4"},
)

bigquery_toolset = BigQueryToolset(
    bigquery_tool_config=BQ_TOOL_CONFIG,
    tool_filter=["list_table_ids", "get_table_info", "execute_sql"],
)

app = App(
    name="l06_4_capstone_thelook_analyst",
    root_agent=root_agent,
    plugins=[SaveFilesAsArtifactsPlugin()],
)
```

In `demo.py`, `--offline` mode swaps `BigQueryToolset` for a `FakeBigQueryClient`-backed `execute_sql` enforcing the exact same `WriteMode.BLOCKED` and `100_000_000`-byte limits while exercising real `record_analyst_focus`, `load_artifacts`, `SaveFilesAsArtifactsPlugin`, and Session 2 state persistence.

## Run It

```bash
# Live default (Vertex AI + BigQuery + GcsArtifactService + Agent Runtime deploy + Stage 6 teardown)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/demo.py --offline

# Run the 100-point automated Capstone Stage 1 grader against solution.py (100/100 PASS, rc=0)
# Note: omitting --offline enforces live GCP preflight and exits with code 2 if credentials are missing.
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/grade.py --offline

# Verify starter exercise.py fails grading until completed (20/100 FAIL, rc=1; shorthand --target exercise works from any cwd)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/grade.py --offline --target exercise
```

## Break-It

Stage 5 (`break_it` in `demo.py`) and Rubric `R4` in `grade.py` prove both BigQuery safety nets fire deterministically:

1. `DROP TABLE orders` is blocked with `PermissionError` (`WriteMode.BLOCKED`).
2. `SELECT * FROM order_items CROSS JOIN products` (`250 MB` estimated scan) is blocked with `ValueError` against `maximum_bytes_billed=100_000_000`.

## Cost and Cleanup

- **Guardrails:** `RunConfig(max_llm_calls=12)`, `BigQueryToolConfig(maximum_bytes_billed=100_000_000)`, `min_instances: 0`, and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
- **Automatic cleanup:** Stage 6 deletes live GCS artifact prefixes (`gs://<project>-adk-basics/l06_4_capstone_thelook_analyst/`) and purges/deletes the deployed Reasoning Engine unless `--keep` is set.
- **Final workshop sign-off:** Run `python3 workshops/google-adk-basics/infra/teardown.py --dry-run` and confirm `remaining_active == 0`.

## Exercise

Open `exercise.py`, implement `build_capstone_stage1(cfg, offline=True)`, and iterate until `grade.py --offline --target .../exercise.py` scores **`100 / 100 | STATUS: PASS`**:

```bash
# Starter stub raises NotImplementedError until completed
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/exercise.py

# Verify reference solution offline
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l06_3`: First Deploy to Vertex AI Agent Runtime](../l06_3_first_deploy_to_agent_runtime/README.md)
- **Next Workshop (Stage 2):** [Google ADK Intermediate — Workflows, Delegation, and Guardrails](../../../google-adk-intermediate/README.md)
- **Module Home:** [Module 06 — Configuration, Testing, and First Deploy](../README.md)

## Official Documentation

- [ADK BigQuery Integration and BigQueryToolset](https://adk.dev/integrations/bigquery/)
- [ADK Artifacts and GcsArtifactService Guide](https://adk.dev/artifacts/)
- [ADK App Container and Plugins Guide](https://adk.dev/apps/)
- [Deploying ADK Agents to Agent Runtime (adk deploy)](https://adk.dev/deploy/agent-runtime/deploy/)
- [Agent Platform Runtime Quickstart for ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk)

## Go Deeper

- [Scale on GCP ADK and Agent Runtime Notebook](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Agents and Tool Use Curriculum](../../../../learning/16-agents-and-tool-use/README.md)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
