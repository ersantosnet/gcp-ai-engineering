# Architecture 02 — The Quality Flywheel, Systematic Evaluation & GEPA Optimization

- **Module Alignment:** `m02_quality_flywheel` (`l02_1_eval_datasets_and_metrics`, `l02_2_eval_compare_and_synthesize`, `l02_3_optimize_with_gepa`)
- **CLI & SDK Versions:** `google-agents-cli==1.15.0` + `google-adk==2.15.0`
- **Companion Navigation:** [Track Blueprint](./00_agentcli_track_blueprint.md) | [Lecture 02](../lectures/02_quality_flywheel_eval_and_gepa_optimization.md) | [Cheatsheet 02](../cheatsheets/02_eval_datasets_metrics_and_gepa.md) | [Slide Deck 01](../slides/01_scaffolding_skills_and_quality_flywheel_deck.md)

## Architectural Context & Constraints

Ad-hoc spot-checking in a chat window creates a classic regression trap: fixing one prompt phrasing silently breaks tool argument formatting or multi-turn grounding on three other scenarios. Module 02 replaces vibe-based prompt tweaks with the **5-Stage Quality Flywheel**: (1) Define canonical `eval_cases` and `metrics_to_run` / `custom_metrics`, (2) Execute `agents-cli eval run` (`generate` + `grade`) with hard `--fail-under METRIC=SCORE` thresholds and `--qps` rate controls, (3) Synthesize multi-turn edge cases via `eval dataset synthesize`, (4) Cluster systematic failures via `eval analyze` (`generate_loss_clusters`), and (5) Evolve candidate instructions with **GEPA (Genetic-Pareto Reflective Evolution)** verified by `eval compare` before promotion.

Three verified ADK `2.15.0` / `agents-cli==1.15.0` architectural constraints govern this pipeline:

1. **Canonical Schema & Verbatim 17 OOTB Metrics:** Evaluation datasets use the top-level `"eval_cases"` array (single-turn `"prompt"` or multi-turn N+1 `"agent_data"` ending on a user turn), and evaluation configs declare `"metrics_to_run"` from the exact 17 built-in metrics returned by `agents-cli eval metric list` (including `MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`, `MULTI_TURN_TRAJECTORY_QUALITY`, `GROUNDING`, `HALLUCINATION`, and `SAFETY`) plus deterministic `"custom_metrics"`.
2. **CLI Prompt-Only vs. Python Full-Agent GEPA Split:** `agents-cli eval optimize` wraps `adk optimize` (`GEPARootAgentPromptOptimizer`), which mutates only the root agent instruction (`agent_prompt`). When an agent loads modular `SkillToolset` skills, mutating both `agent_prompt` and `skill_instructions:<name>` requires the ADK `2.15.0` Python API `GEPARootAgentOptimizer` (`google.adk.optimization.gepa_root_agent_optimizer`).
3. **Explicit Active `optimizer_model` & Metric-Call Budget Cap:** Both `GEPARootAgentPromptOptimizerConfig` and `GEPARootAgentOptimizerConfig` default to a retired legacy model unless `optimizer_model="gemini-3.8-flash"` is configured explicitly. Always set `max_metric_calls` (for example, `40`) and `reflection_minibatch_size` to cap Vertex AI grading spend.

## Primary System Topology

