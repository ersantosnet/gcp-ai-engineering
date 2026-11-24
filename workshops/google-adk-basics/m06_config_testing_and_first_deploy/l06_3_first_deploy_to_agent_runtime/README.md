# Lesson `l06_3`: First Deploy to Vertex AI Agent Runtime

> **Estimated time:** 30 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.02–\$0.05 (live deploy + query + teardown) | **Google Cloud services:** Vertex AI Agent Runtime, Cloud Storage, Cloud Trace

## Why This Matters

Moving an agent from local `adk web` onto **Vertex AI Agent Runtime** (`reasoningEngines`) commonly fails for three avoidable reasons: importing local workshop helper packages (`adk_lab`) inside `agent.py` that are missing from the deployed container, passing deprecated CLI flags (`--trace_to_cloud`, `--staging_bucket`, `--adk_app`, `--env_file`, `--requirements_file`), or forgetting to delete deployed engines and session storage after testing.

This lesson packages a standalone, zero-`adk_lab` `agent.py` alongside `.agent_engine_config.json`, deploys it via ADK 2.15's verified **`adk deploy agent_engine`** flags (`--python_version 3.12 --otel_to_cloud`), queries the live endpoint via `AuthorizedSession`, and enforces zero-orphan cleanup through **`adk_lab.ledger`** and **`adk_lab.teardown`**.

## Learning Objectives

1. Structure a self-contained deployable `agent.py` with zero local-only helper imports (`adk_lab`) so `adk deploy agent_engine` builds cleanly without custom wheel packaging.
2. Configure `.agent_engine_config.json` with scale-to-zero `min_instances: 0`, resource limits (`2` vCPU / `2Gi`), dual enterprise env vars, and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
3. Deploy and query a live Reasoning Engine using ADK 2.15 flags (`--project`, `--region`, `--python_version 3.12`, `--otel_to_cloud`, `--agent_engine_config_file`) while avoiding deprecated flags.
4. Record deployed `agent_runtime_engine` resource names immediately in `adk_lab.ledger` so teardown purges Sessions/Memory Bank storage and deletes the engine automatically.

## Intuition First

- **What it does:** `adk deploy agent_engine` bundles the target lesson folder, builds a managed Python `3.12` container on Vertex AI Agent Runtime, exposes an IAM-authenticated `:streamQuery` REST endpoint, and streams OpenTelemetry traces to Cloud Trace via `--otel_to_cloud`.
- **Why you care:** Managed Agent Runtime scales down to `min_instances: 0` when idle—meaning active compute bills only during requests (`\$0.085/vCPU-hr` + `\$0.009/GiB-hr`). However, unpurged Sessions & Memory Bank storage continues billing at `\$0.30/GiB-month`, so ledger-backed teardown is mandatory.
- **Knob to turn:** Always pin `--python_version 3.12` (so local and cloud runtimes match), pass `--otel_to_cloud` (never `--trace_to_cloud`), and set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in `.agent_engine_config.json`.
- **Python intuition:**
  ```python
  # illustrative
  deploy_cmd = ["adk", "deploy", "agent_engine", "--project", project_id, "--region", "us-central1", "--python_version", "3.12", "--otel_to_cloud", str(lesson_dir)]
  ```
- **Worked example:** A 2-vCPU / 2-GiB engine running 30 seconds of active query execution incurs `(2 * 0.085 + 2 * 0.009) * (30 / 3600) = \$0.0016` in active compute plus `~\$0.002` in Gemini Flash tokens, and `\$0.00` idle storage once Stage 6 teardown purges sessions and deletes the engine.
- **Go deeper:** Review managed deployment scaling in [Scale on GCP ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb).

## Architecture

