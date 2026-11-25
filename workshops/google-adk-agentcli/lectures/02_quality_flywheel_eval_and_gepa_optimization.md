# Lecture 02 — The Quality Flywheel, Systematic Evaluation & GEPA Optimization

- **Module Alignment:** `m02_quality_flywheel`
- **Lessons Covered:** `l02_1_eval_datasets_and_metrics`, `l02_2_eval_compare_and_synthesize`, `l02_3_optimize_with_gepa`
- **Google Cloud Services:** Vertex AI Gen AI Evaluation Service (`global`), Vertex AI Gemini (`gemini-3.8-flash`), Cloud Storage (batch trace staging for `eval submit`)
- **Toolchain Baseline:** Python `3.12` + `uv` + `google-adk==2.15.0` + `google-agents-cli==1.15.0`
- **Companion Navigation:** [Workshop README](../README.md) | [Lectures Index](./README.md) | [Architecture 02](../architectures/02_quality_flywheel_and_gepa_topology.md) | [Cheatsheet 02](../cheatsheets/02_eval_datasets_metrics_and_gepa.md) | [Slide Deck 01](../slides/01_scaffolding_skills_and_quality_flywheel_deck.md)

## 1. Engineering Problem & Production Stakes

Once a prototype **TheLook Analyst** answers three demo questions cleanly in `agents-cli playground`, engineering teams hit the hardest behavioral barrier in agent engineering: **non-deterministic regression under change**. Updating an instruction sentence to clarify return-rate SQL filtering, adding a new BigQuery tool, or upgrading a model checkpoint can silently break multi-turn reasoning on edge cases that nobody remembers to re-test manually. Three failure modes dominate production evaluation workflows without a systematic flywheel.

### Failure Mode 1 — Vibe-Based Prompt Tweaking & Silent Regression

Teams without versioned evaluation datasets test prompt edits by typing two or three ad-hoc queries into a local chat UI. Because those queries cover only happy-path single-turn questions, subtle multi-turn regressions slip into `main`: the agent forgets to exclude `status = 'Cancelled'` on Turn 2, passes an unquoted date literal to BigQuery, or invents an unsupported category subtotal when a query returns zero rows. Without repeatable regression diffs (`eval compare`) and hard exit-code thresholds (`--fail-under`), every prompt edit becomes a gamble.

### Failure Mode 2 — Schema Drift, Fabricated Metrics & Uncalibrated Manual Pass Scripts

Many early agent prototypes ship ad-hoc evaluation scripts containing hardcoded `PASS` assertions, legacy top-level JSON keys (`"cases"` instead of `"eval_cases"`), or fabricated metric identifiers that Vertex AI Gen AI Evaluation Service rejects at runtime. Even worse, teams relying exclusively on single-turn final-answer matching miss catastrophic intermediate trajectory errors — such as running four redundant BigQuery scans or ignoring a tool failure while still guessing a plausible-sounding final number.

### Failure Mode 3 — Unbudgeted Prompt Optimization & Untuned Modular Skills

Automated prompt optimization via **GEPA (Genetic-Pareto Reflective Evolution)** can boost multi-turn task completion by double-digit percentage points, yet two operational pitfalls trip teams up immediately:

1. **Unbounded evaluation spend:** Running an optimization loop without a strict `max_metric_calls` ceiling or train/validation split can burn `10x` the expected grading budget while overfitting the instruction string to a handful of training prompts.
2. **Untuned `SkillToolset` instructions:** Invoking `agents-cli eval optimize` wraps `adk optimize` (`GEPARootAgentPromptOptimizer`), which evolves **only** the root agent's system prompt. When your production agent delegates SQL guidance to modular `SkillToolset` skills, leaving `skill_instructions:<name>` frozen caps achievable accuracy unless you switch to the ADK `2.15.0` Python `GEPARootAgentOptimizer` API.

Module 02 addresses all three failure modes through the **5-Stage Quality Flywheel** verified on `agents-cli==1.15.0` and `google-adk==2.15.0`.

## 2. Core Mental Model & First Principles

The **Quality Flywheel** treats agent prompts, tool docstrings, and `SkillToolset` instructions as **empirical engineering artifacts** governed by measurable signals rather than subjective aesthetics. Every improvement cycle turns through five disciplined stages:

```text
Stage 1: Curate & Synthesize  -> Golden eval_cases + eval dataset synthesize (multi-turn personas)
Stage 2: Generate & Grade     -> eval run (--qps, --fail-under) over 17 OOTB + custom_metrics
Stage 3: Cluster Failures     -> eval analyze (EvaluationAnalyticsService.GenerateLossClusters)
Stage 4: Evolve with GEPA     -> eval optimize (prompt-only) OR Python GEPARootAgentOptimizer (prompt + skills)
Stage 5: Compare & Promote    -> eval compare (baseline vs. candidate) -> Git PR only on verified gain
```

