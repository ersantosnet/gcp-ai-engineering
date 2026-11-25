# Lesson l03_4: Isolated Code Execution with Agent Sandbox & Cloud Run Sandbox

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Status:** **Preview** (tested labeled `[preview-dry-run]` fallback when non-allowlisted) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI Agent Sandbox (Preview), Cloud Run, BigQuery

## Why This Matters

Letting an LLM write and run arbitrary Python statistics (`pandas`, percentile analysis, cohort anomalies) over TheLook BigQuery extracts inside the host agent process risks remote code execution, credential exfiltration, and cross-tenant filesystem contamination. Older extension-based executors (`VertexAiCodeExecutor` in legacy 1.x setups) are deprecated in ADK `2.15` and must not be imported in modern services.

ADK `2.15` ships two real production sandboxes matched to your deployment topology:
1. **`AgentEngineSandboxCodeExecutor`** (Preview): isolated gVisor microVMs on Vertex AI Agent Runtime supporting stateful workspaces up to a 14-day TTL (`1,209,600s`).
2. **`CloudRunSandboxCodeExecutor`**: stateless, zero-egress (`allow_egress=False`) container-local sandbox deployed via `adk deploy cloud_run --with_cloud_run_sandbox`.

## Learning Objectives

1. Attach `AgentEngineSandboxCodeExecutor` cleanly to an `LlmAgent` while omitting static `sandbox_resource_name` so per-session sandboxes stay tenant-isolated and warning-free.
2. Configure `CloudRunSandboxCodeExecutor(timeout_seconds=300, allow_egress=False)` for stateless Cloud Run deployments via `adk deploy cloud_run --with_cloud_run_sandbox`.
3. Provide an honest, clearly labeled `[preview-dry-run]` manifest fallback when an environment is not yet allowlisted for Agent Engine Sandbox Preview.
4. Verify that ADK `2.15` enforces the stateless contract of `CloudRunSandboxCodeExecutor` (`stateful=True` and `optimize_data_file=True` both raise `ValueError`).

## 🧠 Intuition First

### Choosing Between Stateful Agent Sandbox vs. Stateless Cloud Run Sandbox

- **What it does:** Isolates LLM-generated Python code inside hardened sandboxes with explicit network egress and lifetime boundaries rather than running `exec()` in your agent process.
- **Why you care:** Blocks host filesystem access and metadata-server exfiltration even if a prompt-injected data extract tries to execute malicious Python code.
- **Knob to turn:** Leave `sandbox_resource_name=None` on `AgentEngineSandboxCodeExecutor` to prevent multi-tenant state sharing across users, and keep `allow_egress=False` on `CloudRunSandboxCodeExecutor`.
- **Python intuition:**

```python
# illustrative
def recommend_sandbox(stateful_needed: bool, on_cloud_run: bool) -> str:
    if stateful_needed:
        return "AgentEngineSandboxCodeExecutor (up to 14-day TTL)"
    return "CloudRunSandboxCodeExecutor (allow_egress=False)" if on_cloud_run else "BuiltInCodeExecutor"

print("stateful:", recommend_sandbox(True, False))
print("stateless_cr:", recommend_sandbox(False, True))
```

- **Worked example:** Comparing ADK `2.15` code execution options for TheLook analytical Python workloads:

| Executor Class | Isolation Boundary | Statefulness | Network Egress | Deployment Target |
| :--- | :--- | :---: | :---: | :--- |
| `BuiltInCodeExecutor` *(basics `l03_5`)* | Gemini server-side | Single-turn | Disabled | Any Vertex AI call |
| `AgentEngineSandboxCodeExecutor` (`l03_4`) | gVisor microVM / container (Preview) | Stateful (up to 14-day TTL) | Policy-controlled | Vertex AI Agent Runtime |
| `CloudRunSandboxCodeExecutor` (`l03_4`) | Container-local sandbox binary | Strictly stateless (`stateful=False`) | Disabled (`allow_egress=False`) | Cloud Run (`--with_cloud_run_sandbox`) |

