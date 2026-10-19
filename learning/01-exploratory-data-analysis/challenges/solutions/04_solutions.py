"""Solutions to the 🧩 challenges of 04_relationships_correlation_and_leakage.ipynb.

Run from learning/:  uv run --offline python 01-exploratory-data-analysis/challenges/solutions/04_solutions.py
"""

from __future__ import annotations

import learnkit  # import FIRST: points every cache (matplotlib, scikit-learn data) at learning/.cache
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats.contingency import association  # noqa: E402
from sklearn.datasets import fetch_openml  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402
from sklearn.linear_model import LinearRegression  # noqa: E402
from sklearn.model_selection import GroupKFold, KFold, cross_val_score  # noqa: E402
from sklearn.preprocessing import OneHotEncoder  # noqa: E402

MISSING = "<missing>"


# --------------------------------------------------------------------------------------------
# Challenge 1 — adversarial validation: can a model tell 2011 from 2012 without being told the year?
# --------------------------------------------------------------------------------------------
def adversary() -> HistGradientBoostingClassifier:
    """The year classifier: an HGB that reads the categorical columns (season, weather, ...) natively."""
    return HistGradientBoostingClassifier(categorical_features="from_dtype", random_state=42)


def same_day_share(cv, X: pd.DataFrame, y: np.ndarray, groups, day: np.ndarray) -> float:
    """Share of test hours whose day also has hours in the training folds (averaged over the folds)."""
    return float(np.mean([np.isin(day[te], day[tr]).mean() for tr, te in cv.split(X, y, groups)]))


def heldout_permutation_importance(cv, X: pd.DataFrame, y: np.ndarray, groups=None, *, n_repeats: int = 5) -> pd.Series:
    """Fit on each training fold, shuffle one column at a time on that fold's held-out rows, average the AUC drops."""
    drops = []
    for tr, te in cv.split(X, y, groups):
        model = adversary().fit(X.iloc[tr], y[tr])
        perm = permutation_importance(model, X.iloc[te], y[te], scoring="roc_auc", n_repeats=n_repeats, random_state=42)
        drops.append(perm.importances_mean)
    return pd.Series(np.mean(drops, axis=0), index=X.columns)


