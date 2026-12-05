# 02 · Supervised Learning

> **Core question:** *How does a model learn a mapping from inputs to labeled outputs — and how do I know it will still work on tomorrow's data?*

**Status:** ✅ Complete — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-18 · [roadmap §5](../roadmap.md#folder-02-supervised-learning)

## The idea in 60 seconds

Supervised learning turns labelled examples into a function. Show a model enough (input, answer) pairs and it learns
to answer inputs it has never seen. Every method in this folder makes the same three choices in different clothes:

- **a family of functions:** neighbours, lines and curves, trees, sums of trees;
- **a loss** that says how wrong an answer is: squared error, log-loss, Poisson deviance, a business cost;
- **a way to search** the family for the lowest loss: store-and-vote, a closed form, gradient descent, Newton steps,
  greedy splits.

Fitting is the easy part. The hard part is knowing whether the fit will hold tomorrow, for a new customer, a new
product or a user who was not in the training set. A model that memorises its training rows scores perfectly on them
and proves nothing, and neither does an evaluation that lets the same user into both train and test. In this folder
you:

- build kNN, linear, logistic, softmax and Poisson regression, decision trees, random forests and gradient boosting
  from scratch, and prove that each one matches scikit-learn;
- turn scores into decisions: pick metrics and thresholds from business costs, and calibrate probabilities so that
  "80%" means 80%;
- measure generalization honestly, with splits that mimic production, a locked test set and bootstrap confidence
  intervals;
- put a one-millisecond classifier in front of an LLM, and prove with confidence intervals when the cascade beats both.

## Concept map

```mermaid
flowchart LR
    A["01 kNN from scratch: distances and votes"] --> B["02 ⚡ Linear and logistic regression"]
    B --> C["03 Trees, forests and boosting"]
    B --> D["04 Metrics, thresholds, calibration"]
    C --> D
    B --> E["05 ⚡ Generalization, CV, model selection"]
    C --> E
    D --> F["06 ⚡ A classifier in front of an LLM"]
    E --> F
    F --> G["07 ☁️ The same models in BigQuery ML"]
    F --> H["🎯 Mini-project: ticket triage router"]
```

## Why an AI engineer cares

1. **Classic models are the cheapest, fastest "AI" in production.**
   - In notebook 06, a TF-IDF + logistic-regression ticket router trained on 300 tickets scores **0.920**, against
     **0.885** for a zero-shot LLM: a statistical tie, because the 95% CI of the gap includes 0. The classifier answers
     in 0.65 ms at p50. The LLM costs **≈ 3,980×** more per request and is **≈ 1,498×** slower at p95 (synthetic LLM
     answers, illustrative prices).
   - A cascade that escalates only the tickets below a confidence of τ\* = 0.75 sends 11% of the traffic to the LLM and
     scores **0.945**: +0.06 over the LLM alone (CI excludes 0) for 11% of its bill. Against the classifier alone, its
     +0.025 is not beyond noise on 200 test tickets.
   - The same recipe routes prompts between model tiers. A difficulty router keeps 0.910 expected answer quality for
     **52%** of the always-use-the-large-model cost (an oracle reaches 0.917).
2. **Thresholds and calibration decide what a model does.** Guardrails, LLM judges and escalation rules all reduce to
   "score ≥ threshold".
   - In notebook 04, the default 0.5 threshold cost **\$28,125** on held-out fraud data. The threshold that
     `TunedThresholdClassifierCV` chose by cross-validation, 0.020, cost **\$20,325** (saving 95% CI \$3,598 to
     \$12,801). The default was 38% more expensive.
   - Boosted probabilities on Adult were over-confident (expected calibration error 0.078). Temperature scaling, a
     single parameter, cut it to **0.012** without changing the ROC-AUC. It is the same knob as LLM sampling
     temperature: the logits divided by T (T = 2.43 here).
   - Cost-derived thresholds assume calibrated probabilities: calibrating first saved **\$5,025** (95% CI \$1,949 to
     \$8,400). LLM judges and reward models are supervised classifiers too; notebook 06's four-feature answer judge
     reaches an AUC of 0.90.
3. **Evaluation discipline is LLM evaluation discipline.**
   - In notebook 05, shuffled KFold reported an AUC of **0.773** for a model whose users also appeared in training,
     and GroupKFold reported **0.585**. On brand-new users, the model chosen with KFold delivered 0.585 and the model
     chosen with grouped CV 0.645. Prompts from the same user, conversation or template leak across eval splits in
     exactly this way.
   - Picking the best of 50 configurations on a 300-row test set inflated the reported accuracy by **1.9 points** on
     average, and by up to 5.9. Iterating on prompts against a fixed eval set does the same. And 80% accuracy on 100
     examples has a 95% CI of 72–87%; it takes 1,000 examples to narrow it to 77.5–82.5%.
   - Notebook 06 shows why you monitor. On tickets about two products launched after training, the classifier falls
     to 0.45, the escalation rate jumps from 11% to **77%**, and the cascade still holds 0.875. The escalation rate is
     the drift alarm.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | [`01_knn_from_scratch.ipynb`](01_knn_from_scratch.ipynb) | A 25-line NumPy kNN classifier that makes the same 1,000 of 1,000 predictions as scikit-learn's brute-force `KNeighborsClassifier`. Sweep k (k = 1 memorises: train 1.000, test 0.852; k = 15 is best at 0.903), watch distances lose their contrast in high dimensions (512 noise columns: 0.950 → 0.660), and see unscaled `fnlwgt` supply 99.5% of Adult's distances until `StandardScaler` fixes it. Then meet retrieval as kNN on embeddings | 60 min | ≈ 20 s | Folder 01 notebooks 01–02 (concepts only); NumPy broadcasting and matrix products |
| 2 ⚡ | [`02_linear_and_logistic_regression_from_scratch.ipynb`](02_linear_and_logistic_regression_from_scratch.ipynb) | Least squares and ridge in closed form (equal to `LinearRegression` and `Ridge` to 3.3e-13), the lasso by coordinate descent (5 of 8 coefficients exactly 0), logistic and softmax regression by gradient descent (log-loss within 7e-5 of `LogisticRegression` once λ = 1/(C·n)), and a Poisson GLM fitted by Newton/IRLS for insurance claim counts. Then break linear models twice: collinear twins (R² −0.63 under a 0.05 drift, while ridge holds 0.575) and perfectly separable classes | 75 min | ≈ 30 s | Notebook 01; Folder 01 notebook 02 (standardization); matrix products and derivatives |
| 3 | [`03_trees_forests_and_boosting.ipynb`](03_trees_forests_and_boosting.ipynb) | Stump → CART (bit-identical to `DecisionTreeClassifier` at depth 5) → bagging → random forest (one full tree 80.35% → forest 86.5%) → gradient boosting on residuals that matches `GradientBoostingRegressor`. Train `HistGradientBoostingClassifier` with native categoricals, missing values and early stopping on an explicit validation set (it stops at 57 of 1,000 rounds), catch a random ID column ranked #2 by impurity importance but ≈ 0 by held-out permutation importance, read partial dependence, and enforce `monotonic_cst` (a credit limit that never drops as income rises: 0 drops, against 129 for a deep tree) | 75 min | ≈ 1 min | Notebooks 01 and 02 |
| 4 | [`04_metrics_thresholds_and_calibration.ipynb`](04_metrics_thresholds_and_calibration.ipynb) | Precision, recall, F1, ROC-AUC and average precision from a single sort, equal to scikit-learn within 1e-12. On 1%-positive fraud data, "always legit" scores 99.0% accuracy; a stated cost matrix and `TunedThresholdClassifierCV` cut the held-out cost from \$28,125 to \$20,325. Then reliability diagrams, expected calibration error and temperature scaling by hand → `CalibratedClassifierCV(method="temperature")` (ECE 0.078 → 0.012) | 60 min | ≈ 20 s | Notebooks 02 and 03 |
| 5 ⚡ | [`05_generalization_cv_and_model_selection.ipynb`](05_generalization_cv_and_model_selection.ipynb) | A bias–variance simulation (degree 3 is best; degree 15's variance explodes to 1.22), k-fold, stratified, group and time-series splits by hand → `cross_validate`, the same-user leak (KFold 0.773 vs GroupKFold 0.585), the tune-on-the-test-set trap (+1.9 points of fake accuracy), user-clustered bootstrap CIs and slice reports, a leakage-free `Pipeline` + `ColumnTransformer`, successive halving and `sklearn.callback` monitoring | 75 min | ≈ 1.3 min | Notebooks 02 and 03; Folder 01 notebook 04 (leakage) helps |
| 6 ⚡ | [`06_supervised_learning_for_ai_engineers.ipynb`](06_supervised_learning_for_ai_engineers.ipynb) | A support-ticket router: baselines (most frequent 0.11, keyword rules 0.55) → TF-IDF + logistic regression (0.92, verified by hand) vs a zero-shot LLM through `learnkit.llm()` (0.885), with p95 latency and cost per 1,000 requests. Then a confidence cascade (τ\* = 0.75: 0.945 with 11% escalated), the same recipe as an LLM-tier router (0.910 quality for 52% of the always-large cost) and a tiny answer judge (AUC 0.90), and finally a product launch that the escalation rate detects | 80 min | ≈ 15 s | Notebooks 02, 04 and 05 |
| 7 ☁️ | [`07_scale_on_gcp_bigquery_ml.ipynb`](07_scale_on_gcp_bigquery_ml.ipynb) | Freeze a split of `census_adult_income` and train `LOGISTIC_REG` with a `TRANSFORM` clause (`ML.STANDARD_SCALER`, `ML.QUANTILE_BUCKETIZE`, `ML.FEATURE_CROSS`). Read it with `ML.EVALUATE`, `ML.ROC_CURVE`, `ML.EXPLAIN_PREDICT` and `ML.GLOBAL_EXPLAIN`, tune a `BOOSTED_TREE_CLASSIFIER` with `num_trials` and compare the two with a paired bootstrap. Rebuild the model with `bigframes.ml`, put `AI.CLASSIFY` head-to-head with the trained model, and watch a missing `TRANSFORM` silently skew every prediction | 50 min | not run in CI (needs a billed project) | Notebooks 02–06; Folder 01 notebook 07 (BigQuery cost control); a Google Cloud project with billing |

⚡ marks the express path: notebooks 02, 05 and 06 tell the folder's story in 230 of its 475 minutes (about half), and
each one runs on its own. ☁️ marks the optional Google Cloud notebook, which needs a billing-enabled sandbox project.
Its pre-flight cell prints a cost estimate before anything is billed, and its 🧹 Cleanup cell deletes everything the
run created.

**🎯 Mini-project — ticket triage router.** Ship a support-ticket router that tries a classic model first, escalates
low-confidence tickets to an LLM and justifies its threshold with a cost-versus-quality curve. Back it with an honest
test report with confidence intervals, an escalation-rate alarm for distribution shift and a one-page decision memo.
The brief, the rubric, a reference solution and every 🧩 challenge with hints are in
[`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync                 # notebooks 01–06 and every challenge solution: the default dependencies are enough
uv sync --group gcp     # notebook 07 ☁️ (also needs learning/.env, see .env.example)
# or simply: uv sync --all-groups
uv run python shared/tools/prefetch.py --folders 02   # once, on a fresh clone: caches the datasets (needs the network)
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser   # open http://localhost:8888
```

`FAST_MODE=1` (the default) keeps every CPU notebook between about 15 seconds and 1.3 minutes. `FAST_MODE=0` runs the
larger experiments described in each notebook's header card. Every number in this README comes from a `FAST_MODE=1`
run. Datasets are read from the local cache under `learning/.cache/`, so after the prefetch no notebook except ☁️ 07
needs the network. Notebook 06 replays the LLM's answers from a committed **synthetic** fixture (the default
`LEARNKIT_LLM_BACKEND=fixture`), so it needs no API key and costs nothing.

To run the folder's checks yourself (every notebook and every solution script carries its own assertions):

```bash
FAST_MODE=1 uv run --all-groups pytest --nbmake -n 2 --ignore-glob="*scale_on_gcp*" 02-supervised-learning
for f in 02-supervised-learning/challenges/solutions/*.py; do uv run python "$f" || echo "FAIL $f"; done
```

## Glossary

| Term | Meaning | Notebook |
| :--- | :--- | :---: |
| Average precision (AP) | The area under the precision–recall curve, as a step sum. A random model scores the positive rate: 0.010 on 1%-positive fraud, against 0.541 for the real model | 04 |
| Bagging · random forest | Bagging trains each tree on a bootstrap resample and averages them. A random forest also samples candidate features at every split, which decorrelates the trees: its trees were no more accurate than the bagged ones (78.3% vs 78.2%), yet the forest beat bagging by 2.3 points | 03 |
| Baseline (`DummyClassifier`) | The score of a model that ignores the inputs, such as "always the most frequent class". Every result needs one next to it: 0.11 for the ticket router, 99.0% accuracy for "always legit" | 04, 05, 06 |
| Bias–variance decomposition | Expected test error = bias² + variance + noise. Flexible models trade bias for variance: degree 3 was best (test MSE 0.108), and degree 15 reached 1.34 because its variance grew to 1.22 | 03, 05 |
| Bootstrap CI (paired, clustered) | Resample the test rows with replacement, recompute the metric and keep the 2.5th and 97.5th percentiles. *Paired:* both models share each resample, so you get a CI of their difference. *Clustered:* resample users instead of rows when rows are correlated; the user CI was twice as wide | 01–06 |
| Calibration · ECE | A model is calibrated when 80% of its "0.8" predictions are positive. The expected calibration error averages \|accuracy − confidence\| over bins of predictions | 04 |
| CART · Gini · entropy | Classification and regression trees: greedily choose the split that most reduces impurity (Gini 1 − Σp², entropy −Σp log p), then recurse on each side | 03 |
| Cascade · escalation threshold τ | Answer with the cheap model when its confidence is at least τ, and escalate the rest to an expensive model. Choose τ\* on validation data: 0.75 for the ticket router, which escalates 11% of tickets | 06, 🎯 |
| Closed form · normal equation | The exact least-squares solution, w = (AᵀA)⁻¹Aᵀy, computed with a linear solver rather than an explicit inverse. Ridge adds αI to AᵀA, without penalizing the intercept | 02 |
| Condition number | How much a small change in the data can move the solution. Two nearly identical columns pushed cond(AᵀA) to 4.6 × 10⁸ and the coefficients to ±73 | 02 |
| Cross-validation (k-fold, stratified, group, time series) | Rotate which part of the training data is held out. *Stratified* keeps class shares, *group* keeps every row of a user in one fold, and *time series* trains on the past and validates on the future | 05 |
| Curse of dimensionality | In high dimensions the nearest and the farthest neighbours are almost equally far: only 12% apart at d = 1,000, so "nearest" stops meaning "similar" | 01 |
| Decision threshold · Bayes rule | The score above which you act. 0.5 is a convention, not a law. For calibrated probabilities, the cheapest threshold is c_FP / (c_FP + c_FN), 25/525 in notebook 04; otherwise tune it with `TunedThresholdClassifierCV` | 04 |
| Distillation · pseudo-labels | Train a small model on a large model's answers. In 06's 🧩 challenge, 31 LLM-labelled tickets lift the router's accuracy on new products from 0.438 to 0.813 | 06 🧩 |
| Early stopping | Stop adding boosting rounds once the validation loss stops improving. On 10,000 rows or fewer, `HistGradientBoostingClassifier` uses `X_val` / `y_val` only with `early_stopping=True`; here it stopped at 57 of 1,000 rounds | 03 |
| GLM · Poisson regression | A generalized linear model: a linear score passed through a link (log for counts, logit for probabilities) and a loss that matches the target. Poisson regression never predicts a negative rate; Ridge predicted 59 non-positive rates | 02 |
| Gradient boosting | Add small trees one at a time, each fitted to the current residuals (the negative gradient of the loss) and shrunk by a learning rate ν. With leaf means, the training loss falls by exactly ν(2 − ν)·mean(f²) every round | 03 |
| Group leakage | The same user, session or template on both sides of a split, so the score measures recognition instead of generalization | 05 |
| kNN | Predict with the majority label (or the mean) of the k closest training points. There is no training step: the distance *is* the model | 01 |
| Lasso · ridge · elastic net | Linear regression with an L1 penalty (sets coefficients exactly to 0), an L2 penalty (shrinks them) or a mix of both | 02, 02 🧩 |
| Log-loss (cross-entropy) | −mean log p(true label). It punishes confident mistakes hard, and logistic regression minimizes it | 02, 04 |
| MDI · permutation importance | Mean decrease in impurity, computed on the training rows and biased toward high-cardinality columns, vs the drop in a *held-out* score when one column is shuffled | 03 |
| Monotonic constraint (`monotonic_cst`) | Forces predictions to only rise (or only fall) with a feature, encoding domain knowledge such as "a higher income never lowers the credit limit": 0 drops on a 500-point income grid, against 129 for an unconstrained deep tree | 03 |
| Partial dependence | The average prediction as one feature varies while the others keep their observed values | 03 |
| Regularization strength `C` vs λ | scikit-learn's `C` is an *inverse* strength on a summed loss; in a mean-loss objective, λ = 1/(C·n) | 02 |
| Separation | A hyperplane splits the classes perfectly. Unpenalized logistic weights then grow without bound, and scikit-learn does not warn | 02 |
| Softmax regression | Multiclass logistic regression: one weight vector per class, turned into probabilities with the softmax | 02, 06 |
| Successive halving | Try many configurations on a small budget, keep the best fraction and grow the budget (`HalvingRandomSearchCV`) | 05 |
| Temperature scaling | Divide the logits by one scalar T fitted on a calibration split: T > 1 softens over-confident probabilities (T = 2.43 on Adult), T < 1 sharpens them. The same knob as LLM sampling temperature | 04, 06 🧩 |
| TF-IDF | Term frequency × inverse document frequency: sparse text features that up-weight words that are rare across documents | 06 |
| `TRANSFORM` clause | BigQuery ML preprocessing that is fitted on the training rows, stored in the model and replayed by `ML.EVALUATE` and `ML.PREDICT`: a `Pipeline` in SQL | 07 |
| Training/serving skew | Features computed one way at training time and another way at serving time. In 07's break-it lab, a model trained on hand-standardized columns is served raw rows; BigQuery ML cannot know the difference, so nothing raises an error | 07 |
| Test-set tuning (optimism) | Choosing among many configurations by their test score inflates that score: +1.9 points on average for the best of 50 | 05 |
| Validation set | Data held out from training to choose hyperparameters and thresholds, so that the test set is touched once, at the end | 05, 06 |

## Common misconceptions

- ❌ "k = 1 is the most faithful kNN" → ✅ it memorises: training accuracy 1.000, test 0.852. k = 15 scores 0.903
  (+0.051, CI excludes 0) (01).
- ❌ "kNN works on raw features" → ✅ unscaled `fnlwgt` supplies 99.5% of the distance on Adult and holds accuracy at
  0.782, against a 0.7605 baseline; scaling lifts it to 0.811 (01).
- ❌ "`C` is the regularization strength" → ✅ it is the inverse, and it is per row: λ = 1/(C·n). The λ = 1/C slip
  raised the test log-loss from 0.078 to 0.294 (02).
- ❌ "A good test R² means trustworthy coefficients" → ✅ collinear twins kept the test R² while the coefficients swelled
  to ±73. A 0.05 serving drift then sent R² to −0.63, while ridge held 0.575 (02).
- ❌ "scikit-learn warns me when an unpenalized logistic regression has no finite solution" → ✅ on separable data the
  weights grow without bound and no warning appears (02).
- ❌ "Impurity importance shows what the model relies on" → ✅ a random ID column ranked #2 by MDI and #11 (≈ 0) by
  held-out permutation importance (03).
- ❌ "Passing `X_val` turns on early stopping" → ✅ with the default `early_stopping="auto"`,
  `HistGradientBoostingClassifier` ignores it on 10,000 rows or fewer: 300 of 300 rounds, no validation scores. Pass
  `early_stopping=True` (it then stops after 57 rounds) and check `n_iter_` and `validation_score_` (03).
- ❌ "99% accuracy is excellent" → ✅ on 1%-positive fraud data, "always legit" scores 99.0% and catches nothing. Average
  precision (0.010 vs 0.541) tells the truth (04).
- ❌ "0.5 is the natural threshold" → ✅ with a missed fraud costing 20 reviews, 0.5 cost 38% more on held-out data than
  the tuned threshold of 0.020 (04).
- ❌ "A high ROC-AUC means the probabilities are right" → ✅ temperature scaling cut the ECE from 0.078 to 0.012 without
  moving the ROC-AUC at all: ranking and calibration are different properties (04).
- ❌ "Shuffled k-fold CV estimates production accuracy" → ✅ with repeat users it reported an AUC of 0.773; brand-new
  users saw 0.585 (05).
- ❌ "Reporting my best run on the test set is fine" → ✅ the best of 50 configurations inflated accuracy by 1.9 points
  on average, and by up to 5.9 (05).
- ❌ "100 examples are enough to know a model's accuracy" → ✅ 80% on 100 examples has a 95% CI of 72–87% (05).
- ❌ "Use the LLM for every request" → ✅ the classifier tied the LLM in distribution (0.920 vs 0.885) at about
  1/3,980 of the cost per request, and the cascade beat the LLM by +0.06 (06).
- ❌ "Calibrating the router changes which tickets get escalated" → ✅ temperature scaling moved τ\* from 0.75 to 0.875,
  but with the same budget of 22 escalations, 21 of the 22 tickets were identical (06 🧩).
- ❌ "BigQuery ML will refuse to predict on data preprocessed the wrong way" → ✅ in the skew lab, a model trained on
  hand-standardized columns scores raw rows without any error, only with wrong answers. Distribution checks and
  end-to-end tests on raw rows catch it (07 ☁️, to be measured on a live project in Phase 6).

## Data and model licenses

| Asset | Used in | Source | License |
| :--- | :--- | :--- | :--- |
| Adult census (OpenML `adult` v2) | 01, 03, 04, 05, 🧩 03, 🧩 04, 🧩 05 | UCI Machine Learning Repository (Becker & Kohavi, 1996) | CC BY 4.0 (OpenML: Public) |
| California Housing | 02, 03, 🧩 01, 🧩 02 | StatLib (Pace & Barry, 1997), via scikit-learn | Public |
| freMTPL2freq (OpenML 41214) | 02 | CASdatasets (French motor third-party liability claims) | OpenML: CC0. Check the CASdatasets terms before redistributing |
| Bike Sharing (OpenML `Bike_Sharing_Demand` v2) | 03 | UCI (Fanaee-T & Gama, 2013) | CC BY 4.0 (OpenML: Public) |
| Breast Cancer Wisconsin (Diagnostic) | 02, 🧩 02, 🧩 03 | UCI (Wolberg et al., 1995), bundled with scikit-learn | CC BY 4.0 |
| Optical Recognition of Handwritten Digits (`load_digits`) | 02 | UCI (Alpaydin & Kaynak, 1998), bundled with scikit-learn | CC BY 4.0 |
| Synthetic data: two moons and `make_classification` points (01), waves and credit applicants (03), fraud transactions (04), sine curves and 👍 chat sessions (05), support tickets built by `learnkit.data.make_support_tickets` and [`assets/ticket_router_templates.json`](assets/ticket_router_templates.json) (06) | 01, 03, 04, 05, 06, 🧩, 🎯 | Generated by this repository (seeded) | Same as this repository |
| LLM answers for the ticket router (`shared/fixtures/llm/02_ticket_router.jsonl`) | 06, 🧩 06, 🎯 | Synthetic, generated by this repository ([`make_02_ticket_router.py`](../shared/fixtures/llm/generators/make_02_ticket_router.py), deterministic); no real model output or customer text | Same as this repository |
| BigQuery public dataset `ml_datasets.census_adult_income` | 07 ☁️ | Google Cloud Public Datasets (UCI Adult) | CC BY 4.0 |

No model weights are used in this folder. 🧩 = a challenge; 🎯 = the mini-project.

## Official Documentation Links

| Topic | Official documentation | Notebook |
| :--- | :--- | :---: |
| Nearest neighbours | [Nearest Neighbors (User Guide)](https://scikit-learn.org/stable/modules/neighbors.html) · [`KNeighborsClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.neighbors.KNeighborsClassifier.html) · [`DecisionBoundaryDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.inspection.DecisionBoundaryDisplay.html) · [Nearest Neighbors Classification](https://scikit-learn.org/stable/auto_examples/neighbors/plot_classification.html) | 01 |
| Scaling for distance-based models | [`StandardScaler`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.StandardScaler.html) · [Importance of Feature Scaling](https://scikit-learn.org/stable/auto_examples/preprocessing/plot_scaling_importance.html) · [`ValidationCurveDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.ValidationCurveDisplay.html) | 01, 05 |
| Linear models | [Linear Models (User Guide)](https://scikit-learn.org/stable/modules/linear_model.html) · [`LinearRegression`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LinearRegression.html) · [`Ridge`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html) · [`Lasso`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Lasso.html) · [`LogisticRegression`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html) · [`PoissonRegressor`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.PoissonRegressor.html) | 02 |
| Scikit-learn examples behind notebook 02 | [Poisson regression and non-normal loss](https://scikit-learn.org/stable/auto_examples/linear_model/plot_poisson_regression_non_normal_loss.html) · [Ridge coefficients as a function of the L2 regularization](https://scikit-learn.org/stable/auto_examples/linear_model/plot_ridge_coeffs.html) | 02 |
| Trees and ensembles | [Decision Trees (User Guide)](https://scikit-learn.org/stable/modules/tree.html) · [Ensembles (User Guide)](https://scikit-learn.org/stable/modules/ensemble.html) · [`DecisionTreeClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.tree.DecisionTreeClassifier.html) · [`RandomForestClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html) · [`ExtraTreesClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.ExtraTreesClassifier.html) · [`GradientBoostingRegressor`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.GradientBoostingRegressor.html) · [`HistGradientBoostingClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html) | 03 |
| Model inspection | [Permutation feature importance (User Guide)](https://scikit-learn.org/stable/modules/permutation_importance.html) · [`permutation_importance`](https://scikit-learn.org/stable/modules/generated/sklearn.inspection.permutation_importance.html) · [Partial dependence (User Guide)](https://scikit-learn.org/stable/modules/partial_dependence.html) · [`PartialDependenceDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.inspection.PartialDependenceDisplay.html) · [Permutation Importance vs Random Forest Feature Importance (MDI)](https://scikit-learn.org/stable/auto_examples/inspection/plot_permutation_importance.html) | 03 |
| Scikit-learn examples behind notebook 03 | [Single estimator versus bagging: bias-variance decomposition](https://scikit-learn.org/stable/auto_examples/ensemble/plot_bias_variance.html) · [Comparing Random Forests and Histogram Gradient Boosting models](https://scikit-learn.org/stable/auto_examples/ensemble/plot_forest_hist_grad_boosting_comparison.html) · [Monotonic Constraints](https://scikit-learn.org/stable/auto_examples/ensemble/plot_monotonic_constraints.html) · [Release highlights for 1.7 (validation set for HGB early stopping)](https://scikit-learn.org/stable/auto_examples/release_highlights/plot_release_highlights_1_7_0.html) | 03 |
| Metrics and decision thresholds | [Metrics and scoring (User Guide)](https://scikit-learn.org/stable/modules/model_evaluation.html) · [Tuning the decision threshold (User Guide)](https://scikit-learn.org/stable/modules/classification_threshold.html) · [`TunedThresholdClassifierCV`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TunedThresholdClassifierCV.html) · [`FixedThresholdClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.FixedThresholdClassifier.html) · [`metric_at_thresholds`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.metric_at_thresholds.html) · [Post-tuning the decision threshold for cost-sensitive learning](https://scikit-learn.org/stable/auto_examples/model_selection/plot_cost_sensitive_learning.html) | 04 |
| Probability calibration | [Probability calibration (User Guide)](https://scikit-learn.org/stable/modules/calibration.html) · [`CalibratedClassifierCV`](https://scikit-learn.org/stable/modules/generated/sklearn.calibration.CalibratedClassifierCV.html) · [`CalibrationDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.calibration.CalibrationDisplay.html) · [`FrozenEstimator`](https://scikit-learn.org/stable/modules/generated/sklearn.frozen.FrozenEstimator.html) · [Release highlights for 1.9](https://scikit-learn.org/stable/auto_examples/release_highlights/plot_release_highlights_1_9_0.html) | 04, 06 |
| Cross-validation and model selection | [Cross-validation (User Guide)](https://scikit-learn.org/stable/modules/cross_validation.html) · [`cross_validate`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.cross_validate.html) · [`GroupKFold`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html) · [`StratifiedGroupKFold`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html) · [Visualizing cross-validation behavior](https://scikit-learn.org/stable/auto_examples/model_selection/plot_cv_indices.html) · [Nested versus non-nested cross-validation](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html) | 05 |
| Tuning and learning curves | [Successive halving (User Guide)](https://scikit-learn.org/stable/modules/grid_search.html#successive-halving-user-guide) · [`HalvingRandomSearchCV`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.HalvingRandomSearchCV.html) · [Validation and learning curves (User Guide)](https://scikit-learn.org/stable/modules/learning_curve.html) · [`sklearn.callback`](https://scikit-learn.org/stable/api/sklearn.callback.html) | 05 |
| Leakage-free pipelines | [Common pitfalls and recommended practices](https://scikit-learn.org/stable/common_pitfalls.html) · [Pipelines and composite estimators (User Guide)](https://scikit-learn.org/stable/modules/compose.html) · [Introducing the `set_output` API](https://scikit-learn.org/stable/auto_examples/miscellaneous/plot_set_output.html) | 05 |
| Text classification and agents | [Text feature extraction (User Guide)](https://scikit-learn.org/stable/modules/feature_extraction.html#text-feature-extraction) · [`TfidfVectorizer`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html) · [Classification of text documents using sparse features](https://scikit-learn.org/stable/auto_examples/text/plot_document_classification_20newsgroups.html) · [Agent Development Kit (ADK)](https://google.github.io/adk-docs/) | 06 |
| BigQuery ML: models and preprocessing | [Introduction to BigQuery ML](https://docs.cloud.google.com/bigquery/docs/bqml-introduction) · [End-to-end user journey](https://docs.cloud.google.com/bigquery/docs/e2e-journey) · [Logistic regression tutorial](https://docs.cloud.google.com/bigquery/docs/logistic-regression-prediction) · [`CREATE MODEL`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create) · [Generalized linear models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-glm) · [Boosted trees](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-boosted-tree) · [Preprocessing overview](https://docs.cloud.google.com/bigquery/docs/preprocess-overview) · [`TRANSFORM` guide](https://docs.cloud.google.com/bigquery/docs/bigqueryml-transform) · [`TRANSFORM` clause](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-transform) · [`ML.STANDARD_SCALER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-standard-scaler) · [`ML.QUANTILE_BUCKETIZE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-quantile-bucketize) · [`ML.FEATURE_CROSS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-feature-cross) | 07 |
| BigQuery ML: evaluate, explain, tune | [Evaluation overview](https://docs.cloud.google.com/bigquery/docs/evaluate-overview) · [`ML.EVALUATE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate) · [`ML.ROC_CURVE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-roc) · [`ML.PREDICT`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-predict) · [Explainable AI overview](https://docs.cloud.google.com/bigquery/docs/xai-overview) · [`ML.EXPLAIN_PREDICT`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-explain-predict) · [`ML.GLOBAL_EXPLAIN`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-global-explain) · [Hyperparameter tuning overview](https://docs.cloud.google.com/bigquery/docs/hp-tuning-overview) · [`ML.TRIAL_INFO`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-trial-info) | 07 |
| BigQuery DataFrames and AI functions | [BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction) · [ML and AI with BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai) · [BigQuery DataFrames API reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes) · [`AI.CLASSIFY`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify) · [Optimize AI functions](https://docs.cloud.google.com/bigquery/docs/optimize-ai-functions) | 07 |
| Skew, drift and the model lifecycle | [`ML.VALIDATE_DATA_SKEW`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew) · [`ML.VALIDATE_DATA_DRIFT`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-drift) · [Model monitoring overview](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview) · [Export models](https://docs.cloud.google.com/bigquery/docs/exporting-models) · [`EXPORT MODEL`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-export-model) · [Manage models in Vertex AI](https://docs.cloud.google.com/bigquery/docs/managing-models-vertex) | 07 |
| Cost control | [Controlling costs](https://docs.cloud.google.com/bigquery/docs/controlling-costs) · [Labels](https://docs.cloud.google.com/bigquery/docs/labels-intro) · [Parameterized queries](https://docs.cloud.google.com/bigquery/docs/parameterized-queries) · [BigQuery ML pricing](https://cloud.google.com/bigquery/pricing#bqml) | 07 |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| Tier 1 | NotebookLM `Scikit-Learn: Supervised Learning & Examples` (`e0e1812b-a97e-4234-840a-c25fd8a04028`) | The learning path from nearest neighbours to linear models, trees and ensembles, and the bias–variance examples (OLS vs ridge, a single tree vs bagging). The gallery examples notebook 03 rebuilds: permutation importance vs MDI, random forests vs histogram gradient boosting and monotonic constraints, with the key parameters of `HistGradientBoostingClassifier`, `permutation_importance` and `PartialDependenceDisplay`. The Display classes used for boundaries, partial dependence and validation curves (01, 03, 05). One answer cited no sources and claimed that `early_stopping="auto"` switches on whenever `X_val` is passed; scikit-learn 1.9.1 ignores `X_val` on 10,000 rows or fewer, so notebook 03 demonstrates and asserts the measured behaviour (Tier 2) |
| Tier 1 | NotebookLM `Scikit-Learn: Release Notes, Dev & Applications` (`9aaa2c80-cb83-4671-a340-343b4898c25a`) | Which release added what: `monotonic_cst` for trees and forests (1.4); `TunedThresholdClassifierCV` and `FixedThresholdClassifier` (1.5); `FrozenEstimator` and missing-value support in Extra-Trees (1.6); `X_val` / `y_val` for HGB early stopping and `RocCurveDisplay.from_cv_results` (1.7); temperature calibration and the deprecation of `penalty` (1.8); `sklearn.callback` (`ScoringMonitor`, `ProgressBar`), `metric_at_thresholds` and `PrecisionRecallDisplay.from_cv_results` (1.9) (02–05) |
| Tier 1 | NotebookLM `Scikit-Learn: Core & User Guides` (`ab0f0742-b5e2-4615-840a-3abea3d77ff7`) | `cross_validate`, grouped and time-ordered splitters (`GroupKFold`, `StratifiedGroupKFold`, `TimeSeriesSplit`), `GridSearchCV` vs `HalvingRandomSearchCV`, learning and validation curves, `DummyClassifier` baselines, preprocessing inside `Pipeline` + `ColumnTransformer` with `set_output(transform="pandas")`, the user guide's data-leakage pitfalls and nested cross-validation (05) |
| Tier 1 | NotebookLM `Scikit-Learn: Preprocessing, Pipelines & Metrics` (`cfcd4add-daa0-4799-a6bb-4d71b6f521bc`) | The metric Display classes and their `from_estimator` / `from_predictions` factories (04, 05) |
| Tier 1 | NotebookLM `Google ADK + AI Engineering` (`d62a5c59-f34a-41f2-b678-0a98c6c50a5f`) | Putting a cheap classifier in front of an LLM: routing by query complexity ("for simple questions, don't reason"), fallback and escalation, model-tier routing, tracking p50/p95 latency and cost per request, the literature's example of a large model at 99% and 2.0 s against a small task model at 97% and 0.1 s, and teacher–student distillation (06, 🧩 06, 🎯). The answer named its sources in the text but returned no citations; every number notebook 06 reports about its own router is measured, on synthetic data with illustrative prices |
| Tier 1 | NotebookLM `Building LLMs` (`ac67d8d6-58c1-4a3c-b4f9-44d2281de43c`) | Reward models as supervised learners, and sampling temperature as logits divided by T (04's temperature link, 06's answer judge) |
| Tier 1 | NotebookLM `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`) | BigQuery ML model types. `TRANSFORM` storing its statistics in the model and replaying them in `ML.EVALUATE` and `ML.PREDICT`. The outputs of `ML.EVALUATE` and the `predicted_<label>_probs` column, `top_k_features` in `ML.EXPLAIN_PREDICT`, and `enable_global_explain` for `ML.GLOBAL_EXPLAIN`. `NUM_TRIALS` with `HPARAM_RANGE` / `HPARAM_CANDIDATES`, `VIZIER_DEFAULT`, `ML.TRIAL_INFO`, and `ML.PREDICT` using the optimal trial (07) |
| Tier 2 | Official documentation (table above), web search and the installed libraries | Every API call was run against the installed versions: scikit-learn 1.9.1, NumPy 2.5.3, pandas 3.0.6, SciPy 1.18, bigframes 2.51.0 and google-cloud-bigquery 3.46.2. Every from-scratch method has a parity check against its library twin. Web searches checked the BigQuery ML data-split and `TRANSFORM` options, `AI.CLASSIFY`, BigQuery ML pricing, the dataset licenses and the papers linked in each notebook's 📚 Go deeper section |
| Tier 3 | Pre-training memory | Pedagogy, analogies, glue code, and the design of the synthetic datasets (fraud transactions, chat sessions, support tickets) and of the break-it scenarios. Every number quoted in the notebooks and in this README is computed by a notebook or a solution script, not recalled |

The Tier 1 facts reached the notebooks through the build's NotebookLM digests. Notebook 07 has been linted but not yet
executed: its BigQuery behaviour, including how `TRANSFORM` passes extra columns through, the data split under
hyperparameter tuning and the SQL form of `AI.CLASSIFY` used in its challenges, will be verified against a live project
in Phase 6. The LLM answers used by notebook 06, its challenges and the mini-project are synthetic, and every price is
illustrative.

## Go deeper in this repository

- [`../03-unsupervised-learning/`](../03-unsupervised-learning/) — the next folder: structure in data without labels.
  Its mini-project closes the loop with this one by training a supervised router on clusters that an LLM has named.
- [`workshops/machine-learning/`](../../workshops/machine-learning/) — more scikit-learn exercises on every topic here:
  [02 · feature engineering and pipelines](../../workshops/machine-learning/02-feature-engineering-and-pipelines/),
  [03 · regression and optimization](../../workshops/machine-learning/03-regression-optimization-and-time-series/),
  [04 · classification](../../workshops/machine-learning/04-classification-and-algorithmic-foundations/),
  [05 · ensembles, boosting and decision thresholds](../../workshops/machine-learning/05-ensembles-boosting-and-decision-thresholds/)
  and [07 · evaluation, benchmarking and explainability](../../workshops/machine-learning/07-evaluation-benchmarking-and-explainability/).
- [`demos/adk-model-routing/`](../../demos/adk-model-routing/) — rule-based, LLM-based and semantic model routing
  between Gemini model tiers in Google ADK: notebook 06's tier router inside a real agent.
- [`workshops/bigquery-ai-ml-bigframes/`](../../workshops/bigquery-ai-ml-bigframes/) — a full workshop on BigQuery AI,
  BigQuery ML and BigFrames. Its
  [module 04](../../workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/) goes further with
  tabular BigQuery ML, TabFM, and explainability, as in notebook 07.