- **Go deeper:** Review tool execution boundaries in [`02_tools_and_function_calling.ipynb`](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) and LLM threat modeling in [`01_threat_model_for_llm_apps.ipynb`](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb).

## Architecture

```mermaid
flowchart LR
    A["thelook_sandbox_analyst<br/>LlmAgent"] --> T["get_thelook_extract_sample<br/>Bounded Category Extract"]
    A -->|"Stateful (<= 14d TTL)"| AE["AgentEngineSandboxCodeExecutor<br/>gVisor MicroVM (Preview)"]
    A -->|"Stateless Cloud Run"| CR["CloudRunSandboxCodeExecutor<br/>allow_egress=False"]
    AE --> OUT["Isolated Median / Percentile Result"]
    CR --> OUT
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry/agent.py
+++ m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution/agent.py
@@ -1,35 +1,55 @@
-"""Lesson l03_3: Progressive disclosure with SkillToolset and Preview GCPSkillRegistry."""
+"""Lesson l03_4: Isolated AgentEngineSandboxCodeExecutor (Preview) & CloudRunSandboxCodeExecutor."""
 
 from __future__ import annotations
 
 import os
-from pathlib import Path
+from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.integrations.skill_registry import GCPSkillRegistry
-from google.adk.skills import load_skill_from_dir
-from google.adk.tools.skill_toolset import SkillToolset
+from google.adk.code_executors.agent_engine_sandbox_code_executor import (
+    AgentEngineSandboxCodeExecutor,
+)
+from google.adk.integrations.cloud_run import CloudRunSandboxCodeExecutor
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-SKILL_DIR = Path(__file__).resolve().parent / "skills" / "thelook-kpi-playbook"
 
-thelook_skill = load_skill_from_dir(SKILL_DIR)
 
-# Lazy client: credentials load only on async network calls (safe for AgentLoader imports).
-skill_registry = GCPSkillRegistry(
-    project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id",
-    location=os.getenv("GOOGLE_CLOUD_LOCATION", "").strip() or "us-central1",
+def get_thelook_extract_sample() -> dict[str, Any]:
+    """Return a bounded TheLook category order-price extract for isolated Python analysis."""
+    return {
+        "dataset": "bigquery-public-data.thelook_ecommerce",
+        "categories": {
+            "Outerwear & Coats": [98.0, 129.5, 129.5, 164.0, 215.0],
+            "Jeans": [58.0, 74.0, 74.0, 89.5, 112.0],
+        },
+        "currency": "USD",
+    }
+
+
+def build_cloud_run_sandbox_executor(
+    timeout_seconds: int = 300,
+    allow_egress: bool = False,
+) -> CloudRunSandboxCodeExecutor:
+    """Create a stateless Cloud Run container-local code execution sandbox."""
+    return CloudRunSandboxCodeExecutor(
+        timeout_seconds=timeout_seconds,
+        allow_egress=allow_egress,
+    )
+
+
+# Omit static `sandbox_resource_name` so ADK provisions isolated per-session sandboxes cleanly.
+sandbox_executor = AgentEngineSandboxCodeExecutor(
+    agent_engine_resource_name=(os.getenv("AGENT_ENGINE_RESOURCE_NAME") or "").strip() or None,
 )
 
-skill_toolset = SkillToolset(skills=[thelook_skill])
-
 root_agent = LlmAgent(
-    name="thelook_skills_analyst",
+    name="thelook_sandbox_analyst",
     model=MODEL_ID,
-    description="Loads TheLook KPI audit playbooks progressively via SkillToolset and Skill Registry.",
+    description="Runs isolated Python percentile analytics on TheLook extracts inside Agent Sandbox.",
     instruction=(
-        "Use `list_skills`, `load_skill`, and `load_skill_resource` to consult TheLook playbooks "
-        "and cite the loaded skill name and margin thresholds concisely."
+        "Call `get_thelook_extract_sample` to fetch the TheLook category order prices, compute "
+        "median order values for Outerwear & Coats and Jeans inside the isolated sandbox, and report concisely."
     ),
-    tools=[skill_toolset],
+    code_executor=sandbox_executor,
+    tools=[get_thelook_extract_sample],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Lazy Tenant-Isolated `AgentEngineSandboxCodeExecutor` (`agent.py`):** Omitting static `sandbox_resource_name` avoids cross-tenant workspace bleed and eliminates ADK's multi-tenant `UserWarning`, while keeping `AgentLoader` imports credential-free.

```python
from google.adk.code_executors.agent_engine_sandbox_code_executor import (
    AgentEngineSandboxCodeExecutor,
)
from google.adk.integrations.cloud_run import CloudRunSandboxCodeExecutor

