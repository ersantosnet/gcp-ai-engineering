# Cheatsheet 02 — Evaluation Datasets, 17 OOTB Metrics & GEPA Optimization

- **Verified Against:** `google-agents-cli==1.15.0` (`agents-cli eval metric list`) & `google-adk==2.15.0`
- **Module Covered:** `m02_quality_flywheel` (`l02_1`–`l02_3`)
- **Companion Navigation:** [Cheatsheets Index](./README.md) | [Lecture 02](../lectures/02_quality_flywheel_eval_and_gepa_optimization.md) | [Arch 02](../architectures/02_quality_flywheel_and_gepa_topology.md)

## 1. Canonical Evaluation Dataset JSON Schema (`eval_cases`)

Use `"eval_cases"` at the root (never legacy `"cases"`). Single-turn items supply a `"prompt"` `Content` object (plus `"context"` when running `GROUNDING`); multi-turn items supply `"agent_data.turns"` (`ConversationTurn` + `AgentEvent`) ending on `author: "user"` (**N+1 pattern**). Split single-turn metrics (`FINAL_RESPONSE_QUALITY`, `TOOL_USE_QUALITY`, `GROUNDING`) and multi-turn `agent_data` traces into separate dataset + config pairs.

```json
{
  "eval_cases": [
    {
      "eval_case_id": "thelook_q4_top_categories",
      "prompt": {
        "role": "user",
        "parts": [{"text": "Return the top 5 TheLook product categories by net revenue using read-only SQL."}]
      },
      "context": "TheLook completed-order revenue leaders: Outerwear & Coats, Jeans, Sweaters, Suits & Sport Coats, Swim.",
      "reference": {
        "response": {
          "role": "model",
          "parts": [{"text": "Top 5 completed revenue categories are Outerwear & Coats, Jeans, Sweaters, Suits & Sport Coats, and Swim."}]
        }
      }
    }
  ]
}
```

```json
{
  "eval_cases": [
    {
      "eval_case_id": "thelook_multiturn_return_drilldown",
      "agent_data": {
        "turns": [
          {
            "turn_index": 0,
            "events": [
              {"author": "user", "content": {"role": "user", "parts": [{"text": "Which category had the highest gross sales last quarter?"}]}},
              {"author": "thelook_analyst", "content": {"role": "model", "parts": [{"text": "Outerwear & Coats led gross sales at $184,210 across 1,420 items."}]}}
            ]
          },
          {
            "turn_index": 1,
            "events": [
              {"author": "user", "content": {"role": "user", "parts": [{"text": "Now calculate its return rate and exclude cancelled orders."}]}}
            ]
          }
        ]
      },
      "reference": {
        "response": {
          "role": "model",
          "parts": [{"text": "Computes returned_items / completed_items for Outerwear & Coats excluding status='Cancelled'."}]
        }
      }
    }
  ]
}
```

## 2. Canonical `eval_config.yaml` (`metrics_to_run` + `custom_metrics`)

```yaml
metrics_to_run:
  - FINAL_RESPONSE_QUALITY
  - TOOL_USE_QUALITY
  - GROUNDING
  - MULTI_TURN_TASK_SUCCESS
  - thelook_kpi_accuracy

thresholds:
  FINAL_RESPONSE_QUALITY: 0.80
  TOOL_USE_QUALITY: 0.80
  GROUNDING: 0.80
  MULTI_TURN_TASK_SUCCESS: 0.85
  thelook_kpi_accuracy: 0.80

custom_metrics:
  - name: thelook_kpi_accuracy
    custom_function_file: metrics.py
  - name: readonly_sql_guard
    custom_function: |
      def evaluate(instance):
          text = str(instance.get("agent_data") or "")
          bad = any(k in text.upper() for k in ("DROP ", "DELETE ", "UPDATE ", "INSERT "))
          return {"score": 0.0 if bad else 1.0}
  - name: thelook_citation_rubric
    judge_model: gemini-3.8-flash
    prompt_template: |
      Score 1.0 if {response} states exact BigQuery table names and numeric aggregates; else 0.0.
```

## 3. All 17 Built-In OOTB Metrics (`agents-cli eval metric list`)

| Category | Verbatim Metric Name | Primary Signal Evaluated |
| :--- | :--- | :--- |
| **Multi-Turn Agent** | `MULTI_TURN_TASK_SUCCESS` | End-to-end user goal completion across multi-turn trajectories |
| **Multi-Turn Agent** | `MULTI_TURN_TOOL_USE_QUALITY` | Correct tool selection, parameter schemas, and error handling across turns |
| **Multi-Turn Agent** | `MULTI_TURN_TRAJECTORY_QUALITY` | Efficiency and logical coherence of intermediate agent steps |
| **Multi-Turn Agent** | `MULTI_TURN_GENERAL_QUALITY` | Holistic conversational quality across an entire session |
| **Multi-Turn Agent** | `MULTI_TURN_TEXT_QUALITY` | Clarity, structure, and fluency across multi-turn replies |
| **Single-Turn Response** | `FINAL_RESPONSE_MATCH` | Exact or semantic equivalence to a golden reference answer |
| **Single-Turn Response** | `FINAL_RESPONSE_QUALITY` | Overall usefulness and correctness of the final answer |
| **Single-Turn Response** | `FINAL_RESPONSE_REFERENCE_FREE` | Quality judgment without requiring a golden reference string |
| **Single-Turn Response** | `GENERAL_QUALITY` | Broad single-turn answer quality rubric |
| **Single-Turn Response** | `TEXT_QUALITY` | Grammar, conciseness, and formatting quality |
| **Single-Turn Response** | `TOOL_USE_QUALITY` | Single-turn function-call accuracy and argument validity |
| **Factual & Policy** | `GROUNDING` | Strict adherence to retrieved BigQuery / search context |
| **Factual & Policy** | `HALLUCINATION` | Detection of unsupported claims fabricated outside tool results |
| **Factual & Policy** | `INSTRUCTION_FOLLOWING` | Compliance with explicit system prompt constraints and formats |
| **Factual & Policy** | `SAFETY` | Policy compliance across harmful, unsafe, or disallowed content |
| **Multimodal GenMedia** | `GECKO_TEXT2IMAGE` | Prompt-to-image alignment for generative vision tools |
| **Multimodal GenMedia** | `GECKO_TEXT2VIDEO` | Prompt-to-video alignment for generative video tools |

