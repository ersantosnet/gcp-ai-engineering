# Lesson l02_1: Evaluation Datasets, 17 Built-In Metrics & Custom Rubrics

> **Estimated time:** 40–50 minutes | **Level:** Intermediate–Advanced | **Measured cost:** \$0.00 offline, < \$0.05 live (3 Shape A turns + grading) | **Google Cloud services:** Vertex AI Gemini, Gen AI Evaluation Service, BigQuery

## Why This Matters

Shipping agent changes without automated evaluation turns every prompt edit into guesswork. `agents-cli==1.15.0` standardizes evaluation around a strict JSON dataset contract (`eval_cases`) and **17 built-in evaluation metrics** exposed by `agents-cli eval metric list`, backed by custom Python rubrics in `tests/eval/metrics.py` and per-metric CI thresholds (`--fail-under METRIC=SCORE`).

In this lesson, you validate `reference_app/tests/eval/datasets/thelook_eval_dataset.json`, confirm all 17 built-in metric names directly against the installed `agents-cli==1.15.0` binary, and score real Shape A runs dynamically through `metrics.py` without ever hardcoding pass percentages.

## Learning Objectives

After completing this lesson, you will be able to:

1. Structure canonical `eval_cases` datasets using **Shape A** (`prompt` + `reference.response`) for single-turn checks and **Shape B** (`agent_data.turns` ending on a `user` turn, the N+1 rule) for multi-turn follow-ups.
2. Author paired `eval_config.json` and `eval_config.yaml` files referencing only the exact 17 built-in `agents-cli==1.15.0` metric names or explicitly declared `custom_metrics`.
3. Implement deterministic and model-assisted custom metrics in `tests/eval/metrics.py` using `GEMINI_MODEL` (`gemini-3.8-flash`).
4. Measure actual case pass rates across `reference_app/` runs and reject malformed legacy schemas before they enter CI.

## Intuition First

A small, balanced benchmark catches regressions cheaply. If your 4-case TheLook suite scores `1.0` on three cases and `0.0` on the supervisor-approval case, the unweighted mean drops immediately below a `0.80` gate:

```python
scores = [1.0, 1.0, 0.0, 1.0]
mean_score = sum(scores) / len(scores)   # 0.75
gate_pass = mean_score >= 0.80           # False -> blocks release
```

Because `thelook_kpi_accuracy` checks exact policy tokens (`NEEDS_SUPERVISOR_APPROVAL`, `INELIGIBLE_WINDOW_EXPIRED`, `ELIGIBLE`) alongside category names (`Outerwear & Coats`, `Jeans`, `Sweaters`), missing a single high-value approval policy fails the gate deterministically. See [Eval-Driven Development](../../../../learning/14-evaluation-and-llm-as-judge/01_eval_driven_development.ipynb) and [Metrics Zoo](../../../../learning/14-evaluation-and-llm-as-judge/02_metrics_zoo.ipynb) for deeper evaluation theory.

## Architecture

```mermaid
flowchart LR
    DS["thelook_eval_dataset.json (4 Shape A)<br/>+ thelook_multiturn_dataset.json (2 Shape B)"] --> RUN["InMemoryRunner / agents-cli eval run<br/>reference_app/app"]
    CFG["eval_config.{json,yaml} & eval_multiturn_config.yaml<br/>17 OOTB Metrics + custom_metrics"] --> GRADE["agents-cli eval grade + metrics.py<br/>thelook_kpi_accuracy"]
    RUN --> GRADE
    GRADE --> SCORE["Measured Mean Score<br/>--fail-under METRIC=SCORE"]
```

## What Changed

Entering Module 02, `reference_app/` activates its canonical evaluation suite under `tests/eval/`:

```diff
--- m01_inner_loop_app
+++ workshops/google-adk-agentcli/reference_app/tests/eval
@@ -0,0 +1,7 @@
+datasets/thelook_eval_dataset.json       # 4 Shape A Content eval_cases (+ context)
+datasets/basic-dataset.json              # 3 disjoint Shape A validation cases
+datasets/thelook_multiturn_dataset.json  # 2 Shape B ConversationTurn N+1 eval_cases
+eval_config.json                         # single-turn metrics_to_run + custom_metrics
+eval_config.yaml                         # YAML twin for agents-cli eval run --config
+eval_multiturn_config.yaml               # MULTI_TURN_* config for multi-turn traces
+metrics.py                               # thelook_kpi_accuracy (gemini-3.8-flash)
```

## Code Walkthrough

`reference_app/tests/eval/metrics.py` computes actual token/policy match scores from each instance's `response` and `reference` fields:

```python
def evaluate(instance: dict[str, Any]) -> dict[str, Any]:
    ...
```

