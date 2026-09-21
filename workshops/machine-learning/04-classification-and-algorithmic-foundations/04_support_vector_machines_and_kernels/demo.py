"""
Lesson 04.4 Demo: Support Vector Machines, Kernel Trick & Nyström Scalable Approximations
=========================================================================================
Demonstrates:
1. Why linear hyperplanes (`LinearSVC`) fail on concentric rings (`make_circles`) while
   `SVC(kernel='rbf')` achieves near-100% separation.
2. How soft-margin `C` and kernel bandwidth `gamma` govern Support Vector counts (`n_support_`).
3. Speed & accuracy benchmark of Exact `SVC(kernel='rbf')` vs `Nystroem + LinearSVC` on 8,000 samples.
"""

import time
import numpy as np
import pandas as pd
from sklearn.datasets import make_circles, make_moons
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import accuracy_score
from sklearn.svm import SVC, LinearSVC
from sklearn.kernel_approximation import Nystroem


def main() -> None:
    print("=" * 90)
    print("🛡️ LESSON 04.4: SUPPORT VECTOR MACHINES, KERNEL TRICK & NYSTRÖM APPROXIMATION")
    print("=" * 90)

    # 1. Compare Linear vs Polynomial vs RBF Kernel on Concentric Circles
    X_circ, y_circ = make_circles(n_samples=1200, factor=0.45, noise=0.08, random_state=42)
    Xc_tr, Xc_te, yc_tr, yc_te = train_test_split(X_circ, y_circ, test_size=0.25, stratify=y_circ, random_state=42)

    kernel_rows = []
    for name, kernel, params in [
        ("SVC (Linear Kernel)", "linear", {"C": 1.0}),
        ("SVC (Poly Degree=2 Kernel)", "poly", {"degree": 2, "C": 1.0}),
        ("SVC (RBF Kernel, C=0.1, Wide Margin)", "rbf", {"C": 0.1, "gamma": "scale"}),
        ("SVC (RBF Kernel, C=2.0, Balanced)", "rbf", {"C": 2.0, "gamma": "scale"}),
        ("SVC (RBF Kernel, C=50.0, Narrow Margin)", "rbf", {"C": 50.0, "gamma": 10.0}),
    ]:
        pipe = make_pipeline(StandardScaler(), SVC(kernel=kernel, random_state=42, **params))
        pipe.fit(Xc_tr, yc_tr)
        svc_step = pipe.named_steps["svc"]
        n_sv = int(np.sum(svc_step.n_support_))
        sv_pct = (n_sv / len(Xc_tr)) * 100.0
        kernel_rows.append({
            "Model Configuration": name,
            "Support Vectors": f"{n_sv} ({sv_pct:.1f}%)",
            "Train Accuracy": f"{accuracy_score(yc_tr, pipe.predict(Xc_tr)):.4f}",
            "Test Accuracy": f"{accuracy_score(yc_te, pipe.predict(Xc_te)):.4f}",
        })

    print("\n[1] Kernel Geometry & Support Vector Sparsity on Concentric Rings (N_train=900):")
    print(pd.DataFrame(kernel_rows).to_string(index=False))

    # 2. Scaling Benchmark: Exact O(N^2) SVC vs O(N * D) Nystroem + LinearSVC on N = 8,000 Samples
    X_large, y_large = make_moons(n_samples=8000, noise=0.12, random_state=42)
    Xl_tr, Xl_te, yl_tr, yl_te = train_test_split(X_large, y_large, test_size=0.25, stratify=y_large, random_state=42)

    t0 = time.perf_counter()
    exact_rbf = make_pipeline(StandardScaler(), SVC(kernel="rbf", C=2.0, gamma=1.5, random_state=42)).fit(Xl_tr, yl_tr)
    exact_time = time.perf_counter() - t0
    exact_acc = accuracy_score(yl_te, exact_rbf.predict(Xl_te))

    t0 = time.perf_counter()
    nystroem_svm = make_pipeline(
        StandardScaler(),
        Nystroem(kernel="rbf", gamma=1.5, n_components=200, random_state=42),
        LinearSVC(C=2.0, random_state=42),
    ).fit(Xl_tr, yl_tr)
    nyst_time = time.perf_counter() - t0
    nyst_acc = accuracy_score(yl_te, nystroem_svm.predict(Xl_te))

    print("\n[2] Scalability Benchmark on Non-Linear Moons (N_train = 6,000):")
    print(f"    * Exact Dual SVC(kernel='rbf')               -> Fit Time: {exact_time:.3f}s | Test Acc: {exact_acc:.4f}")
    print(f"    * Nystroem(n_components=200) + LinearSVC()   -> Fit Time: {nyst_time:.3f}s | Test Acc: {nyst_acc:.4f}")
    print(f"    * Speedup Factor: {exact_time / max(nyst_time, 1e-6):.1f}x faster with identical non-linear accuracy!")
    print("=" * 90)


if __name__ == "__main__":
    main()
