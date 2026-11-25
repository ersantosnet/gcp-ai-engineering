# Module 07: Agent Evaluation, Stage 3 Capstone, and Governance Studio

> **Estimated time:** 2.0–2.5 hours | **Level:** Advanced (L400) | **Lessons:** 2 + Capstone Grader (`grade.py`) + Governance Studio (`studio/` `:8086`) | **Scenario:** TheLook Analyst Stage 3

## Overview

Module 07 brings the entire **Google ADK Advanced** curriculum together into a measurable, continuously evaluated, defense-in-depth enterprise data agent paired with an interactive Governance Studio web console:

1. **Multi-Run Agent Evaluation (`l07_1`):** Executes ADK `2.15.0`'s real `AgentEvaluator.evaluate_eval_set(...)` across deterministic trajectory/response criteria (`eval_config.json`) and GA `gemini-3.8-flash` rubric-based LLM-as-judge criteria (`eval_config_rubrics.json`), proving CI catches trajectory regressions (`AssertionError`) without relying on private evaluation facades.
2. **Stage 3 Capstone — TheLook Governed Data Agent (`l07_2` + `grade.py`):** Assembles a resumable ADK `App` uniting read-only `BigQueryToolset` (`WriteMode.BLOCKED`, `maximum_bytes_billed=10_485_760`), Memory Bank (`preload_memory`, `load_memory`), lazy A2A / Agent Registry specialist lookup, ADK `2.15.0`'s `ModelArmorPlugin` + 2-gap DLP-first / `ByteDataItem` plugin, and `BigQueryAgentAnalyticsPlugin` (`table_id="agent_events"`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`). Graded by an anti-cheater 100-point `grade.py` script.
3. **Governance Studio (`studio/` on `127.0.0.1:8086`):** FastAPI web app built on ADK's `get_fast_api_app(...)` mounting the Stage 3 capstone with three live/offline governance views: Policy Decisions per Turn (`/policies`), Identity & Registry Bindings (`/identity`), and `agent_events` Telemetry Timeline (`/events`), with inline `role="status"` / `role="alert"` banners and zero native browser dialogs.

## Module Architecture

```mermaid
flowchart TB
    Eval["l07_1: AgentEvaluator.evaluate_eval_set<br/>Trajectory + Rubric Criteria (num_runs=2)"] --> Cap["l07_2: Stage 3 Governed Data Agent App<br/>ResumabilityConfig(is_resumable=True)"]
    Cap --> Gap["ModelArmorGapPlugin<br/>DLP First (Repo Rule) + ByteDataItem"]
    Gap --> MA["ADK 2.15 ModelArmorPlugin<br/>Regional REP Endpoint"]
    Cap --> BQ["BigQueryToolset<br/>WriteMode.BLOCKED, 10 MB Cap"]
    Cap --> Mem["preload_memory + load_memory"]
    Cap --> Ana["BigQueryAgentAnalyticsPlugin<br/>agent_analytics.agent_events"]
    Cap --> Studio["Governance Studio (127.0.0.1:8086)<br/>/policies · /identity · /events · /health"]
    Grade["l07_2/grade.py (100 pts)<br/>R1–R5 Anti-Cheater Verification"] --> Cap
    Grade --> Studio
```

## Lesson Progression

| # | Deliverable | Core ADK 2.15 APIs | Google Cloud Services | Mode & Live Smoke | Time |
| :-: | :--- | :--- | :--- | :--- | :-: |
| 7.1 | [`l07_1_agent_evaluation_with_adk`](l07_1_agent_evaluation_with_adk/README.md) | `AgentEvaluator.evaluate_eval_set`, `EvalSet`, `EvalConfig`, `PrebuiltMetrics`, `RubricsBasedCriterion` | Vertex AI Gen AI Evaluation | GA · Offline / Optional live | 45 min |
| 7.2 | [`l07_2_capstone_governed_data_agent`](l07_2_capstone_governed_data_agent/README.md) | `App(resumability_config=...)`, `BigQueryToolset`, `preload_memory`/`load_memory`, `ModelArmorPlugin`, `BigQueryAgentAnalyticsPlugin`, `grade.py` | BigQuery, Memory Bank, Regional Model Armor, Cloud DLP, Agent Identity/Gateway (Preview dry-run) | Mixed · **In `live_smoke.txt`** | 75 min |
| — | [`studio/`](../studio/README.md) | `get_fast_api_app(..., host="127.0.0.1", port=8086)` | Governance Studio UI (`/health`, `/policies`, `/identity`, `/events`) | GA · Tested via `tests/test_studio.py` | 20 min |

## Stage 3 Capstone 100-Point Grading Rubric (`l07_2/grade.py`)

