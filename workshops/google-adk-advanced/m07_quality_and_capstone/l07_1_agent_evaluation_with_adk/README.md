# Lesson l07_1: Multi-Run Agent Evaluation with ADK 2.15 `AgentEvaluator`

> **Estimated time:** 45 min | **Level:** Advanced (L400) | **Measured cost:** \$0.00 (offline) / \$0.02–\$0.05 (live multi-run + rubric judge) | **Google Cloud services:** Vertex AI Gemini, Gen AI Evaluation

## Why This Matters

Hand-rolled list comparisons over a single prompt hide flaky tool selection, argument drift, and rubric quality regressions. ADK `2.15.0`'s public **`AgentEvaluator.evaluate_eval_set()`** runs every test case in an `EvalSet` across multiple independent runs (`num_runs=2`), grades both deterministic tool trajectories (`tool_trajectory_avg_score`, `response_match_score`) and live LLM-as-a-judge rubrics (`rubric_based_final_response_quality_v1`, `rubric_based_tool_use_quality_v1`), and raises `AssertionError` automatically in CI whenever quality drops below threshold—with zero private facade imports.

## Learning Objectives

1. Author a valid ADK `2.15.0` `EvalSet` (`thelook_eval.evalset.json`) paired with deterministic CI criteria (`eval_config.json`) and live rubric criteria (`eval_config_rubrics.json`).
2. Explicitly pin `JudgeModelOptions(judge_model="gemini-3.8-flash")` on every `RubricsBasedCriterion` so rubric evaluation runs on GA Gemini 3.8 rather than retired defaults.
3. Wrap `root_agent` in `App(name="l07_1_agent_evaluation_with_adk", root_agent=target)` and execute real `await AgentEvaluator.evaluate_eval_set(agent_module=eval_app, eval_set=eval_set, eval_config=eval_config, num_runs=2)` deterministically offline and live.
4. Prove in Stage 5 Break-It that `AgentEvaluator` catches tool-trajectory regressions (`AssertionError`) rather than silently succeeding.

## 🧠 Intuition First

### Two-Tier Evaluation: Fast Deterministic CI + Live Rubric Judge

- **What it does:** `eval_config.json` evaluates exact tool trajectories (`tool_trajectory_avg_score >= 1.0`) and response similarity (`response_match_score >= 0.75`) with zero judge-model cost in CI, while `eval_config_rubrics.json` adds `RubricsBasedCriterion` policies evaluated by `gemini-3.8-flash` for nuanced pre-release quality checks.
- **Why you care:** Deterministic trajectory checks catch broken tool wiring in milliseconds on every pull request; multi-run (`num_runs >= 2`) rubric evaluation catches non-deterministic reasoning regressions before deployment.
- **Knob to turn:** Set `parallelism=1` for deterministic scripted replays, increase `num_runs=3`–`5` in nightly live runs to measure pass-rate variance, and always override `judge_model="gemini-3.8-flash"`.
- **Python intuition:**

```python
# illustrative
eval_app = App(name="l07_1_agent_evaluation_with_adk", root_agent=target)
await AgentEvaluator.evaluate_eval_set(
    agent_module=eval_app,
    eval_set=eval_set,
    eval_config=eval_cfg,
    num_runs=2,
    print_detailed_results=True,
)
```

- **Worked example:** Our TheLook evaluation set tests two core capabilities across `num_runs=2`:

| `eval_id` | Expected Tool Trajectory | CI Metric Thresholds (`eval_config.json`) | Live Judge Rubrics (`eval_config_rubrics.json`) |
| :--- | :--- | :--- | :--- |
| `case_kpi_outerwear` | `get_thelook_category_kpis(category="Outerwear & Coats")` | Trajectory `1.0`, Response `>= 0.75` | `thelook_numeric_accuracy`, `correct_tool_selection` (`>= 0.8`) |
| `case_return_approval` | `check_return_threshold(amount_usd=650.0)` | Trajectory `1.0`, Response `>= 0.75` | `thelook_policy_citation`, `correct_tool_selection` (`>= 0.8`) |