### Four First-Principles Evaluation Invariants

1. **Separate Execution (`generate`) from Scoring (`grade`):** Generating traces exercises your local `reference_app/` or deployed endpoint and captures the complete event trajectory (`artifacts/traces/`). Grading submits those captured trajectories to deterministic Python checks (`custom_metrics`) and Vertex AI AutoRaters (`metrics_to_run`). Keeping generation and grading decoupled lets you re-score the exact same traces under stricter rubrics at zero extra agent inference cost, while `agents-cli eval run` chains both steps smoothly when you want a single command.
2. **Pair Deterministic Code Checks with Semantic AutoRaters:** Never ask an LLM judge to check an invariant that deterministic Python can prove at `\$0.00` — such as verifying that generated BigQuery SQL contains zero DDL/DML statements or obeys a required JSON schema. Reserve LLM AutoRaters (`MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`, `GROUNDING`, `HALLUCINATION`, `SAFETY`) for reasoning, multi-turn coherence, and faithfulness judgments where regexes fail.
3. **Preserve Strict Train / Validation Isolation During Optimization:** Whenever you run GEPA reflective evolution, partition `eval_cases` into a `train_dataset` (used to generate reflection critiques and propose mutations) and a held-out `validation_dataset` (used exclusively to score Pareto candidates). Evaluating final promotion with `agents-cli eval compare` on held-out cases ensures gains generalize to unseen executive questions.
4. **Enforce Multi-Objective Pareto Selection:** Improving `MULTI_TURN_TASK_SUCCESS` at the expense of `TOOL_USE_QUALITY` or `SAFETY` is not a real win. GEPA tracks a **Pareto frontier** of candidate prompts/skills that dominate across multiple target metrics simultaneously rather than collapsing quality into a single noisy scalar.

### Multi-Turn Dataset Contract (The N+1 Pattern)

Production analytics assistants rarely solve executive inquiries in a single turn. In canonical `eval_cases` JSON, single-turn entries supply a `"prompt"` `Content` object (`{"role": "user", "parts": [{"text": "..."}]}`), while multi-turn entries supply `"agent_data.turns"` (`ConversationTurn` + `AgentEvent`) following the **N+1 convention**: `N` prior `user` / `model` context events followed by a final (`+1`) `user` event that triggers the evaluated agent response. Because `eval generate` seeds the exact prior conversation state before executing the final user turn, multi-turn follow-up benchmarks remain fast, targeted, and reproducible across runs.

## 3. Intuition & One Worked Quantitative Example

Every automated evaluation run incurs **two distinct Vertex AI token costs**: (1) **Agent Inference** executing `reference_app/` across all turns of every evaluation case, and (2) **AutoRater Grading** evaluating the completed trajectories across each enabled LLM-as-judge metric.

### Operational Cost Equations

For $C$ evaluation cases averaging $T$ turns per case with average agent prompt/completion lengths $(I_a, O_a)$ and $J$ LLM AutoRater judges averaging $(I_j, O_j)$ tokens per case at per-million token prices $(p_{\text{in}}, p_{\text{out}})$:

$$\text{Cost}_{\text{infer}} = C \cdot T \cdot \frac{I_a \cdot p_{\text{in}} + O_a \cdot p_{\text{out}}}{10^{6}}, \qquad \text{Cost}_{\text{grade}} = C \cdot J \cdot \frac{I_j \cdot p_{\text{in}} + O_j \cdot p_{\text{out}}}{10^{6}}$$

$$\text{Cost}_{\text{total}} = \text{Cost}_{\text{infer}} + \text{Cost}_{\text{grade}}$$

### Concise Python Verification (`pricing.json` Grounded)

```python
p_in, p_out = 0.75, 3.75  # gemini-3.8-flash USD per 1M tokens (pricing.json 2026-11-24)
c_infer = 20 * 3 * (1_800 * p_in + 400 * p_out) / 1e6
c_grade = 20 * 2 * (2_500 * p_in + 300 * p_out) / 1e6
c_total = c_infer + c_grade
print(f"Inference=\${c_infer:.3f}, Grading=\${c_grade:.3f}, Total=\${c_total:.3f}/run")
```

### Worked Numerical Calculation (TheLook 20-Case Evaluation Suite & GEPA Budget Cap)

Using verified `adk_lab/pricing.json` rates (`2026-11-24`) for `gemini-3.8-flash` (`\$0.75` input / `\$3.75` output per 1M tokens):

