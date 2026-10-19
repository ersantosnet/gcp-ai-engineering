"""Solutions to the 🧩 challenges of 02_distributions_outliers_and_transformations.ipynb.

Run from learning/:  uv run --offline python 01-exploratory-data-analysis/challenges/solutions/02_solutions.py
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import learnkit  # noqa: E402  (import before other heavy libs: sets caches)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.base import BaseEstimator, OneToOneFeatureMixin, TransformerMixin  # noqa: E402
from sklearn.datasets import fetch_california_housing  # noqa: E402
from sklearn.metrics import r2_score  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.neighbors import KNeighborsRegressor  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import RobustScaler, StandardScaler  # noqa: E402
from sklearn.utils import get_tags  # noqa: E402
from sklearn.utils.validation import check_is_fitted, validate_data  # noqa: E402

# --- Helpers copied from the notebook (Step 3 and the break-it lab) so this file runs on its own -------------


def mad(x: np.ndarray) -> float:
    """Raw median absolute deviation (not scaled to σ)."""
    x = np.asarray(x, dtype=float)
    return float(np.median(np.abs(x - np.median(x))))


def z_rule(x: np.ndarray, threshold: float = 3.0) -> np.ndarray:
    """Flag |x − mean| / std > threshold."""
    x = np.asarray(x, dtype=float)
    return np.abs(x - x.mean()) / x.std() > threshold


def iqr_rule(x: np.ndarray, k: float = 1.5) -> np.ndarray:
    """Tukey fences: flag values below Q1 − k·IQR or above Q3 + k·IQR."""
    q25, q75 = np.percentile(x, [25, 75])
    return (x < q25 - k * (q75 - q25)) | (x > q75 + k * (q75 - q25))


def mad_rule(x: np.ndarray, threshold: float = 3.5) -> np.ndarray:
    """Flag |modified z| = |0.6745 · (x − median) / MAD| > threshold (Iglewicz–Hoaglin)."""
    x = np.asarray(x, dtype=float)
    return np.abs(0.6745 * (x - np.median(x)) / mad(x)) > threshold


def inject_unit_bug(data: pd.DataFrame, fraction: float = 0.01, seed: int = 0) -> tuple[pd.DataFrame, np.ndarray]:
    """Multiply MedInc by 10,000 in a random `fraction` of rows (income reported in $ instead of $10k)."""
    out = data.copy()
    bad = np.random.default_rng(seed).random(len(out)) < fraction
    out.loc[bad, "MedInc"] *= 10_000
    return out, bad


# --- Challenge 1 -------------------------------------------------------------------------------------------


class Winsorizer(OneToOneFeatureMixin, TransformerMixin, BaseEstimator):
    """Clip every column to its training-set [lower, upper] percentiles.

    Mixins go to the LEFT of ``BaseEstimator``: with ``class Winsorizer(BaseEstimator, TransformerMixin)``
    scikit-learn 1.9 silently drops the transformer tags. ``OneToOneFeatureMixin`` adds
    ``get_feature_names_out``, so ``set_output(transform="pandas")`` works too.
    """

    def __init__(self, lower: float = 1.0, upper: float = 99.0) -> None:
        self.lower = lower
        self.upper = upper

    def fit(self, X, y=None) -> Winsorizer:
        """Learn the per-column clip limits on the training data only (no leakage)."""
        if not 0.0 <= self.lower < self.upper <= 100.0:
            raise ValueError(f"need 0 <= lower < upper <= 100, got lower={self.lower}, upper={self.upper}")
        X = validate_data(self, X, dtype=np.float64, reset=True)
        self.low_, self.high_ = np.percentile(X, [self.lower, self.upper], axis=0)
        return self

    def transform(self, X) -> np.ndarray:
        """Clip to the learned limits (new values beyond the training range are clipped as well)."""
        check_is_fitted(self, ["low_", "high_"])
        X = validate_data(self, X, dtype=np.float64, reset=False)
        return np.clip(X, self.low_, self.high_)


def knn_predictions(steps: list, train: pd.DataFrame, y_tr: np.ndarray, test: pd.DataFrame) -> np.ndarray:
    """Fit ``steps → KNeighborsRegressor(10)`` on the training data and return the test predictions."""
    return make_pipeline(*steps, KNeighborsRegressor(n_neighbors=10)).fit(train, y_tr).predict(test)


def challenge_1() -> None:
    """A stateful ``Winsorizer`` against the 1% unit bug of the break-it lab, then 2% contamination.

    Compare ``Winsorizer → StandardScaler → KNeighborsRegressor(10)`` with ``RobustScaler → kNN`` (test R² and a
    paired bootstrap CI). Raise the contamination to 2%: what happens, and how should the clip percentile
    relate to the contamination rate?
    """
    X, y = fetch_california_housing(as_frame=True, return_X_y=True)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=42)  # the notebook's split
    y_tr, y_te = y_tr.to_numpy(), y_te.to_numpy()

    # The estimator contract first: tags, feature names, limits learned on the training data only.
    print("Challenge 1 — a stateful Winsorizer vs the unit bug")
    assert get_tags(Winsorizer()).transformer_tags is not None, "mixins left of BaseEstimator → transformer tags"
    toy = Winsorizer(25, 75).set_output(transform="pandas").fit(pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0, 100.0]}))
    toy_out = toy.transform(pd.DataFrame({"a": [-50.0, 3.0, 1e6]}))
    assert toy_out["a"].tolist() == [2.0, 3.0, 4.0], "clips new data to the TRAINING percentiles (2 and 4)"
    print(f"  toy: limits learned on [1, 2, 3, 4, 100] = ({toy.low_[0]}, {toy.high_[0]}) → "
          f"[-50, 3, 1e6] becomes {toy_out['a'].tolist()} · columns kept: {list(toy_out.columns)}")

    rows, preds = [], {}
    for fraction in (0.0, 0.01, 0.02):
        train, bad_tr = inject_unit_bug(X_tr, fraction, seed=1)  # the notebook's seeds
        test, _ = inject_unit_bug(X_te, fraction, seed=2)
        print(f"  {fraction:.0%} contamination → {bad_tr.mean():.2%} of the training rows corrupted")
        models = {"StandardScaler": [StandardScaler()], "RobustScaler": [RobustScaler()]}
        for upper in (99, 98, 97):
            models[f"Winsorizer(1, {upper}) → StandardScaler"] = [Winsorizer(1.0, upper), StandardScaler()]
        for name, steps in models.items():
            preds[(fraction, name)] = knn_predictions(steps, train, y_tr, test)
            cap = steps[0].high_[0] if isinstance(steps[0], Winsorizer) else np.nan  # fitted in place
            rows.append({"contamination": f"{fraction:.0%}", "model": name,
                         "test R²": r2_score(y_te, preds[(fraction, name)]), "learned MedInc cap": cap})
    table = pd.DataFrame(rows).set_index(["contamination", "model"])
    print(table.round({"test R²": 4, "learned MedInc cap": 2}).to_string())

    r2, cap = table["test R²"], table["learned MedInc cap"]
    w99, w97 = "Winsorizer(1, 99) → StandardScaler", "Winsorizer(1, 97) → StandardScaler"
    gain = learnkit.stats.paired_bootstrap(r2_score, y_te, preds[(0.01, "RobustScaler")], preds[(0.01, w99)])
    print(f"  1% bug — {w99} minus RobustScaler: {gain}")
    print(f"  Why it wins at 1%: the 99th percentile of MedInc is still a real income (cap {cap[('1%', w99)]:.2f}), so the\n"
          f"  bug is clipped away — and winsorizing ALL columns also tames the natural giants of AveOccup, AveRooms\n"
          f"  and Population that squeeze StandardScaler's inliers (on clean data: {r2[('0%', w99)]:.3f} vs "
          f"{r2[('0%', 'StandardScaler')]:.3f}).\n"
          f"  At 2% the 99th percentile lands INSIDE the corrupted values (cap {cap[('2%', w99)]:,.0f}): the scale is\n"
          f"  blown again ({r2[('2%', w99)]:.3f}, below RobustScaler's {r2[('2%', 'RobustScaler')]:.3f}). Rule: clip\n"
          f"  beyond the contamination — the share above `upper` must clearly exceed the share of bad rows. The margin\n"
          f"  costs a little (clipping real rich districts): at 1% the 97th-percentile clip scores {r2[('1%', w97)]:.3f}"
          f" vs {r2[('1%', w99)]:.3f}.")

    assert gain.estimate > 0 and gain.excludes_zero, "at 1% the winsorized pipeline beats RobustScaler"
    assert cap[("1%", w99)] < 16 < 1_000 < cap[("2%", w99)], "the 99th percentile is real at 1%, corrupted at 2%"
    assert r2[("2%", w99)] < r2[("2%", "RobustScaler")] < r2[("2%", w97)], "99 fails at 2%, 97 works"
    learnkit.check(r2[("2%", w97)] - r2[("2%", w99)] > 0.03,
                   "moving the clip beyond the contamination rate restores the winsorized pipeline")


# --- Challenge 2 -------------------------------------------------------------------------------------------


def precision_recall(flagged: np.ndarray, truth: np.ndarray) -> tuple[float, float]:
    """(precision, recall) of a boolean alert vector; precision is NaN when nothing is flagged."""
    hits = (flagged & truth).sum()
    return (hits / flagged.sum() if flagged.any() else np.nan), hits / truth.sum()


def challenge_2() -> None:
    """Alert rules for LLM latencies: precision and recall of four rules, on raw and on log latencies.

    10,000 latencies ``lognormal(log(800), σ)`` ms; a share of requests times out at 30,000 ms. Timeout shares
    1%, 5%, 10%, 20% and σ ∈ {0.3, 0.6}. Which rule goes in the pager, and which go silent in a big incident?
    """
    rules = {"z > 3": z_rule, "Tukey 1.5×": iqr_rule, "Tukey 3×": lambda v: iqr_rule(v, 3.0), "MAD > 3.5": mad_rule}
    precision_rows, recall_rows, cluster_rows = {}, {}, {}
    for sigma in (0.3, 0.6):
        rng = np.random.default_rng(42)
        healthy = rng.lognormal(mean=np.log(800), sigma=sigma, size=10_000)
        for share in (0.01, 0.05, 0.10, 0.20):
            timed_out = rng.random(10_000) < share
            latency = np.where(timed_out, 30_000.0, healthy)
            key, prec, rec = (sigma, f"{share:.0%}"), {}, {}
            eps = timed_out.mean()
            cluster_rows[key] = {"realized share": eps, "|z| ceiling sqrt((1−ε)/ε)": np.sqrt((1 - eps) / eps)}
            for scale, values in (("raw", latency), ("log", np.log(latency))):
                cluster_rows[key][f"z of a timeout ({scale})"] = (values[timed_out][0] - values.mean()) / values.std()
                for name, rule in rules.items():
                    prec[f"{name} ({scale})"], rec[f"{name} ({scale})"] = precision_recall(rule(values), timed_out)
            precision_rows[key], recall_rows[key] = prec, rec
    names = ["σ", "timeouts"]
    recall = pd.DataFrame(recall_rows).T.rename_axis(names)
    precision = pd.DataFrame(precision_rows).T.rename_axis(names)
    cluster = pd.DataFrame(cluster_rows).T.rename_axis(names)

    print("\nChallenge 2 — alert rules for LLM latencies (10,000 requests, timeouts at 30,000 ms)")
    print("  RECALL (share of timeouts flagged)\n" + recall.round(2).to_string())
    print("  PRECISION (share of alerts that are timeouts; NaN = nothing flagged)\n" + precision.round(2).to_string())
    print("  THE TIGHT CLUSTER: z of the timeouts vs the ceiling\n" + cluster.round(3).to_string())
    worst = precision["MAD > 3.5 (log)"].min()
    z10 = cluster.xs("10%", level="timeouts")
    print(f"  Verdict: page on 'MAD > 3.5 (log)' — recall 1.00 in all 8 settings, precision ≥ {worst:.2f}.\n"
          f"  The z-rule goes silent at 20% on both scales (ceiling ≈ 2.0) and is a coin flip at 10%: the realized\n"
          f"  share is just under 10%, so the ceiling is {z10.iloc[0, 1]:.3f} and a timeout's z lands a hair above or\n"
          f"  below 3 depending on the healthy spread — raw: {z10.loc[0.3, 'z of a timeout (raw)']:.3f} for σ = 0.3"
          f" (caught), {z10.loc[0.6, 'z of a timeout (raw)']:.3f} for σ = 0.6 (missed);\n"
          f"  log: {z10.loc[0.3, 'z of a timeout (log)']:.3f} and {z10.loc[0.6, 'z of a timeout (log)']:.3f} (missed)."
          f" Never put a rule that fails exactly when incidents grow in a pager.\n"
          f"  The robust rules on RAW latencies flood the pager (MAD precision {precision['MAD > 3.5 (raw)'].min():.2f}"
          f" at 1%, σ = 0.6): the lognormal\n  tail is long by nature. Tukey 3× on log is precise but goes silent at 20% when"
          f" σ = 0.6: 20% of the data at the\n  top drag Q3 (and with it the IQR) upwards, so the fence ends up above the"
          f" timeouts.")

    assert (cluster["z of a timeout (raw)"] < cluster["|z| ceiling sqrt((1−ε)/ε)"]).all(), "never above the ceiling"
    assert (cluster["z of a timeout (log)"] < cluster["|z| ceiling sqrt((1−ε)/ε)"]).all()
    silent = cluster["|z| ceiling sqrt((1−ε)/ε)"] <= 3
    assert (recall.loc[silent, ["z > 3 (raw)", "z > 3 (log)"]] == 0).all().all(), "ceiling ≤ 3 → the z-rule is mute"
    assert (recall.xs("20%", level="timeouts")[["z > 3 (raw)", "z > 3 (log)"]] == 0).all().all()
    assert z10.loc[0.3, "z of a timeout (raw)"] > 3 > z10.loc[0.6, "z of a timeout (raw)"], "the 10% coin flip"
    assert (recall["MAD > 3.5 (log)"] == 1).all() and worst > 0.95, "log-MAD: every timeout, few false alarms"
    assert precision["MAD > 3.5 (raw)"].min() < 0.5 < worst, "raw-scale MAD cries wolf"
    learnkit.check(recall.loc[(0.6, "20%"), "Tukey 3× (log)"] == 0, "Tukey 3× on log goes silent at 20% with σ = 0.6")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ All 02 challenges solved")
