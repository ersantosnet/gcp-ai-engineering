"""Lesson 04.1 Exercise: Distance Classifiers & Spatial Neighborhoods.

Complete the TODO sections below to:
1. Compute exact inverse-distance weighted posterior probabilities P(Y=1 | x_q) in NumPy
   given neighbor distances and labels.
2. Build a scale-invariant `StandardScaler` + `KNeighborsClassifier` pipeline that rescues
   classification accuracy on a dataset with heterogeneous feature scales.
"""

import numpy as np
from sklearn.datasets import make_moons
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler


def compute_inverse_distance_proba(
    neighbor_distances: np.ndarray, neighbor_labels: np.ndarray, eps: float = 1e-12
) -> float:
    """Computes the inverse-distance weighted probability P(Y=1 | x_q) for a single query point.

    Formula:
        weights = 1.0 / np.maximum(neighbor_distances, eps)
        prob_class_1 = sum(weights[neighbor_labels == 1]) / sum(weights)
    """
    # TODO: Compute `weights` and return the weighted fraction of class 1 (`float`)
    raise NotImplementedError("Complete compute_inverse_distance_proba()")


def build_scaled_knn_pipeline(
    X_train: np.ndarray, y_train: np.ndarray, n_neighbors: int = 15
) -> Pipeline:
    """Builds and fits a Pipeline with StandardScaler() and distance-weighted KNeighborsClassifier."""
    # TODO: Create and fit a Pipeline with StandardScaler() and
    # KNeighborsClassifier(n_neighbors=n_neighbors, weights="distance", algorithm="ball_tree", p=2)
    raise NotImplementedError("Complete build_scaled_knn_pipeline()")


def run_verification() -> None:
    # Test 1: Inverse-distance probability calculation
    dists = np.array([0.5, 2.0, 4.0])  # weights = [2.0, 0.5, 0.25], sum = 2.75
    labels = np.array([1, 0, 0])  # class 1 weight = 2.0 -> prob = 2.0 / 2.75 = 8/11
    p1 = compute_inverse_distance_proba(dists, labels)
    assert np.isclose(p1, 2.0 / 2.75, atol=1e-6), f"Expected {2.0/2.75:.4f}, got {p1:.4f}"
    print(f"[PASS] Test 1: Inverse-distance weighted posterior P(Y=1|x_q) = {p1:.4f} (vs uniform 0.3333).")

    # Test 2: Scaled KNN Pipeline vs Unscaled KNN on distorted coordinates
    X, y = make_moons(n_samples=700, noise=0.25, random_state=42)
    X_distorted = X.copy()
    X_distorted[:, 0] *= 5000.0  # Stretch x0 by 5,000x

    X_train, X_test, y_train, y_test = train_test_split(
        X_distorted, y, test_size=0.3, stratify=y, random_state=42
    )

    unscaled_knn = KNeighborsClassifier(n_neighbors=15, weights="distance").fit(X_train, y_train)
    scaled_pipe = build_scaled_knn_pipeline(X_train, y_train, n_neighbors=15)

    acc_unscaled = accuracy_score(y_test, unscaled_knn.predict(X_test))
    acc_scaled = accuracy_score(y_test, scaled_pipe.predict(X_test))
    auc_scaled = roc_auc_score(y_test, scaled_pipe.predict_proba(X_test)[:, 1])

    assert acc_scaled > 0.90, f"Scaled KNN accuracy should exceed 90%, got {acc_scaled:.1%}"
    assert acc_scaled > acc_unscaled + 0.12, (
        f"Scaled KNN ({acc_scaled:.1%}) must outperform unscaled KNN ({acc_unscaled:.1%}) by >12%"
    )
    assert auc_scaled > 0.95, f"Expected ROC-AUC > 0.95, got {auc_scaled:.4f}"
    print(
        f"[PASS] Test 2: Scaled KNN Accuracy ({acc_scaled:.1%}, AUC={auc_scaled:.3f}) "
        f">> Unscaled KNN ({acc_unscaled:.1%})."
    )
    print("\nAll Lesson 04.1 exercise assertions passed successfully!")


if __name__ == "__main__":
    run_verification()