```mermaid
sequenceDiagram
    participant D as demo.py (adk_lab)
    participant CLI as adk deploy agent_engine<br/>(--python_version 3.12 --otel_to_cloud)
    participant AR as Vertex AI Agent Runtime<br/>(reasoningEngines, us-central1)
    participant L as adk_lab.ledger<br/>(.adk_lab_state.json)
    D->>CLI: Package standalone agent.py + .agent_engine_config.json
    CLI->>AR: Create Reasoning Engine (min_instances=0)
    AR-->>D: projects/.../locations/us-central1/reasoningEngines/<id>
    D->>L: record_resource("agent_runtime_engine", resource_name)
    D->>AR: POST :streamQuery (AuthorizedSession)
    AR-->>D: Grounded TheLook SLA response (42.5%)
    Note over D,L: Stage 6 finally: purge Sessions storage + DELETE engine?force=true
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m06_config_testing_and_first_deploy/l06_2_testing_agents/agent.py
+++ m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime/agent.py
@@ -1,3 +1,3 @@
-"""Deterministic TheLook margin analyst designed for pytest, adk eval, and adk test."""
+"""Standalone TheLook runtime analyst packaged for `adk deploy agent_engine`."""
 
 from __future__ import annotations
@@ -6,37 +6,49 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.tools import ToolContext
+from google.adk.models import Gemini
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+MODEL_LOCATION = os.getenv("GEMINI_MODEL_LOCATION", "global").strip().lower() or "global"
+
+THELOOK_SLAS: dict[str, dict[str, str]] = {
+    "margin": {
+        "metric": "gross_margin",
+        "target": "42.5%",
+        "policy": "Minimum blended Q4 gross margin across core TheLook apparel categories.",
+    },
+    "returns": {
+        "metric": "return_rate",
+        "target": "<= 11.0%",
+        "policy": "30-day return window for unworn items; refunds above $500 require supervisor approval.",
+    },
+    "bigquery": {
+        "metric": "maximum_bytes_billed",
+        "target": "<= 100 MB",
+        "policy": "Read-only analyst queries cap scanned bytes per query with WriteMode.BLOCKED.",
+    },
+}
 
 
-def calculate_gross_margin(
-    revenue_usd: float,
-    cost_usd: float,
-    tool_context: ToolContext,
-) -> dict[str, float | str]:
-    """Compute exact gross margin USD and percentage and persist `last_margin_pct` in state."""
-    if revenue_usd <= 0:
-        return {"error": "revenue_usd must be positive."}
-    margin_usd = round(revenue_usd - cost_usd, 2)
-    margin_pct = round((margin_usd / revenue_usd) * 100.0, 2)
-    tool_context.state["last_margin_pct"] = margin_pct
+def summarize_thelook_sla(metric: str = "margin") -> dict[str, str]:
+    """Return the official Stage 1 TheLook SLA rule for `margin`, `returns`, or `bigquery`."""
+    key = metric.strip().lower()
+    if key in THELOOK_SLAS:
+        return dict(THELOOK_SLAS[key])
     return {
-        "revenue_usd": revenue_usd,
-        "cost_usd": cost_usd,
-        "margin_usd": margin_usd,
-        "margin_pct": margin_pct,
+        "metric": key,
+        "error": f"Unknown SLA metric {metric!r}",
+        "supported": ", ".join(sorted(THELOOK_SLAS)),
     }
 
 
 root_agent = LlmAgent(
-    name="thelook_testable_analyst",
-    model=DEFAULT_MODEL,
-    description="Deterministic TheLook gross-margin analyst testable via pytest, adk eval, and adk test.",
+    name="thelook_runtime_analyst",
+    model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
+    description="Standalone TheLook SLA analyst deployable directly to Vertex AI Agent Runtime.",
     instruction=(
-        "You are the TheLook financial analyst.\n"
-        "Always call `calculate_gross_margin` when given revenue and cost figures, "
-        "and report exact USD gross profit and percentage margin."
+        "You are the deployed TheLook SLA analyst running on Vertex AI Agent Runtime.\n"
+        "Call `summarize_thelook_sla` for margin, returns, or BigQuery cost questions and "
+        "cite the exact target concisely."
     ),
-    tools=[calculate_gross_margin],
+    tools=[summarize_thelook_sla],
 )
```
<!-- adk-lesson-diff:end -->

- Replaces the margin-testing agent (`l06_2`) with a standalone deployable `thelook_runtime_analyst` importing only Python stdlib, `google.adk.agents.LlmAgent`, and `google.adk.models.Gemini` (binding `client_kwargs={"location": MODEL_LOCATION}` so remote Agent Runtime containers injected with a regional `GOOGLE_CLOUD_LOCATION` still route `gemini-3.8-flash` to `global`, with zero `adk_lab` imports).
- Adds `.agent_engine_config.json` enforcing `min_instances: 0` and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.

