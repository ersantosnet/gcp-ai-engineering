# Lesson l03_3: Agent Skills (`SkillToolset`) and Preview Skill Registry

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Status:** **Preview** (`GCPSkillRegistry` `v1alpha`, tested labeled `[preview-dry-run]` fallback) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Agent Registry Skills (Preview), Vertex AI

## Why This Matters

Stuffing every operational SOP, KPI threshold table, and compliance checklist into an agent's base `instruction` wastes context tokens on unrelated turns and slows prompt maintenance across teams. Open **Agent Skills** (`SKILL.md` + `references/` per `agentskills.io`) solve this through **progressive disclosure**: the agent discovers short summaries first (`list_skills`), loads full instructions only when relevant (`load_skill`), and fetches deep reference tables on demand (`load_skill_resource`).

In ADK `2.15`, **`SkillToolset`** wires local or remote skills cleanly into any `LlmAgent`, while Google Cloud's **Skill Registry** (`GCPSkillRegistry` targeting `https://agentregistry.googleapis.com/v1alpha`, Preview) adds centralized `private-` skill governance and automated security scanning policies (`ENABLED_BLOCKING`, `ENABLED_NONBLOCKING`, `DISABLED`). Because `v1alpha` Skill Registry requires project allowlisting, `demo.py` pairs real local `SkillToolset` execution with a verified **`[preview-dry-run]`** ZIP + manifest validation path.

## Learning Objectives

1. Package a domain skill following the `agentskills.io` specification (`skills/thelook-kpi-playbook/SKILL.md` + `references/margin_thresholds.md`) and load it with `load_skill_from_dir`.
2. Execute all three progressive disclosure stages (`list_skills` -> `load_skill(skill_name=...)` -> `load_skill_resource(skill_name=..., file_path=...)`) through `SkillToolset`.
3. Configure lazy `GCPSkillRegistry(project_id=..., location=...)` safely without import-time ADC calls and render a verified `[preview-dry-run]` `v1alpha` publication manifest.
4. Contrast the three Skill Registry security scanning policies (`ENABLED_BLOCKING`, `ENABLED_NONBLOCKING`, `DISABLED`) and block unsafe skill bundles before publication.

## 🧠 Intuition First

### Three-Level Progressive Disclosure (L1 -> L2 -> L3)

- **What it does:** Exposes only short metadata (`name`, `description`) up front (`L1`), pulls the full `SKILL.md` body (`L2`) only when triggered, and loads `references/*.md` (`L3`) only when exact thresholds are needed.
- **Why you care:** Keeps base prompt token counts low even when an enterprise agent has dozens of specialized playbooks registered.
- **Knob to turn:** Always set `--scanning-policy=enabled-blocking` (`ENABLED_BLOCKING`) in production Skill Registries so skills with unsafe shell patterns or malformed frontmatter never reach `ACTIVE` state.
- **Python intuition:**

```python
# illustrative
skills_catalog = 25
tokens_all_upfront = skills_catalog * 1_800
tokens_progressive = (skills_catalog * 40) + 1_800
print(f"upfront={tokens_all_upfront:,} vs progressive={tokens_progressive:,} tokens")
```

- **Worked example:** Comparing Google Cloud Skill Registry (`v1alpha` Preview) security scanning policies:

| Scanning Policy | Behavior on Security Finding | Recommended Environment |
| :--- | :--- | :--- |
| `ENABLED_BLOCKING` | Blocks skill activation (`ACTIVE`) until finding is remediated | **Production & Staging (Default)** |
| `ENABLED_NONBLOCKING` | Logs finding for security review while allowing publication | Controlled audit migration |
| `DISABLED` | Skips automated security scan | Never recommended for shared org skills |

- **Go deeper:** Review context budgeting in [`04_context_engineering.ipynb`](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) and structured tool declarations in [`02_tools_and_function_calling.ipynb`](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb).

## Architecture

