"""Solutions to the 🧩 challenges of 03_trees_forests_and_boosting.ipynb.

Run from learning/:  uv run --offline python 02-supervised-learning/challenges/solutions/03_solutions.py

Challenge 1 — log-loss gradient boosting from scratch, verified against GradientBoostingClassifier
(bit-identical once y − p is computed with scikit-learn's overflow-safe formula; an ablation shows why).
Challenge 2 — Extra-Trees vs random forest on Adult (NaN categories reach the trees), with paired
bootstrap 95 % CIs. No plots, no network after the first download (datasets are cached in learning/.cache).
"""

from __future__ import annotations

import math
import time

import learnkit  # first third-party import: points every cache (scikit-learn datasets, ...) at learning/.cache
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.compose import ColumnTransformer, make_column_selector
from sklearn.datasets import fetch_openml, load_breast_cancer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OrdinalEncoder
from sklearn.tree import DecisionTreeRegressor
from sklearn.utils import check_random_state


def accuracy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Share of correct predictions (shared by both challenges)."""
    return float(np.mean(np.asarray(y_true) == np.asarray(y_pred)))


# --------------------------------------------------------------------------------------------
# Challenge 1 — log-loss boosting from scratch
# --------------------------------------------------------------------------------------------
def negative_gradient(y: np.ndarray, raw: np.ndarray) -> np.ndarray:
    """y − p for the log-loss (p = sigmoid(raw)), computed the way scikit-learn's HalfBinomialLoss does.

    (y·e − (1 − y)) / (1 + e) with e = exp(−raw) never subtracts two numbers close to 1, so it stays exact
    when p ≈ 1. The naive `y - expit(raw)` differs only in the last bits — but that is enough to break exact
    ties between features that split a node identically in a different way (see the ablation below).
    `math.exp` is the C library's exp, the same function scikit-learn's compiled loss calls (`np.exp` may use
    a different SIMD implementation on some CPUs), so the residuals agree bit for bit on any platform.
    """
    e = np.array([math.exp(-v) for v in np.maximum(raw, -37.0)])  # clipped only to avoid overflow
    neg_gradient = (y * e - (1 - y)) / (1 + e)
    low = raw <= -37.0  # there p = exp(raw) to double precision
    neg_gradient[low] = y[low] - np.array([math.exp(v) for v in raw[low]])
    return neg_gradient


def fit_logloss_boosting(X: np.ndarray, y: np.ndarray, n_rounds: int = 100, learning_rate: float = 0.1,
                         max_depth: int = 3, random_state: int = 0, stable_gradient: bool = True) -> dict:
    """Binary gradient boosting for the log-loss with Newton-step leaf values (Friedman 2001).

    raw score F(x) = log-odds; p = sigmoid(F). Each round fits a regression tree to the negative
    gradient y − p, then replaces every leaf value by one Newton step Σ(y − p) / Σ p(1 − p).
    """
    y = np.asarray(y, dtype=float)
    init = float(logit(np.mean(y)))  # log-odds of the positive rate
    raw = np.full(len(y), init)
    tree_rng = check_random_state(random_state)  # one generator shared by all trees, like scikit-learn
    stages, train_losses = [], [log_loss(y, expit(raw))]
    for _ in range(n_rounds):
        residuals = negative_gradient(y, raw) if stable_gradient else y - expit(raw)
        tree = DecisionTreeRegressor(max_depth=max_depth, random_state=tree_rng).fit(X, residuals)
        leaf_of_row = tree.apply(X)
        leaf_values = {}
        for leaf in np.unique(leaf_of_row):
            in_leaf = leaf_of_row == leaf
            r = residuals[in_leaf]
            p = y[in_leaf] - r  # the leaf's probabilities, recovered from the residuals
            hessian = float(np.mean(p * (1 - p)))  # Σ p(1 − p) / n_leaf
            leaf_values[int(leaf)] = float(np.mean(r)) / hessian if abs(hessian) >= 1e-150 else 0.0
        raw = raw + learning_rate * np.array([leaf_values[int(leaf)] for leaf in leaf_of_row])
        stages.append((tree, leaf_values))
        train_losses.append(log_loss(y, expit(raw)))
    return {"init": init, "stages": stages, "learning_rate": learning_rate, "train_losses": np.array(train_losses)}


def predict_proba_logloss_boosting(model: dict, X: np.ndarray) -> np.ndarray:
    """P(positive class) of the full ensemble: sigmoid(init + ν · Σ leaf values)."""
    raw = np.full(len(X), model["init"])
    for tree, leaf_values in model["stages"]:
        raw = raw + model["learning_rate"] * np.array([leaf_values[int(leaf)] for leaf in tree.apply(X)])
    return expit(raw)


def challenge_1() -> None:
    """Match GradientBoostingClassifier's predict_proba and show the training log-loss falls."""
    X, y = load_breast_cancer(return_X_y=True)
    X = X.astype(np.float32).astype(np.float64)  # scikit-learn trees work in float32: compare like with like
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=42, stratify=y)
    params = {"n_rounds": 100, "learning_rate": 0.1, "max_depth": 3, "random_state": 0}
    t0 = time.perf_counter()
    ours = fit_logloss_boosting(X_train, y_train, **params)
    ours_s = time.perf_counter() - t0
    gbc = GradientBoostingClassifier(n_estimators=params["n_rounds"], learning_rate=params["learning_rate"],
                                     max_depth=params["max_depth"], random_state=params["random_state"])
    gbc.fit(X_train, y_train)

    p_ours = predict_proba_logloss_boosting(ours, X_test)
    p_sk = gbc.predict_proba(X_test)[:, 1]
    learnkit.assert_close(p_ours, p_sk, rtol=0, atol=1e-8,
                          name="test predict_proba vs GradientBoostingClassifier")
    learnkit.assert_close(predict_proba_logloss_boosting(ours, X_train), gbc.predict_proba(X_train)[:, 1],
                          rtol=0, atol=1e-8, name="training predict_proba vs GradientBoostingClassifier")
    # scikit-learn records the binomial deviance = 2 × log-loss after every round
    learnkit.assert_close(2 * ours["train_losses"][1:], gbc.train_score_, rtol=1e-9, atol=1e-12,
                          name="2 × our training log-loss curve vs gbc.train_score_ (binomial deviance)")
    losses = ours["train_losses"]
    learnkit.check(bool(np.all(np.diff(losses) < 0)),
                   f"training log-loss fell at every one of the {len(losses) - 1} rounds "
                   f"({losses[0]:.4f} → {losses[-1]:.4f})")

    baseline = DummyClassifier(strategy="prior").fit(X_train, y_train).predict_proba(X_test)[:, 1]
    print(f"breast cancer: train {X_train.shape}, test {X_test.shape} · ours fitted in {ours_s:.2f} s")
    print(f"max |Δ| test probabilities: {np.max(np.abs(p_ours - p_sk)):.2e}")
    print(f"test log-loss: prior baseline {log_loss(y_test, baseline):.4f} · boosting {log_loss(y_test, p_ours):.4f}")
    print(f"test accuracy {learnkit.stats.bootstrap_ci(accuracy, y_test, (p_ours >= 0.5).astype(int))}")

    # Ablation: the textbook residual y − expit(F) is mathematically identical, but differs in the last bits.
    naive = fit_logloss_boosting(X_train, y_train, **params, stable_gradient=False)
    p_naive = predict_proba_logloss_boosting(naive, X_test)
    n_diff = int(np.sum(np.abs(p_naive - p_sk) > 1e-8))
    print(f"ablation, residuals as y − expit(F): {n_diff} of {len(p_sk)} test probabilities differ from scikit-learn "
          f"(max |Δ| {np.max(np.abs(p_naive - p_sk)):.2f}) — two features that split a node identically are tied, "
          "and last-bit noise decides which one is asked")