`demo.py` validates both `eval_cases` (enforcing the N+1 trailing-user rule on Shape B) and `metrics_to_run` against the 17 built-in metrics returned by `agents-cli eval metric list`:

```python
def validate_eval_dataset(dataset: dict[str, Any]) -> list[str]:
    ...

def validate_eval_config(config: dict[str, Any], ootb_metrics: set[str] | frozenset[str]) -> list[str]:
    ...
```

And `reference_app/tests/eval/eval_config.yaml` pairs built-in metrics with the custom rubric:

```yaml
metrics_to_run:
  - FINAL_RESPONSE_QUALITY
  - TOOL_USE_QUALITY
  - GROUNDING
  - MULTI_TURN_TASK_SUCCESS
  - thelook_kpi_accuracy
```

## Run It

```bash
# Live default (runs Shape A cases against Vertex AI + BigQuery and checks agents-cli eval metric list)
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_1_eval_datasets_and_metrics/demo.py

# Deterministic offline CI run (ScriptedLlm + FakeBigQueryClient + real metrics.py scoring)
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_1_eval_datasets_and_metrics/demo.py --offline

# Inspect all 17 built-in evaluation metrics directly with agents-cli 1.15.0
uv run --directory workshops/google-adk-agentcli agents-cli eval metric list

# Launch local playground on 127.0.0.1:8080 to manually inspect edge cases
cd workshops/google-adk-agentcli/reference_app && uv run --directory .. agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents

# Verify reference solution offline
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_1_eval_datasets_and_metrics/solution.py --offline
```

## Break-It

Stage 5 (`run_break_it`) passes a legacy-shaped dataset using root key `"cases"` instead of `"eval_cases"` and a config referencing `"unknown_legacy_metric"`, verifying that both validators fail with clear schema diagnostics:

```text
=== Stage 5 — Break-It (l02_1_eval_datasets_and_metrics) ===
[offline] Break-It verified: rejected legacy dataset (Dataset must define a non-empty 'eval_cases' list.) and unknown metric (Metric 'unknown_legacy_metric' is neither one of the 17 OOTB metrics nor declared in custom_metrics.).
```

## Cost and Cleanup

- **Run cost:** \$0.00 offline; live execution evaluates 3 Shape A turns guarded by `RunConfig(max_llm_calls=12)` and BigQuery `maximum_bytes_billed=50_000_000` (< \$0.05). Use `--qps` on `agents-cli eval run` to stay comfortably within project quota.
- **Workspace cleanup:** `demo.py` cleans up its temporary `reference_app/` clone in `finally:`.
- **Cloud cleanup:** Confirm zero lingering ledger resources:

```bash
uv run --directory workshops/google-adk-agentcli python infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement:

1. `validate_eval_dataset(dataset: dict[str, Any]) -> list[str]` — require non-empty `eval_cases` and validate each case with `EvalCase` + `split_case_history` (Shape A `Content` `prompt` or Shape B `agent_data.turns` ending on `author == "user"`).
2. `validate_eval_config(config: dict[str, Any], ootb_metrics: set[str]) -> list[str]` — ensure every entry in `metrics_to_run` belongs to `ootb_metrics` or `custom_metrics`.
3. `list_shape_counts(dataset: dict[str, Any]) -> dict[str, int]` — return `{"shape_a": ..., "shape_b": ...}`.

Verify with:

```bash
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_1_eval_datasets_and_metrics/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l01_3: Local Development Inner Loop](../../m01_spec_driven_scaffolding/l01_3_development_inner_loop/README.md) and [Module 02 Overview](../README.md)
- **Next lesson:** [Lesson l02_2: Eval Run, Compare, Synthesize & Submit](../l02_2_eval_compare_and_synthesize/README.md)
- **Companion hubs:** [Lecture 02](../../lectures/02_quality_flywheel_eval_and_gepa_optimization.md) · [Architecture 02](../../architectures/02_quality_flywheel_and_gepa_topology.md) · [Cheatsheet 02](../../cheatsheets/02_eval_datasets_metrics_and_gepa.md)

## Official Documentation

- [ADK Evaluation Overview](https://adk.dev/evaluate/)
- [ADK Evaluation Criteria](https://adk.dev/evaluate/criteria/)
- [ADK Custom Evaluation Metrics](https://adk.dev/evaluate/custom_metrics/)
- [Agent Evaluation on Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation)
- [Offline Evaluation on Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-offline)

## Go Deeper

- [Eval-Driven Development](../../../../learning/14-evaluation-and-llm-as-judge/01_eval_driven_development.ipynb)
- [Metrics Zoo](../../../../learning/14-evaluation-and-llm-as-judge/02_metrics_zoo.ipynb)
- [Agent and Trajectory Evals](../../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb)
- **See Also:** [ADK Model Routing Demo](../../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
