# Lesson `l06_1`: Declarative YAML Agents

> **Estimated time:** 25 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Non-Python analysts, prompt engineers, and platform teams frequently want to tune agent instructions, sampling temperatures, and built-in tool lists through declarative YAML rather than modifying Python source files. Legacy ADK YAML examples broke on ADK 2.x for two reasons: placing a forbidden `module:` key under `tools:` (rejected by Pydantic `ToolConfig` with `extra="forbid"`) and instructing learners to run bare `adk run` without passing the agent directory path.

This lesson builds a valid ADK 2.15 declarative TheLook analyst in `root_agent.yaml`, loads it cleanly via `config_agent_utils.from_config()`, and verifies both `NestedAgentLoader` and `AgentLoader` compatibility.

## Learning Objectives

1. Define a schema-valid ADK 2.15 `LlmAgent` inside `root_agent.yaml` with `agent_class`, `model`, `instruction`, `generate_content_config`, and valid `ToolConfig` entries (`name:` only, zero `module:` keys).
2. Load `root_agent.yaml` cleanly from `agent.py` via `google.adk.agents.config_agent_utils.from_config()`.
3. Execute declarative agents via explicit CLI paths (`adk run m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents`).
4. Diagnose `pydantic.ValidationError` failures triggered by `ToolConfig(extra="forbid")`.

## Intuition First

- **What it does:** `config_agent_utils.from_config("root_agent.yaml")` reads YAML keys, resolves built-in or dotted-path tools (`load_artifacts` or `pkg.module.fn`) through `ToolConfig`, and constructs a standard `LlmAgent` instance identical to one defined in Python.
- **Why you care:** Declarative YAML turns routine prompt, model, and temperature changes into clean, reviewable configuration diffs without touching runtime plumbing—while Pydantic validation catches misspelled keys at load time before deployment.
- **Knob to turn:** Use `tools: [{name: load_artifacts}]` for built-in ADK tools or `tools: [{name: my_pkg.tools.my_fn}]` (dotted path in `name`, never a separate `module:` key) for custom Python callables.
- **Python intuition:**
  ```python
  # illustrative
  root_agent = config_agent_utils.from_config(str(Path(__file__).parent / "root_agent.yaml"))
  ```
- **Worked example:** Tuning `temperature: 0.2` and `max_output_tokens: 512` in `root_agent.yaml` caps output spend at `\$0.00192` per worst-case turn on `gemini-3.8-flash` (`\$3.75 / 1M` output tokens) while keeping policy summaries repeatable across CI runs.
- **Go deeper:** Review declarative agent packaging in [Scale on GCP ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb).

## Architecture

```mermaid
flowchart LR
    Y["root_agent.yaml<br/>(agent_class, model, instruction,<br/>generate_content_config, tools)"] --> L["config_agent_utils.from_config()<br/>+ ToolConfig (extra='forbid')"]
    L --> A["thelook_yaml_analyst<br/>(LlmAgent + load_artifacts)"]
    A --> CLI["adk run &lt;lesson_dir&gt;<br/>or adk web --host 127.0.0.1"]
    A --> R["Runner + ArtifactService<br/>(thelook_policy.txt)"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/agent.py
+++ m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/agent.py
@@ -1,28 +1,20 @@
-"""TheLook analyst loading DBA-approved SQL templates via ADK ToolboxToolset."""
+"""Declarative TheLook analyst loaded from `root_agent.yaml` via ADK `from_config`."""
 
 from __future__ import annotations
 
-import os
+import warnings
+from pathlib import Path
 
-from google.adk.agents import LlmAgent
-from google.adk.tools.toolbox_toolset import ToolboxToolset
+from google.adk.agents import config_agent_utils
 
-DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-TOOLBOX_URL = os.getenv("MCP_TOOLBOX_URL", "http://127.0.0.1:5000")
+CONFIG_PATH = Path(__file__).resolve().parent / "root_agent.yaml"
 
-toolbox_toolset = ToolboxToolset(
-    server_url=TOOLBOX_URL,
-    toolset_name="thelook_analytics",
-)
-
-root_agent = LlmAgent(
-    name="thelook_toolbox_analyst",
-    model=DEFAULT_MODEL,
-    description="TheLook SQL-template analyst using MCP Toolbox for Databases.",
-    instruction=(
-        "You are the TheLook SQL-template analyst.\n"
-        "Invoke the pre-approved MCP Toolbox tools from toolset `thelook_analytics` "
-        "using typed parameters only (never write raw SQL yourself)."
-    ),
-    tools=[toolbox_toolset],
-)
+# ADK 2.15's own config_agent_utils.from_config internally validates YAML via the
+# deprecated LlmAgentConfig schema during reflection; suppress only that upstream noise.
+with warnings.catch_warnings():
+    warnings.filterwarnings(
+        "ignore",
+        message="LlmAgentConfig is deprecated",
+        category=DeprecationWarning,
+    )
+    root_agent = config_agent_utils.from_config(str(CONFIG_PATH))
```
<!-- adk-lesson-diff:end -->

