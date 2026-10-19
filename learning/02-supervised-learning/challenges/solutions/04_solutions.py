"""Solutions to the 🧩 challenges of 04_metrics_thresholds_and_calibration.ipynb.

Run from learning/:  uv run --offline python 02-supervised-learning/challenges/solutions/04_solutions.py

Challenge 1 — sigmoid vs isotonic vs temperature calibration of the over-confident Adult booster from
Build 4: test Brier scores with paired bootstrap 95 % CIs, and which methods leave ROC-AUC unchanged.
Challenge 2 — the threshold with the highest recall subject to precision ≥ 0.9, chosen on out-of-fold
fraud scores of the training set, then measured on the held-out test set with bootstrap 95 % CIs.
No plots, no network after the first download (the Adult data is cached in learning/.cache).
"""

from __future__ import annotations

import learnkit  # first third-party import: points every cache (scikit-learn datasets, ...) at learning/.cache
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.datasets import fetch_openml, make_classification
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.metrics import (
    confusion_matrix_at_thresholds,
    log_loss,
    metric_at_thresholds,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split


def brier(y: np.ndarray, prob: np.ndarray) -> float:
    """Mean squared distance between probability and outcome (lower is better)."""
    return float(np.mean((prob - y) ** 2))


def precision(y: np.ndarray, y_pred: np.ndarray) -> float:
    """Share of flagged rows that are positive (0 when nothing is flagged) — NumPy, fast in loops."""
    flagged = y_pred == 1
    return float(np.mean(y[flagged])) if flagged.any() else 0.0


def recall(y: np.ndarray, y_pred: np.ndarray) -> float:
    """Share of positive rows that are flagged."""
    return float(np.mean(y_pred[y == 1]))


# --------------------------------------------------------------------------------------------
# Challenge 1 — three calibrators for the same frozen booster
# --------------------------------------------------------------------------------------------
def challenge_1() -> None:
    """Sigmoid (Platt), isotonic and temperature scaling, fitted on the same calibration split."""
    print("Challenge 1 — sigmoid vs isotonic vs temperature on the Adult booster")
    adult = fetch_openml(name="adult", version=2, as_frame=True, parser="auto")
    X, y = adult.data, (adult.target == ">50K").astype(int).to_numpy()
    # the exact splits and booster of Build 4
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, stratify=y, random_state=42)
    X_fit, X_cal, y_fit, y_cal = train_test_split(X_train, y_train, test_size=0.3, stratify=y_train,
                                                  random_state=42)
    booster = HistGradientBoostingClassifier(max_iter=300, early_stopping=False, categorical_features="from_dtype",
                                             random_state=42).fit(X_fit.iloc[:3000], y_fit[:3000])
    probs = {"raw booster": booster.predict_proba(X_test)[:, 1]}
    for method in ("sigmoid", "isotonic", "temperature"):
        # FrozenEstimator: the booster is not refit; each calibrator learns from the calibration split only
        calibrated = CalibratedClassifierCV(FrozenEstimator(booster), method=method).fit(X_cal, y_cal)
        probs[method] = calibrated.predict_proba(X_test)[:, 1]

    raw_auc = roc_auc_score(y_test, probs["raw booster"])
    rows = []
    for name, p in probs.items():
        rows.append({"probabilities": name, "Brier": brier(y_test, p), "log-loss": log_loss(y_test, p),
                     "ROC-AUC": roc_auc_score(y_test, p), "AUC − raw AUC": roc_auc_score(y_test, p) - raw_auc,
                     "distinct values": np.unique(p).size})
    table = pd.DataFrame(rows).set_index("probabilities")
    print(table.round(5).to_string())

    print("\nPaired bootstrap 95% CIs of Brier differences on the same 14 653 test rows (negative = B is better):")
    diffs = {}
    for a, b in (("raw booster", "sigmoid"), ("raw booster", "isotonic"), ("raw booster", "temperature"),
                 ("temperature", "sigmoid"), ("temperature", "isotonic")):
        diffs[(a, b)] = learnkit.stats.paired_bootstrap(brier, y_test, probs[a], probs[b])
        print(f"  Brier({b}) − Brier({a}): {diffs[(a, b)]}")

    for method in ("sigmoid", "isotonic", "temperature"):
        learnkit.check(diffs[("raw booster", method)].high < 0,
                       f"{method} lowers the test Brier score beyond resampling noise")
    # σ(a·z + b) with a > 0 and σ(z / T) are strictly increasing in the logit z: the ranking cannot change
    learnkit.check(abs(table.loc["sigmoid", "AUC − raw AUC"]) < 1e-6, "sigmoid keeps ROC-AUC (a monotone map)")
    learnkit.check(abs(table.loc["temperature", "AUC − raw AUC"]) < 1e-9, "temperature keeps ROC-AUC (a monotone map)")
    # isotonic regression is a *step* function: many scores share one value, so ties change the AUC
    learnkit.check(table.loc["isotonic", "distinct values"] < table.loc["raw booster", "distinct values"] / 10,
                   "isotonic maps the scores onto a few steps (ties)")
    learnkit.check(abs(table.loc["isotonic", "AUC − raw AUC"]) > 1e-6, "isotonic changes ROC-AUC (ties)")
    methods = ["sigmoid", "isotonic", "temperature"]
    spread = table.loc[methods, "Brier"].max() - table.loc[methods, "Brier"].min()
    smallest_gain = table.loc["raw booster", "Brier"] - table.loc[methods, "Brier"].max()
    learnkit.check(spread < smallest_gain / 10, f"the three calibrators are within {spread:.4f} Brier of each other, "
                   f"under a tenth of the smallest gain over the raw booster ({smallest_gain:.4f})")
    learnkit.check(diffs[("temperature", "isotonic")].high > 0, "isotonic does not beat temperature beyond noise")
    print("Takeaway: calibrating at all matters far more than the choice of method here. Sigmoid and temperature\n"
          "are one- or two-parameter monotone maps that keep the ranking; isotonic is more flexible (any monotone\n"
          f"step function) but needs more calibration data and creates ties that move ROC-AUC. Even with {len(y_cal):,}\n"
          "calibration rows it does not beat the simple maps — start with temperature or sigmoid.")


