"""Solutions to the two challenges of Folder 02 · Notebook 01 (kNN from scratch).

Run from `learning/`:

    uv run python 02-supervised-learning/challenges/solutions/01_solutions.py

Challenge 1 — distance-weighted kNN from scratch, parity with
`KNeighborsClassifier(weights="distance", algorithm="brute")`.
Challenge 2 — a from-scratch kNN regressor on California Housing, parity with
`KNeighborsRegressor(algorithm="brute")`, and raw vs standardized features compared with a paired
bootstrap 95% CI of the RMSE difference.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import numpy as np
from sklearn.datasets import fetch_california_housing, make_moons
from sklearn.metrics import root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def pairwise_sq_dists(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """Squared Euclidean distances between every row of A and every row of B, clipped at 0."""
    A, B = np.asarray(A, dtype=float), np.asarray(B, dtype=float)
    sq = (A**2).sum(axis=1)[:, None] - 2.0 * A @ B.T + (B**2).sum(axis=1)[None, :]
    return np.maximum(sq, 0.0)


def k_nearest(sq_dists: np.ndarray, k: int) -> np.ndarray:
    """Indices of the k smallest distances per row, nearest first."""
    idx = np.argpartition(sq_dists, kth=k - 1, axis=1)[:, :k]
    order = np.argsort(np.take_along_axis(sq_dists, idx, axis=1), axis=1, kind="stable")
    return np.take_along_axis(idx, order, axis=1)


def distance_weights(dist: np.ndarray) -> np.ndarray:
    """1 / distance per neighbour; a row with exact matches (distance 0) keeps only those, weight 1 each."""
    with np.errstate(divide="ignore"):
        w = 1.0 / dist
    exact = np.isinf(w)
    rows = exact.any(axis=1)
    w[rows] = exact[rows]  # True → 1.0, False → 0.0 (scikit-learn's rule)
    return w


class WeightedKNN:
    """kNN classifier with `weights="uniform"` (plain vote) or `weights="distance"` (1 / distance)."""

    def __init__(self, k: int = 5, weights: str = "distance", chunk_size: int = 2048):
        assert weights in ("uniform", "distance")
        self.k, self.weights, self.chunk_size = k, weights, chunk_size

    def fit(self, X, y):
        self.X_ = np.asarray(X, dtype=float)
        self.classes_, self.y_ = np.unique(y, return_inverse=True)
        return self

    def _proba_chunk(self, Xc: np.ndarray) -> np.ndarray:
        sq = pairwise_sq_dists(Xc, self.X_)
        nn = k_nearest(sq, self.k)
        dist = np.sqrt(np.take_along_axis(sq, nn, axis=1))
        w = np.ones_like(dist) if self.weights == "uniform" else distance_weights(dist)
        votes = np.zeros((len(Xc), len(self.classes_)))
        for j in range(self.k):  # add each neighbour's weight to its class column
            np.add.at(votes, (np.arange(len(Xc)), self.y_[nn[:, j]]), w[:, j])
        return votes / votes.sum(axis=1, keepdims=True)

    def predict_proba(self, X) -> np.ndarray:
        X = np.asarray(X, dtype=float)
        return np.vstack([self._proba_chunk(X[s:s + self.chunk_size]) for s in range(0, len(X), self.chunk_size)])

    def predict(self, X) -> np.ndarray:
        return self.classes_[self.predict_proba(X).argmax(axis=1)]


class KNNRegressorFromScratch:
    """kNN regressor: the prediction is the mean target of the k nearest training rows."""

    def __init__(self, k: int = 5, chunk_size: int = 2048):
        self.k, self.chunk_size = k, chunk_size

    def fit(self, X, y):
        self.X_, self.y_ = np.asarray(X, dtype=float), np.asarray(y, dtype=float)
        return self

    def predict(self, X) -> np.ndarray:
        X = np.asarray(X, dtype=float)
        out = [self.y_[k_nearest(pairwise_sq_dists(X[s:s + self.chunk_size], self.X_), self.k)].mean(axis=1)
               for s in range(0, len(X), self.chunk_size)]
        return np.concatenate(out)


def challenge_1() -> None:
    """Distance-weighted kNN: exact-match rule on a toy, then parity on the notebook's moons split."""
    w = distance_weights(np.array([[0.0, 0.0, 5.0], [1.0, 2.0, 4.0]]))
    learnkit.assert_close(w, [[1, 1, 0], [1, 0.5, 0.25]], rtol=0, atol=0, name="1/distance weights + exact-match rule")

    # Integer coordinates → every distance is computed exactly, so exact matches really are 0.0.
    X_toy = np.array([[0, 0], [0, 0], [3, 4], [6, 8], [1, 1]], dtype=float)
    y_toy = np.array([0, 1, 1, 1, 1])
    queries = np.array([[0, 0], [3, 4], [2, 1]], dtype=float)  # chosen so no tie sits at the k-th place
    ours = WeightedKNN(k=3).fit(X_toy, y_toy)
    ref = KNeighborsClassifier(n_neighbors=3, weights="distance", algorithm="brute").fit(X_toy, y_toy)
    learnkit.assert_close(ours.predict_proba(queries), ref.predict_proba(queries), rtol=0, atol=1e-12,
                          name="toy with exact matches: predict_proba")
    learnkit.assert_close(ours.predict_proba(queries)[0], [0.5, 0.5], rtol=0, atol=0,
                          name="two exact matches with different labels → 50/50")

    X, y = make_moons(n_samples=1300, noise=0.3, random_state=42)
    X_train, X_test, y_train, y_test = train_test_split(X, y, train_size=300, random_state=42, stratify=y)
    for k in (5, 15):
        ours = WeightedKNN(k=k).fit(X_train, y_train)
        ref = KNeighborsClassifier(n_neighbors=k, weights="distance", algorithm="brute").fit(X_train, y_train)
        learnkit.assert_equal(ours.predict(X_test), ref.predict(X_test), name=f"k={k:>2} distance-weighted predictions")
        learnkit.assert_close(ours.predict_proba(X_test), ref.predict_proba(X_test), rtol=0, atol=1e-12,
                              name=f"k={k:>2} distance-weighted predict_proba")
        uniform = WeightedKNN(k=k, weights="uniform").fit(X_train, y_train).predict(X_test)
        acc_u, acc_d = np.mean(uniform == y_test), np.mean(ours.predict(X_test) == y_test)
        print(f"   k={k:>2}: test accuracy uniform {acc_u:.3f} vs distance-weighted {acc_d:.3f}")