```mermaid
flowchart TD
    subgraph DATA["Stage 1: Datasets & Metric Config"]
        DS["tests/eval/datasets/*.json<br/>eval_cases (prompt & N+1 agent_data)"]
        SYN["agents-cli eval dataset synthesize<br/>Model-Based User Simulator"]
        CFG["eval_config.yaml<br/>metrics_to_run (17 OOTB) + custom_metrics"]
    end

    subgraph RUNNER["Stage 2: Local & Cloud Evaluation"]
        GEN["agents-cli eval generate<br/>reference_app/ -> artifacts/traces/"]
        GRD["agents-cli eval grade / eval run<br/>--qps 15.0 --fail-under METRIC=SCORE"]
        SUB["agents-cli eval submit & eval results<br/>GCS Staging -> Vertex AI Eval Service"]
    end

    subgraph DIAG["Stage 3: Failure Clustering & Regression Diff"]
        ANA["agents-cli eval analyze<br/>Loss Clusters (Task Success / Tool Use)"]
        CMP["agents-cli eval compare<br/>Baseline vs. Candidate JSON Gate"]
    end

    subgraph OPT["Stage 4-5: GEPA Reflective Evolution"]
        CLIOPT["agents-cli eval optimize<br/>GEPARootAgentPromptOptimizer (Prompt-Only)"]
        PYOPT["Python GEPARootAgentOptimizer<br/>Evolves agent_prompt + skill_instructions"]
        PROM["Promote Winning Candidate<br/>to reference_app/ & Git PR"]
    end

    DS --> GEN
    SYN --> GRD
    CFG --> GRD
    GEN --> GRD
    DS --> SUB
    GRD --> ANA
    GRD --> CMP
    ANA --> CLIOPT
    ANA --> PYOPT
    CLIOPT --> CMP
    PYOPT --> CMP
    CMP -->|"All --fail-under gates pass"| PROM
```

## Execution Sequence

```mermaid
sequenceDiagram
    participant Eng as Engineer / CI
    participant CLI as agents-cli 1.15.0
    participant App as reference_app/ (Temp Copy)
    participant Eval as Vertex AI Eval Service (global)
    participant GEPA as GEPA Optimizer (optimizer_model=gemini-3.8-flash)

    Eng->>CLI: agents-cli eval run --dataset eval.json --config eval_config.yaml --qps 10 --fail-under MULTI_TURN_TASK_SUCCESS=0.85
    CLI->>App: Replay eval_cases (single-turn & N+1 multi-turn)
    App-->>CLI: Populated traces (artifacts/traces/)
    CLI->>Eval: Grade traces across metrics_to_run + custom_metrics
    Eval-->>CLI: Baseline scores (artifacts/grade_results/baseline.json)
    Eng->>CLI: agents-cli eval analyze --eval-result baseline.json --metric multi_turn_tool_use_quality
    CLI->>Eval: EvaluationAnalyticsService.GenerateLossClusters
    Eval-->>Eng: Ranked root-cause failure clusters
    Eng->>GEPA: Run GEPARootAgentOptimizer (max_metric_calls=40, optimizer_model=gemini-3.8-flash)
    loop Pareto Generations (Budget-Capped)
        GEPA->>App: Evaluate minibatch on mutated agent_prompt & skill_instructions
        GEPA->>Eval: Score candidate on validation split
        Eval-->>GEPA: Pareto front update
    end
    GEPA-->>Eng: Candidate prompt + skill patch
    Eng->>CLI: agents-cli eval compare baseline.json candidate.json
    CLI-->>Eng: Regression diff verifying +delta with zero safety regressions
```

## Key Trade-Offs & Alternatives Matrix

| Evaluation Dimension | Option A | Option B | Engineering Guidance |
| :--- | :--- | :--- | :--- |
| **Execution locus** | `agents-cli eval run` (local agent, remote Vertex AI grader) | `agents-cli eval submit` / `eval results` (GCS batch cloud eval) | Use `eval run` in inner loop and PR gates (`--fail-under`, `--qps`); use `eval submit` for large pre-release suites over deployed Agent Runtimes. |
| **GEPA engine** | `agents-cli eval optimize` (`GEPARootAgentPromptOptimizer`) | Python `GEPARootAgentOptimizer` | CLI is fastest when only root `instruction` needs tuning; switch to Python API whenever `SkillToolset` skill instructions drive tool selection. |
| **Judge mix** | 17 OOTB AutoRaters (`MULTI_TURN_TASK_SUCCESS`, `HALLUCINATION`) | Deterministic `custom_metrics` (SQL read-only / schema checks) | Combine both: deterministic code checks catch exact SQL/JSON invariants at `\$0.00`, while AutoRaters catch semantic reasoning errors. |
| **Dataset expansion** | Hand-curated golden `eval_cases` | `agents-cli eval dataset synthesize` (user simulator) | Keep 15–30 curated golden cases for deterministic CI baselines and use synthesized multi-turn personas to uncover adversarial edge cases. |