# --------------------------------------------------------------------------------------------
# Challenge 2 — highest recall subject to precision ≥ 0.9
# --------------------------------------------------------------------------------------------
def challenge_2() -> None:
    """Choose the threshold on out-of-fold training scores, report it once on the test set."""
    print("\nChallenge 2 — highest recall at precision ≥ 0.9 (fraud data of the notebook)")
    n_transactions = 30_000 if learnkit.FAST_MODE else 100_000
    X, y = make_classification(n_samples=n_transactions, n_features=20, n_informative=6, n_redundant=4,
                               weights=[0.99], flip_y=0.0, class_sep=1.0, random_state=42)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, stratify=y, random_state=42)

    # out-of-fold scores: every training transaction is scored by a model that never saw it
    oof = cross_val_predict(HistGradientBoostingClassifier(random_state=42), X_train, y_train,
                            cv=StratifiedKFold(5, shuffle=True, random_state=42), method="predict_proba")[:, 1]
    tns, fps, fns, tps, thresholds = confusion_matrix_at_thresholds(y_train, oof)
    prec_curve, rec_curve = tps / (tps + fps), tps / (tps + fns)  # thresholds are sorted high → low
    # parity check of the counts against metric_at_thresholds with our NumPy precision
    values, thr_sk = metric_at_thresholds(y_train, oof, precision)
    learnkit.assert_equal(thresholds, thr_sk, name="same thresholds from both helpers")
    learnkit.assert_close(prec_curve, values, rtol=0, atol=1e-12, name="precision at every threshold")

    feasible = prec_curve >= 0.9
    learnkit.check(bool(feasible.any()), "some threshold reaches precision ≥ 0.9 out of fold")
    best = int(np.argmax(np.where(feasible, rec_curve, -1.0)))  # first = highest threshold among the ties
    t_star = float(thresholds[best])
    flag_05 = (oof >= 0.5).astype(int)
    print(f"out of fold, chosen threshold {t_star:.4f}: precision {prec_curve[best]:.3f} · recall {rec_curve[best]:.3f} "
          f"({int(tps[best])} of {int(y_train.sum())} frauds caught, {int(fps[best])} false alarms)")
    print(f"out of fold, default threshold 0.5   : precision {precision(y_train, flag_05):.3f} · "
          f"recall {recall(y_train, flag_05):.3f}")

    # refit on the whole training set (as TunedThresholdClassifierCV does), then touch the test set once
    model = HistGradientBoostingClassifier(random_state=42).fit(X_train, y_train)
    p_test = model.predict_proba(X_test)[:, 1]
    pred_star, pred_05 = (p_test >= t_star).astype(int), (p_test >= 0.5).astype(int)
    p_ci = learnkit.stats.bootstrap_ci(precision, y_test, pred_star)
    r_ci = learnkit.stats.bootstrap_ci(recall, y_test, pred_star)
    print(f"test, chosen threshold: flagged {int(pred_star.sum())} of {len(y_test):,} · precision {p_ci} · "
          f"recall {r_ci}")
    print(f"test, default 0.5     : flagged {int(pred_05.sum())} · precision {precision(y_test, pred_05):.4f} · "
          f"recall {recall(y_test, pred_05):.4f}")
    gap = learnkit.stats.paired_bootstrap(precision, y_test, pred_05, pred_star)
    low_t, high_t = sorted((0.5, t_star))
    n_between = int(np.sum((p_test >= low_t) & (p_test < high_t)))
    print(f"test precision, chosen − default 0.5 (paired bootstrap): {gap} · test transactions scored between "
          f"the two thresholds: {n_between}")
    learnkit.check(p_ci.high >= 0.9, "0.9 is inside (or below) the test precision CI: the target is plausible")
    learnkit.check(r_ci.low > 0, "the chosen threshold catches frauds on the test set")

    n_needed = int(np.ceil(0.9 * 0.1 * (1.96 / 0.03) ** 2))  # flags needed for a ±0.03 CI around 0.9
    verdict = "meets" if p_ci.estimate >= 0.9 else "misses"
    evidence = "confirms the target" if p_ci.low > 0.9 else "can neither confirm nor reject the target"
    between = (f"The whole difference between the two rules rests on the {n_between} test transactions scored "
               "between 0.5 and\nthe chosen threshold" if n_between else
               "On the test set both rules flag exactly the same transactions")
    print(f"Honest reading: the test precision {verdict} the 0.9 target (point estimate {p_ci.estimate:.3f}), but it\n"
          f"rests on {int(pred_star.sum())} flagged transactions, so its 95% CI spans {p_ci.low:.2f}–{p_ci.high:.2f}: "
          f"the test set {evidence}.\n{between}; verifying precision ≥ 0.9 to ±0.03 takes "
          f"≈ {n_needed} flags (0.9·0.1·(1.96/0.03)²).\nThe threshold also transfers imperfectly: it was picked to "
          "*just* satisfy the constraint on one sample\n(the winner's curse), and the refit model "
          f"({model.n_iter_} boosting rounds) is not identical to the five fold models whose\nscores chose it "
          "(early stopping picks each model's number of rounds). Leave a margin (e.g. target 0.92)\n"
          "and monitor precision after launch.")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ Notebook 04 challenge solutions passed")