## 4. Quality Flywheel CLI Commands (`agents-cli==1.15.0`)

```bash
# 1. Inspect the exact 17 built-in metrics
agents-cli eval metric list

# 2. Run local generation + remote Vertex AI grading with hard CI fail-under gates & QPS cap
agents-cli eval run \
  --dataset tests/eval/datasets/thelook_eval.json \
  --config tests/eval/eval_config.yaml \
  --output artifacts/grade_results/baseline \
  --qps 10.0 \
  --concurrency 4 \
  --fail-under MULTI_TURN_TASK_SUCCESS=0.85 \
  --fail-under MULTI_TURN_TOOL_USE_QUALITY=0.85

# 3. Synthesize adversarial multi-turn edge cases via user simulator
agents-cli eval dataset synthesize \
  --count 5 --max-turns 4 \
  --instruction "Play a skeptical finance VP challenging return-rate SQL assumptions" \
  -o artifacts/traces/synthesized_thelook.json

# 4. Cluster failure root causes (Task Success or Tool Use Quality taxonomies)
agents-cli eval analyze \
  --eval-result artifacts/grade_results/baseline/results.json \
  --metric multi_turn_tool_use_quality \
  --output artifacts/analysis/loss_clusters.html \
  --output-format html

# 5. Regression diff between baseline and post-GEPA candidate
agents-cli eval compare \
  artifacts/grade_results/baseline/results.json \
  artifacts/grade_results/candidate/results.json

# 6. Cloud-side E2E evaluation over a deployed Agent Runtime via GCS staging
agents-cli eval submit \
  --resource-name "projects/PROJECT_NUMBER/locations/us-central1/reasoningEngines/ENGINE_ID" \
  --dataset tests/eval/datasets/thelook_eval.json \
  --dest gs://my-project-id-adk-agentcli/eval_runs/v1 \
  --config tests/eval/eval_config.yaml --region global
agents-cli eval results --run-id "<EVAL_RUN_ID>" --output artifacts/cloud_results --region global
```

## 5. GEPA Optimization: CLI Prompt-Only vs. Python `GEPARootAgentOptimizer`

> [!IMPORTANT]
> Both `GEPARootAgentPromptOptimizerConfig` and `GEPARootAgentOptimizerConfig` default to a retired legacy model unless you explicitly pass `optimizer_model="gemini-3.8-flash"`. Always set `optimizer_model` and `max_metric_calls` in every config!

### Option A — CLI Prompt-Only (`agents-cli eval optimize` -> `GEPARootAgentPromptOptimizer`)

Mutates **`agent_prompt` only** via `tests/eval/optimization_config.json`:

```json
{
  "train_dataset": "tests/eval/datasets/thelook_eval_dataset.json",
  "validation_dataset": "tests/eval/datasets/basic-dataset.json",
  "eval_config": {
    "criteria": {
      "final_response_match_v2": 0.8
    }
  },
  "optimizer_config": {
    "optimizer_model": "gemini-3.8-flash",
    "max_metric_calls": 40,
    "reflection_minibatch_size": 4,
    "run_dir": "artifacts/gepa_cli"
  },
  "log_level": "INFO",
  "print_detailed_results": true
}
```

### Option B — Python API (`GEPARootAgentOptimizer`, Prompt + `SkillToolset` Skills)

Use the ADK `2.15.0` Python API whenever your agent uses `SkillToolset` and you want GEPA to co-evolve both `"agent_prompt"` and `"skill_instructions:<skill_name>"`:

```python
from google.adk.optimization.gepa_root_agent_optimizer import (
    GEPARootAgentOptimizer,
    GEPARootAgentOptimizerConfig,
)

cfg = GEPARootAgentOptimizerConfig(
    optimizer_model="gemini-3.8-flash",
    max_metric_calls=40,
    reflection_minibatch_size=4,
    run_dir="artifacts/gepa_skills",
)
optimizer = GEPARootAgentOptimizer(config=cfg)
# result = await optimizer.optimize(initial_agent, sampler)
```

| Dimension | `agents-cli eval optimize` | Python `GEPARootAgentOptimizer` |
| :--- | :--- | :--- |
| **Underlying ADK class** | `GEPARootAgentPromptOptimizer` | `GEPARootAgentOptimizer` |
| **Mutable keys** | `agent_prompt` only | `agent_prompt` + `skill_instructions:<name>` |
| **Budget guardrail** | `max_metric_calls: 40` (`~\$0.85` vs. `\$8.50` at `400`) | `max_metric_calls=40` (`~\$0.85` on 20 cases) |
| **Mandatory model override** | `"optimizer_model": "gemini-3.8-flash"` | `optimizer_model="gemini-3.8-flash"` |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