```mermaid
flowchart LR
    A["thelook_skills_analyst<br/>LlmAgent"] --> ST["SkillToolset"]
    ST -->|"L1: list_skills()"| L1["Metadata Summary<br/>thelook-kpi-playbook"]
    ST -->|"L2: load_skill(skill_name)"| L2["SKILL.md<br/>3-Step Audit SOP"]
    ST -->|"L3: load_skill_resource(skill_name, file_path)"| L3["references/margin_thresholds.md"]
    SR["GCPSkillRegistry (Preview v1alpha)<br/>ENABLED_BLOCKING scan"] -.->|"Optional Remote Catalog"| ST
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics/agent.py
+++ m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry/agent.py
@@ -1,86 +1,35 @@
-"""Lesson l03_2: Custom BasePlugin + BigQueryAgentAnalyticsPlugin (`agent_events`) on App."""
+"""Lesson l03_3: Progressive disclosure with SkillToolset and Preview GCPSkillRegistry."""
 
 from __future__ import annotations
 
 import os
-from typing import Any
+from pathlib import Path
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.callback_context import CallbackContext
-from google.adk.apps import App
-from google.adk.models.llm_request import LlmRequest
-from google.adk.models.llm_response import LlmResponse
-from google.adk.plugins import BasePlugin, ContextFilterPlugin, GlobalInstructionPlugin
-from google.adk.plugins.bigquery_agent_analytics_plugin import (
-    BigQueryAgentAnalyticsPlugin,
-    BigQueryLoggerConfig,
-)
-from google.adk.tools import BaseTool, ToolContext
+from google.adk.integrations.skill_registry import GCPSkillRegistry
+from google.adk.skills import load_skill_from_dir
+from google.adk.tools.skill_toolset import SkillToolset
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-_CATEGORY_MARGINS: dict[str, dict[str, Any]] = {
-    "outerwear & coats": {"category": "Outerwear & Coats", "gross_margin_pct": 46.8, "revenue_usd": 184250.00},
-    "jeans": {"category": "Jeans", "gross_margin_pct": 41.2, "revenue_usd": 128410.50},
-}
+SKILL_DIR = Path(__file__).resolve().parent / "skills" / "thelook-kpi-playbook"
 
+thelook_skill = load_skill_from_dir(SKILL_DIR)
 
-class TheLookAuditPlugin(BasePlugin):
-    """App-wide audit plugin counting model calls, tool invocations, and cumulative tokens."""
+# Lazy client: credentials load only on async network calls (safe for AgentLoader imports).
+skill_registry = GCPSkillRegistry(
+    project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id",
+    location=os.getenv("GOOGLE_CLOUD_LOCATION", "").strip() or "us-central1",
+)
 
-    def __init__(self, name: str = "thelook_audit_plugin") -> None:
-        super().__init__(name=name)
-        self.model_calls: int = 0
-        self.total_tokens: int = 0
-        self.tool_calls: list[str] = []
-
-    async def before_model_callback(
-        self, *, callback_context: CallbackContext, llm_request: LlmRequest
-    ) -> LlmResponse | None:
-        self.model_calls += 1
-        return None
-
-    async def after_model_callback(
-        self, *, callback_context: CallbackContext, llm_response: LlmResponse
-    ) -> LlmResponse | None:
-        usage = getattr(llm_response, "usage_metadata", None)
-        self.total_tokens += int(getattr(usage, "total_token_count", 0) or 0)
-        return None
-
-    async def after_tool_callback(
-        self, *, tool: BaseTool, tool_args: dict[str, Any], tool_context: ToolContext, result: dict[str, Any]
-    ) -> dict[str, Any] | None:
-        self.tool_calls.append(tool.name)
-        return None
-
-
-def get_category_margin_kpi(category: str) -> dict[str, Any]:
-    """Fetch TheLook category gross margin percentage and completed revenue in USD."""
-    return dict(_CATEGORY_MARGINS.get(category.strip().lower(), _CATEGORY_MARGINS["outerwear & coats"]))
-
-
-bq_analytics_plugin = BigQueryAgentAnalyticsPlugin(
-    project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id",
-    dataset_id=os.getenv("BQ_ANALYTICS_DATASET", "").strip() or "agent_analytics",
-    table_id="agent_events",
-    config=BigQueryLoggerConfig(enabled=True, batch_size=1, enable_otel_correlation=True),
-)
-audit_plugin = TheLookAuditPlugin()
+skill_toolset = SkillToolset(skills=[thelook_skill])
 
 root_agent = LlmAgent(
-    name="thelook_instrumented_analyst",
+    name="thelook_skills_analyst",
     model=MODEL_ID,
-    description="TheLook category margin analyst instrumented with global App plugins.",
-    instruction="Call `get_category_margin_kpi` for the requested category and report margin and USD revenue.",
-    tools=[get_category_margin_kpi],
+    description="Loads TheLook KPI audit playbooks progressively via SkillToolset and Skill Registry.",
+    instruction=(
+        "Use `list_skills`, `load_skill`, and `load_skill_resource` to consult TheLook playbooks "
+        "and cite the loaded skill name and margin thresholds concisely."
+    ),
+    tools=[skill_toolset],
 )
-
-app = App(
-    name="thelook_plugins_app",
-    root_agent=root_agent,
-    plugins=[
-        bq_analytics_plugin,
-        audit_plugin,
-        GlobalInstructionPlugin(global_instruction="Always include currency (USD) and TheLook category name."),
-        ContextFilterPlugin(num_invocations_to_keep=4),
-    ],
-)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Local Skill Loading & Lazy `GCPSkillRegistry` (`agent.py`):** `load_skill_from_dir` parses `skills/thelook-kpi-playbook/SKILL.md`, and `GCPSkillRegistry` initializes lazily with safe env defaults so `AgentLoader` imports cleanly offline.

```python
from google.adk.integrations.skill_registry import GCPSkillRegistry
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset

thelook_skill = load_skill_from_dir(SKILL_DIR)

skill_registry = GCPSkillRegistry(
    project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id"),
    location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
)

skill_toolset = SkillToolset(skills=[thelook_skill])
```

2. **Verified ADK `2.15` `SkillToolset` Argument Names (`offline_script.json`):** `load_skill` takes `skill_name` (not `name`) and `load_skill_resource` takes `skill_name` plus `file_path` (not `path`).

```python
from google.adk.agents import LlmAgent

root_agent = LlmAgent(
    name="thelook_skills_analyst",
    model=MODEL_ID,
    description="Loads TheLook KPI audit playbooks progressively via SkillToolset and Skill Registry.",
    instruction=(
        "Use `list_skills`, `load_skill`, and `load_skill_resource` to consult TheLook playbooks "
        "and cite the loaded skill name and margin thresholds concisely."
    ),
    tools=[skill_toolset],
)
```

3. **Labeled `[preview-dry-run]` ZIP & Manifest Validation (`demo.py`):** `preview_skill_registry_dry_run` packages `skills/thelook-kpi-playbook/` into an in-memory ZIP archive, validates YAML frontmatter and `private-` naming, and prints the exact `v1alpha` endpoint and `gcloud agent-registry skills create` command without fabricating Preview API success.

## Run It

```bash
# Live default on Google Cloud Vertex AI (local SkillToolset + labeled Preview Registry dry-run)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry/demo.py

# Deterministic offline CI mode (exercises list_skills -> load_skill -> load_skill_resource)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry/demo.py --offline

# Inspect the skills-enabled agent in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) builds two invalid temporary skill directories: one missing YAML frontmatter `name`/`description` and one containing an unapproved `UnsafeLocalCodeExecutor` shell instruction. Running the pre-publish validator under `ENABLED_BLOCKING` rejects both bundles before a ZIP archive can ever be uploaded to Skill Registry.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` sets `RunConfig(max_llm_calls=20)` (3 progressive disclosure tool calls + 1 grounded synthesis turn = 4 LLM calls).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.02 live on Vertex AI. No Skill Registry resources are uploaded during dry-run.
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `validate_skill_bundle_for_registry(skill_dir, scanning_policy="ENABLED_BLOCKING")` enforcing `private-` naming, YAML frontmatter (`name`, `description`), and scanning policy rules. Verify against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry/exercise.py
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_3_agent_skills_and_skill_registry/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l03_2_plugins_and_bigquery_agent_analytics`](../l03_2_plugins_and_bigquery_agent_analytics/README.md) (global `App` plugins and BigQuery telemetry).
- **Next lesson:** [`l03_4_agent_sandbox_code_execution`](../l03_4_agent_sandbox_code_execution/README.md) (isolated gVisor & Cloud Run code execution sandboxes).
- **Companion Reference Hubs:** [Module 03 Overview](../README.md) | [Lecture 03](../../lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md) | [Architecture 03](../../architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md) | [Cheatsheet 03](../../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md).

## Official Documentation

- [ADK Agent Skills (`SkillToolset`)](https://adk.dev/skills/)
- [ADK Skills Registry Integration](https://adk.dev/integrations/skills-registry/)
- [Agent Skills Open Specification](https://agentskills.io/specification)
- [Google Cloud Agent Registry Skill Scanning](https://docs.cloud.google.com/agent-registry/scan-skills)

## Go Deeper

- [Context Engineering Foundations](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb)
- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
