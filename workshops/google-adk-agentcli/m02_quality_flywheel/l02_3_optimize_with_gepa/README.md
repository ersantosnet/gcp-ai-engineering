# Lesson l02_3: Prompt & Skill Optimization with GEPA

> **Estimated time:** 40–50 minutes | **Level:** Advanced | **Measured cost:** \$0.00 offline, \$0.10–\$0.35 live (budget-capped at `max_metric_calls=12`) | **Google Cloud services:** Vertex AI Gemini, ADK Optimization (`GEPA`)

## Why This Matters

Once evaluation reveals recurring failure modes (for example, forgetting to flag eligible refunds above 500 USD as `NEEDS_SUPERVISOR_APPROVAL`), manually hand-editing prompts becomes slow and brittle. ADK `2.15.0` and `agents-cli==1.15.0` integrate **GEPA (Genetic-Pareto Prompt Optimization)** across two distinct paths that every production engineer must keep straight:

1. **CLI prompt-only path (`agents-cli eval optimize`):** Wraps `adk optimize` -> `GEPARootAgentPromptOptimizer` using `tests/eval/optimization_config.json`. It refines `agent_prompt` (`root_agent.instruction`) only — it does **not** evolve `SkillToolset` skill instructions.
2. **Python skill+prompt path (`GEPARootAgentOptimizer`):** Evolves both `agent_prompt` AND `skill_instructions:<skill_name>` (e.g., `skill_instructions:thelook-kpi-analyst`) while cloning `SkillToolset` safely on every candidate evaluation.

Crucially, both `GEPARootAgentPromptOptimizerConfig` and `GEPARootAgentOptimizerConfig` must always receive an explicit active GA model (`optimizer_model="gemini-3.8-flash"`) rather than relying on library defaults, paired with a hard `max_metric_calls` ceiling.

## Learning Objectives

After completing this lesson, you will be able to:

1. Choose accurately between `agents-cli eval optimize` (prompt-only) and Python `GEPARootAgentOptimizer` (prompt + `SkillToolset` instructions).
2. Configure `tests/eval/optimization_config.json` with explicit `"optimizer_model": "gemini-3.8-flash"`, separate `train_dataset` / `validation_dataset` splits, and a strict `max_metric_calls` cap.
3. Instantiate ADK `2.15.0` `GEPARootAgentPromptOptimizerConfig` and `GEPARootAgentOptimizerConfig` with explicit model pinning and inspect exact seed-candidate keys (`agent_prompt` vs. `skill_instructions:thelook-kpi-analyst`).
4. Enforce pre-flight budget guardrails so misconfigured GEPA loops cannot trigger hundreds of uncontrolled evaluation calls.

## Intuition First

Each GEPA reflection step evaluates a minibatch across candidate instructions plus a reflection LLM call. Bounding `max_metric_calls` directly bounds worst-case optimization spend:

```python
max_metric_calls = 12
tokens_per_eval_call = 1800
est_total_tokens = max_metric_calls * tokens_per_eval_call   # 21,600 tokens
over_budget_calls = 500
spend_ratio = over_budget_calls / max_metric_calls           # 41.67x more expensive
```

By capping `max_metric_calls <= 20` during workshops and validating both train and validation splits, you iterate safely before running wider offline sweeps. See [Prompt Optimization with Evals](../../../../learning/12-prompt-and-context-engineering/03_prompt_optimization_with_evals.ipynb) and [Scale on GCP: Prompt Optimization](../../../../learning/12-prompt-and-context-engineering/07_scale_on_gcp_prompt_optimization.ipynb).

## Architecture

```mermaid
flowchart TB
    APP["reference_app/app/agent.py<br/>root_agent + SkillToolset"] --> PATH1["CLI Path: agents-cli eval optimize<br/>GEPARootAgentPromptOptimizer"]
    APP --> PATH2["Python API Path<br/>GEPARootAgentOptimizer"]
    CFG["tests/eval/optimization_config.json<br/>optimizer_model: gemini-3.8-flash<br/>max_metric_calls: 12"] --> PATH1
    CFG --> PATH2
    PATH1 --> OUT1["Evolves: agent_prompt ONLY"]
    PATH2 --> OUT2["Evolves: agent_prompt +<br/>skill_instructions:thelook-kpi-analyst"]
```

## What Changed

Completing Module 02, `reference_app/tests/eval/optimization_config.json` pins `optimizer_model: "gemini-3.8-flash"`, separates train and validation datasets, and caps `max_metric_calls` at `12`:

```diff
--- l02_2_eval_compare_only
+++ workshops/google-adk-agentcli/reference_app/tests/eval/optimization_config.json
@@ -0,0 +1,9 @@
+train_dataset: tests/eval/datasets/thelook_eval_dataset.json
+validation_dataset: tests/eval/datasets/basic-dataset.json
+optimizer_config:
+  optimizer_model: "gemini-3.8-flash"   # Explicit GA override (never rely on SDK default)
+  max_metric_calls: 12                  # Strict workshop cost cap (<= 20)
+  reflection_minibatch_size: 2
```

## Code Walkthrough

`demo.py` instantiates BOTH ADK `2.15.0` GEPA configuration classes with explicit `optimizer_model=cfg.gemini_model` (`"gemini-3.8-flash"`):

