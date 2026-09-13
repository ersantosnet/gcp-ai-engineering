# Lecture 03: The Quality Flywheel & Systematic Evaluations

In Lecture 03, we explore **Phase 4 (Evaluate)**: transforming agent development from subjective "vibe-checks" into an empirical, data-driven engineering discipline using the **Quality Flywheel**.

---

## 1. Why Subjective Testing Fails

In traditional software, deterministic unit tests pass or fail with clear assertions. In agent engineering:
* Prompts that work for one case may degrade five others.
* Stochastic LLM outputs can vary subtly across turns.
* Tool hallucinations and argument misalignments often only surface in multi-turn edge cases.

The **Quality Flywheel** provides an iterative, 5-stage loop to measure, grade, and optimize agent performance systematically:

```text
Prepare Data ──> Run Inference ──> Grade Traces ──> Analyze Failures ──> Optimize & Fix
      ▲                                                                         │
      └─────────────────────────── Iterate ─────────────────────────────────────┘
```

---

## 2. The 5 Stages of the Quality Flywheel

### Stage 1: Prepare Data (`tests/eval/datasets/`)
Evaluation cases are stored in canonical JSON files defining inputs, expected tool calls, and reference outputs:
* **Default Path**: Hand-author `tests/eval/datasets/basic-dataset.json`. Start with 2–5 critical business cases.
* **Opt-in CLI Path**: Use `agents-cli eval dataset synthesize --count 10` to generate synthetic multi-turn user conversation scenarios.

### Stage 2: Run Inference (`agents-cli eval generate`)
Executes the agent against every test case in the dataset and captures full runtime trajectories into `artifacts/traces/traces_<timestamp>.json`.

### Stage 3: Grade Traces (`agents-cli eval grade`)
Applies quantitative metrics and LLM-as-a-Judge evaluators over the captured traces:
* **`trajectory_match`**: Did the agent call the right tools with the right arguments in the right sequence?
* **`semantic_similarity`**: Does the final text match the expected golden response?
* **`rubric_score`**: An LLM judge evaluates the response against custom natural-language grading criteria.

> **Shortcut**: Run `agents-cli eval run` to execute Stage 2 (generate) and Stage 3 (grade) in a single chained command!

### Stage 4: Analyze Failures (`agents-cli eval analyze`)
Open the generated HTML scorecard (`artifacts/grade_results/results_<timestamp>.html`) to inspect failed cases.
When dealing with larger test suites (10+ cases), run `agents-cli eval analyze` to automatically cluster failure patterns (e.g., tool description ambiguity, missing context).

### Stage 5: Optimize & Fix (`agents-cli eval optimize`)
* **Manual Fix**: Adjust system instructions or improve tool docstrings based on the failure analysis.
* **Automated Fix**: Run `agents-cli eval optimize` to run **ADK GEPA** (Generative Evolutionary Prompt Adaptation). This automatically iterates on your system prompt against your target evaluation metric.
* **Regression Check**: Run `agents-cli eval compare baseline.json new.json` to verify that your new score improved without regressing previously passing cases.

---

## 3. Evaluation Best Practices

1. **Start Small**: Begin with 1–2 test cases before building a massive evaluation suite.
2. **Expect Iteration**: High-performing agents typically require 5–10 iterations of the flywheel before achieving target scores.
3. **Commit Baselines**: Store your verified `results_baseline.json` in version control to prevent silent regressions during pull request reviews.
