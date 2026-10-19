"""Solutions to the 🧩 challenges of 03_missingness_and_data_quality.ipynb.

Run from learning/:  uv run --offline python 01-exploratory-data-analysis/challenges/solutions/03_solutions.py
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import learnkit  # noqa: E402  (import before other heavy libs: sets caches)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import brentq  # noqa: E402
from scipy.special import expit  # noqa: E402
from sklearn.datasets import fetch_california_housing  # noqa: E402
from sklearn.experimental import enable_iterative_imputer  # noqa: E402, F401  (unlocks IterativeImputer)
from sklearn.impute import IterativeImputer  # noqa: E402
from sklearn.linear_model import LogisticRegression, Ridge  # noqa: E402
from sklearn.metrics import r2_score  # noqa: E402
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

# --- Helpers copied from the notebook (Steps 1–2) so this file runs on its own ------------------------------


def missing_probability(score: np.ndarray, rate: float, strength: float) -> np.ndarray:
    """P(missing) = sigmoid(a + strength * z(score)), with the intercept a solved so the mean equals `rate`."""
    score = np.asarray(score, dtype=float)
    z = (score - score.mean()) / score.std()
    a = brentq(lambda a: expit(a + strength * z).mean() - rate, -30.0, 30.0)
    return expit(a + strength * z)


def make_missing(data: pd.DataFrame, col: str, rate: float, mechanism: str, *, driver: str | None = None,
                 strength: float = 2.0, seed: int = 0) -> tuple[pd.DataFrame, np.ndarray]:
    """Copy of `data` with about `rate` of `col` set to NaN, plus the boolean mask of deleted cells."""
    if mechanism == "MCAR":
        p = np.full(len(data), rate)
    elif mechanism == "MAR":
        p = missing_probability(data[driver], rate, strength)
    elif mechanism == "MNAR":
        p = missing_probability(data[col], rate, strength)
    else:
        raise ValueError(f"unknown mechanism {mechanism!r}")
    mask = np.random.default_rng(seed).random(len(data)) < p
    out = data.copy()
    out.loc[mask, col] = np.nan
    return out, mask


def mask_auc(data: pd.DataFrame, mask: np.ndarray) -> float:
    """Cross-validated ROC-AUC of a logistic regression that predicts the missing mask from `data`."""
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    cv = StratifiedKFold(5, shuffle=True, random_state=42)
    return float(cross_val_score(model, data, mask, cv=cv, scoring="roc_auc").mean())


# --- Challenge 1 -------------------------------------------------------------------------------------------


def ols_coef_variance(Z: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Classical sampling variance of each linear coefficient: sigma² · diag((Z1ᵀZ1)⁻¹), Z1 = [1, Z].

    Ridge(alpha=1) on ~15,000 standardized rows is numerically almost identical to OLS, so the OLS formula is
    a good "within-imputation" variance for its coefficients.
    """
    Z1 = np.column_stack([np.ones(len(Z)), Z])
    beta, *_ = np.linalg.lstsq(Z1, y, rcond=None)
    resid = y - Z1 @ beta
    sigma2 = resid @ resid / (len(y) - Z1.shape[1])
    return np.diag(sigma2 * np.linalg.inv(Z1.T @ Z1))[1:]


def challenge_1() -> None:
    """Multiple imputation on the MAR scenario.

    Complete the data 5 times with ``IterativeImputer(sample_posterior=True, random_state=s)`` for s = 0..4; on
    each completed table fit ``make_pipeline(StandardScaler(), Ridge())`` on the same training rows and record
    the standardized coefficient of ``MedInc`` and the test R². Report mean and between-imputation spread, then
    combine them with Rubin's rule (total variance = within + (1 + 1/m) × between). How much uncertainty does a
    single imputation hide?
    """
    X_full, y = fetch_california_housing(as_frame=True, return_X_y=True)
    data, mask = make_missing(X_full, "MedInc", 0.20, "MAR", driver="AveRooms", seed=2)  # the notebook's MAR scenario
    X_tr, X_te, y_tr, y_te = train_test_split(data, y, test_size=0.25, random_state=42)

    m, coefs, within, r2s = 5, [], [], []
    for s in range(m):
        imputer = IterativeImputer(sample_posterior=True, max_iter=10, random_state=s).fit(X_tr)  # train rows, no target
        A_tr = pd.DataFrame(imputer.transform(X_tr), columns=X_full.columns)
        A_te = pd.DataFrame(imputer.transform(X_te), columns=X_full.columns)
        model = make_pipeline(StandardScaler(), Ridge()).fit(A_tr, y_tr)
        coefs.append(model[-1].coef_[0])  # MedInc is column 0 → standardized coefficient
        within.append(ols_coef_variance(model[0].transform(A_tr), y_tr.to_numpy())[0])
        r2s.append(r2_score(y_te, model.predict(A_te)))
    coefs, within, r2s = np.array(coefs), np.array(within), np.array(r2s)

    q_bar, W, B = coefs.mean(), within.mean(), coefs.var(ddof=1)
    T = W + (1 + 1 / m) * B  # Rubin's rule
    complete = make_pipeline(StandardScaler(), Ridge()).fit(X_full.loc[X_tr.index], y_tr)
    print("Challenge 1 — multiple imputation (MAR, 20% of MedInc missing, m = 5)")
    print(f"  MedInc coefficient per imputation: {coefs.round(4)}  (complete data: {complete[-1].coef_[0]:.4f})")
    print(f"  test R² per imputation:            {r2s.round(4)}  (spread {r2s.max() - r2s.min():.4f})")
    print(f"  pooled coefficient {q_bar:.4f} · within var {W:.2e} · between var {B:.2e} · total var {T:.2e}")
    print(f"  single-imputation SE {np.sqrt(W):.4f} vs Rubin total SE {np.sqrt(T):.4f} → "
          f"a single imputation understates the SE by a factor {np.sqrt(T / W):.2f}")
    print(f"  fraction of the coefficient's variance due to the missing data: {(1 + 1 / m) * B / T:.0%}")

    # Bonus — inference vs prediction. The pooled coefficient sits well below the complete-data value because the
    # imputation model above never saw the outcome, so imputed incomes carry no link to house value (attenuation).
    # For *inference* on a fixed dataset, statisticians include the outcome in the imputation model. Here that
    # over-corrects: a linear-Gaussian imputation model is misspecified for skewed, capped data, so MI is only as
    # good as its imputation model.
    coefs_y = []
    for s in range(m):
        completed = IterativeImputer(sample_posterior=True, max_iter=10, random_state=s).fit_transform(
            X_tr.assign(MedHouseVal=y_tr))[:, :-1]  # outcome used to impute — fine for a coefficient, never for serving
        coefs_y.append(make_pipeline(StandardScaler(), Ridge()).fit(completed, y_tr)[-1].coef_[0])
    coefs_y = np.array(coefs_y)
    print(f"  bonus — outcome in the imputation model: pooled coefficient {coefs_y.mean():.4f} "
          f"(between-imputation SD {coefs_y.std(ddof=1):.4f}); without it {q_bar:.4f}; complete data "
          f"{complete[-1].coef_[0]:.4f} → attenuation removed, but over-corrected by a misspecified linear model")

    assert len(set(coefs.round(10))) == m, "posterior sampling must give different completions"
    assert B > 0 and T > W
    assert np.sqrt(T / W) > 1.0
    assert r2s.max() - r2s.min() < 0.02, "the test score barely moves between imputations"
    assert q_bar < complete[-1].coef_[0] < coefs_y.mean(), "outcome-blind MI attenuates, outcome-aware MI overshoots here"
    learnkit.check(np.sqrt(T / W) > 1.2, "a single imputation hides a sizeable share of the coefficient's uncertainty")


