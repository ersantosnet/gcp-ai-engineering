# Module 06 — Declarative Config, Testing, First Deploy, and Capstone Stage 1

> **Estimated time:** 110–130 min (4 lessons + graded Capstone Stage 1) | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.05–\$0.15 (live incl. deploy + teardown) | **Google Cloud services:** Vertex AI, BigQuery, Cloud Storage, Agent Runtime

## Executive Overview

Shipping a reliable agent takes more than writing a prompt. Module 06 closes Stage 1 of the **TheLook e-commerce analyst** (`bigquery-public-data.thelook_ecommerce`) by moving from declarative configuration through multi-tier deterministic verification to your first managed Vertex AI Agent Runtime deployment and a 100-point graded capstone:

1. **Declarative YAML Agents (`l06_1`):** Define an ADK 2.15 agent in `root_agent.yaml` with valid `ToolConfig` entries (removing the legacy forbidden `module:` key rejected by `extra="forbid"`) and correct explicit `adk run` path syntax.
2. **Testing Agents (`l06_2`):** Build a four-tier verification pyramid combining `pytest` + `InMemoryRunner` + `ScriptedLlm`, `adk eval` (`eval_set.json`), `adk test` deterministic JSON event replay (`tests/smoke_thelook.json`), and a conceptual review of `adk conformance test --mode replay`.
3. **First Deploy to Vertex AI Agent Runtime (`l06_3`):** Package a standalone, zero-`adk_lab` `agent.py` with `.agent_engine_config.json`, deploy via `adk deploy agent_engine --python_version 3.12 --otel_to_cloud`, query the live `reasoningEngines` endpoint, and tear down cleanly via `adk_lab.ledger` (purging Sessions storage so idle `$0.30/GiB-month` charges never linger).
4. **Capstone Stage 1 — TheLook Analyst (`l06_4`):** Integrate read-only `BigQueryToolset`, scoped session state with `{key?}` templating, `GcsArtifactService` + `SaveFilesAsArtifactsPlugin` on `App`, Agent Runtime deployment, and automated 5×20 = 100-point grading via `grade.py`.

## Architecture & Build-Test-Deploy Pipeline

```mermaid
flowchart LR
    Y["l06_1 Declarative Config<br/>root_agent.yaml (ToolConfig)"] --> T["l06_2 Testing Pyramid<br/>pytest + adk eval + adk test"]
    T --> D["l06_3 First Deploy<br/>adk deploy agent_engine<br/>(--python_version 3.12 --otel_to_cloud)"]
    D --> C["l06_4 Capstone Stage 1<br/>BigQueryToolset + Scoped State<br/>+ GcsArtifactService + App Plugin"]
    C --> G["grade.py (5 x 20 = 100 pts)<br/>R1..R5 Automated Rubric"]
    C --> TD["adk_lab.ledger & teardown<br/>Purge Sessions + Delete Engine"]
```

## Lesson Map

| Lesson | Path | Core ADK 2.15 APIs | Google Cloud Services | Target Time |
| :--- | :--- | :--- | :--- | :---: |
| **`l06_1`** | [Declarative YAML Agents](./l06_1_declarative_yaml_agents/README.md) | `root_agent.yaml`, `config_agent_utils.from_config()`, `ToolConfig` (`extra="forbid"`) | Vertex AI | 25 min |
| **`l06_2`** | [Testing Agents (`pytest`, `adk eval`, `adk test`)](./l06_2_testing_agents/README.md) | `InMemoryRunner`, `ScriptedLlm`, `EvalSet`, `adk test` JSON replay | Vertex AI | 25 min |
| **`l06_3`** | [First Deploy to Vertex AI Agent Runtime](./l06_3_first_deploy_to_agent_runtime/README.md) | `adk deploy agent_engine`, `--otel_to_cloud`, `.agent_engine_config.json`, `adk_lab.ledger` | Vertex AI Agent Runtime | 30 min |
| **`l06_4`** | [Capstone Stage 1: TheLook Analyst](./l06_4_capstone_thelook_analyst/README.md) | `BigQueryToolset`, `WriteMode.BLOCKED`, `App(plugins=[SaveFilesAsArtifactsPlugin()])`, `grade.py` | BigQuery, Cloud Storage, Agent Runtime | 40 min |

## Direct Artifact Index

- `l06_1_declarative_yaml_agents/` — 7-file bundle + valid `root_agent.yaml`.
- `l06_2_testing_agents/` — 7-file bundle + `eval_set.json` + `tests/smoke_thelook.json`.
- `l06_3_first_deploy_to_agent_runtime/` — 7-file bundle + `.agent_engine_config.json` (standalone `agent.py`, zero `adk_lab` imports).
- `l06_4_capstone_thelook_analyst/` — 7-file bundle + `.agent_engine_config.json` + `thelook_executive_brief.txt` + `grade.py` (100-point rubric grader).

## Key Engineering Invariants & Bug Fixes

