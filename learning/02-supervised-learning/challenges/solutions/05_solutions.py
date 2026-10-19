"""Solutions to the 🧩 challenges of 05_generalization_cv_and_model_selection.ipynb.

Run from learning/:  uv run --offline python 02-supervised-learning/challenges/solutions/05_solutions.py

Challenge 1 — the outer loop of nested cross-validation written by hand, checked index-for-index against
cross_val_score(GridSearchCV(...)), and the optimism of the non-nested best_score_ with a bootstrap CI.
Challenge 2 — StratifiedGroupKFold on the 👍 sessions data: no user crosses a split, every test fold keeps
the 👍 rate within 5 points, and out-of-fold ROC-AUC per user-activity slice with user-level bootstrap CIs.
No plots, no network after the first download (the Adult data is cached in learning/.cache).
"""

from __future__ import annotations

import time

import learnkit  # first third-party import: points every cache (scikit-learn datasets, ...) at learning/.cache
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.compose import ColumnTransformer, make_column_selector
from sklearn.datasets import fetch_openml
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import get_scorer, roc_auc_score
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedGroupKFold,
    StratifiedKFold,
    cross_val_predict,
    cross_val_score,
    train_test_split,
)
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

C_GRID = {"clf__C": np.logspace(-3, 2, 6).tolist()}  # 0.001 … 100


def auc_fast(y: np.ndarray, score: np.ndarray) -> float:
    """ROC-AUC by the rank (Mann–Whitney) formula — equal to roc_auc_score, fast inside bootstrap loops."""
    ranks = rankdata(score)
    n_pos = int(np.sum(y))
    return float((ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * (len(y) - n_pos)))


def make_lr_pipeline() -> Pipeline:
    """The notebook's preprocessing (scale numbers, one-hot categories) + logistic regression."""
    onehot = OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20, sparse_output=False)
    prep = ColumnTransformer([("num", StandardScaler(), make_column_selector(dtype_include="number")),
                              ("cat", onehot, make_column_selector(dtype_include="category"))])
    return Pipeline([("prep", prep), ("clf", LogisticRegression(max_iter=1000))])


# --------------------------------------------------------------------------------------------
# Challenge 1 — nested cross-validation by hand
# --------------------------------------------------------------------------------------------
def nested_cv_by_hand(X: pd.DataFrame, y: np.ndarray, outer: StratifiedKFold, inner: StratifiedKFold) -> np.ndarray:
    """Outer loop by hand: tune C on each outer-training part only, score the refit winner on the outer test part."""
    scorer = get_scorer("roc_auc")  # the scorer cross_val_score uses (decision_function when available)
    scores = []
    for train_idx, test_idx in outer.split(X, y):
        search = GridSearchCV(make_lr_pipeline(), C_GRID, cv=inner, scoring="roc_auc")
        search.fit(X.iloc[train_idx], y[train_idx])  # sees nothing of the outer test part
        scores.append(scorer(search, X.iloc[test_idx], y[test_idx]))
    return np.array(scores)


def optimism_one_split(X: pd.DataFrame, y: np.ndarray, seed: int, inner: StratifiedKFold) -> tuple[float, float, bool]:
    """(non-nested best_score_, nested estimate, same pick everywhere?) on one random outer 5-fold split.

    Both use the same outer folds, so the score of C on outer fold k is the same number in both; they only
    differ in *who chooses C*: the outer test folds themselves (non-nested) or an inner CV (nested).
    """
    outer = StratifiedKFold(5, shuffle=True, random_state=seed)
    flat = GridSearchCV(make_lr_pipeline(), C_GRID, cv=outer, scoring="roc_auc", refit=False).fit(X, y)
    split_scores = np.array([flat.cv_results_[f"split{k}_test_score"] for k in range(5)])  # (fold, C)
    chosen = []
    for train_idx, _ in outer.split(X, y):
        inner_search = GridSearchCV(make_lr_pipeline(), C_GRID, cv=inner, scoring="roc_auc", refit=False)
        inner_search.fit(X.iloc[train_idx], y[train_idx])
        chosen.append(inner_search.best_index_)
    nested = float(np.mean(split_scores[np.arange(5), chosen]))
    return float(flat.best_score_), nested, all(c == flat.best_index_ for c in chosen)