sandbox_executor = AgentEngineSandboxCodeExecutor(
    agent_engine_resource_name=os.getenv("AGENT_ENGINE_RESOURCE_NAME") or None,
)
```

2. **Stateless Cloud Run Sandbox Builder (`agent.py`):** Exposing `build_cloud_run_sandbox_executor` alongside `root_agent` verifies both ADK `2.15` sandbox executors with real constructors (`timeout_seconds=300`, `allow_egress=False`).

```python
def build_cloud_run_sandbox_executor(
    timeout_seconds: int = 300,
    allow_egress: bool = False,
) -> CloudRunSandboxCodeExecutor:
    return CloudRunSandboxCodeExecutor(
        timeout_seconds=timeout_seconds,
        allow_egress=allow_egress,
    )
```

3. **Honest Preview Dry-Run Fallback (`demo.py`):** In `--offline` mode, `adk_lab.offline.patch_agent_models` strips remote code executors automatically while `render_preview_sandbox_manifest` emits a clearly labeled `[preview-dry-run]` manifest. In live mode, `demo.py` invokes live Agent Engine Sandbox when `AGENT_ENGINE_RESOURCE_NAME` is configured and allowlisted, or falls back transparently to `[preview-dry-run]` on Preview `403`/`404` responses without fabricating sandbox execution.

## Run It

```bash
# Live default on Google Cloud Vertex AI (uses live Sandbox if allowlisted, else labeled [preview-dry-run])
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution/demo.py --offline

# Inspect the sandbox analyst in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) attempts two illegal configurations on `CloudRunSandboxCodeExecutor`: `CloudRunSandboxCodeExecutor(stateful=True)` and `CloudRunSandboxCodeExecutor(optimize_data_file=True)`. ADK `2.15` immediately rejects both with `ValueError`, proving that stateful multi-turn workspaces belong on `AgentEngineSandboxCodeExecutor` rather than Cloud Run's stateless sandbox.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` sets `RunConfig(max_llm_calls=20)`.
- **Measured cost:** \$0.00 offline; \$0.01–\$0.03 live on Vertex AI. Agent Runtime compute bills active vCPU-seconds (`\$0.085/vCPU-hr`, `\$0.009/GiB-hr`) and zero when idle.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `select_sandbox_executor(deployment_target, needs_stateful_workspace)` returning real ADK `2.15` sandbox executors and raising `ValueError` for invalid `cloud_run` + stateful combinations. Verify against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution/exercise.py
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l03_3_agent_skills_and_skill_registry`](../l03_3_agent_skills_and_skill_registry/README.md) (progressive skill disclosure and scanning policies).
- **Next lesson:** [`l03_5_consumption_tiers_and_model_routing`](../l03_5_consumption_tiers_and_model_routing/README.md) (Standard, Flex, and Priority PayGo headers, `global`-only Flex rules, and `trafficType` verification).
- **Companion Reference Hubs:** [Module 03 Overview](../README.md) | [Lecture 03](../../lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md) | [Architecture 03](../../architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md) | [Cheatsheet 03](../../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md).

## Official Documentation

- [ADK Code Execution on Agent Runtime](https://adk.dev/integrations/code-exec-agent-runtime/)
- [Vertex AI Agent Sandbox Code Execution Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/code-execution-overview)

## Go Deeper

- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- [Threat Model for LLM Applications](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
