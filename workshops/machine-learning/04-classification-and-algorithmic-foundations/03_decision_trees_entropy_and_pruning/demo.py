"""Lesson 04.3 Demo: Decision Trees, Gini vs Entropy & Cost-Complexity Pruning.

Demonstrates:
1. Mathematical comparison of Gini Impurity vs Shannon Entropy and Information Gain.
2. Severe overfitting of an unconstrained DecisionTreeClassifier (100% train accuracy,
   hundreds of leaves, poor test Log-Loss).
3. Tracing the `cost_complexity_pruning_path` across `ccp_alpha` to find the optimal
   subtree maximizing validation accuracy & ROC-AUC.
4. Exporting human-auditable decision rules with `export_text` and `plot_tree`.
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.inspection import DecisionBoundaryDisplay
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree


def gini_impurity(p: np.ndarray) -> np.ndarray:
    """Computes binary Gini impurity 2 * p * (1 - p)."""
    return 2.0 * p * (1.0 - p)


def shannon_entropy(p: np.ndarray) -> np.ndarray:
    """Computes binary Shannon entropy in bits: -p log2(p) - (1-p) log2(1-p)."""
    p_safe = np.clip(p, 1e-12, 1.0 - 1e-12)
    return -p_safe * np.log2(p_safe) - (1.0 - p_safe) * np.log2(1.0 - p_safe)


def main() -> None:
    print("=" * 84)
    print("LESSON 04.3 DEMO: DECISION TREES, IMPURITY CRITERIA & COST-COMPLEXITY PRUNING")
    print("=" * 84)

    # 1. Compare Gini Impurity vs Shannon Entropy values across class proportions p
    p_vals = np.array([0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0])
    df_imp = pd.DataFrame(
        {
            "Class 1 Proportion (p)": p_vals,
            "Gini Impurity 2p(1-p)": gini_impurity(p_vals),
            "Scaled Entropy 0.5*H(p)": 0.5 * shannon_entropy(p_vals),
            "Shannon Entropy H(p) [bits]": shannon_entropy(p_vals),
        }
    )
    print("\n[1] Mathematical Comparison: Binary Gini Impurity vs Shannon Entropy:")
    print(df_imp.to_string(index=False, float_format=lambda v: f"{v:8.4f}"))

    # 2. Generate noisy classification dataset and split into Train / Val / Test
    X, y = make_classification(
        n_samples=1400,
        n_features=12,
        n_informative=5,
        n_redundant=2,
        flip_y=0.12,  # 12% label noise to trigger severe unpruned tree memorization!
        class_sep=1.1,
        random_state=42,
    )
    feature_names = [f"sensor_{i:02d}" for i in range(X.shape[1])]

    X_train_full, X_test, y_train_full, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_train_full, y_train_full, test_size=0.25, stratify=y_train_full, random_state=42
    )

    # 3. Trace Cost-Complexity Pruning Path
    unpruned_tree = DecisionTreeClassifier(criterion="gini", random_state=42).fit(
        X_train, y_train
    )
    path = unpruned_tree.cost_complexity_pruning_path(X_train, y_train)
    ccp_alphas = path.ccp_alphas

    # Sample ~25 evenly spaced alphas along the path for evaluation
    candidate_alphas = np.unique(
        np.quantile(ccp_alphas[:-1], np.linspace(0.0, 0.96, 25))
    )
    val_records = []
    best_alpha = 0.0
    best_val_auc = -1.0

    for alpha in candidate_alphas:
        clf = DecisionTreeClassifier(
            criterion="gini", ccp_alpha=float(alpha), random_state=42
        ).fit(X_train, y_train)
        val_auc = roc_auc_score(y_val, clf.predict_proba(X_val)[:, 1])
        val_acc = accuracy_score(y_val, clf.predict(X_val))
        val_records.append(
            {
                "ccp_alpha": float(alpha),
                "Leaves": clf.get_n_leaves(),
                "Depth": clf.get_depth(),
                "Train Acc": accuracy_score(y_train, clf.predict(X_train)),
                "Val Acc": val_acc,
                "Val ROC-AUC": val_auc,
            }
        )
        if val_auc > best_val_auc:
            best_val_auc = val_auc
            best_alpha = float(alpha)

    pruned_gini = DecisionTreeClassifier(
        criterion="gini", ccp_alpha=best_alpha, random_state=42
    ).fit(X_train, y_train)
    pruned_entropy = DecisionTreeClassifier(
        criterion="entropy", ccp_alpha=best_alpha * 1.5, random_state=42
    ).fit(X_train, y_train)

    summary_rows = []
    for name, tree in [
        ("Unpruned CART (ccp_alpha=0.0, Gini)", unpruned_tree),
        (f"Cost-Pruned CART (ccp_alpha={best_alpha:.4f}, Gini)", pruned_gini),
        (f"Cost-Pruned CART (ccp_alpha={best_alpha*1.5:.4f}, Entropy)", pruned_entropy),
    ]:
        proba_te = tree.predict_proba(X_test)[:, 1]
        summary_rows.append(
            {
                "Model": name,
                "Depth": tree.get_depth(),
                "Leaves": tree.get_n_leaves(),
                "Train Acc": accuracy_score(y_train, tree.predict(X_train)),
                "Test Acc": accuracy_score(y_test, tree.predict(X_test)),
                "Test ROC-AUC": roc_auc_score(y_test, proba_te),
                "Test Log-Loss": log_loss(y_test, proba_te),
            }
        )

    print("\n[2] Unpruned vs Cost-Complexity Pruned Decision Tree Generalization (12% Label Noise):")
    print(pd.DataFrame(summary_rows).to_string(index=False, float_format=lambda v: f"{v:8.4f}"))

    print(f"\n[3] Top-3 Levels of Audited Decision Rules (`export_text`, Optimal ccp_alpha={best_alpha:.4f}):")
    print(export_text(pruned_gini, feature_names=feature_names, max_depth=2))

    # 4. Plot pruning curve and pruned tree diagram
    df_path = pd.DataFrame(val_records)
    out_dir = Path(__file__).resolve().parent
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))

    axes[0].plot(df_path["ccp_alpha"], df_path["Train Acc"], marker="o", label="Train Accuracy", lw=1.8)
    axes[0].plot(df_path["ccp_alpha"], df_path["Val Acc"], marker="s", label="Validation Accuracy", lw=2.0)
    axes[0].plot(df_path["ccp_alpha"], df_path["Val ROC-AUC"], marker="^", label="Validation ROC-AUC", lw=2.0)
    axes[0].axvline(best_alpha, color="crimson", linestyle="--", label=f"Optimal alpha={best_alpha:.4f}")
    axes[0].set_title("Cost-Complexity Pruning Path (ccp_alpha)")
    axes[0].set_xlabel("Effective Penalty ccp_alpha")
    axes[0].set_ylabel("Score")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    plot_tree(
        pruned_gini,
        max_depth=2,
        feature_names=feature_names,
        class_names=["Normal", "Fault"],
        filled=True,
        rounded=True,
        ax=axes[1],
        fontsize=8,
    )
    axes[1].set_title(f"Pruned Decision Tree Top Splits ({pruned_gini.get_n_leaves()} Total Leaves)")

    plt.tight_layout()
    plot_path = out_dir / "decision_tree_pruning_demo.png"
    plt.savefig(plot_path, dpi=120)
    plt.close(fig)
    print(f"Saved Cost-Complexity Pruning & Tree Visualization to: {plot_path}")

    # 5. NotebookLM P4 Grounding — DecisionBoundaryDisplay.from_estimator on 2D Subspace
    tree_2d = DecisionTreeClassifier(ccp_alpha=best_alpha, random_state=42).fit(X_train[:, :2], y_train)
    fig_db, ax_db = plt.subplots(figsize=(6, 4.5))
    disp = DecisionBoundaryDisplay.from_estimator(
        tree_2d, X_train[:, :2], response_method="predict_proba", cmap="RdBu", alpha=0.6, ax=ax_db
    )
    plt.close(fig_db)
    print(f"[4] DecisionBoundaryDisplay.from_estimator Grid Shape: {disp.response.shape}")


if __name__ == "__main__":
    main()