def challenge_1() -> None:
    """Nested CV equals cross_val_score(GridSearchCV); the non-nested best_score_ is optimistic."""
    print("Challenge 1 — nested cross-validation by hand (Adult, logistic regression, C grid of 6)")
    adult = fetch_openml(name="adult", version=2, as_frame=True, parser="auto")
    X_all, y_all = adult.data, (adult.target == ">50K").astype(int).to_numpy()
    # a stratified 2 000-row sample keeps the run short; selection luck is larger on small data
    X, _, y, _ = train_test_split(X_all, y_all, train_size=2000, stratify=y_all, random_state=42)
    X = X.reset_index(drop=True)
    outer = StratifiedKFold(5, shuffle=True, random_state=42)
    inner = StratifiedKFold(3, shuffle=True, random_state=0)  # fixed seed: same inner folds in both versions

    t0 = time.perf_counter()
    by_hand = nested_cv_by_hand(X, y, outer, inner)
    library = cross_val_score(GridSearchCV(make_lr_pipeline(), C_GRID, cv=inner, scoring="roc_auc"), X, y,
                              cv=outer, scoring="roc_auc")
    print(f"nested outer-fold AUCs, by hand: {np.round(by_hand, 4).tolist()}  ({time.perf_counter() - t0:.1f} s)")
    learnkit.assert_close(by_hand, library, rtol=0, atol=0, name="by-hand nested CV = cross_val_score(GridSearchCV)")

    t0 = time.perf_counter()
    # 8 random outer splits of the same 2 000 rows (seed 42 is the split above)
    results = [optimism_one_split(X, y, seed, inner) for seed in range(42, 50)]
    flat, nested, same_pick = map(np.array, zip(*results, strict=True))
    learnkit.assert_close(nested[0], by_hand.mean(), rtol=0, atol=1e-12,
                          name="nested estimate from the per-fold lookup = by-hand nested mean (seed 42)")
    optimism = flat - nested
    ci = learnkit.stats.bootstrap_ci(np.mean, optimism, n_boot=2000)
    print(f"{len(optimism)} outer splits ({time.perf_counter() - t0:.1f} s): non-nested best_score_ {flat.mean():.4f} "
          f"vs nested {nested.mean():.4f}")
    print(f"optimism per split: {np.round(optimism, 4).tolist()}")
    print(f"on {int(same_pick.sum())} of {len(optimism)} splits every inner search picked the non-nested winner, "
          "so both estimates coincide exactly")
    print(f"mean optimism of the non-nested best_score_ (bootstrap over splits): {ci}")
    learnkit.check(ci.estimate > 0, "the non-nested best_score_ is optimistic on average")
    learnkit.check(ci.high < 0.005, "… but by less than half an AUC point for six smooth values of C")
    print("Takeaway: the selection bias is tiny here — the six C values give nearly the same AUC, and the inner\n"
          "searches mostly agree with the outer folds' choice. On a single split it can even be negative (when\n"
          "the inner searches happen to pick each fold's own winner), so average over splits. The bias grows\n"
          "with the number and diversity of candidates and shrinks with data: the notebook's best-of-50 lab\n"
          "measured +1.9 points. Report the nested (or locked-test) number, not best_score_.")