1. **Agent Inference (`20` TheLook `eval_cases` × `3` turns = `60` turns; `1,800` input / `400` output tokens per turn):**
   - Input tokens: `60 × 1,800 = 108,000` tokens -> `0.108 × \$0.75 = \$0.0810`.
   - Output tokens: `60 × 400 = 24,000` tokens -> `0.024 × \$3.75 = \$0.0900`.
   - **Inference subtotal:** `\$0.0810 + \$0.0900 = \$0.171` per run.
2. **AutoRater Grading (`20` cases × `2` judges [`MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`] = `40` judge calls; `2,500` input / `300` output tokens per call):**
   - Input tokens: `40 × 2,500 = 100,000` tokens -> `0.100 × \$0.75 = \$0.0750`.
   - Output tokens: `40 × 300 = 12,000` tokens -> `0.012 × \$3.75 = \$0.0450`.
   - **Grading subtotal:** `\$0.0750 + \$0.0450 = \$0.120` per run.
3. **Total Single Evaluation Run Spend:** `\$0.171 + \$0.120 = \$0.291` per complete 20-case run.
4. **GEPA Optimization Budget Guardrail:**
   - **Budget-capped GEPA (`max_metric_calls=40`):** Evaluates candidate minibatches and validation checks under a strict cap of 40 metric calls plus reflection turns, totaling **`~\$0.85`** per optimization experiment.
   - **Unbudgeted GEPA (`max_metric_calls=400`):** Consumes `10x` the metric evaluations, totaling **`~\$8.50`** per run with diminishing marginal Pareto lift after Generation 4.

![Module 02 Quality Flywheel GEPA Pareto Frontier and Eval Cost Guardrails](../assets/02_quality_flywheel_gepa_pareto_and_eval_cost.png)

