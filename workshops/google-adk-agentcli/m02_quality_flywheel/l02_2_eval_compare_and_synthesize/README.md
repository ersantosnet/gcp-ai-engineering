# Lesson l02_2: Eval Run, Compare, Synthesize & Cloud Submit

> **Estimated time:** 40–50 minutes | **Level:** Intermediate–Advanced | **Measured cost:** \$0.00 offline, < \$0.08 live (eval run + GCS staging) | **Google Cloud services:** Gen AI Evaluation Service, Cloud Storage, Agent Runtime

## Why This Matters

A single evaluation snapshot tells you where your agent stands today, not whether a pull request made it better or worse. `agents-cli==1.15.0` completes the CI quality gate loop with five composable commands:

- `agents-cli eval run --qps 5.0 --fail-under FINAL_RESPONSE_QUALITY=0.80` (chains generation + grading and exits `1` on threshold failure).
- `agents-cli eval compare BASELINE CANDIDATE` (pure in-process JSON diff emitting exact numeric deltas).
- `agents-cli eval dataset synthesize` (generates multi-turn N+1 traces).
- `agents-cli eval analyze --eval-result ... --metric multi_turn_task_success` (clusters failure modes).
- `agents-cli eval submit --resource-name ... --dataset ... --dest gs://...` and `agents-cli eval results --run-id ...` (cloud-side E2E evaluation on the Eval Service).

## Learning Objectives

After completing this lesson, you will be able to:

1. Gate pull requests using `agents-cli==1.15.0` `eval run --qps ... --fail-under METRIC=SCORE`.
2. Diff baseline vs. candidate evaluation JSON reports via `agents-cli eval compare` and compute programmatic promotion vs. `REGRESSION_DETECTED` verdicts.
3. Construct Shape B N+1 multi-turn evaluation traces ending on a user prompt turn.
4. Stage evaluation artifacts to Cloud Storage (`gs://<bucket>/evals/`) and construct valid `agents-cli eval submit` commands for cloud-side grading.

## Intuition First

Comparing candidate vs. baseline scores across four TheLook cases isolates the exact impact of fixing a missing policy rule:

```python
baseline = [1.0, 1.0, 0.0, 1.0]    # Missed 500 USD supervisor check -> 0.75
candidate = [1.0, 1.0, 1.0, 1.0]   # Enforces NEEDS_SUPERVISOR_APPROVAL -> 1.00
delta = (sum(candidate) - sum(baseline)) / len(baseline)  # +0.25
```

Because `agents-cli eval compare` runs strictly in-process with zero API calls, CI pipelines can fail fast on any negative delta before provisioning staging infrastructure. See [Regression Evals in CI](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) and [Error Analysis and Loss Clusters](../../../../learning/14-evaluation-and-llm-as-judge/06_error_analysis_and_loss_clusters.ipynb).

## Architecture

```mermaid
flowchart LR
    BASE["baseline_grade.json<br/>measured 0.75"] --> CMP["agents-cli eval compare<br/>in-process JSON diff (+0.25)"]
    CAND["candidate_grade.json<br/>measured 1.00"] --> CMP
    CMP --> GATE{"Delta >= -max_regression?"}
    GATE --> |"Yes"| GCS["GCS Staging Bucket<br/>gs://bucket/evals/"]
    GATE --> |"No"| BLOCK["REGRESSION_DETECTED<br/>Exit 1 in CI"]
    GCS --> SUB["agents-cli eval submit<br/>Cloud Eval Service"]
```

## What Changed

From `l02_1` (single benchmark run) to `l02_2` (automated CI comparison & cloud submission), `reference_app/.github/workflows/staging.yaml` integrates `agents-cli==1.15.0`'s `--qps` and repeatable `--fail-under` thresholds:

```diff
--- l02_1_single_eval_snapshot
+++ workshops/google-adk-agentcli/reference_app/.github/workflows/staging.yaml
@@ -1,2 +1,7 @@
-agents-cli eval grade --config tests/eval/eval_config.yaml
+agents-cli eval run \
+  --dataset tests/eval/datasets/thelook_eval_dataset.json \
+  --config tests/eval/eval_config.yaml \
+  --qps 5.0 \
+  --fail-under FINAL_RESPONSE_QUALITY=0.80 \
+  --fail-under TOOL_USE_QUALITY=0.80
```

## Code Walkthrough

`demo.py` scores real baseline and candidate responses dynamically through `reference_app/tests/eval/metrics.py` (`_score_trace_set`), writes JSON grade files inside the temp workspace, invokes `agents-cli eval compare`, and checks `compute_eval_delta`:

```python
def compute_eval_delta(
    baseline: dict[str, float],
    candidate: dict[str, float],
    max_regression: float = 0.0,
) -> dict[str, Any]:
    ...

def build_n_plus_1_case(
    case_id: str,
    user_turn_1: str,
    agent_turn_1: str,
    user_followup: str,
) -> dict[str, Any]:
    ...
```

And `build_eval_submit_command` constructs the cloud-side Eval Service invocation while validating `gs://` destination staging:

```python
def build_eval_submit_command(
    resource_name: str,
    dataset_path: str,
    dest_gcs_uri: str,
    metrics: list[str],
) -> list[str]:
    ...
```

## Run It

```bash
# Live default (computes deltas, runs agents-cli eval compare, validates submit command)
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_2_eval_compare_and_synthesize/demo.py

# Deterministic offline CI run (scores dynamically + stages trace to FakeGcsClient)
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_2_eval_compare_and_synthesize/demo.py --offline

# Local interactive playground on 127.0.0.1:8080
cd workshops/google-adk-agentcli/reference_app && uv run --directory .. agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents

# Verify reference solution offline
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_2_eval_compare_and_synthesize/solution.py --offline
```

## Break-It

Stage 5 (`run_break_it`) feeds a regressed candidate (`1.00 -> 0.75` on `thelook_kpi_accuracy`, `0.92 -> 0.90` on `FINAL_RESPONSE_QUALITY`) into `compute_eval_delta(..., max_regression=0.0)` and asserts that the CI gate blocks release:

```text
=== Stage 5 — Break-It (l02_2_eval_compare_and_synthesize) ===
[offline] Break-It verified: CI quality gate returned REGRESSION_DETECTED on regressions=['FINAL_RESPONSE_QUALITY (-0.0200)', 'thelook_kpi_accuracy (-0.2500)'].
```

## Cost and Cleanup

- **Run cost:** \$0.00 offline (`agents-cli eval compare` is 100% local in-process); live cloud runs via `eval submit` are bounded by `--qps` and `RunConfig(max_llm_calls=12)` (< \$0.08).
- **Workspace cleanup:** Temporary `artifacts/baseline_grade.json` and `artifacts/candidate_grade.json` live inside `tempfile.mkdtemp()` and are deleted in `finally:`.
- **Cloud cleanup:** Staged GCS buckets carry a 7-day lifecycle rule in Terraform; confirm zero active ledger entries:

```bash
uv run --directory workshops/google-adk-agentcli python infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement:

1. `compute_eval_delta(baseline, candidate, max_regression=0.0) -> dict[str, Any]` — compute per-metric diffs and return `REGRESSION_DETECTED` whenever a metric drops past `max_regression`.
2. `build_n_plus_1_case(case_id, user_turn_1, agent_turn_1, user_followup) -> dict[str, Any]` — build a valid `EvalCase` Shape B object (`ConversationTurn` + `AgentEvent`) ending on `author: "user"`.
3. `build_eval_submit_command(resource_name, dataset_path, dest_gcs_uri, metrics) -> list[str]` — require `gs://` destination URI and non-empty metric list.

Verify with:

```bash
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_2_eval_compare_and_synthesize/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l02_1: Evaluation Datasets, 17 Built-In Metrics & Custom Rubrics](../l02_1_eval_datasets_and_metrics/README.md)
- **Next lesson:** [Lesson l02_3: Prompt & Skill Optimization with GEPA](../l02_3_optimize_with_gepa/README.md)
- **Companion hubs:** [Lecture 02](../../lectures/02_quality_flywheel_eval_and_gepa_optimization.md) · [Architecture 02](../../architectures/02_quality_flywheel_and_gepa_topology.md) · [Cheatsheet 02](../../cheatsheets/02_eval_datasets_metrics_and_gepa.md)

## Official Documentation

- [ADK User Simulation & Synthetic Evals](https://adk.dev/evaluate/user-sim/)
- [Agent Evaluation on Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation)
- [Offline Evaluation on Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-offline)

## Go Deeper

- [Regression Evals in CI](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb)
- [Error Analysis and Loss Clusters](../../../../learning/14-evaluation-and-llm-as-judge/06_error_analysis_and_loss_clusters.ipynb)
- [Preference and Eval Datasets](../../../../learning/19-dataset-engineering-and-synthetic-data/05_preference_and_eval_datasets.ipynb)
- **See Also:** [ADK Model Routing Demo](../../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