- **Go deeper:** Explore rubric design, LLM-as-a-judge bias controls, and CI regression suites in [Evaluation and LLM-as-a-Judge Track](../../../../learning/14-evaluation-and-llm-as-judge/README.md) and [Agent and Trajectory Evals](../../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb).

## Architecture

```mermaid
flowchart LR
    Set["thelook_eval.evalset.json<br/>2 TheLook EvalCases"] --> Eval["ADK 2.15 AgentEvaluator<br/>evaluate_eval_set(num_runs=2)"]
    Cfg["eval_config.json<br/>+ eval_config_rubrics.json"] --> Eval
    Agent["thelook_eval_target_agent<br/>Gemini 3.8 Flash (global)"] --> Eval
    Eval -->|"All Scores >= Threshold"| Pass["CI PASS"]
    Eval -->|"Regression Detected"| Fail["AssertionError (CI FAIL)"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc/agent.py
+++ m07_quality_and_capstone/l07_1_agent_evaluation_with_adk/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l06_3: Ambient event-driven TheLook triage agent with idempotent trigger_delivery audit."""
+"""Lesson l07_1: TheLook agent under evaluation via ADK 2.15 AgentEvaluator."""
 
 from __future__ import annotations
@@ -7,51 +7,41 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.cli.trigger_routes import TRIGGER_DELIVERY_STATE_KEY
-from google.adk.tools.tool_context import ToolContext
+from google.adk.models import Gemini
 
-MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
+DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
+MODEL_LOCATION = os.getenv("GEMINI_MODEL_LOCATION", "").strip() or "global"
+
+THELOOK_KPIS: dict[str, dict[str, Any]] = {
+    "outerwear & coats": {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0},
+    "jeans": {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5},
+    "sweaters": {"category": "Sweaters", "orders": 980, "revenue_usd": 94120.25},
+}
 
 
-def record_thelook_event_audit(
-    event_type: str,
-    resource_uri: str,
-    summary: str,
-    tool_context: ToolContext,
-) -> dict[str, Any]:
-    """Record an idempotent audit entry keyed by ADK's `session.state['trigger_delivery']` metadata."""
-    delivery = dict(tool_context.state.get(TRIGGER_DELIVERY_STATE_KEY) or {})
-    source = str(delivery.get("source") or "direct")
-    delivery_id = str(delivery.get("id") or "local-0")
-    scope = str(delivery.get("subscription") or delivery.get("event_source") or "default")
-    idempotency_key = f"{source}:{scope}:{delivery_id}"
+def get_thelook_category_kpis(category: str) -> dict[str, Any]:
+    """Return deterministic TheLook revenue and order KPIs for a product category."""
+    key = category.strip().lower()
+    return dict(THELOOK_KPIS.get(key, THELOOK_KPIS["outerwear & coats"]))
 
-    audit_log = dict(tool_context.state.get("ambient_audit") or {})
-    duplicate = idempotency_key in audit_log
-    if not duplicate:
-        audit_log[idempotency_key] = {
-            "event_type": event_type,
-            "resource_uri": resource_uri,
-            "summary": summary,
-            "source": source,
-            "delivery_id": delivery_id,
-        }
-        tool_context.state["ambient_audit"] = audit_log
+
+def check_return_threshold(amount_usd: float) -> dict[str, Any]:
+    """Check whether a TheLook refund amount requires supervisor confirmation (>= $500)."""
+    requires_supervisor = float(amount_usd) >= 500.0
     return {
-        "idempotency_key": idempotency_key,
-        "duplicate": duplicate,
-        "recorded_count": len(audit_log),
-        "source": source,
+        "amount_usd": float(amount_usd),
+        "threshold_usd": 500.0,
+        "requires_supervisor_approval": requires_supervisor,
+        "policy_id": "TL-RET-2026",
     }
 
 
 root_agent = LlmAgent(
-    name="thelook_ambient_triage_agent",
-    model=MODEL_ID,
-    description="TheLook unattended ambient agent triaging Pub/Sub and Eventarc push triggers idempotently.",
+    name="thelook_eval_target_agent",
+    model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
+    description="TheLook KPI and return-policy agent evaluated via ADK 2.15 AgentEvaluator.",
     instruction=(
-        "ROLE:THELOOK_AMBIENT_TRIAGE Process incoming JSON Pub/Sub or Eventarc push notifications "
-        "about TheLook inventory spikes or GCS batch arrivals. Always call record_thelook_event_audit "
-        "to record an idempotent audit entry keyed by trigger_delivery metadata."
+        "ROLE:THELOOK_EVAL_TARGET Call get_thelook_category_kpis for revenue/order questions and "
+        "check_return_threshold for refund approval questions. Answer clearly with exact numbers and policy IDs."
     ),
-    tools=[record_thelook_event_audit],
+    tools=[get_thelook_category_kpis, check_return_threshold],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` wraps `Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION})` so the evaluated agent targets `global` cleanly regardless of regional GCP settings:

```python
from google.adk.agents import LlmAgent
from google.adk.models import Gemini

root_agent = LlmAgent(
    name="thelook_eval_target_agent",
    model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
    tools=[get_thelook_category_kpis, check_return_threshold],
)
```

`demo.py` validates both `eval_config.json` and `eval_config_rubrics.json`, executes real `AgentEvaluator.evaluate_eval_set(..., num_runs=2)`, and runs an intentional regression in Stage 5 Break-It:

```python
from google.adk.evaluation.agent_evaluator import AgentEvaluator
from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_metrics import JudgeModelOptions, PrebuiltMetrics, RubricsBasedCriterion
from google.adk.evaluation.eval_set import EvalSet
```

### Guarding Against Retired Default Judge Models

When constructing `RubricsBasedCriterion` (either in JSON via `eval_config_rubrics.json` or programmatically in `solution.py`), always pin `judge_model_options=JudgeModelOptions(judge_model="gemini-3.8-flash")`. Leaving `judge_model_options` unset causes older library defaults to request retired model identifiers at runtime, breaking CI pipelines.

| Config File | Mode | Metrics Evaluated | Judge Model |
| :--- | :--- | :--- | :--- |
| `eval_config.json` | Offline & Live CI | `tool_trajectory_avg_score` (`1.0`), `response_match_score` (`0.75`) | None (deterministic) |
| `eval_config_rubrics.json` | Live Pre-Release | `rubric_based_final_response_quality_v1` (`0.8`), `rubric_based_tool_use_quality_v1` (`0.8`) | `gemini-3.8-flash` |

## Run It

### Deterministic Offline Mode (`AgentEvaluator.evaluate_eval_set` x 2 Runs)

```bash
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_1_agent_evaluation_with_adk/demo.py --offline
```

### Live Google Cloud Mode (`gemini-3.8-flash` on `global`)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_1_agent_evaluation_with_adk/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) builds a single-case `EvalSet` expecting an uncalled tool `wrong_tool_name`, runs `AgentEvaluator.evaluate_eval_set(..., num_runs=1)`, and catches `AssertionError`—proving the evaluator actively blocks broken tool trajectories in CI.

## Cost and Cleanup

- **Offline cost:** `\$0.00`.
- **Live cost:** `2` cases x `2` runs x `2` LLM turns = `8` Flash calls (`< \$0.02`), plus rubric judge calls if running `eval_config_rubrics.json` (`< \$0.03`).
- **Cleanup:** Zero cloud resources are provisioned by this lesson.

## Exercise

Open `exercise.py` and implement `build_rubric_eval_config(trajectory_threshold=1.0, rubric_threshold=0.8)` returning a validated `EvalConfig` with `RubricsBasedCriterion` pinned to `JudgeModelOptions(judge_model="gemini-3.8-flash")` and zero legacy metric keys.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_1_agent_evaluation_with_adk/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Module 07 Overview](../README.md) and [Lesson l06_3 — Ambient Agents with Pub/Sub and Eventarc](../../m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc/README.md).
- **Next:** [Lesson l07_2 — Capstone Stage 3: TheLook Governed Data Agent](../l07_2_capstone_governed_data_agent/README.md) and [Governance Studio](../../studio/README.md).

## Official Documentation

- [ADK Agent Evaluation Guide](https://adk.dev/evaluate/)

## Go Deeper

- [Evaluation and LLM-as-a-Judge Track](../../../../learning/14-evaluation-and-llm-as-judge/README.md)
- [Regression Evals in CI](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