- **Valid YAML `ToolConfig`:** `ToolConfig` enforces `extra="forbid"` and accepts only `name` and optional `args` — never put `module:` under `tools:`.
- **Explicit `adk run` Path:** Always pass the lesson directory path (`adk run m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents`), never bare `adk run`.
- **Standalone Deployable `agent.py`:** Both `l06_3/agent.py` and `l06_4/agent.py` import only Python stdlib, `google.adk.*`, `google.genai.*`, and `google.cloud.*` (zero `adk_lab` imports) so Agent Runtime container builds succeed without extra wheel flags.
- **Current Deploy Flags Only:** Always pass `--python_version 3.12` and `--otel_to_cloud`; never pass deprecated `--trace_to_cloud`, `--staging_bucket`, `--adk_app`, `--env_file`, or `--requirements_file`.
- **Zero-Orphan Teardown:** Agent Runtime compute bills only while active (`\$0.085/vCPU-hr`, `\$0.009/GiB-hr`), whereas unpurged Sessions storage bills `\$0.30/GiB-month` until deleted — `adk_lab.teardown` purges storage before deleting the engine.

## Testing & Deployment Gate Matrix

Every change to the TheLook analyst progresses through four local/CI verification tiers before promoting to managed Vertex AI Agent Runtime:

| Tier | Command / Tool | Network Required | Primary Failure Mode Caught |
| :--- | :--- | :---: | :--- |
| **Unit & Contract** | `pytest workshops/google-adk-basics/tests` | No (`ScriptedLlm`) | Schema drift, broken `AgentLoader` discovery, deprecation warnings, state bugs |
| **Eval Trajectory** | `adk eval ... eval_set.json` | Live LLM (or offline check) | Tool-selection regressions (`tool_trajectory_avg_score`) and answer quality drift |
| **Event Replay** | `adk test m06_.../l06_2_testing_agents` | No (recorded JSON replay) | Unexpected event ordering, `nodeInfo` path drift, or broken tool responses |
| **Conformance** | `adk conformance test --mode replay` | No (recorded replay) | Cross-version ADK runner protocol incompatibilities |
| **Managed Deploy** | `adk deploy agent_engine --otel_to_cloud` | Yes (Vertex AI) | Packaging leaks (`adk_lab` imports), IAM permission gaps, cold-start failures |

## Capstone Stage 1 Grading Rubric (`l06_4/grade.py`)

Run `grade.py --offline` (or invoke live after passing `adk_lab.preflight`—missing GCP credentials fail fast with exit code `2`) to score `solution.py` or your own `exercise.py` across five equal-weight production criteria:

| Criterion | Weight | What `grade.py` Verifies |
| :--- | :---: | :--- |
| **`R1` — ADK 2.15 `App` & Non-Deprecated BQ** | 20 pts | Standalone `agent.py` (`<= 150` logical lines, zero `adk_lab` imports), `BigQueryToolset` (`WriteMode.BLOCKED`, `>= 10 MiB`), and `App(plugins=[SaveFilesAsArtifactsPlugin()])` |
| **`R2` — Scoped State & `{key?}` Safety** | 20 pts | Cross-session `user:` / `app:` persistence via `get_session()`, `temp:` eviction, and cold-start `{key?}` safety |
| **`R3` — Artifacts, `load_artifacts` & Plugin** | 20 pts | `App(plugins=[SaveFilesAsArtifactsPlugin()])` export, `thelook_executive_brief.txt` staging, and `load_artifacts` invocation |
| **`R4` — Read-Only & Cost Guardrails (Break-It)** | 20 pts | `WriteMode.BLOCKED` blocks `DROP TABLE` (`PermissionError`) and `maximum_bytes_billed` rejects oversized `CROSS JOIN` (`ValueError`) |
| **`R5` — Deploy Spec & Zero-Orphan Teardown** | 20 pts | `--otel_to_cloud`, `--python_version 3.12`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and zero active orphan entries in `adk_lab.ledger` |

## Companion Reference Hubs

- **Theoretical Lecture:** [Lecture 06 — Declarative Config, Testing, and First Deploy](../lectures/06_declarative_config_testing_and_first_deploy.md)
- **Architecture ADR:** [Architecture 06 — Declarative YAML, Testing, and Agent Runtime Deploy Topology](../architectures/06_declarative_yaml_testing_and_agent_runtime_deploy_topology.md)
- **Production Cheatsheet:** [Cheatsheet 06 — ADK CLI Quick Reference](../cheatsheets/06_adk_cli_quick_reference.md)
- **Presentation Slides:** [Deck 03 — MCP, Config, Testing, and First Deploy](../slides/03_mcp_config_testing_and_first_deploy_deck.md)

## Quickstart Run Commands

```bash
# Deterministic offline verification across all four M06 lessons
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/demo.py --offline
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_2_testing_agents/demo.py --offline
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_3_first_deploy_to_agent_runtime/demo.py --offline
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/demo.py --offline

# Run the Stage 1 Capstone 100-point automated grader
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/grade.py --offline

# Verify native `adk test` JSON event replay on l06_2
uv run --directory workshops/google-adk-basics adk test m06_config_testing_and_first_deploy/l06_2_testing_agents
```

## Module Production Checklist

- [ ] `root_agent.yaml` loads cleanly through `NestedAgentLoader` and `AgentLoader` with zero `module:` keys under `tools:`.
- [ ] `eval_set.json` validates against ADK 2.15 `EvalSet`, and `tests/smoke_thelook.json` passes `adk test`.
- [ ] `.agent_engine_config.json` enforces `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and dual `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` / `GOOGLE_GENAI_USE_VERTEXAI=TRUE`.
- [ ] `l06_4/grade.py --offline` scores `100 / 100` (`PASS`, exit `0`) on `solution.py` and `< 100` (`FAIL`, exit `1`) on `exercise.py`.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
