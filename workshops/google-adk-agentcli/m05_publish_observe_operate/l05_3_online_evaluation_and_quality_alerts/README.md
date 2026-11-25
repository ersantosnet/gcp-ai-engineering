# Lesson 5.3 — Online Evaluation and Quality Alerts

**Estimated Time:** 35 minutes | **Level:** Production / Advanced Ops | **Measured Live Cost:** 0.00 USD (offline / dry-run alert policy & local snapshot analysis) | **GCP Services:** Vertex AI Online Evaluation (`OnlineEvaluatorService`), Cloud Monitoring Alerts, Gen AI Evaluation Analytics

## Why This Matters

Offline regression datasets (Module 02) catch breaking changes before deployment, but production traffic drifts over time as user prompts, seasonal catalog items, and upstream schemas shift. **Online Evaluation** (`OnlineEvaluatorService`) samples live agent traces every ~10 minutes, grades them asynchronously with OOTB metrics, publishes scores to Cloud Monitoring (`aiplatform.googleapis.com/online_evaluator/scores`), and feeds failure clusters back into `agents-cli eval analyze` and GEPA optimization.

## Learning Objectives

By completing this lesson, you will be able to:

1. Configure bounded `OnlineEvaluatorService` sampling (`5%` default) to reduce production AutoRater spend by `95%` while catching systematic quality regressions.
2. Construct a Cloud Monitoring alert policy on `aiplatform.googleapis.com/online_evaluator/scores` with a minimum `600s` alignment window to eliminate transient alert fatigue.
3. Cluster low-scoring turns into actionable root causes using `cluster_eval_failures()` and `agents-cli eval analyze --metric [multi_turn_task_success|multi_turn_tool_use_quality]`.
4. Close the Quality Flywheel in CI with `agents-cli 1.15.0 eval run --qps 10.0 --fail-under MULTI_TURN_TASK_SUCCESS=0.85`.

## Intuition First

Grading 100% of production turns doubles or triples LLM token spend, whereas grading a `5%` random sample over a 10-minute rolling window detects real regressions rapidly at a fraction of the cost.

```python
# Online AutoRater sampling economics (100,000 weekly turns at 5% sample rate)
weekly_turns = 100_000
sampled_turns = int(weekly_turns * 0.05)  # 5,000 graded turns (95% cost reduction)
```

## Architecture

```mermaid
flowchart LR
    Live["Deployed TheLook Analyst<br/>Traces + agent_events"]
    Online["OnlineEvaluatorService<br/>10-min loop | 5% sampling"]
    Mon["Cloud Monitoring Alert<br/>aiplatform.googleapis.com/online_evaluator/scores<br/>duration >= 600s | threshold < 0.85"]
    Analyze["agents-cli eval analyze<br/>GenerateLossClusters<br/>(multi_turn_task_success / tool_use)"]
    CI["agents-cli 1.15.0 eval run<br/>--qps & --fail-under METRIC=SCORE"]

    Live --> Online --> Mon
    Online --> Analyze --> CI
```

## What Changed

Lesson 5.3 extends Lesson 5.2's passive telemetry (`agent_events` and Cloud Trace) into active quality governance:

- **Automated drift detection:** Scores live sampled invocations against verified OOTB metrics (`MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`, `GROUNDING`, `SAFETY`).
- **Alert fatigue prevention:** `build_quality_alert_policy()` enforces `alignment_seconds >= 600` and `min_sample_rate <= 0.5` before exporting alert JSON.
- **`agents-cli 1.15.0` CI regression gates:** Pairs `agents-cli eval analyze` loss clusters with repeatable `--fail-under METRIC=SCORE` and `--qps` rate controls on `agents-cli eval run`.

## Code Walkthrough

### 1. Cloud Monitoring Quality Alert Policy Builder (`solution.py`)

```python
def build_quality_alert_policy(
    project_id: str,
    metric_name: str,
    threshold: float,
    *,
    alignment_seconds: int = 600,
    min_sample_rate: float = 0.05,
) -> dict[str, Any]:
    ...
```

### 2. Root-Cause Failure Clustering (`solution.py`)

```python
def cluster_eval_failures(
    records: list[dict[str, Any]],
    *,
    threshold: float = 0.85,
    top_k: int = 3,
) -> list[dict[str, Any]]:
    ...
```

### 3. `agents-cli 1.15.0` Loss-Cluster & CI Gate Commands

```bash
# Cluster failing turns from a grade results JSON snapshot
agents-cli eval analyze \
  --eval-result artifacts/grade_results/latest.json \
  --metric multi_turn_task_success \
  --top-k 5 \
  --output-format json

# Enforce minimum quality score in CI (exits 1 when score drops below 0.85)
agents-cli eval run \
  --dataset tests/eval/datasets/thelook_eval_dataset.json \
  --qps 10.0 \
  --fail-under MULTI_TURN_TASK_SUCCESS=0.85 \
  --fail-under MULTI_TURN_TOOL_USE_QUALITY=0.85
```

## Run It

### Offline Mode (Zero Cloud Calls)

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_3_online_evaluation_and_quality_alerts/demo.py --offline
```

### Live Validation (Schema Check Without Unbounded Loops)

```bash
GOOGLE_CLOUD_PROJECT=my-real-project GOOGLE_CLOUD_REGION=us-central1 \
  uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_3_online_evaluation_and_quality_alerts/demo.py
```

## Break-It

Stage 5 (`run_break_it`) attempts two classic monitoring misconfigurations:
1. Setting `min_sample_rate=1.0` (grading every turn, causing AutoRater billing spikes).
2. Setting `alignment_seconds=0` (a zero-second alert window that pages on-call engineers on any single transient error).

Both calls raise `ValueError` inside `build_quality_alert_policy()` before any Cloud Monitoring policy is applied.

## Cost and Cleanup

- **Bounded AutoRater Spend:** Keeping `min_sample_rate=0.05` and grading with `gemini-3.5-flash-lite` keeps ongoing online evaluation costs predictable.
- **No Unbounded Background Monitors:** This lesson validates alert JSON and clusters local snapshots without leaving a paid background monitor active.
- **Verify Clean State:**

```bash
python3 workshops/google-adk-agentcli/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_quality_alert_policy(...)` and `cluster_eval_failures(...)` with full OOTB metric validation, sampling caps, and minimum 600-second alert windows.

### Solution & Verification

```bash
uv run --directory workshops/google-adk-agentcli python m05_publish_observe_operate/l05_3_online_evaluation_and_quality_alerts/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson 5.2 — Observability, Cloud Trace, and BigQuery Agent Analytics](../l05_2_observability_trace_and_bigquery_analytics/README.md).
- **Next Lesson:** [Lesson 5.4 — FinOps Billing Exports and Teardown](../l05_4_finops_and_teardown/README.md).

## Official Documentation

- [Evaluate Agents Online (Agent Platform)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-online)
- [Configure Quality Alerts for Online Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/quality-alerts)
- [Agent Evaluation Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation)
- [ADK Evaluation Criteria Reference](https://adk.dev/evaluate/criteria/)

## Go Deeper

- [Error Analysis and Loss Clusters (Notebook)](../../../../learning/14-evaluation-and-llm-as-judge/06_error_analysis_and_loss_clusters.ipynb)
- [Lecture 05 — Publish, Observability, Online Eval, and FinOps](../../lectures/05_publish_observability_online_eval_and_finops.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
