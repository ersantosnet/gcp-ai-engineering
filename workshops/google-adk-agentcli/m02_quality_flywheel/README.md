# Module 02: The Quality Flywheel, Evaluation & GEPA Optimization

> **Estimated time:** 2.0–2.5 hours | **Level:** Intermediate–Advanced | **Running scenario:** TheLook Analyst (Stage 4) | **Toolchain:** `google-adk==2.15.0`, `google-agents-cli==1.15.0`, Gen AI Evaluation Service, GEPA

Module 02 turns ad-hoc prompt tweaking into a repeatable **Quality Flywheel** driven directly against [`../reference_app/`](../reference_app/README.md). You will build canonical `eval_cases` datasets covering both single-turn Shape A prompts and multi-turn Shape B (`agent_data.turns` N+1) trajectories, score responses using the **17 built-in `agents-cli==1.15.0` metrics** plus custom Python rubrics, gate pull requests with `--fail-under METRIC=SCORE` and `agents-cli eval compare`, and run budget-guarded **GEPA** prompt and skill optimization (`GEPARootAgentPromptOptimizer` vs. `GEPARootAgentOptimizer`).

## Module Objectives

By the end of Module 02, you will be able to:

1. Author canonical evaluation datasets (`eval_cases` Shape A and Shape B N+1) and `eval_config.json`/`eval_config.yaml` (`metrics_to_run`, `thresholds`, `custom_metrics`) without legacy metric names or hardcoded pass rates.
2. Select accurately from the exact 17 built-in metrics returned by `agents-cli eval metric list` and author deterministic/LLM-judge custom metrics in `tests/eval/metrics.py`.
3. Automate regression gating with `agents-cli eval run --qps ... --fail-under METRIC=SCORE`, diff baseline vs. candidate runs via `agents-cli eval compare`, synthesize multi-turn datasets, analyze failure clusters, and stage cloud runs with `agents-cli eval submit`.
4. Distinguish CLI prompt-only GEPA (`agents-cli eval optimize` -> `GEPARootAgentPromptOptimizer`) from Python API skill+prompt GEPA (`GEPARootAgentOptimizer` evolving `agent_prompt` and `skill_instructions:<name>`), always setting `optimizer_model="gemini-3.8-flash"` explicitly and capping `max_metric_calls`.

## Module Architecture

```mermaid
flowchart LR
    L1["l02_1: Eval Datasets & 17 Metrics<br/>eval_cases + metrics_to_run + metrics.py"] --> L2["l02_2: Run, Compare & Synthesize<br/>--fail-under + eval compare + eval submit"]
    L2 --> L3["l02_3: Optimize with GEPA<br/>eval optimize vs GEPARootAgentOptimizer"]
    L3 --> M3["Module 03: Production Infrastructure<br/>scaffold enhance + Terraform + WIF CI/CD"]
    L3 -. "updated prompt / SKILL.md re-evaluated" .-> L1
```

## Exact 17 Built-In Evaluation Metrics (`agents-cli eval metric list`)

| Category | Built-In Metric Names (`agents-cli==1.15.0`) |
| :--- | :--- |
| **Final Response** | `FINAL_RESPONSE_MATCH`, `FINAL_RESPONSE_QUALITY`, `FINAL_RESPONSE_REFERENCE_FREE` |
| **Core Quality & Safety** | `GENERAL_QUALITY`, `GROUNDING`, `HALLUCINATION`, `INSTRUCTION_FOLLOWING`, `SAFETY`, `TEXT_QUALITY` |
| **Tool & Multi-Turn** | `TOOL_USE_QUALITY`, `MULTI_TURN_GENERAL_QUALITY`, `MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TEXT_QUALITY`, `MULTI_TURN_TOOL_USE_QUALITY`, `MULTI_TURN_TRAJECTORY_QUALITY` |
| **Multimodal (Gecko)** | `GECKO_TEXT2IMAGE`, `GECKO_TEXT2VIDEO` |

## Lesson Progression