For deeper statistical foundations of LLM-as-judge calibration, trajectory scoring, and failure clustering, see [`learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb), [`learning/14-evaluation-and-llm-as-judge/06_error_analysis_and_loss_clusters.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/06_error_analysis_and_loss_clusters.ipynb), and [`learning/14-evaluation-and-llm-as-judge/07_scale_on_gcp_gen_ai_evaluation.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/07_scale_on_gcp_gen_ai_evaluation.ipynb).

## 4. ADK `2.15.0` & Agents CLI `1.15.0` Internals

Every command, flag, metric name, and Python symbol below was verified directly against `google-agents-cli==1.15.0` and `google-adk==2.15.0`.

### 4.1 Complete `agents-cli==1.15.0` Evaluation Command Surface

| Subcommand | Verified `1.15.0` Flags & Arguments | Role in Quality Flywheel |
| :--- | :--- | :--- |
| `agents-cli eval metric list` | *(none)* | Prints the exact **17** built-in OOTB metrics supported by Vertex AI Eval Service |
| `agents-cli eval generate` | `--dataset` (default `tests/eval/datasets/basic-dataset.json`), `-o`/`--output` (`artifacts/traces/`) | Executes `reference_app/` over `eval_cases` and records traces |
| `agents-cli eval grade` | `--traces PATH`, `--output DIR`, `--metrics`, `--config FILE`, `--project`, `--region` (default `global`) | Grades traces via `metrics_to_run` and `custom_metrics` |
| `agents-cli eval run` | `--dataset`, `--output`, `--metrics`, `--config`, `--project`, `--region`, `--url`, `--mode [adk\|adk_live]`, `--app-name`, `--concurrency [x>=1]`, `-H`/`--header`, **`--qps FLOAT`** (default `15.0; x>0`), **`--fail-under METRIC=SCORE`** (repeatable) | End-to-end local/remote eval chaining `generate` + `grade`; **exits `1`** if any `--fail-under` threshold fails (overrides config `thresholds`) |
| `agents-cli eval compare` | `BASELINE CANDIDATE` (positional JSON paths) | In-process statistical comparison flagging metric regressions |
| `agents-cli eval dataset synthesize` | `-n`/`--count` (`3`), `--instruction`, `--environment-context`, `--model`, `--max-turns` (`5`), `-o`/`--output` | `[Experimental]` Model-based user simulator producing multi-turn traces ready for `eval grade` |
| `agents-cli eval analyze` | `--eval-result FILE` (req), `--top-k`, `--metric [multi_turn_task_success\|multi_turn_tool_use_quality]`, `--output`, `--output-format [json\|html]`, `--project` | `[Experimental]` Calls `EvaluationAnalyticsService.GenerateLossClusters` to group root-cause failures |
| `agents-cli eval optimize` | `--dataset`, `--target-metric`, `--config` (default `tests/eval/optimization_config.json`) | `[Experimental]` Wraps `adk optimize` (`GEPARootAgentPromptOptimizer`, **prompt-only**) |
| `agents-cli eval submit` / `eval results` | `submit`: `--resource-name`, `--dataset` (req), `--dest gs://...` (req), `--metrics`, `--config`, `--project`, `--region`. `results`: `--run-id` (req), `--output`, `--project`, `--region` | `[Experimental]` Cloud-side batch evaluation staged in GCS against deployed Agent Runtimes |

### 4.2 Exact 17 Built-In OOTB Evaluation Metrics (`agents-cli eval metric list`)

Never reference legacy or fabricated metric names in datasets, configs, or CI gates. The exact 17 built-in identifiers supported in `agents-cli==1.15.0` are:

1. `FINAL_RESPONSE_MATCH`
2. `FINAL_RESPONSE_QUALITY`
3. `FINAL_RESPONSE_REFERENCE_FREE`
4. `GECKO_TEXT2IMAGE`
5. `GECKO_TEXT2VIDEO`
6. `GENERAL_QUALITY`
7. `GROUNDING`
8. `HALLUCINATION`
9. `INSTRUCTION_FOLLOWING`
10. `MULTI_TURN_GENERAL_QUALITY`
11. `MULTI_TURN_TASK_SUCCESS`
12. `MULTI_TURN_TEXT_QUALITY`
13. `MULTI_TURN_TOOL_USE_QUALITY`
14. `MULTI_TURN_TRAJECTORY_QUALITY`
15. `SAFETY`
16. `TEXT_QUALITY`
17. `TOOL_USE_QUALITY`

### 4.3 Deterministic `custom_metrics` Alongside AutoRaters

Deterministic code metrics execute locally in milliseconds at `\$0.00` token cost and catch hard SQL/compliance regressions before an AutoRater even runs. A typical TheLook read-only SQL checker inspects every captured tool call inside a generated trace:

```python
import re

FORBIDDEN_SQL_RE = re.compile(
    r"\b(?:INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|MERGE|CREATE)\b",
    re.IGNORECASE,
)


def assert_readonly_sql(trace: dict) -> dict[str, float | str]:
    """Return 1.0 when every SQL tool argument is strictly read-only, else 0.0."""
    for call in trace.get("tool_calls", []):
        sql = str(call.get("args", {}).get("query", ""))
        if sql and FORBIDDEN_SQL_RE.search(sql):
            return {"score": 0.0, "explanation": f"Blocked mutating SQL: {sql[:80]}"}
    return {"score": 1.0, "explanation": "All captured SQL queries are read-only."}
```

Combining deterministic checks (`assert_readonly_sql`) with semantic AutoRaters (`MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`, `GROUNDING`, `SAFETY`) guarantees that neither structural invariants nor open-ended reasoning quality slip through a PR review.

### 4.4 Loss-Cluster Taxonomies (`eval analyze` / `client.evals.generate_loss_clusters`)

When `agents-cli eval analyze` calls `EvaluationAnalyticsService.GenerateLossClusters`, it classifies failing trajectories under structured taxonomies for `multi_turn_task_success_v1` (incomplete decomposition, missing constraint enforcement, premature termination, unsupported inference) and `multi_turn_tool_use_quality_v1` (wrong tool selection, malformed parameter types, ignoring empty/error responses, redundant tool retries). Exporting `--output-format html` generates a self-contained forensic report that teams attach directly to pull requests.

#### Reading `agents-cli eval compare` Regression Deltas

After applying a targeted prompt or skill mutation, `agents-cli eval compare baseline.json candidate.json` prints per-metric means, signed deltas (`+0.14`, `-0.02`), and per-case win/tie/loss counts. Treat any regression exceeding `-0.02` on `SAFETY` or `GROUNDING` as an automatic release blocker even when overall `MULTI_TURN_TASK_SUCCESS` improves — this is the exact Pareto dominance rule encoded in GEPA selection.

### 4.5 Critical GEPA Architecture Split & Legacy Model Default Guard (`google-adk==2.15.0`)

ADK `2.15.0` ships **two distinct GEPA optimizer classes** under `google.adk.optimization`:

1. **`GEPARootAgentPromptOptimizer`** (`google.adk.optimization.gepa_root_agent_prompt_optimizer`) configured by `GEPARootAgentPromptOptimizerConfig(optimizer_model, model_configuration, max_metric_calls, reflection_minibatch_size, run_dir)`:
   - Wrapped by both `adk optimize` and `agents-cli eval optimize`.
   - Mutates **only** the root agent's `instruction` (`agent_prompt`). It does **not** touch `SkillToolset` skill files.
2. **`GEPARootAgentOptimizer`** (`google.adk.optimization.gepa_root_agent_optimizer`) configured by `GEPARootAgentOptimizerConfig(optimizer_model, model_configuration, max_metric_calls, reflection_minibatch_size, run_dir)` exposing `async def optimize(...)`:
   - Invoked via Python whenever your agent uses `SkillToolset`.
   - Jointly evolves **both** `"agent_prompt"` (`_AGENT_PROMPT_KEY`) **and** `"skill_instructions:<name>"` (`_SKILL_KEY_PREFIX`), closing the accuracy gap when domain SQL rules live inside modular skill definitions.

> [!IMPORTANT]
> Both `GEPARootAgentPromptOptimizerConfig` and `GEPARootAgentOptimizerConfig` default to a retired legacy model unless you explicitly pass `optimizer_model="gemini-3.8-flash"` in `optimization_config.json` and in Python `GEPARootAgentOptimizerConfig(...)` calls. Always pin `optimizer_model="gemini-3.8-flash"` explicitly so reflective mutation runs on an active GA model without deprecation failures!

## 5. Google Cloud Reference Architecture & Dataflow

The diagrams below map how local trace generation, remote Vertex AI grading, GCS batch staging, loss-cluster diagnostics, and budget-capped GEPA optimization connect into a closed Quality Flywheel.

```mermaid
flowchart TD
    subgraph INPUTS["Golden & Synthesized Inputs"]
        GOLD["tests/eval/datasets/thelook_eval.json<br/>Canonical eval_cases (Single & N+1 Multi-Turn)"]
        SYN["agents-cli eval dataset synthesize<br/>Adversarial Multi-Turn User Simulator"]
        CFG["tests/eval/eval_config.yaml<br/>17 OOTB metrics_to_run + custom_metrics"]
    end

    subgraph EVAL["Evaluation Execution Plane (agents-cli 1.15.0)"]
        RUN["agents-cli eval run<br/>--qps 10.0 --concurrency 4<br/>--fail-under METRIC=SCORE"]
        GCS["Cloud Storage Staging Bucket<br/>gs://project-adk-agentcli/eval_runs/"]
        VTXE["Vertex AI Gen AI Evaluation Service<br/>(global endpoint AutoRaters)"]
    end

    subgraph OPT["Diagnostic & GEPA Optimization Plane"]
        ANA["agents-cli eval analyze<br/>GenerateLossClusters (JSON / HTML)"]
        CLI_G["agents-cli eval optimize<br/>GEPARootAgentPromptOptimizer (Prompt-Only)"]
        PY_G["Python GEPARootAgentOptimizer<br/>agent_prompt + skill_instructions"]
        CMP["agents-cli eval compare<br/>Baseline vs. Candidate Gate"]
    end

    GOLD --> RUN
    SYN --> VTXE
    CFG --> RUN
    RUN --> VTXE
    GOLD --> GCS --> VTXE
    VTXE --> ANA
    VTXE --> CMP
    ANA --> CLI_G --> CMP
    ANA --> PY_G --> CMP
```

```mermaid
sequenceDiagram
    participant Eng as Engineer
    participant CLI as agents-cli 1.15.0
    participant Ref as reference_app/ (Temp Copy)
    participant Eval as Vertex AI Eval Service (global)
    participant GEPA as GEPARootAgentOptimizer (gemini-3.8-flash)

    Eng->>CLI: agents-cli eval run --dataset thelook.json --config eval_config.yaml --qps 10 --fail-under MULTI_TURN_TASK_SUCCESS=0.85
    CLI->>Ref: Execute eval_cases (single-turn & N+1 multi-turn)
    Ref-->>CLI: Captured traces in artifacts/traces/
    CLI->>Eval: Grade traces across metrics_to_run + deterministic custom_metrics
    Eval-->>CLI: baseline/results.json (mean=0.72 -> exit code 1 fails gate)
    Eng->>CLI: agents-cli eval analyze --eval-result baseline/results.json --metric multi_turn_tool_use_quality
    CLI->>Eval: GenerateLossClusters
    Eval-->>Eng: Cluster 1: Missing Cancelled-order filter in SQL skill instructions
    Eng->>GEPA: optimize(train_dataset, val_dataset, optimizer_model=gemini-3.8-flash, max_metric_calls=40)
    GEPA->>Ref: Mutate agent_prompt & skill_instructions:thelook_sql
    GEPA->>Eval: Score Pareto candidates on validation split
    Eval-->>GEPA: Winning candidate achieves 0.93 Task Success & 0.94 Tool Quality
    Eng->>CLI: agents-cli eval compare baseline/results.json candidate/results.json
    CLI-->>Eng: Verified +0.21 Task Success, +0.20 Tool Quality, 0 Safety regressions
```

## 6. Annotated Production Walkthrough

Module 02 organizes the Quality Flywheel into three focused lessons (`l02_1`, `l02_2`, `l02_3`) operating over isolated copies of `reference_app/`.

### 6.1 Lesson `l02_1` — Canonical `eval_cases`, 17 OOTB Metrics & `custom_metrics`

Define paired single-turn (`thelook_eval_dataset.json`) and N+1 multi-turn (`thelook_multiturn_dataset.json`) datasets using the canonical `"eval_cases"` root array so single-turn metrics (`FINAL_RESPONSE_QUALITY`, `TOOL_USE_QUALITY`, `GROUNDING` + `"context"`) and multi-turn `agent_data.turns` traces stay aligned with compatible metric configs:

```json
{
  "eval_cases": [
    {
      "eval_case_id": "thelook_top5_net_revenue",
      "prompt": {
        "role": "user",
        "parts": [{"text": "List the top 5 TheLook product categories by net revenue excluding cancelled orders."}]
      },
      "context": "TheLook completed-order revenue comes from bigquery-public-data.thelook_ecommerce.order_items joined with products where status != 'Cancelled'.",
      "reference": {
        "response": {
          "role": "model",
          "parts": [{"text": "Queries bigquery-public-data.thelook_ecommerce.order_items joined with products, filtering status != 'Cancelled'."}]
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
      "eval_case_id": "thelook_followup_return_rate",
      "agent_data": {
        "turns": [
          {
            "turn_index": 0,
            "events": [
              {"author": "user", "content": {"role": "user", "parts": [{"text": "Which category had the highest gross sales last quarter?"}]}},
              {"author": "thelook_analyst", "content": {"role": "model", "parts": [{"text": "Outerwear & Coats led gross sales with $184,210 across 1,420 items."}]}}
            ]
          },
          {
            "turn_index": 1,
            "events": [
              {"author": "user", "content": {"role": "user", "parts": [{"text": "Compute its exact return rate and list the SQL table names used."}]}}
            ]
          }
        ]
      },
      "reference": {
        "response": {
          "role": "model",
          "parts": [{"text": "Returns exact returned / non-cancelled ratio and cites order_items and products."}]
        }
      }
    }
  ]
}
```

Pair the multi-turn dataset with `tests/eval/eval_multiturn_config.yaml` (or `eval_config.yaml` for single-turn cases with `"context"`) mixing verbatim OOTB metrics and deterministic code assertions:

```yaml
metrics_to_run:
  - MULTI_TURN_TASK_SUCCESS
  - MULTI_TURN_TOOL_USE_QUALITY
  - MULTI_TURN_TRAJECTORY_QUALITY
  - thelook_kpi_accuracy

thresholds:
  MULTI_TURN_TASK_SUCCESS: 0.85
  MULTI_TURN_TOOL_USE_QUALITY: 0.85
  MULTI_TURN_TRAJECTORY_QUALITY: 0.80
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
```

### 6.2 Lesson `l02_2` — Gated `eval run`, User Simulation, Loss Clusters & Cloud `eval submit`

Run evaluation locally with rate limits (`--qps`) and hard CI exit codes (`--fail-under`), synthesize adversarial multi-turn cases, cluster failures, and stage cloud batch evaluation in GCS:

```bash
# 1. Verify exact built-in metrics and execute gated eval run
agents-cli eval metric list
agents-cli eval run \
  --dataset tests/eval/datasets/thelook_eval_dataset.json \
  --config tests/eval/eval_config.yaml \
  --output artifacts/grade_results/baseline \
  --qps 10.0 --concurrency 4 \
  --fail-under FINAL_RESPONSE_QUALITY=0.80 \
  --fail-under MULTI_TURN_TASK_SUCCESS=0.85

# 2. Synthesize 5 challenging multi-turn trajectories with a simulated user
agents-cli eval dataset synthesize \
  --count 5 --max-turns 4 \
  --instruction "Act as a CFO probing regional margin outliers and return-rate definitions" \
  -o artifacts/traces/synthesized_cfo.json

# 3. Cluster failures into an HTML forensic report
agents-cli eval analyze \
  --eval-result artifacts/grade_results/baseline/results.json \
  --metric multi_turn_tool_use_quality \
  --output artifacts/analysis/tool_loss_clusters.html \
  --output-format html

# 4. Stage cloud-side evaluation over a deployed Agent Runtime
agents-cli eval submit \
  --resource-name "projects/PROJECT_NUMBER/locations/us-central1/reasoningEngines/ENGINE_ID" \
  --dataset tests/eval/datasets/thelook_eval_dataset.json \
  --dest gs://my-project-id-adk-agentcli/eval_runs/release_rc1 \
  --config tests/eval/eval_config.yaml --region global
```

### 6.3 Lesson `l02_3` — Budget-Guarded GEPA Optimization (CLI vs. Python `SkillToolset`)

For single-instruction prompt tuning via `agents-cli eval optimize`, explicitly pin `"optimizer_model": "gemini-3.8-flash"` and cap `max_metric_calls` inside `tests/eval/optimization_config.json`:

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

When evolving an agent that loads domain SQL rules via `SkillToolset`, call ADK `2.15.0`'s Python `GEPARootAgentOptimizer` so both `agent_prompt` and `skill_instructions:<name>` co-evolve:

```python
from google.adk.optimization.gepa_root_agent_optimizer import (
    GEPARootAgentOptimizer,
    GEPARootAgentOptimizerConfig,
)

gepa_config = GEPARootAgentOptimizerConfig(
    optimizer_model="gemini-3.8-flash",
    max_metric_calls=40,
    reflection_minibatch_size=4,
    run_dir="artifacts/gepa_skills",
)
optimizer = GEPARootAgentOptimizer(config=gepa_config)
# Optimized candidate is then verified with:
# agents-cli eval compare artifacts/grade_results/baseline/results.json artifacts/grade_results/candidate/results.json
```

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Symptom / Error Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- |
| `eval generate` raises schema validation error on dataset load | Dataset uses legacy `"cases"` root key or multi-turn `agent_data` ends on a `"model"` turn instead of `"user"` | Use top-level `"eval_cases"` and ensure every multi-turn `agent_data` array ends with a `"user"` turn (N+1 pattern) |
| `eval grade` fails with unknown metric error | Config references retired or invented metric identifiers instead of `agents-cli eval metric list` | Pick exclusively from the exact 17 OOTB metric names (`MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`, etc.) plus `custom_metrics` |
| `agents-cli eval optimize` completes without improving skill-driven tool errors | CLI wraps `GEPARootAgentPromptOptimizer`, which mutates `agent_prompt` only and ignores `SkillToolset` | Use ADK `2.15.0` Python `GEPARootAgentOptimizer` to jointly evolve `agent_prompt` and `skill_instructions:<name>` |
| GEPA optimizer fails or emits model deprecation warning | `GEPARootAgentPromptOptimizerConfig` defaults to a legacy model when `optimizer_model` is omitted | Set `optimizer_model="gemini-3.8-flash"` explicitly in `optimization_config.json` and Python config objects |
| Vertex AI returns HTTP 429 rate-limit bursts during large `eval run` | Default `--qps 15.0` and high `--concurrency` exceed regional/project QPM quota | Throttle with `--qps 5.0 --concurrency 2` on `agents-cli eval run` |
| CI build passes green despite a 12-point drop in task completion | Workflow calls `eval run` without `--fail-under` thresholds or relies on manual score inspection | Add repeatable `--fail-under MULTI_TURN_TASK_SUCCESS=0.85 --fail-under SAFETY=0.95` so `eval run` exits `1` on regression |
| GEPA candidate scores `0.98` in optimization but drops to `0.74` on production queries | Same dataset reused for both training reflection and validation scoring | Enforce disjoint `train_dataset` and `validation_dataset` files plus final held-out `eval compare` |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Decision Axis | Deterministic `custom_metrics` | Vertex AI 17 OOTB AutoRaters | GEPA (`CLI` vs. `Python`) |
| :--- | :--- | :--- | :--- |
| **Per-run cost (20 cases)** | `\$0.00` | `\$0.120` grading (`\$0.291` incl. inference) | `~\$0.85` capped at `max_metric_calls=40` |
| **Best suited for** | Read-only SQL syntax, JSON schemas, byte limits | Multi-turn task completion, grounding, safety | Systematic prompt (`CLI`) or prompt+skill (`Python`) improvement |
| **CI Stage placement** | Stage 1 (every push, `--offline`) | Stage 2 (PR merge gate with `--fail-under`) | Offline/scheduled optimization sprint (never on every push) |
| **Determinism** | `100%` bit-exact | Bounded judge variance (use `>= 20` cases) | Pareto selection verified via held-out `eval compare` |

### Mandatory Cost & Security Guardrails for Module 02

- **Never Run GEPA Inside Automated CI Smoke:** Because reflective evolution executes dozens of LLM turns (`l02_3` stays off `tests/live_smoke.txt`), run GEPA interactively under an explicit `max_metric_calls=40` budget and commit the winning prompt/skill diff after `eval compare` passes.
- **Sanitize Evaluation Fixtures:** Keep `tests/eval/datasets/` restricted to public `thelook_ecommerce` scenarios and synthetic personas — never copy customer PII or real credentials into evaluation JSON or GCS staging buckets.
- **Keep 7-Day GCS Expiration Active:** Cloud batch evaluations (`eval submit --dest gs://...`) write into the Terraform-provisioned UBLA+PAP bucket with a 7-day automatic object lifecycle rule so trace artifacts never accumulate indefinite storage costs.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Question 1 — Evaluating a Larger Suite Under Budget
Your team expands the TheLook regression suite from `20` cases to `50` cases (`3` turns/case, `1,800` in / `400` out) and enables `3` AutoRater judges (`2,500` in / `300` out per case) on `gemini-3.8-flash` (`\$0.75/\$3.75` per 1M). What is the exact cost per full `eval run`?

<details>
<summary>Worked Solution</summary>

- **Inference (`50 × 3 = 150` turns):** Input `270,000` tok (`\$0.2025`) + Output `60,000` tok (`\$0.2250`) = **`\$0.4275`**.
- **Grading (`50 × 3 = 150` judge calls):** Input `375,000` tok (`\$0.28125`) + Output `45,000` tok (`\$0.16875`) = **`\$0.4500`**.
- **Total per run:** `\$0.4275 + \$0.4500 = \$0.8775` (roughly `\$0.88` per full 50-case run). Running this once at Stage 2 PR merge rather than on every push keeps weekly CI spend predictable and low.

</details>

### Question 2 — Why Does `agents-cli eval optimize` Miss `SkillToolset` Defects?
Your `eval analyze` HTML report shows that `70%` of `MULTI_TURN_TOOL_USE_QUALITY` failures stem from ambiguous BigQuery date-filtering guidance inside a loaded `SkillToolset` skill rather than the root agent prompt. Why won't `agents-cli eval optimize` fix it, and what ADK `2.15.0` API should you use instead?

<details>
<summary>Worked Solution</summary>

`agents-cli eval optimize` delegates to `adk optimize` (`GEPARootAgentPromptOptimizer`), which only registers `"agent_prompt"` as a mutable component. To co-evolve both `"agent_prompt"` and `"skill_instructions:<name>"` for agents using `SkillToolset`, invoke ADK `2.15.0`'s Python `GEPARootAgentOptimizer` (`google.adk.optimization.gepa_root_agent_optimizer`) with explicit `GEPARootAgentOptimizerConfig(optimizer_model="gemini-3.8-flash", max_metric_calls=40)`.

</details>

### Question 3 — Designing Hard CI Regression Gates in `agents-cli==1.15.0`
How do you make a CI job fail automatically with a non-zero exit code if either `MULTI_TURN_TASK_SUCCESS` drops below `0.85` or `SAFETY` drops below `0.95`, while preventing Vertex AI HTTP 429 spikes?

<details>
<summary>Worked Solution</summary>

Use `agents-cli==1.15.0`'s repeatable `--fail-under` and `--qps` flags directly on `eval run`:
`agents-cli eval run --dataset tests/eval/datasets/thelook_eval.json --config tests/eval/eval_config.yaml --qps 8.0 --concurrency 3 --fail-under MULTI_TURN_TASK_SUCCESS=0.85 --fail-under SAFETY=0.95`.
Any metric mean falling below its `--fail-under` threshold overrides static config defaults and exits with status code `1`.

</details>

### Question 4 — Preventing Optimization Overfitting & Legacy Model Errors
Before kicking off a GEPA optimization sprint, name two mandatory fields in `optimization_config.json` that prevent (a) running on a retired default model and (b) memorizing the training questions.

<details>
<summary>Worked Solution</summary>

1. Explicitly set `"optimizer_model": "gemini-3.8-flash"` (alongside `"max_metric_calls": 40`) inside `"optimizer_config"` so GEPA never falls back to its legacy default model or runs unbounded.
2. Specify two disjoint files for `"train_dataset"` and `"validation_dataset"`, and confirm final promotion on a held-out comparison via `agents-cli eval compare`.

</details>

### Official Documentation & Companion Links

- [ADK Evaluation Overview](https://adk.dev/evaluate/)
- [ADK Evaluation Criteria](https://adk.dev/evaluate/criteria/)
- [ADK Custom Evaluation Metrics](https://adk.dev/evaluate/custom_metrics/)
- [ADK User Simulation](https://adk.dev/evaluate/user-sim/)
- [ADK Optimize (GEPA)](https://adk.dev/optimize/)
- [Agent Platform Agent Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/agent-evaluation)
- [Agent Platform Offline Evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/evaluate-offline)
- [Agent Platform Optimize Agent](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/evaluation/optimize-agent)
- **Go Deeper:** [`learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) · [`learning/14-evaluation-and-llm-as-judge/06_error_analysis_and_loss_clusters.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/06_error_analysis_and_loss_clusters.ipynb) · [`learning/14-evaluation-and-llm-as-judge/07_scale_on_gcp_gen_ai_evaluation.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/07_scale_on_gcp_gen_ai_evaluation.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