def challenge_2() -> None:
    """kNN regression on California Housing: parity with scikit-learn, then raw vs standardized RMSE."""
    housing = fetch_california_housing(as_frame=True)
    X, y = housing.data.to_numpy(), housing.target.to_numpy()
    X_train, X_test, y_train, y_test = train_test_split(X, y, train_size=8000, test_size=2000, random_state=42)
    k = 10

    pred_raw = KNNRegressorFromScratch(k=k).fit(X_train, y_train).predict(X_test)
    ref_raw = KNeighborsRegressor(n_neighbors=k, algorithm="brute").fit(X_train, y_train).predict(X_test)
    learnkit.assert_close(pred_raw, ref_raw, rtol=0, atol=1e-12, name="raw features: predictions vs KNeighborsRegressor")

    scaler = StandardScaler().fit(X_train)  # statistics from the training split only
    pred_scaled = KNNRegressorFromScratch(k=k).fit(scaler.transform(X_train), y_train).predict(scaler.transform(X_test))
    ref_scaled = make_pipeline(StandardScaler(), KNeighborsRegressor(n_neighbors=k, algorithm="brute"))
    learnkit.assert_close(pred_scaled, ref_scaled.fit(X_train, y_train).predict(X_test), rtol=0, atol=1e-12,
                          name="standardized features: predictions vs Pipeline(StandardScaler, KNeighborsRegressor)")

    baseline = root_mean_squared_error(y_test, np.full_like(y_test, y_train.mean()))
    rmse_raw, rmse_scaled = root_mean_squared_error(y_test, pred_raw), root_mean_squared_error(y_test, pred_scaled)
    diff = learnkit.stats.paired_bootstrap(root_mean_squared_error, y_test, pred_raw, pred_scaled)
    print(f"   test RMSE (×$100k): predict-the-mean baseline {baseline:.3f} | raw kNN {rmse_raw:.3f} | "
          f"standardized kNN {rmse_scaled:.3f}")
    print(f"   RMSE(standardized) − RMSE(raw): {diff}")
    learnkit.check(diff.high < 0, "standardizing lowers the RMSE beyond resampling noise (95% CI below 0)")
    learnkit.check(rmse_raw < baseline, "even the raw kNN beats the predict-the-mean baseline")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ Notebook 01 challenge solutions passed")