```python
from google.adk.optimization.gepa_root_agent_optimizer import GEPARootAgentOptimizerConfig
from google.adk.optimization.gepa_root_agent_prompt_optimizer import GEPARootAgentPromptOptimizerConfig

prompt_opt_cfg = GEPARootAgentPromptOptimizerConfig(
    optimizer_model=cfg.gemini_model,
    max_metric_calls=configured_calls,
    reflection_minibatch_size=2,
)
full_opt_cfg = GEPARootAgentOptimizerConfig(
    optimizer_model=cfg.gemini_model,
    max_metric_calls=configured_calls,
    reflection_minibatch_size=2,
)
```

And `extract_gepa_seed_candidate()` mirrors ADK `2.15.0`'s internal candidate extraction, proving why `SkillToolset` agents require `GEPARootAgentOptimizer` to evolve `skill_instructions:thelook-kpi-analyst`:

```python
def extract_gepa_seed_candidate(agent: Any, *, include_skills: bool = True) -> dict[str, str]:
    ...

def validate_gepa_budget(
    max_metric_calls: int,
    *,
    ceiling: int = MAX_WORKSHOP_METRIC_CALLS,
    optimizer_model: str = "gemini-3.8-flash",
) -> list[str]:
    ...
```

## Run It

```bash
# Live default (validates optimization_config.json, GEPA configs, and agents-cli eval optimize --help)
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_3_optimize_with_gepa/demo.py

# Deterministic offline CI run
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_3_optimize_with_gepa/demo.py --offline

# Inspect the CLI prompt-only optimizer flags inside reference_app/
cd workshops/google-adk-agentcli/reference_app && uv run --directory .. agents-cli eval optimize --help

# Launch local playground on 127.0.0.1:8080 to verify optimized behavior interactively
cd workshops/google-adk-agentcli/reference_app && uv run --directory .. agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents

# Verify reference solution offline
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_3_optimize_with_gepa/solution.py --offline
```

## Break-It

Stage 5 (`run_break_it`) runs two guardrails: (1) rejects an unsafe `max_metric_calls=500` budget above the `20`-call workshop ceiling, and (2) demonstrates that prompt-only GEPA (`include_skills=False`) omits `skill_instructions:thelook-kpi-analyst` even when `SkillToolset` is attached:

```text
=== Stage 5 — Break-It (l02_3_optimize_with_gepa) ===
[offline] Break-It verified: rejected runaway budget (max_metric_calls=500 exceeds workshop budget ceiling (20).) and confirmed prompt-only GEPA keys=['agent_prompt'] omit 'skill_instructions:thelook-kpi-analyst'.
```

## Cost and Cleanup

- **Run cost:** \$0.00 offline; live GEPA runs are strictly bounded by `max_metric_calls <= 20` and `RunConfig(max_llm_calls=12)` (\$0.10–\$0.35 when invoking live optimization). Never launch `agents-cli eval optimize` without checking `optimization_config.json` first.
- **Workspace cleanup:** `demo.py` deletes its temporary `reference_app/` copy in `finally:`.
- **Cloud cleanup:** Confirm zero active ledger resources:

```bash
uv run --directory workshops/google-adk-agentcli python infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement:

1. `extract_gepa_seed_candidate(agent, *, include_skills=True) -> dict[str, str]` — extract `agent_prompt` plus `skill_instructions:<name>` for attached `SkillToolset` skills.
2. `validate_gepa_budget(max_metric_calls, *, ceiling=20, optimizer_model="gemini-3.8-flash") -> list[str]` — enforce budget bounds and active GA optimizer models.
3. `build_eval_optimize_command(dataset, target_metric, config="tests/eval/optimization_config.json") -> list[str]` — assemble the canonical `agents-cli eval optimize` argv list.

Verify with:

```bash
uv run --directory workshops/google-adk-agentcli python m02_quality_flywheel/l02_3_optimize_with_gepa/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l02_2: Eval Run, Compare, Synthesize & Cloud Submit](../l02_2_eval_compare_and_synthesize/README.md)
- **Next lesson:** [Module 03: Production Infrastructure, Terraform & WIF CI/CD](../../m03_production_infrastructure/README.md) -> [Lesson l03_1: Scaffold Enhance & Terraform](../../m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/README.md)
- **Companion hubs:** [Lecture 02](../../lectures/02_quality_flywheel_eval_and_gepa_optimization.md) · [Architecture 02](../../architectures/02_quality_flywheel_and_gepa_topology.md) · [Cheatsheet 02](../../cheatsheets/02_eval_datasets_metrics_and_gepa.md)

## Official Documentation

- [ADK Prompt & Agent Optimization](https://adk.dev/optimize/)
- [ADK Agent Skills Guide](https://adk.dev/skills/)
- [Optimize an Agent on Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/optimize-agent)

## Go Deeper

- [Prompt Optimization with Evals](../../../../learning/12-prompt-and-context-engineering/03_prompt_optimization_with_evals.ipynb)
- [Scale on GCP: Prompt Optimization](../../../../learning/12-prompt-and-context-engineering/07_scale_on_gcp_prompt_optimization.ipynb)
- [Scale on GCP: Gen AI Evaluation](../../../../learning/14-evaluation-and-llm-as-judge/07_scale_on_gcp_gen_ai_evaluation.ipynb)
- **See Also:** [ADK Context Caching Demo](../../../../demos/adk-context-caching/README.md)

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