# --------------------------------------------------------------------------------------------
# Challenge 2 — StratifiedGroupKFold and per-user slices
# --------------------------------------------------------------------------------------------
def make_user_sessions(n_users: int = 150, sessions_per_user: int = 20, seed: int = 42):
    """The notebook's chat sessions of repeat users; label = thumbs-up (copied so this file runs standalone)."""
    r = np.random.default_rng(seed)
    sizes = np.clip(r.poisson(sessions_per_user, n_users), 5, None)
    user = np.repeat(np.arange(n_users), sizes)
    n = user.size
    profile = r.normal(size=(n_users, 6))[user] + r.normal(scale=0.1, size=(n, 6))  # constant per user
    mood = r.normal(scale=1.5, size=n_users)[user]  # hidden user-level propensity
    session = r.normal(size=(n, 3))  # per-session features
    logit = -1.0 + mood + session @ np.array([0.6, -0.5, 0.4])
    y = (r.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    cols = [f"profile_{i}" for i in range(6)] + ["answer_length", "latency", "turns"]
    return pd.DataFrame(np.hstack([profile, session]), columns=cols), y, user


def cluster_bootstrap_ci(metric, y: np.ndarray, score: np.ndarray, groups: np.ndarray, n_boot: int = 1000,
                         seed: int = 42) -> learnkit.stats.BootstrapResult:
    """Percentile CI of metric(y, score), resampling whole groups (users) with replacement."""
    r = np.random.default_rng(seed)
    uniq = np.unique(groups)
    rows_of = {g: np.flatnonzero(groups == g) for g in uniq}
    stats = np.empty(n_boot)
    for b in range(n_boot):
        idx = np.concatenate([rows_of[g] for g in r.choice(uniq, size=uniq.size)])
        stats[b] = metric(y[idx], score[idx])
    low, high = np.quantile(stats, [0.025, 0.975])
    return learnkit.stats.BootstrapResult(metric(y, score), float(low), float(high), 0.95, n_boot)


def slice_gap_ci(y: np.ndarray, score: np.ndarray, groups: np.ndarray, in_a: np.ndarray, in_b: np.ndarray,
                 n_boot: int = 1000, seed: int = 42) -> learnkit.stats.BootstrapResult:
    """CI of AUC(slice b) − AUC(slice a): the slices share no user, so users are resampled within each slice."""
    r = np.random.default_rng(seed)
    slices = []
    for m in (in_a, in_b):
        uniq = np.unique(groups[m])
        slices.append((uniq, {g: np.flatnonzero(m & (groups == g)) for g in uniq}))
    gaps = np.empty(n_boot)
    for b in range(n_boot):
        aucs = []
        for uniq, rows_of in slices:
            idx = np.concatenate([rows_of[g] for g in r.choice(uniq, size=uniq.size)])
            aucs.append(auc_fast(y[idx], score[idx]))
        gaps[b] = aucs[1] - aucs[0]
    low, high = np.quantile(gaps, [0.025, 0.975])
    gap = auc_fast(y[in_b], score[in_b]) - auc_fast(y[in_a], score[in_a])
    return learnkit.stats.BootstrapResult(gap, float(low), float(high), 0.95, n_boot)


def challenge_2() -> None:
    """Stratified group folds, then out-of-fold AUC for light, medium and heavy users."""
    print("\nChallenge 2 — StratifiedGroupKFold + per-user-activity slices (👍 sessions data)")
    X, y, users = make_user_sessions()
    cv = StratifiedGroupKFold(5, shuffle=True, random_state=42)
    overall = y.mean()
    print(f"{len(y)} sessions · {np.unique(users).size} users · overall 👍 rate {overall:.3f}")
    for k, (train_idx, test_idx) in enumerate(cv.split(X, y, groups=users)):
        crossing = np.intersect1d(users[train_idx], users[test_idx]).size
        rate = y[test_idx].mean()
        print(f"fold {k}: {np.unique(users[test_idx]).size:3d} test users · {len(test_idx):4d} sessions · "
              f"👍 rate {rate:.3f} ({rate - overall:+.3f}) · users on both sides: {crossing}")
        learnkit.check(crossing == 0, f"fold {k}: no user is on both sides of the split")
        learnkit.check(abs(rate - overall) <= 0.05, f"fold {k}: 👍 rate within 5 points of the overall rate")

    model = make_pipeline(StandardScaler(), LogisticRegression())  # the notebook's honest pick
    oof = cross_val_predict(model, X, y, groups=users, cv=cv, method="predict_proba")[:, 1]
    learnkit.assert_close(auc_fast(y, oof), roc_auc_score(y, oof), rtol=0, atol=1e-12, name="auc_fast = roc_auc_score")
    total = cluster_bootstrap_ci(auc_fast, y, oof, users)
    print(f"out-of-fold ROC-AUC, all users: {total}")
    learnkit.check(0.55 < total.estimate < 0.8, "the honest out-of-fold AUC is modest, as in the notebook")

    sessions = np.bincount(users)  # sessions per user
    edges = np.quantile(sessions, [1 / 3, 2 / 3])
    level_of_user = np.select([sessions < edges[0], sessions < edges[1]], ["light", "medium"], default="heavy")
    level = level_of_user[users]  # one label per session
    rows = []
    for name in ("light", "medium", "heavy"):
        m = level == name
        sizes = sessions[level_of_user == name]
        ci = cluster_bootstrap_ci(auc_fast, y[m], oof[m], users[m])
        rows.append({"slice": name, "users": sizes.size, "sessions": int(m.sum()), "positives": int(y[m].sum()),
                     "sessions per user": f"{sizes.min()}–{sizes.max()}", "ROC-AUC": ci.estimate,
                     "95% CI (users resampled)": f"{ci.low:.3f}–{ci.high:.3f}"})
        learnkit.check(int(y[m].sum()) >= 30, f"{name} users: at least 30 positives, enough for a CI")
    table = pd.DataFrame(rows).set_index("slice")
    print(table.round(3).to_string())

    # decide the comparison *before* looking at the table: do heavy users get a better model than light ones?
    gap = slice_gap_ci(y, oof, users, level == "light", level == "heavy")
    print(f"ROC-AUC, heavy − light users (users resampled within each slice): {gap}")
    learnkit.check(gap.low < 0 < gap.high, "heavy − light: the CI includes 0 — no evidence of a difference")
    top = table["ROC-AUC"].idxmax()
    print(f"Reading: the generator draws each user's mood and session effects independently of how active the user\n"
          f"is, so the three slices share the same true AUC and every gap above is noise. The {top} slice looks best\n"
          f"({table.loc[top, 'ROC-AUC']:.3f}), but singling out the most striking of three slices *after* looking is "
          "the best-of-N\ntrap of this notebook. Each slice holds only ~50 users, so its CI is wide: slice "
          "comparisons need many\nmore *users*, not more sessions per user.")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ Notebook 05 challenge solutions passed")