| Lesson | Folder | Core Focus | Primary `agents-cli==1.15.0` & ADK `2.15.0` Surface |
| :--- | :--- | :--- | :--- |
| **02.1** | [`l02_1_eval_datasets_and_metrics/`](l02_1_eval_datasets_and_metrics/README.md) | Canonical datasets, 17 OOTB metrics & custom rubrics | `agents-cli eval metric list`, `eval_cases` (Shape A + Shape B), `eval_config.json/.yaml`, `metrics.py` |
| **02.2** | [`l02_2_eval_compare_and_synthesize/`](l02_2_eval_compare_and_synthesize/README.md) | Regression gating, trace synthesis & cloud submission | `eval run --qps --fail-under`, `eval compare`, `eval dataset synthesize`, `eval analyze`, `eval submit`, `eval results` |
| **02.3** | [`l02_3_optimize_with_gepa/`](l02_3_optimize_with_gepa/README.md) | Budget-guarded GEPA prompt & skill evolution | `eval optimize`, `optimization_config.json`, `GEPARootAgentPromptOptimizerConfig`, `GEPARootAgentOptimizerConfig` |

## Companion Reference Hubs

- **Lecture:** [Lecture 02 — The Quality Flywheel, Evaluation, and GEPA Optimization](../lectures/02_quality_flywheel_eval_and_gepa_optimization.md)
- **Architecture:** [Architecture 02 — Quality Flywheel and GEPA Topology](../architectures/02_quality_flywheel_and_gepa_topology.md)
- **Cheatsheet:** [Cheatsheet 02 — Eval Datasets, Metrics, and GEPA](../cheatsheets/02_eval_datasets_metrics_and_gepa.md)
- **Slides:** [Deck 01 — Scaffolding, Skills, and Quality Flywheel](../slides/01_scaffolding_skills_and_quality_flywheel_deck.md)

## Key `reference_app/` Evaluation Artifacts

| Artifact | Role in Module 02 |
| :--- | :--- |
| [`../reference_app/tests/eval/datasets/thelook_eval_dataset.json`](../reference_app/tests/eval/datasets/thelook_eval_dataset.json) | 4-case single-turn Shape A benchmark (`Content` `prompt` + `context` + `reference.response`). |
| [`../reference_app/tests/eval/datasets/basic-dataset.json`](../reference_app/tests/eval/datasets/basic-dataset.json) | Disjoint 3-case Shape A validation split (`validation_dataset` for GEPA + default `eval generate`). |
| [`../reference_app/tests/eval/datasets/thelook_multiturn_dataset.json`](../reference_app/tests/eval/datasets/thelook_multiturn_dataset.json) | 2-case Shape B N+1 multi-turn benchmark (`ConversationTurn` + `AgentEvent` ending on `user`). |
| [`../reference_app/tests/eval/eval_config.json`](../reference_app/tests/eval/eval_config.json) | JSON single-turn evaluation config (`metrics_to_run`, `thresholds`, `custom_metrics`). |
| [`../reference_app/tests/eval/eval_config.yaml`](../reference_app/tests/eval/eval_config.yaml) | YAML twin passed to `agents-cli eval run --config` and `eval grade --config`. |
| [`../reference_app/tests/eval/eval_multiturn_config.yaml`](../reference_app/tests/eval/eval_multiturn_config.yaml) | Multi-turn evaluation config pairing `MULTI_TURN_*` metrics with `thelook_multiturn_dataset.json`. |
| [`../reference_app/tests/eval/metrics.py`](../reference_app/tests/eval/metrics.py) | Custom `thelook_kpi_accuracy` rubric unwrapping `Content` dicts and plain strings. |
| [`../reference_app/tests/eval/optimization_config.json`](../reference_app/tests/eval/optimization_config.json) | GEPA config explicitly pinning `optimizer_model: "gemini-3.8-flash"` and `max_metric_calls: 12`. |

## Running Module 02 Locally

```bash
# Deterministic offline pass across all three Module 02 lessons
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_1_eval_datasets_and_metrics/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_2_eval_compare_and_synthesize/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_3_optimize_with_gepa/demo.py --offline
```

## GEPA Optimization: Two-Path Decision Matrix

