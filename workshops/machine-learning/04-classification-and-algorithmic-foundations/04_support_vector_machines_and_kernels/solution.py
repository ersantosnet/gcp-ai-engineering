"""
Lesson 04.4 Reference Solution: Support Vector Machines, Kernel Trick & Nyström Approximation
=============================================================================================
Complete runnable reference implementation passing all verification assertions.
"""

import numpy as np
from sklearn.datasets import make_circles
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.metrics import accuracy_score
from sklearn.svm import SVC, LinearSVC
from sklearn.kernel_approximation import Nystroem


def fit_rbf_svc_and_get_sv_fraction(X_train: np.ndarray, y_train: np.ndarray) -> tuple[Pipeline, float]:
    """
    Build and fit `make_pipeline(StandardScaler(), SVC(kernel='rbf', C=2.0, gamma='scale', random_state=42))`
    and compute the Support Vector fraction.
    """
    pipe = make_pipeline(
        StandardScaler(),
        SVC(kernel="rbf", C=2.0, gamma="scale", random_state=42),
    ).fit(X_train, y_train)
    svc_step = pipe.named_steps["svc"]
    sv_fraction = float(np.sum(svc_step.n_support_) / len(X_train))
    return pipe, sv_fraction


def fit_nystroem_linear_svc(X_train: np.ndarray, y_train: np.ndarray) -> Pipeline:
    """
    Build and fit `StandardScaler + Nystroem(150) + LinearSVC`.
    """
    pipe = make_pipeline(
        StandardScaler(),
        Nystroem(kernel="rbf", gamma=1.5, n_components=150, random_state=42),
        LinearSVC(C=2.0, random_state=42),
    ).fit(X_train, y_train)
    return pipe


if __name__ == "__main__":
    X, y = make_circles(n_samples=1500, factor=0.45, noise=0.07, random_state=42)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, stratify=y, random_state=42)

    raw_linear = make_pipeline(StandardScaler(), LinearSVC(random_state=42)).fit(X_tr, y_tr)
    rbf_pipe, sv_frac = fit_rbf_svc_and_get_sv_fraction(X_tr, y_tr)
    nyst_pipe = fit_nystroem_linear_svc(X_tr, y_tr)

    lin_acc = accuracy_score(y_te, raw_linear.predict(X_te))
    rbf_acc = accuracy_score(y_te, rbf_pipe.predict(X_te))
    nyst_acc = accuracy_score(y_te, nyst_pipe.predict(X_te))

    print(f"LinearSVC Test Acc: {lin_acc:.4f} | Exact RBF SVC Test Acc: {rbf_acc:.4f} (SV Fraction: {sv_frac*100:.1f}%) | "
          f"Nystroem + LinearSVC Test Acc: {nyst_acc:.4f}")

    assert sv_frac < 0.25, f"Expected Support Vector fraction < 25%, got {sv_frac*100:.1f}%"
    assert rbf_acc > 0.98 and nyst_acc > 0.98, "Both RBF SVC and Nystroem+LinearSVC must exceed 98% test accuracy!"
    print("\n✅ All Lesson 04.4 Solution assertions passed!")
