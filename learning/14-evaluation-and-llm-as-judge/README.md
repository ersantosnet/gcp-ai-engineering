# 14 · Evaluation and LLM-as-Judge

> **Core question:** *How do we know an LLM system is good — and that today's change didn't make it worse?*

**Status:** ✅ Active development — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §14](../roadmap.md#suggested-folder-14-evaluation-and-llm-as-judge-priority-a)

## Source Attribution & Grounding Status

> [!NOTE]
> All technical curriculum, code patterns, and architectural designs in this folder follow the 3-Tier Grounding Hierarchy:
> - **Tier 1 (Grounding Authority):** Grounded in Google ADK (2.12.x), Gemini Enterprise Agent Platform (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`), and installed library sources (`sentence-transformers`, `scikit-learn`, `scipy`, `learnkit`).
> - **Tier 2 (Official Documentation):** Grounded in [Vertex AI Generative AI Evaluation Service](https://cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-overview), [BigQuery ML.EVALUATE Reference](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate), and [Google Agent Development Kit Evaluation](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-development-kit/overview).
> - **Tier 3 (Pre-Training Memory):** Classic statistical hypothesis testing (McNemar's discordant test, paired percentile bootstrap, Wilson score intervals, Wald's Sequential Probability Ratio Test) verified with rigorous executable assertions.

## The idea in 60 seconds

"Evals are the primary bottleneck" for shipping AI applications. Prompts, retrieval systems, and agent orchestration graphs are code: whenever an engineer modifies a prompt or changes a tool schema, they risk introducing silent, catastrophic regressions.

1. **The AI Testing Pyramid:** A robust evaluation strategy follows a structured pyramid: ≈ 70% deterministic component and tool-schema tests, ≈ 20% trajectory and integration evals, and ≈ 10% human review and red-teaming.
2. **Metrics Zoo Beyond Exact Match:** While exact match and BLEU/ROUGE work for rigid strings, modern agent systems require multidimensional scoring: groundedness, task success, trajectory recall, and tool parameter key-value accuracy.
3. **LLM-as-a-Judge with Bias Mitigation:** Using high-capacity models as judges requires active bias mitigation: position swapping to counteract primacy/recency bias, few-shot calibration to avoid self-preference, and Cohen's $\kappa$ agreement tracking against human labels.
4. **Trajectory & Multi-Step Observability:** Agent systems act across multiple steps. Trajectories must be evaluated independently from the final response: validating tool choice, parameter schemas, and execution order (`tool_call_valid`, `tool_name_match`, `tool_parameter_kv_match`).
5. **Continuous Integration Regression Gates:** In CI/CD pipelines, candidates must be diffed against production baselines using paired statistical tests (McNemar's test and paired bootstrap) and multi-objective Pareto gates that prevent latency and token cost blowouts.
6. **Loss Taxonomy & Error Clustering:** Instead of chasing isolated anecdotal bugs, vectorize evaluation failure traces with local sentence encoders, cluster them via $k$-means, and prioritize engineering sprints by **Expected Quality Lift** ($\text{Cluster Share} \times \text{Estimated Fix Rate}$).
7. **Cloud Scale on GCP:** In enterprise production, evaluate thousands of traces using Vertex AI managed `EvalTask`, trajectory autoraters (`TrajectoryInOrderMatch`), and BigQuery continuous trace monitoring (`ML.EVALUATE`).

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ Eval-Driven Development<br/>(AI Testing Pyramid, Golden Datasets)"] --> B["02 Metrics Zoo<br/>(Exact Match, BLEU/ROUGE, Calibration)"]
    B --> C["03 ⚡ LLM-as-a-Judge from Scratch<br/>(Pointwise vs Pairwise, Bias Swapping)"]
    C --> D["04 Agent & Trajectory Evals<br/>(Tool Valid, Trajectory Recall, Personas)"]
    D --> E["05 ⚡ Regression Evals in CI<br/>(McNemar, Paired Bootstrap, Wilson Intervals)"]
    E --> F["06 Error Analysis & Loss Clusters<br/>(MiniLM Vectors, Taxonomy, Quality Lift)"]
    F --> G["07 ☁️ Scale on GCP Gen AI Eval<br/>(Vertex EvalTask, BigQuery ML.EVALUATE)"]
    E --> H["🎯 Mini-Project: CI Quality Firewall<br/>(Scorecard Diff, Loss Intelligence, Decision Gate)"]
    F --> H
```

## Why an AI engineer cares

1. **Eliminating Release Paralysis:**
   - Without automated regression evaluation gates, engineering teams rely on subjective "vibe checks," debating single-prompt observations and delaying production releases.
2. **Protecting Operational Budgets (Preventing Token Blowout):**
   - Candidate prompts often introduce verbose Chain-of-Thought reasoning that raises benchmark accuracy by an insignificant $+0.5\%$ while increasing token costs by $+160\%$ and doubling p95 latency.
   - Multi-objective gates enforce strict latency and cost budgets before pull requests can merge.
3. **Escaping the Anecdotal Bug Trap:**
   - Fixing the loudest bug reported by an executive often expends entire engineering sprints on a $1.7\%$ edge case.
   - Unsupervised loss clustering identifies systematic failure patterns, proving that resolving the top-2 loss clusters eliminates over $65\%$ of all defect instances.
4. **Statistical Rigor on Stochastic Outputs:**
   - Because LLM generation is non-deterministic (temperature $T > 0$), naive single-run boolean checks yield flaky test suites.
   - Wilson score intervals and $K$-trial rollouts bound stochastic uncertainty with mathematical confidence.

## Tracks through the folder

- **⚡ Express Track (Notebooks 01 → 03 → 05, ~2.5 hours):** Master eval-driven development pyramids, build pointwise and pairwise LLM-as-a-judge evaluators with position-bias swapping, and implement an automated CI regression gate with McNemar's paired test and Wilson score intervals.
- **Full Track (Notebooks 01–07 + Mini-Project, ~6.5 hours):** Complete mastery including the full metrics zoo, multi-turn agent trajectory evaluation, unsupervised loss clustering with sentence transformers, and Google Cloud Vertex AI `EvalTask` scaling.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | `01_eval_driven_development.ipynb` | The AI testing pyramid (70% component/schema, 20% trajectory, 10% human); golden datasets; eval-fix feedback loop; synthetic test generation | 45 min | ≈ 10 s | Python basics |
| 2 | `02_metrics_zoo.ipynb` | Exact match, token F1, BLEU/ROUGE (and why n-gram overlap misleads), semantic embedding similarity, functional code execution, confidence calibration | 60 min | ≈ 20 s | Notebook 01, basic NLP |
| 3 ⚡ | `03_llm_as_judge_from_scratch.ipynb` | Pointwise rubrics vs pairwise side-by-side judges; position, verbosity, and self-preference bias mitigation; judge-human agreement (Cohen's $\kappa$); bootstrap CIs | 60 min | ≈ 25 s | Notebooks 01 & 02 |
| 4 | `04_agent_and_trajectory_evals.ipynb` | Exact, in-order, and any-order trajectory matching; tool parameter key-value accuracy; independent evaluation of trajectory and response; multi-turn user persona simulation | 60 min | ≈ 30 s | Notebooks 02 & 03 |
| 5 ⚡ | [`05_regression_evals_in_ci.ipynb`](05_regression_evals_in_ci.ipynb) | Automated CI regression gate mirroring `agents-cli eval compare`; baseline vs candidate scorecard diffing across accuracy, groundedness, trajectory recall, p95 latency, and token cost; paired bootstrap and McNemar's discordant test; Wilson score interval stabilization; multi-objective budget break-it | 45 min | ≈ 6 s | Statistical testing basics |
| 6 | [`06_error_analysis_and_loss_clusters.ipynb`](06_error_analysis_and_loss_clusters.ipynb) | Ingest 120 failed agent traces; dense vectorization via cached `sentence-transformers/all-MiniLM-L6-v2`; silhouette-optimized clustering into canonical Loss Taxonomy (`wrong_tool_choice`, `missed_constraint`, `unfaithful_hallucination`, `malformed_json_schema`, `false_abstention`); Expected Quality Lift prioritization proving top-2 clusters resolve $>65\%$ of defects; anecdotal fix trap break-it | 45 min | ≈ 22 s | Unsupervised clustering, embeddings |
| 7 ☁️ | [`07_scale_on_gcp_gen_ai_evaluation.ipynb`](07_scale_on_gcp_gen_ai_evaluation.ipynb) | Vertex AI managed Gen AI Evaluation service (`EvalTask`); computation metrics (`exact_match`, `rouge_l_sum`, `tool_call_valid`, `tool_parameter_kv_match`); `PointwiseMetric`, `PairwiseMetric`, and adaptive rubrics; continuous trace evaluation with BigQuery `ML.EVALUATE` and `maximum_bytes_billed` safeguards | 45 min | not run in CI (cloud) | GCP billing-enabled project |

**🎯 Mini-project — Automated CI/CD Quality Firewall & Root-Cause Loss Intelligence Engine:**
Build an end-to-end evaluation firewall for continuous deployment. Ingest paired baseline and candidate traces across 150 benchmark support queries, calculate 5-dimension scorecards, perform McNemar and paired bootstrap hypothesis testing, stabilize stochastic outputs with Wilson score intervals, cluster failed candidate traces into structured root causes with local MiniLM embeddings, and enforce an automated release gate that approves high-efficiency candidates while rejecting cost blowouts. Benchmark results and save diagnostic visualizations to `.cache/artifacts/14/ci_quality_firewall.png`. Full brief and grading rubric in [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync
uv run jupyter lab --ip 127.0.0.1 --port 8888 --no-browser
```

To run all challenge solutions and verify parity:

```bash
for s in 14-evaluation-and-llm-as-judge/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

## Glossary

| Term | Meaning with Concrete Evidence | Notebook |
| :--- | :--- | :---: |
| **McNemar's Test** | Non-parametric paired test analyzing discordant pairs ($b$ vs $c$) in binary classification outcomes; ignores concordant passes/fails to evaluate true regression | 05 ⚡ |
| **Paired Bootstrap** | Resampling paired evaluation observations with replacement over $B=1,000$ iterations to compute empirical confidence intervals of metric differences | 05 ⚡ |
| **Wilson Score Interval** | Asymmetric binomial confidence interval that accurately models stochastic pass rates near $p=0$ and $p=1$ without normal approximation breakdown | 05 ⚡ |
| **Expected Quality Lift** | $\text{Cluster Share} \times \text{Estimated Fix Rate}$; formal metric ranking engineering sprints by systemic error reduction | 06 |
| **Loss Taxonomy** | Canonical classification of generative failure modes (`wrong_tool_choice`, `missed_constraint`, `unfaithful_hallucination`, `malformed_json_schema`, `false_abstention`) | 06 |
| **Trajectory Recall** | Proportion of golden reference tool calls correctly executed in the agent's interaction trajectory | 04, 05 ⚡ |
| **Position Bias** | Tendency of LLM judges to favor the first or second candidate response; mitigated by order-swapped pairwise evaluations | 03 ⚡ |
| **EvalTask** | Managed Google Cloud Vertex AI evaluation orchestrator running computation metrics and autoraters across distributed worker pools | 07 ☁️ |

## Official Documentation Links

| Resource | Documentation URL | Covered In |
| :--- | :--- | :---: |
| **Vertex AI Gen AI Evaluation Overview** | [https://cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-overview](https://cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-overview) | 05 ⚡, 07 ☁️ |
| **Vertex AI EvalTask API Reference** | [https://cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-get-started](https://cloud.google.com/vertex-ai/generative-ai/docs/models/evaluation-get-started) | 07 ☁️ |
| **BigQuery ML.EVALUATE Function** | [https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate) | 07 ☁️ |
| **Google Agent Development Kit (ADK) Evaluation** | [https://cloud.google.com/vertex-ai/generative-ai/docs/agent-development-kit/overview](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-development-kit/overview) | 04, 05 ⚡, 07 ☁️ |
| **Scikit-Learn Model Evaluation & Metrics** | [https://scikit-learn.org/stable/modules/model_evaluation.html](https://scikit-learn.org/stable/modules/model_evaluation.html) | 02, 05 ⚡ |
| **Sentence-Transformers Documentation** | [https://www.sbert.net/](https://www.sbert.net/) | 06, Mini-Project |
| **Scikit-Learn Clustering User Guide** | [https://scikit-learn.org/stable/modules/clustering.html](https://scikit-learn.org/stable/modules/clustering.html) | 06 |