| Optimization Path | Entry Point | Components Evolved | Required Model & Budget Guardrails |
| :--- | :--- | :--- | :--- |
| **CLI Prompt-Only** | `agents-cli eval optimize --config tests/eval/optimization_config.json` (wraps `adk optimize` -> `GEPARootAgentPromptOptimizer`) | `agent_prompt` (`root_agent.instruction`) only | Set `"optimizer_model": "gemini-3.8-flash"` explicitly and cap `max_metric_calls <= 20`. |
| **Python Skill + Prompt** | `GEPARootAgentOptimizer` (`google.adk.optimization.gepa_root_agent_optimizer`) | `agent_prompt` **and** `skill_instructions:<skill_name>` (e.g., `skill_instructions:thelook-kpi-analyst`) | Pass `GEPARootAgentOptimizerConfig(optimizer_model="gemini-3.8-flash", max_metric_calls=12, reflection_minibatch_size=2)`. |

## Key `agents-cli==1.15.0` Evaluation Commands

| Command | Purpose | Key `1.15.0` Options |
| :--- | :--- | :--- |
| `agents-cli eval metric list` | List all 17 built-in evaluation metric names | Pure local lookup; zero API calls |
| `agents-cli eval run` | Generate traces and grade in a single step | `--dataset`, `--config`, `--qps 5.0`, repeatable `--fail-under METRIC=SCORE` (exits `1` below threshold) |
| `agents-cli eval compare` | Diff baseline vs. candidate grade JSON files | Pure in-process comparison emitting dotted key diffs and signed deltas |
| `agents-cli eval dataset synthesize` | Synthesize multi-turn N+1 evaluation traces | `-n`, `--max-turns`, `--instruction` |
| `agents-cli eval analyze` | Identify failure loss clusters in grade JSON | `--eval-result`, `--metric [multi_turn_task_success\|multi_turn_tool_use_quality]`, `--top-k` |
| `agents-cli eval submit` / `results` | Run cloud-side E2E evaluation on Eval Service | `--resource-name`, `--dataset`, `--dest gs://...`, `--metrics`, `--run-id` |
| `agents-cli eval optimize` | Prompt-only GEPA loop over ADK Python agents | `--dataset`, `--target-metric`, `--config tests/eval/optimization_config.json` |

## Common Module 02 Pitfalls & Fixes

| Symptom | Root Cause | Resolution |
| :--- | :--- | :--- |
| Schema check rejects dataset | Root key uses legacy name or Shape B ends on an `agent` turn | Use top-level `eval_cases` and ensure Shape B `agent_data.turns` ends on `role: "user"` (N+1 rule). |
| `eval optimize` never updates `SKILL.md` | CLI path delegates to prompt-only `GEPARootAgentPromptOptimizer` | Use Python `GEPARootAgentOptimizer` when optimizing `SkillToolset` instructions. |
| Unexpected optimizer model default | Omitting `optimizer_model` falls back to SDK internal defaults | Always pass `optimizer_model="gemini-3.8-flash"` in Python configs and `optimization_config.json`. |

## Module 02 Completion Checklist

- [ ] `l02_1` verifies all 17 OOTB metric names via `agents-cli eval metric list`, executes Shape A cases dynamically with `metrics.py`, and rejects malformed schemas in Stage 5.
- [ ] `l02_2` diffs measured `0.75` vs. `1.00` scores (`+0.25` delta) using `agents-cli eval compare`, builds a valid N+1 trace, stages artifacts to GCS, and catches `-0.25` regressions.
- [ ] `l02_3` configures both GEPA optimizers explicitly with `optimizer_model="gemini-3.8-flash"`, verifies `skill_instructions:thelook-kpi-analyst` vs. prompt-only key sets, and blocks runaway `max_metric_calls` budgets.

## Next Module

Proceed to [Module 03: Production Infrastructure, Terraform & Keyless WIF CI/CD](../m03_production_infrastructure/README.md) to promote the verified prototype with `agents-cli scaffold enhance`, container hygiene checks, and keyless GitHub Actions OIDC federation.

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