# --------------------------------------------------------------------------------------------
# Challenge 2 — Extra-Trees vs random forest on Adult
# --------------------------------------------------------------------------------------------
def nan_codes() -> ColumnTransformer:
    """Categories → ordinal codes; missing AND unseen categories stay NaN so the trees route them natively."""
    encoder = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=np.nan, encoded_missing_value=np.nan)
    return ColumnTransformer([("cat", encoder, make_column_selector(dtype_include="category"))],
                             remainder="passthrough", verbose_feature_names_out=False)


def challenge_2() -> None:
    """Fit time, test accuracy and ROC-AUC of ExtraTreesClassifier vs RandomForestClassifier."""
    adult = fetch_openml(name="adult", version=2, as_frame=True, parser="auto")
    X = adult.data
    y = (adult.target == ">50K").to_numpy(dtype=int)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42, stratify=y)
    if learnkit.FAST_MODE:  # keep the whole script well under 2 minutes on a laptop CPU
        X_train, y_train = X_train.iloc[:15_000], y_train[:15_000]
        X_test, y_test = X_test.iloc[:6_000], y_test[:6_000]
    n_missing = int(X_train.isna().to_numpy().sum())
    print(f"Adult: train {X_train.shape}, test {X_test.shape} · {n_missing:,} missing training cells reach the "
          "trees as NaN")

    results = {}
    for name, forest in (("random forest", RandomForestClassifier), ("extra trees", ExtraTreesClassifier)):
        model = make_pipeline(nan_codes(), forest(n_estimators=200, min_samples_leaf=2, n_jobs=2, random_state=42))
        t0 = time.perf_counter()
        model.fit(X_train, y_train)
        fit_s = time.perf_counter() - t0
        proba = model.predict_proba(X_test)[:, 1]
        results[name] = {"fit_s": fit_s, "proba": proba, "pred": (proba >= 0.5).astype(int)}
        print(f"{name:13s} fit {fit_s:5.2f} s · test accuracy {accuracy(y_test, results[name]['pred']):.4f} · "
              f"ROC-AUC {roc_auc_score(y_test, proba):.4f}")

    rf, et = results["random forest"], results["extra trees"]
    acc_diff = learnkit.stats.paired_bootstrap(accuracy, y_test, rf["pred"], et["pred"])
    auc_diff = learnkit.stats.paired_bootstrap(roc_auc_score, y_test, rf["proba"], et["proba"])
    print(f"extra trees − random forest: accuracy {acc_diff}")
    print(f"extra trees − random forest: ROC-AUC  {auc_diff}")
    print(f"fit-time ratio (random forest / extra trees): {rf['fit_s'] / et['fit_s']:.1f}×")
    summary = pd.DataFrame({name: {"fit_s": round(r["fit_s"], 2), "accuracy": round(accuracy(y_test, r["pred"]), 4),
                                   "roc_auc": round(roc_auc_score(y_test, r["proba"]), 4)}
                            for name, r in results.items()}).T
    print(summary.to_string())
    faster = "extra trees" if et["fit_s"] < rf["fit_s"] else "random forest"
    print(f"faster to train here: {faster} (Extra-Trees draws one random threshold per candidate feature instead of "
          "scanning every sorted cut, but grows deeper trees)")
    learnkit.check(min(roc_auc_score(y_test, r["proba"]) for r in results.values()) > 0.85,
                   "both forests rank incomes well (ROC-AUC > 0.85) with NaN categories routed natively")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ Notebook 03 challenge solutions passed")