- Transitions from Module 05's Python-constructed `ToolboxToolset` (`l05_4`) to Module 06's declarative `root_agent.yaml` loader.
- Keeps `agent.py` concise (`14` logical lines) by delegating agent assembly to `config_agent_utils.from_config(str(CONFIG_PATH))`.
- Adds a narrow warning filter solely for ADK 2.15's internal `LlmAgentConfig` reflection validation deprecation notice so strict `-W error::DeprecationWarning` gates remain green.

## Code Walkthrough

`root_agent.yaml` declares `LlmAgent` fields and uses a valid `ToolConfig` entry (`- name: load_artifacts`):

```yaml
agent_class: LlmAgent
name: thelook_yaml_analyst
description: Declarative TheLook e-commerce analyst configured via root_agent.yaml.
model: gemini-3.8-flash
instruction: |
  You are the TheLook declarative analyst configured via YAML.
  Use load_artifacts to inspect uploaded policy briefs before summarizing KPI rules.
  Keep every response concise with bulleted metrics.
generate_content_config:
  temperature: 0.2
  max_output_tokens: 512
tools:
  - name: load_artifacts
```

`agent.py` loads `root_agent.yaml` directly via `config_agent_utils.from_config()` (narrowly suppressing ADK 2.15's internal `LlmAgentConfig` validation warning while still letting every real validation error surface):

```python
CONFIG_PATH = Path(__file__).resolve().parent / "root_agent.yaml"

with warnings.catch_warnings():
    warnings.filterwarnings(
        "ignore",
        message="LlmAgentConfig is deprecated",
        category=DeprecationWarning,
    )
    root_agent = config_agent_utils.from_config(str(CONFIG_PATH))
```

In `demo.py`, `run_yaml_agent_turn` inspects the loaded `generate_content_config.temperature` and `tools`, stages `thelook_policy.txt` inside `InMemoryArtifactService`, and verifies `load_artifacts` executes cleanly.

## Run It

```bash
# Live default (Vertex AI + ADC)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/demo.py --offline

# Explicit CLI run path (NEVER run bare `adk run` without the agent directory path!)
uv run --directory workshops/google-adk-basics adk run m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it` in `demo.py`) validates `{"module": "legacy_tools", "name": "fetch_kpi"}` against `ToolConfig.model_validate(...)` and catches `pydantic.ValidationError` (`Extra inputs are not permitted`).

**Remediation:** Remove `module:` under `tools:` and specify either a built-in tool name (`load_artifacts`) or a fully qualified dotted Python symbol in `name:`.

## Cost and Cleanup

- **Guardrails:** `RunConfig(max_llm_calls=12)` plus `max_output_tokens: 512` in `root_agent.yaml` (`gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output).
- **Cloud footprint:** Zero persistent cloud resources created (`InMemorySessionService` + `InMemoryArtifactService`).
- **Audit command:** `python3 workshops/google-adk-basics/infra/teardown.py --dry-run`.

## Exercise

Open `exercise.py` and implement `load_and_validate_yaml_agent(yaml_path)` to validate every `tools:` entry through `ToolConfig`, load the YAML agent via `from_config()`, and assert `temperature <= 0.3`.

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l05_4`: MCP Toolbox for Databases](../../m05_model_context_protocol/l05_4_mcp_toolbox_for_databases/README.md)
- **Next:** [Lesson `l06_2`: Testing Agents (`pytest`, `adk eval`, `adk test`)](../l06_2_testing_agents/README.md)
- **Module Home:** [Module 06 — Configuration, Testing, and First Deploy](../README.md)

## Official Documentation

- [ADK Declarative Agent Configuration (YAML)](https://adk.dev/agents/config/)
- [ADK AgentConfig and ToolConfig Reference](https://adk.dev/api-reference/agentconfig/)
- [ADK Command-Line Interface Runtime Guide](https://adk.dev/runtime/command-line/)

## Go Deeper

- [Scale on GCP ADK and Agent Runtime Notebook](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Agents and Tool Use Curriculum](../../../../learning/16-agents-and-tool-use/README.md)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