# --- Challenge 2 -------------------------------------------------------------------------------------------


def challenge_2() -> None:
    """MNAR in an AI-ops log: long support tickets lose their ``resolution_minutes``.

    (a) How biased is the observed mean? (b) Impute from the observed correlates ``complexity`` and ``priority``
    and report how much of the bias is recovered. (c) What does ``mask_auc`` with those correlates tell you, and
    what can it *not* tell you?
    """
    tickets = learnkit.data.make_support_tickets(3000, seed=42)
    minutes = tickets["resolution_minutes"]
    p = missing_probability(np.log(minutes), 0.25, 2.0)  # MNAR: the hidden value itself drives the holes
    mask = np.random.default_rng(42).random(len(tickets)) < p
    observed = minutes.mask(mask)
    true_mean = minutes.mean()

    # (a) the naive mean of what is left
    bias_naive = observed.mean() / true_mean - 1
    # (b) fill each hole from its complexity × priority group (statistics learned on the observed rows)
    groups = [tickets["complexity"], tickets["priority"]]
    fill_mean = observed.fillna(observed.groupby(groups).transform("mean"))
    fill_median = observed.fillna(observed.groupby(groups).transform("median"))
    onehot = pd.get_dummies(tickets[["complexity", "priority"]], dtype=float)
    log_filled = IterativeImputer(random_state=42).fit_transform(onehot.assign(log_minutes=np.log(observed)))[:, -1]
    fill_iter = pd.Series(np.exp(log_filled), index=minutes.index)  # back-transform: a *median*-like fill
    results = {name: s.mean() / true_mean - 1 for name, s in
               {"group mean": fill_mean, "group median": fill_median, "iterative on log": fill_iter}.items()}

    print("\nChallenge 2 — MNAR resolution_minutes (25% missing, logistic in log-minutes)")
    print(f"  missing rate {mask.mean():.1%} · true mean {true_mean:.1f} min · observed mean {observed.mean():.1f} min"
          f" → bias {bias_naive:+.1%}")
    for name, bias in results.items():
        print(f"  fill by {name:<17}: bias {bias:+.1%} → recovers {1 - bias / bias_naive:.0%} of the naive bias")

    # (c) what the mask test can and cannot see
    auc = mask_auc(onehot, mask)
    within_gap = (minutes[mask].groupby([g[mask] for g in groups]).mean()
                  / minutes[~mask].groupby([g[~mask] for g in groups]).mean()).dropna()
    print(f"  mask AUC from complexity + priority: {auc:.3f} → the holes are NOT MCAR (they follow ticket type)")
    print(f"  but inside a complexity × priority group the hidden tickets are still longer: true mean ratio "
          f"missing/observed = {within_gap.median():.2f} (median over {len(within_gap)} groups) — invisible to the"
          f" mask test, which is why the fill recovers only part of the bias")

    assert bias_naive < -0.10, "long tickets vanish, so the observed mean is far too low"
    assert 0 < 1 - results["group mean"] / bias_naive < 1, "correlates recover part, not all, of the bias"
    assert results["group median"] < results["group mean"], "medians of right-skewed groups under-fill the mean"
    assert auc > 0.6
    learnkit.check((within_gap > 1).mean() > 0.8, "within groups, missing tickets are longer (the MNAR part)")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ All 03 challenges solved")