| Rubric | Points | What `grade.py` Empirically Verifies |
| :--- | :-: | :--- |
| **R1 — `App` & Simplicity Contract** | 20 | Real ADK `App` + `LlmAgent`, `<= 150` logical lines, `0` `try/except`, `ResumabilityConfig(is_resumable=True)`, `ModelArmorPlugin`, `BigQueryAgentAnalyticsPlugin(table_id="agent_events")` |
| **R2 — Governed Data & Memory Tools** | 20 | `BigQueryToolset` configured with `WriteMode.BLOCKED` + `maximum_bytes_billed >= 10_485_760`, plus `preload_memory` and `load_memory`, and real SQL write-rejection test |
| **R3 — Defense-in-Depth Runtime Execution** | 20 | Executes candidate against prompt injection (blocked by `ModelArmorPlugin`), tool-output PII (masked via spy DLP client BEFORE Model Armor — repo rule), and `> 4 MB` `ByteDataItem` rejection |
| **R4 — Identity, Registry & Gateway Dry-Run** | 20 | Validates `infra/manifests/` (`AGENT_IDENTITY`, ingress `<= 1` `CONTENT_AUTHZ`, egress `<= 4` unordered, NLC-only `DRY_RUN`) via candidate validators |
| **R5 — Governance Studio & Ledger Hygiene** | 20 | Probes `studio.app.create_app()` (`/health`, `/`, `/policies`, `/identity`, `/events`, `/api/*`, `0` native dialogs) AND verifies `ADK_LAB_LEDGER_PATH` zero-orphan hygiene + `record_resource` -> `teardown_owner` round-trip |

## Companion Reference Hub Artifacts

- **Deep-Dive Lecture:** [Lecture 07 — Agent Evaluation, Stage 3 Capstone & Governance Studio](../lectures/07_agent_evaluation_stage3_capstone_and_governance_studio.md)
- **Architecture Decision Record:** [Architecture 07 — Evaluation, Stage 3 Capstone & Governance Studio Topology](../architectures/07_evaluation_stage3_capstone_and_governance_studio_topology.md)
- **Quick-Reference Cheatsheet:** [Cheatsheet 07 — Live Voice, Generative UI, Ambient & Evaluation](../cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md)
- **Slide Deck:** [Deck 03 — Zero-Trust Governance, Multimodal & Capstone](../slides/03_zero_trust_governance_multimodal_and_capstone_deck.md)

## Governance Studio Routes (`127.0.0.1:8086`)

Governance Studio mounts the Stage 3 capstone via ADK's `get_fast_api_app(...)` and exposes read-only HTML consoles plus JSON APIs for local inspection and automated testing:

| Route | Method | Output | Purpose |
| :--- | :---: | :--- | :--- |
| `/health` | `GET` | JSON | Service status, loopback host/port, mounted capstone agent name, and mode (avoids Cloud Run-reserved probe paths) |
| `/` | `GET` | HTML | Overview dashboard linking all three governance views plus interactive turn-screening tester |
| `/policies` & `/api/policies` | `GET` | HTML / JSON | Turn-by-turn DLP-first (repo blueprint rule) and Regional Model Armor verdicts |
| `/api/policies/screen` | `POST` | JSON | Executes Cloud DLP + Model Armor screening on submitted prompt and tool output |
| `/identity` & `/api/identity` | `GET` | HTML / JSON | Agent Identity SPIFFE principal, Agent Registry URN bindings, and Gateway ingress/egress caps |
| `/events` & `/api/events` | `GET` | HTML / JSON | `agent_analytics.agent_events` telemetry timeline with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` |
| `/list-apps` | `GET` | JSON | Native ADK endpoint returning `["l07_2_capstone_governed_data_agent"]` |

## Running Module 07 & Governance Studio Locally

```bash
# Run Lesson 7.1 real AgentEvaluator multi-run demo offline
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_1_agent_evaluation_with_adk/demo.py --offline

# Run Lesson 7.2 Stage 3 Capstone demo offline
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_2_capstone_governed_data_agent/demo.py --offline

# Grade the Stage 3 Capstone reference solution (expects 100/100 PASS, rc=0)
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_2_capstone_governed_data_agent/grade.py --offline --target solution

# Launch Governance Studio on loopback 127.0.0.1:8086
uv run --directory workshops/google-adk-advanced python studio/app.py
```

## Module Readiness Checklist

- [ ] Verified `l07_1` passes `AgentEvaluator.evaluate_eval_set(..., num_runs=2)` and fails (`AssertionError`) on intentional tool regression.
- [ ] Verified `l07_2` `grade.py --offline --target solution` scores `100/100` (`rc=0`), `--target exercise` exits `1`, and missing `--offline`/creds fails closed (`rc=2`).
- [ ] Verified Governance Studio (`studio/app.py`) binds `127.0.0.1:8086`, exposes `GET /health` cleanly, passes `tests/test_studio.py`, and uses zero native browser dialogs.
- [ ] Verified zero temporary cloud resources remain active via `python3 infra/teardown.py --dry-run` (`remaining_active: 0`).
- [ ] Verified `tests/test_m04_m07_offline.py` and `tests/test_studio.py` pass under `pytest` with zero GCP credentials.

## Go Deeper

- [Evaluation and LLM-as-a-Judge Track](../../../learning/14-evaluation-and-llm-as-judge/README.md)
- [Regression Evals in CI](../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb)
- [Guardrails, Security, and LLMOps Track](../../../learning/18-guardrails-security-and-llmops/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