## Canonical Evaluation & GEPA Configuration Contracts

Every evaluation artifact consumed by `agents-cli==1.15.0` obeys strict JSON/YAML keys verified in `tests/test_cli_and_eval_schema.py`:

```json
{
  "eval_cases": [
    {
      "eval_case_id": "thelook_top_categories_single",
      "prompt": {
        "role": "user",
        "parts": [{"text": "List the top 5 TheLook product categories by net revenue in Q4."}]
      },
      "context": "TheLook completed-order revenue rankings come from bigquery-public-data.thelook_ecommerce.",
      "reference": {
        "response": {
          "role": "model",
          "parts": [{"text": "Must execute read-only BigQuery aggregation over order_items and products."}]
        }
      }
    }
  ]
}
```

For budget-guarded GEPA optimization, always set `optimizer_model` explicitly to `"gemini-3.8-flash"` (overriding the legacy SDK default) and keep `train_dataset` disjoint from `validation_dataset`:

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
    "run_dir": "artifacts/gepa_runs"
  }
}
```

| GEPA Interface | Mutable Targets | Primary Use Case | Required Model Guard |
| :--- | :--- | :--- | :--- |
| **`agents-cli eval optimize`** (`GEPARootAgentPromptOptimizer`) | `agent_prompt` only | Rapid CLI prompt tuning for single-instruction agents | Explicit `optimizer_model: "gemini-3.8-flash"` in `optimization_config.json` |
| **Python `GEPARootAgentOptimizer`** (`google.adk.optimization.gepa_root_agent_optimizer`) | `agent_prompt` AND `skill_instructions:<name>` | Agents mounting `SkillToolset` domain skills where skill prose drives tool calls | Explicit `GEPARootAgentOptimizerConfig(optimizer_model="gemini-3.8-flash", max_metric_calls=40)` |

## Production Guardrails & Anti-Patterns

- **Never Ship Uncapped GEPA Runs:** Leaving `max_metric_calls` unbounded can burn 10x+ grading budget (`\$8.50` at 400 calls vs. `\$0.85` at 40 calls on 20 cases). Cap `max_metric_calls`, separate `train_dataset` from `validation_dataset` to prevent prompt overfitting, and always set `optimizer_model="gemini-3.8-flash"` explicitly.
- **Rate-Limit Parallel AutoRaters (`--qps` & `--concurrency`):** In `agents-cli==1.15.0`, tune `--qps` (default `15.0`) and `--concurrency` on `eval run` to stay safely within project Vertex AI quota without triggering HTTP 429 bursts.
- **Fail Closed in CI with `--fail-under`:** Repeatable `--fail-under MULTI_TURN_TASK_SUCCESS=0.85 --fail-under SAFETY=0.95` flags exit with status code `1` on regression, eliminating manual JSON inspection or hardcoded pass scripts.
- **Avoid Legacy Eval Schemas:** Never place `"cases"` at the root or use fabricated metric identifiers; always validate JSON against `"eval_cases"`, `"metrics_to_run"`, and the exact 17 names from `agents-cli eval metric list`.

## Official Documentation References

- [ADK Evaluation Overview](https://adk.dev/evaluate/)
- [ADK Evaluation Criteria](https://adk.dev/evaluate/criteria/)
- [ADK Custom Evaluation Metrics](https://adk.dev/evaluate/custom_metrics/)
- [ADK User Simulation](https://adk.dev/evaluate/user-sim/)
- [ADK Optimize (GEPA)](https://adk.dev/optimize/)
- [Agent Platform Agent Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation)
- [Agent Platform Offline Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-offline)
- [Agent Platform Optimize Agent](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/optimize-agent)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
