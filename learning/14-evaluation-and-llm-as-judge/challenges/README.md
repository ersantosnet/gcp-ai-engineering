# 🧩 Folder 14 Challenges — Evaluation and LLM-as-Judge

> Every notebook ends with two 🧩 challenges. Each one asks you to implement an evaluation algorithm,
> statistical hypothesis test, or error analysis pipeline from scratch, proving mathematical rigor
> with executable assertions or diagnosing critical production failure modes (such as silent regressions,
> token cost explosions, or flawed anecdotal bug fixing).
> The folder closes with the 🎯 **Mini-Project: Automated CI/CD Quality Firewall & Root-Cause Loss Intelligence Engine**,
> an end-to-end continuous evaluation gate that scores candidates across 5 dimensions, executes McNemar and bootstrap
> significance testing, clusters failure traces via dense embeddings, and enforces multi-objective release gates.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures.
4. Finish with the [🎯 Mini-Project: Automated CI/CD Quality Firewall & Root-Cause Loss Intelligence Engine](#-mini-project--automated-cicd-quality-firewall--root-cause-loss-intelligence-engine), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 ⚡ | AI Testing Pyramid Coverage Allocator | Synthetic Golden Dataset Generator | `01_solutions.py` | ≈ 5 s |
| 02 | Token F1 vs Exact Match Discrepancy Analyzer | Expected Calibration Error (ECE) for LLMs | `02_solutions.py` | ≈ 5 s |
| 03 ⚡ | Position-Swapped Pairwise Judge & Cohen's $\kappa$ | Calibration of Pointwise Likert Rubrics | `03_solutions.py` | ≈ 10 s |
| 04 ⚡ | Multi-Step Trajectory Precision and Recall | Persona-Based User Simulation Dialog Evaluator | `04_solutions.py` | ≈ 10 s |
| 05 ⚡ | Wald's Sequential Probability Ratio Test (SPRT) | Cost-Calibrated Multi-Armed Bandit Gate | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 5 s |
| 06 | Density-Based Loss Discovery with Outlier Rejection | Targeted Loss Fix Regression Verifier | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 15 s |
| 07 ☁️ | Vertex AI EvalTask Batch Specification Builder | BigQuery Continuous Evaluation Query & Alerting | `07_solutions.py` | drafted |
| 🎯 | Mini-Project: Automated CI/CD Quality Firewall & Loss Engine | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 15 s |

```bash
cd learning
# Run individual solutions:
uv run --offline python 14-evaluation-and-llm-as-judge/challenges/solutions/05_solutions.py
uv run --offline python 14-evaluation-and-llm-as-judge/challenges/solutions/06_solutions.py
uv run --offline python 14-evaluation-and-llm-as-judge/challenges/solutions/mini_project_reference.py

# Or verify all available solutions at once:
for s in 14-evaluation-and-llm-as-judge/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

---

## 01 · Eval-Driven Development

[Open notebook](../01_eval_driven_development.ipynb)

### 🧩 Challenge 1 — AI Testing Pyramid Coverage Allocator
> Implement a portfolio test optimizer that allocates test cases across the three layers of the AI testing pyramid
> (70% deterministic component tests, 20% trajectory evals, 10% human review). Given an engineering budget and
> risk profile, calculate optimal sample allocation and expected defect catch rate.

### 🧩 Challenge 2 — Synthetic Golden Dataset Generator with Edge Case Seeding
> Build a synthetic test case generator that creates paired prompt-gold tuples with intentional edge case perturbations
> (ambiguous intents, adversarial prompt injections, boundary numeric values).

---

## 02 · Metrics Zoo

[Open notebook](../02_metrics_zoo.ipynb)

### 🧩 Challenge 1 — Token F1 vs Exact Match Discrepancy Analyzer
> Quantify scenarios where Exact Match falsely scores semantically correct paraphrases as 0.0, while ROUGE-1/ROUGE-L
> artificially inflate hallucinated responses. Build a calibrated hybrid metric.

### 🧩 Challenge 2 — Expected Calibration Error (ECE) for LLMs
> Implement Expected Calibration Error (ECE) across reliability diagram bins for an LLM confidence estimator.
> Prove that temperature scaling ($T > 1.0$) reduces overconfidence on out-of-domain queries.

---

## 03 · LLM-as-a-Judge from Scratch

[Open notebook](../03_llm_as_judge_from_scratch.ipynb)

### 🧩 Challenge 1 — Position-Swapped Pairwise Judge & Cohen's $\kappa$
> Build a pairwise side-by-side judge that swaps presentation order (A/B vs B/A) to measure position bias.
> Compute Cohen's $\kappa$ inter-rater agreement between the judge model and human annotations.

### 🧩 Challenge 2 — Calibration of Pointwise Likert Rubrics
> Author a 5-point Likert rubric for evaluating agent safety and instruction following.
> Implement anchor few-shot exemplars and verify variance reduction across multiple sampling trials.

---

## 04 · Agent and Trajectory Evals

[Open notebook](../04_agent_and_trajectory_evals.ipynb)

### 🧩 Challenge 1 — Multi-Step Trajectory Precision and Recall
> Implement an evaluator that measures tool-calling trajectory precision, trajectory recall, and execution order accuracy
> independently from the final text response.

### 🧩 Challenge 2 — Persona-Based User Simulation Dialog Evaluator
> Build an automated user simulator with hidden conversation goals (e.g., return an item without a receipt)
> to stress-test multi-turn agent recovery and conversational boundaries.

---

## 05 · Regression Evals in CI

[Open notebook](../05_regression_evals_in_ci.ipynb) · [Reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — Sequential Probability Ratio Test (SPRT / Wald's Invariant Test)
> **Goal:** Standard CI evaluation runs all $N=200$ test cases even when a candidate is overwhelmingly superior
> or catastrophically regressed. Implement Abraham Wald's SPRT to dynamically early-stop benchmark runs.
>
> - **Input:** Sequential stream of binary pass/fail outcomes from test runs.
> - **Hypotheses:** $H_0: p \le 0.75$ (unacceptable quality) vs $H_1: p \ge 0.85$ (release-ready quality) with $\alpha = 0.05$ and $\beta = 0.10$.
> - **Requirements:** Calculate cumulative log-likelihood ratio $\Lambda_m$. Terminate immediately when $\Lambda_m \ge \ln\frac{1-\beta}{\alpha}$ or $\Lambda_m \le \ln\frac{\beta}{1-\alpha}$.
> - **Verification:** Prove that a candidate with true $p=0.92$ triggers early acceptance in fewer than 50 steps (saving $>75\%$ of compute), while a weak candidate ($p=0.55$) triggers early rejection in fewer than 25 steps.

<details>
<summary>💡 Hints</summary>

- The log-likelihood increment for a pass is $\ln(p_1 / p_0)$; for a fail, it is $\ln((1 - p_1) / (1 - p_0))$.
- Accumulate the sum; after each test item, compare against Wald's constant boundaries.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- A strong candidate ($p=0.92$) triggers `ACCEPT_H1` at step 49 (saving 151 unnecessary evaluations).
- A weak candidate ($p=0.55$) triggers `REJECT_TO_H0` at step 17 (saving 183 evaluations).
</details>

### 🧩 Challenge 2 — Cost-Calibrated Multi-Armed Bandit Gate
> **Goal:** When comparing multiple candidate prompts or agent graphs, implement a Bayesian Thompson Sampling
> bandit that balances exploration across variants while penalizing candidates that violate tail latency SLAs or token budgets.
>
> - **Utility function:** $\text{Utility} = \text{Success} - (\lambda_{\text{cost}} \times \text{Cost}) - (\gamma_{\text{latency}} \times \max(0, \text{Latency} - \text{SLA}))$.
> - **Verification:** Prove that under a 500ms latency SLA, the bandit routes $>90\%$ of traffic to lean, compliant candidates and starves bloated Chain-of-Thought variants.

---

## 06 · Error Analysis and Loss Clusters

[Open notebook](../06_error_analysis_and_loss_clusters.ipynb) · [Reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Density-Based Loss Discovery with Outlier / Noise Rejection
> **Goal:** $k$-means forces every failure trace into a cluster, even isolated, one-off anomalies that should be ignored.
> Implement density-based failure clustering using DBSCAN/HDBSCAN semantics over cosine embeddings.
>
> - **Requirements:** Cluster failure vectors with `DBSCAN(metric="cosine", eps=0.25, min_samples=4)`.
> - **Verification:** Verify that core systematic failure clusters (share $>10\%$) are cleanly isolated while one-off anecdotal complaints are assigned label `-1` (noise).

<details>
<summary>💡 Hints</summary>

- Use `SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", local_files_only=True)`.
- Normalize embeddings before running DBSCAN so that cosine distance corresponds directly to Euclidean distance on unit sphere: $d_{\text{cosine}} = 1 - u \cdot v = \frac{1}{2} \|u - v\|^2$.
</details>

<details>
<summary>🔎 What the reference solution finds</summary>

- Discovers 2 primary systematic clusters (25 traces each) and correctly quarantines 10 isolated anecdotal traces into label `-1` ($16.7\%$ noise share).
</details>

### 🧩 Challenge 2 — Targeted Loss Fix Regression Verifier
> **Goal:** Build an automated verification harness that verifies an engineering prompt patch directed at a specific
> loss cluster (e.g. `wrong_tool_choice`).
>
> - **Requirements:**
>   1. Assert that defects in the targeted cluster decrease by $\ge 80\%$.
>   2. Assert that non-targeted clusters experience zero statistically significant regression using McNemar's paired discordance test ($p \ge 0.05$).
> - **Verification:** Approve clean patches and reject regressive patches that introduce collateral errors.

---

## 07 · Scale on GCP: Gen AI Evaluation

[Open notebook](../07_scale_on_gcp_gen_ai_evaluation.ipynb)

### 🧩 Challenge 1 — Vertex AI EvalTask Batch Specification Builder
> Build a Python configuration module that compiles a complex multi-metric `EvalTask` definition
> combining computation metrics (`exact_match`, `rouge_l_sum`, `tool_parameter_kv_match`) and model-based autoraters.

### 🧩 Challenge 2 — BigQuery Continuous Trace Evaluation & Quota Alerting
> Write a scheduled BigQuery SQL evaluation pipeline with `maximum_bytes_billed` and resource labels
> that computes moving 7-day average groundedness and p95 latency, alerting via email or Slack when groundedness drops below $0.88$.

---

## 🎯 Mini-Project — Automated CI/CD Quality Firewall & Root-Cause Loss Intelligence Engine

[Reference solution](solutions/mini_project_reference.py)

### Scenario and Architecture

You are the Principal AI Engineer responsible for the continuous deployment of an enterprise AI customer support agent.
Every week, product managers and software engineers submit pull requests modifying system prompts, tool interfaces,
and retrieval parameters.

You must build an **Automated CI/CD Quality Firewall & Root-Cause Loss Intelligence Engine**:
1. **Multi-Objective Scorecard Diffing:** Ingest paired evaluation traces for Baseline (`v1.0-prod`) and Candidate (`v1.2-lean`) across 150 test cases, calculating accuracy, groundedness, trajectory recall, p95 latency, and token cost.
2. **Statistical Hypothesis Testing:** Execute paired bootstrap confidence intervals (`learnkit.stats.paired_bootstrap`) and McNemar's paired discordance test. Compute Wilson score confidence intervals on stochastic candidate outcomes.
3. **Automated Loss Intelligence:** Extract all failed candidate traces, embed error signals using local MiniLM, and cluster failures into a canonical Loss Taxonomy (`wrong_tool_choice`, `missed_constraint`, `malformed_json_schema`). Calculate Expected Quality Lift to guide engineering sprint priorities.
4. **Automated Release Decision Gate:** Approve candidates that improve or maintain accuracy while reducing costs and staying within latency SLAs; reject candidates that blow token budgets or introduce regressions.
5. **Telemetry & Visualization Export:** Save a dual-panel diagnostic chart to `.cache/artifacts/14/ci_quality_firewall.png`.

```mermaid
flowchart TD
    A["Pull Request Trigger<br/>(Candidate v1.2 vs Baseline v1.0)"] --> B["Benchmark Execution<br/>(150 Paired Interaction Traces)"]
    B --> C["Multi-Objective Scorecard<br/>(Acc, Grounded, Traj, p95 Latency, Cost)"]
    C --> D["Statistical Hypothesis Testing<br/>(McNemar Discordance + Wilson 95% CI)"]
    C --> E["Loss Intelligence Pipeline<br/>(MiniLM Vectors + KMeans Loss Clustering)"]
    D --> F["Quality Firewall Gate<br/>(Budget & Regression Check)"]
    E --> G["Sprint Backlog Prioritizer<br/>(Expected Quality Lift Ranking)"]
    F --> H["Artifacts Export<br/>(ci_quality_firewall.png + PR Summary)"]
    G --> H
```

### Self-Grading Rubric

| Criterion | Target | Verification in Reference Solution |
| :--- | :--- | :--- |
| **Complete Scorecard** | Evaluates accuracy, groundedness, trajectory recall, p95 latency, and cost/1k | `compute_engine_scorecard` computes all 5 dimensions across 150 traces |
| **Statistical Rigor** | Paired bootstrap and McNemar test executed | `evaluate_statistical_rigor` verifies $p$-values and Wilson score bounds |
| **Loss Clustering** | Failed traces clustered with local MiniLM | `cluster_failure_traces` isolates loss categories and computes Expected Lift |
| **CI Gate Decision** | Multi-objective Pareto check enforced | `evaluate_firewall` approves lean candidates and blocks regressions |
| **Offline Execution** | Zero network calls; standard CPU | Uses `SentenceTransformer(..., local_files_only=True)` and exits 0 in < 20s |
| **Diagnostic Plot** | Dual-panel scorecard and taxonomy chart | Saved to `learning/.cache/artifacts/14/ci_quality_firewall.png` |

Run the reference solution:
```bash
uv run --offline python 14-evaluation-and-llm-as-judge/challenges/solutions/mini_project_reference.py
```