def challenge_1() -> None:
    """Adversarial validation on Bike Sharing: label 2011 rows 0 and 2012 rows 1, drop `count` and `year`.

    Compare the CV ROC-AUC of a year classifier under shuffled 5-fold CV and under 5 folds grouped by day,
    explain the gap, find what gives the year away (held-out permutation importance) and relate it to
    Break-it 2 (shuffled K-fold R² 0.947 vs TimeSeriesSplit 0.802 on the same data).
    """
    bikes = fetch_openml(name="Bike_Sharing_Demand", version=2, as_frame=True, parser="auto").frame
    y = bikes["year"].to_numpy()  # 0 = 2011, 1 = 2012: the "adversarial" label
    X = bikes.drop(columns=["count", "year"])  # `year` IS the label; `count` would give it away through the growth
    day = (bikes["hour"].diff() < 0).cumsum().to_numpy()  # a new day starts whenever the hour wraps around
    # Sanity checks: 730 days (2 × 365), each inside one year, and the two years in almost equal shares
    assert day.max() + 1 == 730 and pd.Series(y).groupby(day).nunique().max() == 1
    assert abs(y.mean() - 0.5) < 0.01

    schemes = {
        "shuffled 5-fold": (KFold(n_splits=5, shuffle=True, random_state=42), None),
        "grouped by day": (GroupKFold(n_splits=5, shuffle=True, random_state=42), day),
    }
    auc, share, importance = {}, {}, {}
    for name, (cv, groups) in schemes.items():
        auc[name] = cross_val_score(adversary(), X, y, cv=cv, groups=groups, scoring="roc_auc")
        share[name] = same_day_share(cv, X, y, groups, day)
        importance[name] = heldout_permutation_importance(cv, X, y, groups)
        print(f"{name:16s} year-classifier ROC-AUC {auc[name].mean():.3f} (folds {auc[name].min():.3f}–"
              f"{auc[name].max():.3f}) · test hours with same-day hours in training: {share[name]:.1%}")
    shuffled_auc, grouped_auc = auc["shuffled 5-fold"].mean(), auc["grouped by day"].mean()
    learnkit.check(shuffled_auc > 0.75 and grouped_auc < 0.65 and shuffled_auc - grouped_auc > 0.2,
                   f"shuffled folds 'separate' the years (AUC {shuffled_auc:.3f}); on days it has never seen the "
                   f"model barely beats a coin (AUC {grouped_auc:.3f})")
    assert share["shuffled 5-fold"] > 0.99 and share["grouped by day"] == 0.0

    table = pd.DataFrame(importance).sort_values("grouped by day", ascending=False)
    print("\nheld-out permutation importance (mean drop in ROC-AUC over the 5 test folds):\n" + table.round(3).to_string())
    top3 = set(table.index[:3])
    learnkit.check(top3 <= {"humidity", "temp", "feel_temp", "month"},
                   f"on unseen days only weather-for-the-season gives the year away: top 3 = {sorted(top3)}")
    weekday_shuffled, weekday_grouped = table.loc["weekday", "shuffled 5-fold"], table.loc["weekday", "grouped by day"]
    learnkit.check(weekday_shuffled > 0.03 and weekday_grouped <= 0,
                   f"`weekday` only fingerprinted days: importance {weekday_shuffled:.3f} with shuffled folds, "
                   f"{weekday_grouped:.3f} on unseen days")

    # What really differs between the years: the weather of the same month
    monthly = bikes.groupby(["month", "year"])[["temp", "humidity"]].mean().unstack()
    warmer = (monthly["temp"][1] - monthly["temp"][0]).round(1)
    print("\n2012 minus 2011, mean temperature by month (°C):", warmer.to_dict())
    print("2012 minus 2011, mean humidity by month:", (monthly["humidity"][1] - monthly["humidity"][0]).round(2).to_dict())
    assert warmer[1] > 2 and warmer[3] > 4  # a warmer January and March in 2012

    # Relation to Break-it 2: the target moved a lot while the features barely did
    demand = bikes.groupby("year")["count"].mean()
    print(f"\nmean rentals per hour: 2011 {demand[0]:.1f} → 2012 {demand[1]:.1f} ({demand[1] / demand[0] - 1:+.0%}). "
          "The features barely know the year, so only `year` (time) can carry that growth: the same reason "
          "Break-it 2's fold 3, trained on 2011, under-predicted 2012 — and the same same-day neighbours inflated "
          "its shuffled K-fold R² (0.947 vs 0.802).")

    # Caveat: coarser groups can push a grouped AUC BELOW 0.5
    by_week = cross_val_score(adversary(), X, y, cv=GroupKFold(n_splits=5, shuffle=True, random_state=42),
                              groups=day // 7, scoring="roc_auc").mean()
    learnkit.check(by_week < 0.5, f"caveat: folds grouped by week give AUC {by_week:.3f} < 0.5 — holding out whole weeks "
                                  "removes many same-year rows of that season from training, so exactly there the model "
                                  "leans towards the OTHER year; a design artifact, not a signal")


# --------------------------------------------------------------------------------------------
# Challenge 2 — a mixed-type association matrix for Adult
# --------------------------------------------------------------------------------------------
def as_labels(s: pd.Series) -> np.ndarray:
    """Categorical column → string labels with an explicit "<missing>" category."""
    return s.astype(object).where(s.notna(), MISSING).astype(str).to_numpy()


def cramers_v(a, b) -> float:
    """Cramér's V from a contingency table (no continuity correction) — as in the notebook."""
    table = pd.crosstab(a, b).to_numpy(dtype=float)
    n = table.sum()
    expected = table.sum(axis=1, keepdims=True) * table.sum(axis=0, keepdims=True) / n
    chi2 = float(((table - expected) ** 2 / expected).sum())
    return float(np.sqrt(chi2 / (n * (min(table.shape) - 1))))


def correlation_ratio(categories, values) -> float:
    """η = √(between-group sum of squares / total sum of squares) of `values` grouped by `categories`."""
    frame = pd.DataFrame({"c": np.asarray(categories), "v": np.asarray(values, dtype=float)})
    grand = frame["v"].mean()
    groups = frame.groupby("c")["v"].agg(["size", "mean"])
    ss_between = float((groups["size"] * (groups["mean"] - grand) ** 2).sum())
    ss_total = float(((frame["v"] - grand) ** 2).sum())
    return float(np.sqrt(ss_between / ss_total))


def mixed_association(df: pd.DataFrame) -> pd.DataFrame:
    """Symmetric [0, 1] matrix: |Pearson r| (num–num), Cramér's V (cat–cat), η (num–cat)."""
    numeric = {c: pd.api.types.is_numeric_dtype(df[c]) for c in df.columns}
    labels = {c: as_labels(df[c]) for c in df.columns if not numeric[c]}
    cols = list(df.columns)
    out = pd.DataFrame(np.eye(len(cols)), index=cols, columns=cols)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            if numeric[a] and numeric[b]:
                value = abs(np.corrcoef(df[a].astype(float), df[b].astype(float))[0, 1])
            elif not numeric[a] and not numeric[b]:
                value = cramers_v(labels[a], labels[b])
            else:
                cat, num = (a, b) if not numeric[a] else (b, a)
                value = correlation_ratio(labels[cat], df[num])
            out.loc[a, b] = out.loc[b, a] = value
    return out


def challenge_2() -> None:
    """Mixed association matrix for Adult (Pearson / Cramér's V / correlation ratio η) + heatmap."""
    # Hand-checkable correlation ratios: constant within groups → 1; equal group means → 0
    assert np.isclose(correlation_ratio(["a", "a", "b", "b"], [1, 1, 5, 5]), 1.0)
    assert np.isclose(correlation_ratio(["a", "a", "b", "b"], [1, 3, 1, 3]), 0.0)

    adult = fetch_openml(name="adult", version=2, as_frame=True, parser="auto").frame
    print(f"Adult: {adult.shape[0]:,} rows × {adult.shape[1]} columns")
    matrix = mixed_association(adult)

    # Parity 1: η² equals the R² of a one-way ANOVA (least squares on one-hot categories)
    for cat, num in [("relationship", "age"), ("occupation", "hours-per-week"), ("class", "capital-gain")]:
        onehot = OneHotEncoder(sparse_output=False).fit_transform(as_labels(adult[cat]).reshape(-1, 1))
        r2 = LinearRegression().fit(onehot, adult[num]).score(onehot, adult[num])
        learnkit.assert_close(matrix.loc[cat, num] ** 2, r2, rtol=1e-9, name=f"η²({num} | {cat}) vs ANOVA R²")
    # Parity 2: Cramér's V against SciPy
    table = pd.crosstab(as_labels(adult["relationship"]), as_labels(adult["sex"])).to_numpy()
    learnkit.assert_close(matrix.loc["relationship", "sex"], association(table, method="cramer"), rtol=1e-12,
                          name="V(relationship, sex) vs scipy association")
    # Structural checks + a known identity: education-num is a recoding of education
    values = matrix.to_numpy()
    assert np.allclose(values, values.T) and np.allclose(np.diag(values), 1.0)
    assert ((values >= 0) & (values <= 1 + 1e-12)).all()
    learnkit.assert_close(matrix.loc["education", "education-num"], 1.0, atol=1e-12,
                          name="η(education-num | education) = 1 (a pure recoding)")

    pairs = matrix.where(np.triu(np.ones(matrix.shape, dtype=bool), k=1)).stack().sort_values(ascending=False)
    print("strongest pairs:", pairs.head(6).round(3).to_dict())
    print("association with the target `class`:",
          matrix["class"].drop("class").sort_values(ascending=False).round(3).head(5).to_dict())
    learnkit.check(matrix.loc["relationship", "sex"] > 0.6 and matrix.loc["relationship", "marital-status"] > 0.4,
                   f"redundant demographics: V(relationship, sex) = {matrix.loc['relationship', 'sex']:.2f}, "
                   f"V(relationship, marital-status) = {matrix.loc['relationship', 'marital-status']:.2f}")

    fig, ax = plt.subplots(figsize=(9, 7.5))
    im = ax.imshow(values, cmap="viridis", vmin=0, vmax=1)
    ax.set_xticks(range(len(matrix)), matrix.columns, rotation=60, ha="right")
    ax.set_yticks(range(len(matrix)), matrix.index)
    for i in range(len(matrix)):
        for j in range(len(matrix)):
            ax.text(j, i, f"{values[i, j]:.2f}", ha="center", va="center", fontsize=6,
                    color="black" if values[i, j] > 0.6 else "white")
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="association (|r|, Cramér's V or η; 0 = none, 1 = deterministic)")
    ax.set_title("Adult census: mixed-type association matrix")
    path = learnkit.artifact_path("01", "04_adult_association.png")
    fig.savefig(path, dpi=110)
    plt.close(fig)
    print(f"heatmap saved to {path}")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ All 04 challenges solved")