## Code Walkthrough

`agent.py` stays completely standalone so Agent Runtime container builds succeed out of the box:

```python
def summarize_thelook_sla(metric: str = "margin") -> dict[str, str]:
    """Return the official Stage 1 TheLook SLA rule for `margin`, `returns`, or `bigquery`."""
    key = metric.strip().lower()
    if key in THELOOK_SLAS:
        return dict(THELOOK_SLAS[key])
    return {
        "metric": key,
        "error": f"Unknown SLA metric {metric!r}",
        "supported": ", ".join(sorted(THELOOK_SLAS)),
    }


root_agent = LlmAgent(
    name="thelook_runtime_analyst",
    model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
    description="Standalone TheLook SLA analyst deployable directly to Vertex AI Agent Runtime.",
    instruction=(
        "You are the deployed TheLook SLA analyst running on Vertex AI Agent Runtime.\n"
        "Call `summarize_thelook_sla` for margin, returns, or BigQuery cost questions and "
        "cite the exact target concisely."
    ),
    tools=[summarize_thelook_sla],
)
```

In `demo.py`, `build_deploy_command` constructs the exact ADK 2.15 command using `--python_version 3.12`, `--otel_to_cloud`, and `--agent_engine_config_file`, queries the deployed `:streamQuery` endpoint with `"class_method": "async_stream_query"`, and relies on `resolve_deploy_region` plus explicit global `Gemini` binding so regional Agent Runtime deployments run in `us-central1` while `gemini-3.8-flash` inference routes to `global`.

## Run It

```bash
# Live default (deploys to Agent Runtime, queries remotely, and tears down in Stage 6!)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime/demo.py

# Live run keeping the deployed engine for manual inspection (remember to tear down afterward!)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime/demo.py --keep

# Deterministic offline CI mode (validates deploy command, config privacy, and temp-ledger teardown)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime/demo.py --offline
```

## Break-It

Stage 5 (`break_it` in `demo.py`) verifies that deprecated `--trace_to_cloud` is absent in favor of `--otel_to_cloud` and demonstrates why passing `--keep` retains an `ACTIVE` entry in `.adk_lab_state.json` until you explicitly run `infra/teardown.py --owner basics:l06_3`.

## Cost and Cleanup

- **Pricing (`adk_lab/pricing.json`):** Active compute `\$0.085/vCPU-hr` + `\$0.009/GiB-hr` (idle compute unbilled at `min_instances=0`), Sessions & Memory Bank storage `\$0.30/GiB-month` until purged, `gemini-3.8-flash` `\$0.75 / 1M` input & `\$3.75 / 1M` output.
- **Automatic cleanup:** Stage 6 calls `teardown_owner("basics:l06_3")` which purges Sessions/Memories before calling `DELETE ...?force=true`.
- **Audit command:** `python3 workshops/google-adk-basics/infra/teardown.py --dry-run` (must report `remaining_active: 0`).

## Exercise

Open `exercise.py` and implement `construct_agent_engine_deploy_args(project_id, region, agent_dir)` and `verify_ledger_lifecycle(tmp_ledger)`.

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l06_2`: Testing Agents (`pytest`, `adk eval`, `adk test`)](../l06_2_testing_agents/README.md)
- **Next:** [Lesson `l06_4`: Capstone Stage 1 — TheLook Analyst](../l06_4_capstone_thelook_analyst/README.md)
- **Module Home:** [Module 06 — Configuration, Testing, and First Deploy](../README.md)

## Official Documentation

- [ADK Deployment to Agent Runtime Overview](https://adk.dev/deploy/agent-runtime/)
- [Deploying ADK Agents to Agent Runtime (adk deploy)](https://adk.dev/deploy/agent-runtime/deploy/)
- [Agent Platform Runtime Quickstart for ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk)

## Go Deeper

- [Scale on GCP ADK and Agent Runtime Notebook](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Agents and Tool Use Curriculum](../../../../learning/16-agents-and-tool-use/README.md)
- **See Also:** [Google ADK Agentcli Workshop](../../../google-adk-agentcli/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
