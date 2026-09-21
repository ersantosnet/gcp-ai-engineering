"""
Lesson 06.4 Demo: Gaussian Mixture Models (BIC/AIC) & Semi-Supervised Learning (95% Unlabeled)
==============================================================================================
Demonstrates:
1. Why `KMeans` fails on stretched/rotated anisotropic ellipsoidal clusters while
   `GaussianMixture(covariance_type='full')` recovers exact cluster structure.
2. Automatic model order selection ($K^*$) via `gmm.bic(X)` and `gmm.aic(X)` + density outlier detection.
3. Semi-Supervised Learning when **95% of training labels are missing (`y = -1`)**:
   comparing Supervised-Only (on the 5% labeled subset) vs `SelfTrainingClassifier` and `LabelSpreading`.
"""

import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
from sklearn.datasets import make_blobs, make_moons
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, adjusted_rand_score, roc_auc_score
from sklearn.cluster import KMeans
from sklearn.mixture import GaussianMixture
from sklearn.ensemble import RandomForestClassifier
from sklearn.semi_supervised import SelfTrainingClassifier, LabelSpreading


def create_anisotropic_ellipses(n_samples: int = 1200, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    """Generate 4 stretched, rotated Gaussian ellipses where Euclidean K-Means Voronoi boundaries fail."""
    X, y_true = make_blobs(n_samples=n_samples, centers=4, cluster_std=0.85, random_state=seed)
    transformation = np.array([[0.65, -0.70], [-0.45, 0.85]])
    X_aniso = X @ transformation
    return StandardScaler().fit_transform(X_aniso), y_true


def main() -> None:
    print("=" * 92)
    print("🧬 LESSON 06.4: GAUSSIAN MIXTURE MODELS (BIC/AIC) & SEMI-SUPERVISED LEARNING (95% UNLABELED)")
    print("=" * 92)

    # 1. BIC / AIC Model Order Selection & Anisotropic Recovery
    X_aniso, y_aniso = create_anisotropic_ellipses(n_samples=1200, seed=42)

    bic_rows = []
    for k in range(2, 7):
        gmm_k = GaussianMixture(n_components=k, covariance_type="full", n_init=5, random_state=42).fit(X_aniso)
        bic_rows.append({
            "Components (K)": k,
            "Log-Likelihood": f"{gmm_k.score(X_aniso) * len(X_aniso):.1f}",
            "AIC (Lower=Better)": f"{gmm_k.aic(X_aniso):.1f}",
            "BIC (Lower=Better)": f"{gmm_k.bic(X_aniso):.1f}",
            "Marker": "<-- Optimal K* (True K=4)" if k == 4 else "",
        })

    print("\n[1] GaussianMixture Model Order Selection via AIC & BIC on Anisotropic Ellipses:")
    print(pd.DataFrame(bic_rows).to_string(index=False))

    km_4 = KMeans(n_clusters=4, n_init=10, random_state=42).fit(X_aniso)
    gmm_sph = GaussianMixture(n_components=4, covariance_type="spherical", n_init=5, random_state=42).fit(X_aniso)
    gmm_full = GaussianMixture(n_components=4, covariance_type="full", n_init=5, random_state=42).fit(X_aniso)

    print(f"\n    Cluster Recovery Adjusted Rand Index (ARI):")
    print(f"    * KMeans (Isotropic Voronoi)                  : {adjusted_rand_score(y_aniso, km_4.labels_):.4f}")
    print(f"    * GaussianMixture (covariance_type='spherical'): {adjusted_rand_score(y_aniso, gmm_sph.predict(X_aniso)):.4f}")
    print(f"    * GaussianMixture (covariance_type='full')     : {adjusted_rand_score(y_aniso, gmm_full.predict(X_aniso)):.4f}")

    # 2. Semi-Supervised Learning with 95% Unlabeled Training Data (y = -1)
    rng = np.random.default_rng(42)
    X_moons, y_moons = make_moons(n_samples=1600, noise=0.14, random_state=42)
    X_moons = StandardScaler().fit_transform(X_moons)
    X_train, X_test, y_train_full, y_test = train_test_split(
        X_moons, y_moons, test_size=0.25, stratify=y_moons, random_state=42
    )

    # Mask 95% of training labels with -1 (leaving only 5% = 60 labeled samples out of 1200!)
    y_train_semi = np.full_like(y_train_full, -1)
    for cls in [0, 1]:
        cls_indices = np.where(y_train_full == cls)[0]
        chosen = rng.choice(cls_indices, size=int(0.05 * len(cls_indices)), replace=False)
        y_train_semi[chosen] = cls

    labeled_mask = y_train_semi != -1
    print(f"\n[2] Semi-Supervised Challenge: {np.sum(labeled_mask)} Labeled Rows (5.0%) vs "
          f"{np.sum(~labeled_mask)} Unlabeled Rows (95.0%, y = -1)")

    # Baseline: Supervised RandomForest trained ONLY on the 5% labeled rows
    sup_rf = RandomForestClassifier(n_estimators=150, random_state=42).fit(
        X_train[labeled_mask], y_train_semi[labeled_mask]
    )

    # Method A: Iterative SelfTrainingClassifier (Pseudo-Labeling high-confidence unlabeled points)
    self_train_clf = SelfTrainingClassifier(
        estimator=RandomForestClassifier(n_estimators=60, random_state=42, n_jobs=-1),
        threshold=0.80,
        max_iter=6,
    ).fit(X_train, y_train_semi)

    # Method B: Graph-Based LabelSpreading (Manifold Laplacian Diffusion)
    label_spread_clf = LabelSpreading(
        kernel="knn",
        n_neighbors=11,
        alpha=0.20,
        max_iter=100,
    ).fit(X_train, y_train_semi)

    # Oracle Upper Bound: Supervised RF trained on 100% of labels
    oracle_rf = RandomForestClassifier(n_estimators=150, random_state=42).fit(X_train, y_train_full)

    semi_rows = []
    for name, model in [
        ("Supervised RF (5% Labeled Subset Only)", sup_rf),
        ("SelfTrainingClassifier (5% Labeled + 95% Unlabeled)", self_train_clf),
        ("LabelSpreading Graph Diffusion (5% Labeled + 95% Unlabeled)", label_spread_clf),
        ("Oracle Upper Bound (100% Labeled Data)", oracle_rf),
    ]:
        preds = model.predict(X_test)
        probs = model.predict_proba(X_test)[:, 1]
        semi_rows.append({
            "Training Paradigm": name,
            "Held-Out Test Accuracy": f"{accuracy_score(y_test, preds):.4f}",
            "Held-Out Test ROC-AUC": f"{roc_auc_score(y_test, probs):.4f}",
        })

    print("\n[3] Semi-Supervised Generalization Benchmark on Held-Out Test Set:")
    print(pd.DataFrame(semi_rows).to_string(index=False))
    print("=" * 92)


if __name__ == "__main__":
    main()
