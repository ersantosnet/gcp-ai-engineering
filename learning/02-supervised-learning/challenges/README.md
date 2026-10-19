# 🧩 Folder 02 challenges — Supervised Learning

> Every notebook ends with two 🧩 challenges. Each one asks you to extend a model you built from scratch, or to
> answer a question the notebook left open, and to prove the result with a parity check or a confidence interval.
> The folder closes with a 🎯 mini-project that strings everything together: a support-ticket router that puts a
> classic model in front of an LLM.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 mini-project](#-mini-project--ticket-triage-router), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 | Distance-weighted kNN | kNN regression with and without scaling | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 10 s |
| 02 ⚡ | Elastic-net coordinate descent | Newton/IRLS logistic regression | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 35 s |
| 03 | Log-loss boosting from scratch | Extra-Trees vs random forest on Adult | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 20 s |
| 04 | Sigmoid vs isotonic vs temperature | Highest recall at precision ≥ 0.9 | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 40 s |
| 05 ⚡ | Nested cross-validation by hand | `StratifiedGroupKFold` and per-user slices | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 1.5 min |
| 06 ⚡ | Distil the teacher | Calibrate, then threshold | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 15 s |
| 07 ☁️ | Notebook 04's cost-based threshold, in SQL | Notebook 06's cascade, in SQL | hints only (needs a billed project) | — |
| 🎯 | Mini-project: ticket triage router | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 10 s |

```bash
cd learning
uv run --offline python 02-supervised-learning/challenges/solutions/01_solutions.py
# … one script per notebook; they all run with the default dependencies (no extra uv group)
uv run --offline python 02-supervised-learning/challenges/solutions/mini_project_reference.py
```

The scripts read Adult and California Housing from the local cache under `learning/.cache/`. On a fresh clone,
download them once with `uv run python shared/tools/prefetch.py --folders 02` (this step needs the network); the
breast-cancer data ships with scikit-learn.

Every script is **standalone**: it re-implements the few notebook functions it needs, so you can read it top to bottom.
It prints what it finds, **asserts** it (the script fails loudly if a number drifts), and ends with
`✅ Notebook NN challenge solutions passed`. One helper is shared: `06_solutions.py` and the mini-project import
[`ticket_router_data.py`](solutions/ticket_router_data.py), a copy of notebook 06's dataset cell. Both read the LLM's
answers from the committed **synthetic** fixture `learning/shared/fixtures/llm/02_ticket_router.jsonl` through
`learnkit.llm`, so they need no network and cost nothing. Run `ticket_router_data.py` on its own to self-check the
splits and the fixture coverage. Only the mini-project saves a figure, under `learning/.cache/artifacts/02/`
(git-ignored, so nothing lands in the repository).

---

## 01 · kNN from scratch

[Open the notebook](../01_knn_from_scratch.ipynb) · [reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — Distance-weighted kNN

> Extend `KNNFromScratch` with `weights="distance"` (each neighbour votes with weight 1 / distance; a query that
> coincides with training points uses only those exact matches) and prove identical predictions and `predict_proba`
> within 1e-12 against `KNeighborsClassifier(weights="distance", algorithm="brute")` for k = 5 and 15.

<details><summary>💡 Hints</summary>

- Your top-k step returns *squared* distances. Take `np.sqrt` before inverting: scikit-learn weights by 1 / Euclidean
  distance, not 1 / squared distance.
- Replace the vote count by a weighted sum per class, for example with
  `np.add.at(votes, (rows, class_of_neighbour), weights)`. Divide each row by its total to get `predict_proba`.
- Exact matches: `1 / 0` gives `inf`. For every row that contains an infinite weight, set the exact matches to 1 and
  the other neighbours to 0. That is scikit-learn's rule. Test it on a three-point toy set, including two exact
  matches with different labels.
- Parity needs the same neighbours. Keep continuous features (no distance ties) and compare on the notebook's
  two-moons test set.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Predictions are identical on all 1,000 two-moons test points for k = 5 and k = 15, and `predict_proba` matches with
  a largest difference of exactly 0, not just within 1e-12.
- The exact-match rule passes its toy tests: a query that sits on two training points with different labels gets
  50/50.
- Distance weighting does not help on this data. Test accuracy is 0.882 (uniform) vs 0.879 (distance) at k = 5, and
  0.903 vs 0.888 at k = 15. The 1 / distance weights let the closest few points dominate, which shrinks the effective
  neighbourhood, and the notebook already showed that small neighbourhoods overfit the noisy moons.

</details>

### 🧩 Challenge 2 — kNN regression with and without scaling

> Write a from-scratch kNN regressor (the mean of the k neighbours' targets) for California Housing, match
> `KNeighborsRegressor(algorithm="brute")` to 1e-12, then compare test RMSE on raw versus standardized features with a
> paired bootstrap 95 % CI.

<details><summary>💡 Hints</summary>

- Reuse `pairwise_sq_dists` and the top-k selection from the notebook. The prediction is
  `y_train[neighbours].mean(axis=1)`.
- Process the test rows in chunks. On the full dataset, the distance matrix would hold about 68 million float64 values
  (≈ 545 MB). The reference solution samples 8,000 training and 2,000 test rows and uses k = 10.
- Fit the scaler on the training rows only. On the library side, `make_pipeline(StandardScaler(),
  KNeighborsRegressor(...))` does that for you.
- Score both models on the *same* test rows, so you can use
  `learnkit.stats.paired_bootstrap(root_mean_squared_error, y_test, pred_raw, pred_scaled)`. Add a predict-the-mean
  baseline as the reference point.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Both versions match scikit-learn exactly (largest difference 0), on raw and on standardized features.
- Test RMSE, in units of \$100k: predict-the-mean baseline 1.155, raw kNN 1.105, standardized kNN **0.624**.
  Standardizing lowers the RMSE by 0.481 (95% CI 0.445 to 0.520).
- Why raw kNN barely beats the baseline: `Population` has a standard deviation of about 1,146 and supplies 99.99% of
  the raw feature variance. The "nearest" districts are simply those with a similar head count. Notebook 01 saw the
  same effect with `fnlwgt` on Adult.

</details>

---

## 02 ⚡ · Linear and logistic regression from scratch

[Open the notebook](../02_linear_and_logistic_regression_from_scratch.ipynb) · [reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — Elastic-net coordinate descent

> Extend `lasso_cd` to the elastic-net objective (1/(2n))‖y − b − Xw‖² + α·ρ·‖w‖₁ + ½·α·(1 − ρ)·‖w‖² with
> ρ = `l1_ratio`, and match `ElasticNet(alpha, l1_ratio, tol=1e-10, max_iter=100_000)` within 1e-4 on the standardized
> California data for `l1_ratio` = 0.2, 0.5 and 0.8 (same zero pattern too).

<details><summary>💡 Hints</summary>

- Write the objective for one coordinate with all the others fixed. The L2 term only adds curvature, so the update
  becomes `w_j = S(x_jᵀ r_(−j) / n, α·ρ) / (‖x_j‖² / n + α·(1 − ρ))`, where `S` is the notebook's soft-threshold
  and `r_(−j)` is the residual without feature j.
- Center X and y first, so the intercept drops out of the loop. Recover it at the end as `b = ȳ − x̄ᵀw`.
- Keep the residual vector up to date as you change each coordinate: add the old contribution back, then subtract
  the new one. Recomputing `y − Xw` for every coordinate is d times slower.
- Two free sanity checks: `l1_ratio = 1` must reproduce your lasso, and `l1_ratio = 0` must equal
  `Ridge(alpha=n·α)`, because the two estimators scale the penalty differently.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The coefficients match `ElasticNet` within 2.2e-10, far inside the 1e-4 tolerance, and the zero patterns are
  identical: 2, 4 and 5 of the 8 coefficients are exactly 0 for `l1_ratio` = 0.2, 0.5 and 0.8. More L1 means more
  exact zeros.
- Both limits check out. `l1_ratio = 1` is the lasso (largest difference 4.8e-13), and `l1_ratio = 0` is ridge with
  α_ridge = n·α (2.6e-12).

</details>

### 🧩 Challenge 2 — Newton/IRLS logistic regression

> Replace gradient descent by Newton's method (Hessian Aᵀ diag(p(1 − p)) A / n + λ·diag(0, 1, …, 1)), show that on
> the breast-cancer split it reaches a step below 1e-10 within a dozen iterations (gradient descent ran 5 000) with the
> error roughly squaring at each final step, and match the train log-loss of `LogisticRegression(C=1.0, tol=1e-10)`
> within 1e-6.

<details><summary>💡 Hints</summary>

- One Newton step solves `H · step = gradient` with `np.linalg.solve`. Never invert H. The gradient is
  `Aᵀ(p − y) / n + λ·diag(0, 1, …, 1)·θ`.
- Use the notebook's translation λ = 1/(C·n): `C=1.0` means λ = 1/n for your mean-loss objective. The 0 in the
  diagonal leaves the intercept unpenalized, as scikit-learn does.
- Standardize the features on the training rows, as in the notebook.
- Print `max |step|` at every iteration. Quadratic convergence shows up as the exponent roughly doubling near the end.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Newton's step sizes are 0.75, 0.30, 0.48, 0.92, 0.33, 0.16, 0.025, 6.3e-4, 6.0e-7 and 6.1e-13. The step drops below
  1e-10 after **10 iterations**; the notebook's gradient descent was still 9.5e-3 away after 5,000.
- The first steps are large and uneven. Newton's method only converges quadratically once it is close to the optimum,
  and then it does: each of the last three steps is at most 10 × the square of the previous one.
- Train and test log-loss match `LogisticRegression(C=1)` within 2.7e-9, and the coefficients within 6.4e-7.

</details>

---

## 03 · Trees, forests and boosting

[Open the notebook](../03_trees_forests_and_boosting.ipynb) · [reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — Log-loss boosting from scratch

> Extend `fit_boosting` to binary classification: start from the log-odds of the positive rate, fit each
> `DecisionTreeRegressor` to the residuals `y − p`, then replace every leaf value by the Newton step
> Σ(y − p) / Σ p(1 − p). Match `GradientBoostingClassifier`'s `predict_proba` (atol 1e-8; hint: compute `y − p` as
> `(y·e − (1 − y)) / (1 + e)` with `e = exp(−F)`, like scikit-learn — last-bit noise otherwise breaks ties between
> features differently) and show that the training log-loss falls.

<details><summary>💡 Hints</summary>

- Keep a raw score F per row, starting at `logit(y.mean())`, and convert it with p = sigmoid(F) only when you need
  probabilities.
- Each round: fit `DecisionTreeRegressor(max_depth=3)` to the residuals, find each row's leaf with `tree.apply(X)`,
  overwrite each leaf's value with Σ(y − p) / Σ p(1 − p), and add ν × leaf value to F. Store the leaf values: you need
  them again at prediction time.
- Create one random generator with `check_random_state(0)` and pass that same object to every tree, as scikit-learn
  does. It decides the order in which tied features are tried.
- `GradientBoostingClassifier.train_score_` stores the binomial deviance, which is 2 × the log-loss. Compare it with
  your curve × 2.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- On the breast-cancer split (398 training and 171 test rows), the predictions are **bit-identical** to
  `GradientBoostingClassifier`: the largest difference is 0 on both training and test probabilities, and 2 × the
  training log-loss matches `train_score_` within 3.6e-16.
- The training log-loss falls at every one of the 100 rounds, from 0.660 to 0.0014. The test log-loss is 0.162,
  against 0.661 for the prior, and test accuracy is 0.942 (95% CI 0.906 to 0.977).
- Ablation: with the residuals computed as `y − expit(F)`, 19 of the 171 test probabilities differ from scikit-learn,
  by up to 0.11. When two features split a node identically, they are tied, and last-bit noise decides which one the
  tree asks.

</details>

### 🧩 Challenge 2 — Extra-Trees vs random forest on Adult

> Let missing categories reach the trees as NaN (`OrdinalEncoder(encoded_missing_value=np.nan)`;
> `ExtraTreesClassifier` supports NaN since 1.6) and compare `ExtraTreesClassifier` with `RandomForestClassifier`:
> fit time, test accuracy and ROC-AUC with a paired bootstrap 95 % CI of the difference.

<details><summary>💡 Hints</summary>

- Turn categories into ordinal codes and keep missing *and* unseen categories as NaN:
  `OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=np.nan, encoded_missing_value=np.nan)` inside a
  `ColumnTransformer` with `remainder="passthrough"`. Both forests accept NaN, so you need no imputer.
- Time only the `fit` call with `time.perf_counter()`, and give both forests the same `n_estimators` and `n_jobs`.
- Score both forests on the same test rows, then use `learnkit.stats.paired_bootstrap` for the accuracy and ROC-AUC
  differences.
- In FAST_MODE, a subsample of 15,000 training and 6,000 test rows keeps the run short.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- 1,957 missing training cells reach the trees as NaN. On the reference machine:

  | Forest | Fit time | Test accuracy | Test ROC-AUC |
  | :--- | :---: | :---: | :---: |
  | Random forest | 2.17 s | 0.8645 | 0.9152 |
  | Extra-Trees | 1.52 s | 0.8565 | 0.9110 |

- Extra-Trees − random forest: accuracy −0.0080 (95% CI −0.0130 to −0.0033) and ROC-AUC −0.0042 (95% CI −0.0066 to
  −0.0016). Both intervals exclude 0, so on this data the random forest is slightly but genuinely better.
- Extra-Trees trains 1.4× faster. It draws one random threshold per candidate feature instead of scanning every
  sorted cut, although it grows deeper trees.

</details>

---

## 04 · Metrics, thresholds and calibration

[Open the notebook](../04_metrics_thresholds_and_calibration.ipynb) · [reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — Sigmoid vs isotonic vs temperature

> On the Adult booster from Build 4, fit `CalibratedClassifierCV(FrozenEstimator(booster), method=...)` with
> `"sigmoid"`, `"isotonic"` and `"temperature"` on the calibration split; compare their test Brier scores with paired
> bootstrap 95% CIs, and check which of the three leave ROC-AUC unchanged.

<details><summary>💡 Hints</summary>

- `FrozenEstimator(booster)` tells `CalibratedClassifierCV` not to refit the booster. Each calibrator then learns
  only from the calibration split you pass to `fit`.
- Reuse Build 4's splits and booster, and score all four probability vectors (raw plus three calibrated) on the same
  test rows, so a paired bootstrap of the Brier differences is valid.
- A strictly increasing map keeps the ranking, and therefore ROC-AUC. A map that is only non-decreasing can merge
  different scores into ties, and ties move ROC-AUC. Count the distinct values of each probability vector with
  `np.unique(p).size`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Test Brier score: raw booster 0.1126 → sigmoid 0.1015, isotonic 0.1020, temperature 0.1018. Every calibrator beats
  the raw booster beyond noise, by about 0.011 (each 95% CI excludes 0), and log-loss falls from 0.422 to 0.318–0.321.
- The three methods are within 0.0004 of each other, less than a tenth of the smallest gain. Isotonic − temperature is
  +0.0002 (95% CI −0.0003 to +0.0007).
- Sigmoid and temperature keep ROC-AUC at exactly 0.9022. Isotonic maps 14,625 distinct scores onto 104 steps, and the
  ties cost 0.0004 of AUC.
- Calibrating at all matters far more than the choice of method. Even with 10,257 calibration rows, the flexible
  isotonic map does not beat the one- and two-parameter maps, so start with temperature or sigmoid.

</details>

### 🧩 Challenge 2 — Highest recall at precision ≥ 0.9

> With out-of-fold fraud scores on the training set (`cross_val_predict`), use `metric_at_thresholds` (or your
> `counts_at_thresholds`) to find the threshold with the highest recall subject to precision ≥ 0.9; then report test
> precision and recall at that threshold with bootstrap 95% CIs.

<details><summary>💡 Hints</summary>

- Out-of-fold scores come from `cross_val_predict(model, X_train, y_train, cv=StratifiedKFold(5, shuffle=True,
  random_state=42), method="predict_proba")[:, 1]`. Every training row is scored by a model that never saw it.
- `metric_at_thresholds(y, scores, metric)` returns `(values, thresholds)`, with the thresholds sorted from high to
  low. `confusion_matrix_at_thresholds` returns the four counts at every threshold, and precision and recall follow
  from them.
- Among the thresholds with precision ≥ 0.9, take the one with the highest recall. Then refit on the whole training
  set, as `TunedThresholdClassifierCV` does, and touch the test set once.
- Count how many test transactions your threshold flags. A precision measured on a few dozen flags has a wide CI. How
  many flags would you need to check 0.9 to within ±0.03?

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Out of fold, the chosen threshold is 0.798: precision 0.910 and recall 0.386 (81 of 210 frauds caught, 8 false
  alarms). The default 0.5 gives 0.835 and 0.457.
- On the test set, the threshold flags 37 of 9,000 transactions: precision 0.865 (95% CI 0.74 to 0.97) and recall
  0.356 (95% CI 0.26 to 0.45). The point estimate misses 0.9, but with 37 flags the test set can neither confirm nor
  reject the target.
- Checking precision ≥ 0.9 to within ±0.03 takes about 385 flags (0.9 · 0.1 · (1.96 / 0.03)²). The threshold was also
  chosen to *just* meet the constraint on one sample (the winner's curse). Leave a margin, for example a target of
  0.92, and monitor precision after launch.

</details>

---

## 05 ⚡ · Generalization, cross-validation and model selection

[Open the notebook](../05_generalization_cv_and_model_selection.ipynb) · [reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — Nested cross-validation by hand

> Write the outer loop of nested cross-validation yourself (outer `StratifiedKFold(5)`, inner `GridSearchCV` over
> `LogisticRegression(C=…)` on Adult), check it matches `cross_val_score(GridSearchCV(...), ...)` exactly with the same
> splits, and measure how optimistic the non-nested `best_score_` is (with a bootstrap CI).

<details><summary>💡 Hints</summary>

- For each `train_idx, test_idx` of the outer splitter, fit a fresh `GridSearchCV` on the outer-training rows only.
  Then score its refit winner on the outer-test rows with the same scorer, `get_scorer("roc_auc")`.
- Exact equality needs identical splits. Fix `random_state` on both the outer and the inner splitter, and keep the
  preprocessing inside the `Pipeline`.
- Optimism is the non-nested `best_score_` minus the nested estimate. On a single split it can be 0 or even negative,
  so repeat over several outer seeds and bootstrap the mean.
- A stratified sample of 2,000 rows keeps the run short.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The by-hand outer-fold AUCs, [0.909, 0.886, 0.908, 0.894, 0.889], equal `cross_val_score(GridSearchCV(...))`
  exactly (largest difference 0).
- Over 8 random outer splits, the non-nested `best_score_` averages 0.8973, against 0.8971 for nested CV: an optimism
  of 0.0001 (95% CI 0.0000 to 0.0003). On 6 of the 8 splits, every inner search picked the non-nested winner, so the
  two estimates coincide exactly.
- The bias is tiny here because the six values of C score almost the same. It grows with the number and diversity of
  candidates and shrinks with more data: the notebook's best-of-50 lab measured +1.9 points. Report the nested (or
  locked-test) number, not `best_score_`.

</details>

### 🧩 Challenge 2 — `StratifiedGroupKFold` and per-user slices

> On the 👍 sessions data, build stratified group folds, check that no user crosses the split and that the 👍 rate of
> every test fold stays within 5 points of the overall rate; then report out-of-fold AUC per user-activity slice
> (light / medium / heavy users) with bootstrap CIs.

<details><summary>💡 Hints</summary>

- `StratifiedGroupKFold(5, shuffle=True, random_state=42).split(X, y, groups=user_id)` yields the folds. For each
  fold, check that the training users and the test users share no one.
- Collect out-of-fold scores, so every session is scored by a model that never saw its user. Then slice the users by
  activity (sessions per user), for example into thirds.
- Resample *users*, not sessions, for every CI (a cluster bootstrap, as in the notebook). Check that each slice has
  enough positives, say 30 or more, before you trust its interval.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- 2,996 sessions from 150 users, with a 👍 rate of 0.395. Every test fold (29–31 users) stays within 0.9 points of the
  overall rate, and no user is on both sides of any split.
- The out-of-fold ROC-AUC is 0.665 (95% CI 0.636 to 0.691), as modest as in the notebook.
- By slice: light users (46 users, 9–17 sessions each) 0.623, medium users (49, 18–21) 0.701, heavy users (55, 22–32)
  0.661. Heavy − light is +0.038 (95% CI −0.037 to +0.111): no evidence of a difference.
- The generator draws each user's behaviour independently of how active the user is, so all three slices share the
  same true AUC. Singling out the best-looking slice (medium, 0.701) after looking is the best-of-N trap again. Slice
  comparisons need many more *users*, not more sessions per user.

</details>

---

## 06 ⚡ · Supervised learning for AI engineers

[Open the notebook](../06_supervised_learning_for_ai_engineers.ipynb) · [reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Distil the teacher

> Label the first 32 shifted tickets with the LLM's (fixture) answers, retrain the router on the 300 training tickets
> plus those 32 pseudo-labelled ones (same hyperparameters), and measure on the *other* 32 shifted tickets: router
> accuracy and escalation rate at τ\* before vs after, with bootstrap 95 % CIs. Confirm that in-distribution test
> accuracy did not drop.

<details><summary>💡 Hints</summary>

- Split the 64 shifted tickets into a harvest half (the first 32) and a hold-out half (the last 32). Drop unusable
  LLM replies (`None`) from the harvest.
- Retrain with the tuned router's `best_params_`. Do not re-tune on the pseudo-labels.
- Keep τ\* as chosen on validation. Compare before and after on the *same* hold-out tickets with
  `learnkit.stats.paired_bootstrap`, then repeat the comparison on the 200 test tickets.
- A more realistic variant: production logs only contain LLM answers for the tickets the router *escalated*. Retrain
  on those alone and compare.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- 31 of the 32 LLM replies are usable, and 90.3% of the pseudo-labels are correct. You can check this only because
  the data are synthetic.
- On the other 32 shifted tickets at τ\* = 0.75, router accuracy rises from 0.438 to **0.813** (+0.375, 95% CI +0.156
  to +0.594), and the escalation rate falls from 78% to **34%** (−0.44, 95% CI −0.69 to −0.22). In-distribution test
  accuracy does not drop (+0.005, 95% CI 0.000 to +0.015).
- Escalated-only variant (23 labelled tickets): accuracy +0.219 (95% CI −0.06 to +0.50), which is not beyond noise on
  32 hold-out tickets, while escalation still falls (−0.34, 95% CI −0.59 to −0.09). Fewer labels teach less, so keep
  harvesting.

</details>

### 🧩 Challenge 2 — Calibrate, then threshold

> Wrap the router in `CalibratedClassifierCV(method="temperature")`, compare validation log-loss before and after,
> re-pick τ\* on validation and report the cascade's test accuracy and escalation rate. Does temperature scaling change
> which tickets are escalated, or only the number τ\* that selects them?

<details><summary>💡 Hints</summary>

- Fit the temperature on out-of-fold scores of the *training* tickets:
  `CalibratedClassifierCV(clone(router), method="temperature", ensemble=False, cv=StratifiedKFold(5, ...))`. Validation
  then stays untouched for the log-loss comparison and for picking τ\*.
- Check your understanding: for this 8-intent router, the calibrated probabilities equal
  `softmax(beta_ · router.decision_function(X))`, with the fitted `beta_` on the calibrator and T = 1 / beta_.
- Dividing every logit by the same T never changes the argmax, so the predicted intents stay the same. Compare the
  escalated sets with a Jaccard overlap and the confidence rankings with Spearman's ρ.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The fitted temperature is T = 0.759. It is below 1, so it *sharpens* the router. Validation log-loss falls from
  0.1792 to 0.1572 (−0.022, 95% CI −0.036 to −0.006).
- τ\* moves from 0.75 to 0.875, but the test cascade barely changes: accuracy 0.945 vs 0.940, escalation 11.0% vs
  10.5%.
- The escalated sets overlap with a Jaccard index of 0.95 (22 vs 21 tickets), and the confidence rankings have a
  Spearman ρ of 0.999. With the same budget of 22 escalations, 21 of the 22 tickets are identical. Temperature scaling
  mainly changes the number τ\*, not which tickets are escalated.

</details>

---

## 07 ☁️ · Scale it on Google Cloud: supervised learning in BigQuery ML

[Open the notebook](../07_scale_on_gcp_bigquery_ml.ipynb) · there is no reference script, because it would need a billed
project. Both challenges reuse what the notebook has already created: the logistic-regression model `LOGREG_MODEL`,
the split table `SPLIT_VIEW` and the stored Gemini answers in `LLM_TABLE`. Do them **before** you run the 🧹 Cleanup
cell. Each costs cents: Challenge 1 runs a few small `ML.*` queries, and Challenge 2 makes no new Gemini calls until
its last, optional step.

> [!NOTE]
> The SQL and Python below are **sketches** that show the building blocks. Like notebook 07 itself, they have not been
> run in CI. Dry-run each query first, and read the error message if BigQuery rejects it.

### 🧩 Challenge 1 — Notebook 04's cost-based threshold, in SQL

> Suppose a missed high earner (a false negative) costs 5 and a false alarm costs 1 (illustrative numbers). Compute the
> cost at every threshold of `ML.ROC_CURVE` on the **eval** rows, pick the cheapest threshold `t`, then score the test
> rows with `ML.PREDICT(MODEL …, (…), STRUCT(t AS threshold))` and compare the total test cost with the 0.5 threshold,
> with a paired bootstrap CI on the difference.

<details><summary>💡 Hints</summary>

- `ML.ROC_CURVE` returns one row per threshold with `true_positives`, `false_positives`, `true_negatives` and
  `false_negatives`, so the cost is a single expression:

  ```sql
  SELECT threshold, 5 * false_negatives + 1 * false_positives AS cost
  FROM ML.ROC_CURVE(MODEL `{LOGREG_MODEL}`,
                    (SELECT * EXCEPT (split) FROM `{SPLIT_VIEW}` WHERE split = 'eval'))
  ORDER BY cost
  LIMIT 5
  ```

- Score the test rows at the cheapest threshold with
  ``ML.PREDICT(MODEL `{LOGREG_MODEL}`, ({TEST_ROWS}), STRUCT(t AS threshold))``. Here `t` comes from your own query,
  not from a user. A value typed by a user would need a query parameter instead (Self-check question 5).
- You already hold the test probabilities in `test_pred` (`p_over_50k`), so you can also compare locally. Compute each
  row's cost (5 for a missed high earner, 1 for a false alarm) at `t` and at 0.5, then run
  `learnkit.stats.paired_bootstrap` on the same rows.
- Sanity check with notebook 04's Bayes rule. If the probabilities are calibrated, the cheapest threshold is
  1 / (1 + 5) ≈ 0.17. If your `t` lands far from it, ask whether the model is calibrated.

</details>

### 🧩 Challenge 2 — Notebook 06's cascade, in SQL

> Reuse the stored `llm_label` column (no new Gemini calls): send a row to the LLM only when the logistic regression's
> probability lies inside an uncertainty band `[low, high]`. Choose the band on one half of the sample, then report
> accuracy and the share escalated on the other half, with bootstrap CIs, against the classifier alone and the LLM
> alone. Finish with the query that would call `AI.CLASSIFY` only for the uncertain rows of a new batch.

<details><summary>💡 Hints</summary>

- `LLM_TABLE` holds the sampled test rows with their `profile` text and the stored `llm_label`. Score it with the
  trained model, and split it into two halves by hashing:

  ```sql
  SELECT
    income_bracket,
    llm_label,
    (SELECT p.prob FROM UNNEST(predicted_income_bracket_probs) AS p WHERE p.label = '>50K') AS p_over_50k,
    MOD(ABS(FARM_FINGERPRINT(profile)), 2) AS half
  FROM ML.PREDICT(MODEL `{LOGREG_MODEL}`, (SELECT * FROM `{LLM_TABLE}`))
  ```

- Read the result into pandas once and sweep the bands locally on half 0. The cascade answers with `llm_label` when
  `low ≤ p ≤ high` and the call succeeded, and with the classifier's `p ≥ 0.5` otherwise. Choose the band by accuracy
  at a fixed escalation budget, or by an illustrative cost per call as in notebook 06. Then measure it once on half 1.
- With `FAST_MODE=1`, `LLM_TABLE` has 200 rows, so each half holds about 100 and the intervals are wide. With
  `FAST_MODE=0` it has 1,000 rows.
- For the production query, materialize the uncertain rows first, then classify only those. A BigQuery DataFrames
  sketch, where `NEW_BATCH_SQL` builds the same `profile` column as the notebook's `SAMPLE_SQL`:

  ```python
  SCORED_SQL = f"""
  SELECT profile,
         (SELECT p.prob FROM UNNEST(predicted_income_bracket_probs) AS p WHERE p.label = '>50K') AS p_over_50k
  FROM ML.PREDICT(MODEL `{LOGREG_MODEL}`, ({NEW_BATCH_SQL}))
  """
  scored = bpd.read_gbq(SCORED_SQL)
  uncertain = scored[(scored["p_over_50k"] >= LOW) & (scored["p_over_50k"] <= HIGH)].cache()  # materialized
  uncertain["llm_label"] = bbq.ai.classify((INSTRUCTIONS, uncertain["profile"]), [">50K", "<=50K"],
                                           endpoint=GEMINI_MODEL)
  ```

- Count the uncertain rows before you write the result, and check the job statistics (or `INFORMATION_SCHEMA.JOBS`,
  filtered by the `learning-folder` label) to confirm that the number of Gemini calls matches. In a single SQL
  statement, whether a `WHERE` clause around `AI.CLASSIFY` stops the calls for the filtered rows depends on the query
  plan. Materializing first removes the doubt. For a pure-SQL version, check the argument syntax on the
  [`AI.CLASSIFY` reference page](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify).

</details>

---

## 🎯 Mini-project — Ticket triage router

> **Ship a support-ticket router that tries a classic model first, escalates low-confidence tickets to an LLM, and
> justifies its escalation threshold with a cost-versus-quality curve.** Deliver four things:
>
> 1. **The router:** a trained classifier, compared with baselines, plus an LLM fallback for every ticket whose
>    confidence is below a threshold τ.
> 2. **A cost-versus-quality curve** that sweeps τ on validation data and justifies your τ\*, with every cost assumption
>    written down.
> 3. **An honest test report:** accuracy, escalation share and cost per 1,000 tickets for classifier-only, LLM-only
>    and the cascade, with bootstrap 95% CIs.
> 4. **A one-page decision memo:** recommendation, evidence, risks (distribution shift) and the monitoring rule that
>    tells you when to re-tune.

**Time:** about 3–4 hours. **Format:** a notebook or a script, plus the curve and a `decision_memo.md`. Save outputs
with `learnkit.artifact_path("02", ...)`, which writes under the git-ignored `learning/.cache/artifacts/`. Never commit
real tickets or customer text.

### Steps

1. **Data and splits.** Use notebook 06's synthetic tickets: 300 training, 100 validation and 200 test tickets, plus
   64 shifted tickets about two products launched after training. [`solutions/ticket_router_data.py`](solutions/ticket_router_data.py)
   rebuilds them with `load_splits()`. You can also bring your own labelled text with a time-ordered split. Do not look
   at the test split until step 5.
2. **Baselines and the classifier.** Start with the most frequent class and keyword rules. Then tune TF-IDF + logistic
   regression with cross-validation on the training tickets only, scored by log-loss, because the cascade will trust
   the probabilities.
3. **The LLM fallback.** Get zero-shot labels through `learnkit.llm(...)`. The committed synthetic fixture
   `02_ticket_router` covers every validation, test and shifted ticket, so this step costs nothing and needs no
   network. Parse the replies robustly, and decide what an unusable reply means: fall back to the classifier, or count
   a misroute?
4. **The curve on validation.** Sweep τ from 0 (never escalate) to ∞ (always escalate). For each τ, record accuracy,
   the escalation share and an illustrative total cost: misrouted tickets plus LLM calls. Choose τ\* here. Write the
   prices down and label them illustrative.
5. **The honest test.** Touch the test split once. Report classifier-only, LLM-only and the cascade at τ\*, with
   bootstrap 95% CIs on accuracy, cost and the paired differences, and say which differences are beyond noise.
6. **Stress and shift.** How does τ\* move if an LLM call costs 10×, 100× or 1,000× more, and at what price does the
   cascade stop paying off? Replay the cascade on the shifted tickets. Then design an escalation-rate alarm, for
   example the validation share plus 3 binomial standard errors for the batch size, and show that it stays quiet on the
   test batch and fires on the shifted one.
7. **The memo.** One screen: recommendation, why this τ, the evidence with CIs, cost, risk, the monitoring rule and
   the caveats.

### Rubric

Score each row from 1 to 4. A score of 15 or more out of 20 means the folder's skills are solid.

| Criterion | 🌱 1 · Getting started | 🌿 2 · Developing | 🌳 3 · Proficient | 🏆 4 · Exemplary |
| :--- | :--- | :--- | :--- | :--- |
| **Classifier and baselines** | A classifier with no baseline, or one tuned on the test set | Baselines and a classifier, but hyperparameters chosen by hand on validation or test data | Most-frequent and rule baselines, then a TF-IDF + logistic-regression router tuned by cross-validation inside the training tickets | Also reads the errors by intent (confusion matrix), checks a parity or a hand-computed score, and explains which tickets the classifier gets wrong and why the LLM might not |
| **Cascade and threshold** | A fixed τ with no justification | A sweep of τ, but τ\* picked by eye or on the test set | τ\* minimizes a stated, illustrative cost on validation, and the curve shows accuracy, escalation share and cost | Also stress-tests τ\* against price changes, reports the break-even LLM price and handles unusable LLM replies explicitly |
| **Evidence** | Point estimates only | CIs on single numbers, but not on differences | Paired bootstrap CIs on the accuracy and cost differences, with an honest reading of which gains are beyond noise | Also separates validation claims from test claims (optimism), reports per-intent results with sizes, and estimates how many tickets would settle an open question |
| **Shift and monitoring** | Not addressed | Shifted tickets evaluated, but no monitoring rule | An escalation-rate alarm whose limit comes from validation and the batch size, quiet on test and firing on shift | Also proposes the response (harvest LLM labels, retrain, re-pick τ) and shows or estimates its effect, as in notebook 06's Challenge 1 |
| **Memo and reproducibility** | No memo, or code that only runs on the author's machine | A memo without numbers, or manual steps to rerun | One command reruns everything offline and seeded, with asserts. The memo states the recommendation, evidence, cost, risks and caveats | Fast (< 5 min in FAST_MODE). Every price is marked illustrative and lives in one constant, synthetic data are labelled as such, and a short README explains how to rerun with real prices and traffic |

### Reference solution

[`solutions/mini_project_reference.py`](solutions/mini_project_reference.py) applies these steps to notebook 06's
synthetic tickets, with the LLM answers from the synthetic fixture and **illustrative** prices: about \$0.000064 per
LLM call and \$0.40 per misrouted ticket.

<details><summary>🔎 What the reference solution finds</summary>

- **Router:** C = 100 with unigrams, chosen by 5-fold cross-validated log-loss on the 300 training tickets.
- **The curve on 100 validation tickets.** Never escalating (τ = 0) gives 0.93 accuracy at \$28.00 per 1,000 tickets.
  τ\* = 0.75 escalates 12% of tickets and reaches 0.98 at \$8.01. Always escalating gives 0.94 at \$24.06. At these
  prices, misrouted tickets, not LLM calls, dominate the cost.
- **Stress test.** τ\* stays at 0.75 until an LLM call costs 1,000× more, and drops to 0.275 (3% escalated) at
  3,000×. On test, the cascade stays cheaper than the classifier alone until one call costs about \$0.091 (1,409× the
  illustrative price). The validation estimate, \$0.167, was optimistic because the same 100 tickets chose τ\*.
- **Test (200 tickets, never used for any choice).** An unusable LLM reply counts as a misroute for LLM-only; the
  cascade falls back to the classifier.

  | Policy | Accuracy (95% CI) | Escalated | USD per 1,000 tickets (95% CI) |
  | :--- | :---: | :---: | :---: |
  | Classifier only | 0.920 (0.880–0.955) | 0% | 32.0 (18.0–48.0) |
  | LLM only | 0.885 (0.840–0.925) | 100% | 46.1 (30.0–64.1) |
  | Cascade, τ\* = 0.75 | **0.945** (0.910–0.970) | 11% | **22.0** (12.0–36.0) |

  The cascade beats the LLM alone on accuracy (+0.060, 95% CI +0.025 to +0.100) and on cost (−\$24.1 per 1,000
  tickets, 95% CI −40.1 to −10.1). Against the classifier alone, its gains are **not beyond noise** on 200 tickets:
  +0.025 accuracy (95% CI −0.010 to +0.060) and −\$10.0 (95% CI −24.0 to +4.0).
- **Shift (64 tickets about two new products).** The classifier alone falls to 0.453, and the cascade holds 0.875
  (+0.42, 95% CI +0.28 to +0.56) by escalating 77% of the tickets. The alarm (validation share + 3 binomial standard
  errors) stays quiet on the test batch (11.0% against a limit of 18.9%) and fires on the shifted batch (76.6% against
  24.2%).
- **Memo.** Ship the cascade at τ\* = 0.75: about 11% of traffic goes to the LLM, for 48% of the always-LLM cost per
  ticket, misroutes included. Alert on the escalation share. When the alarm fires, label the escalated tickets with
  the LLM, retrain (notebook 06, Challenge 1) and re-pick τ on fresh validation data.
- The curve is saved as `learning/.cache/artifacts/02/mini_project_cost_quality.png`.

</details>
