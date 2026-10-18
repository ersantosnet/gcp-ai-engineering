#!/usr/bin/env python3
"""Guided Demo 04.5: Neural Networks & Multi-Layer Perceptrons (MLPClassifier)."""

import numpy as np
import pandas as pd
from sklearn.datasets import make_moons, make_classification
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.neural_network import MLPClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, log_loss, accuracy_score

def main():
    print("=" * 75)
    print("DEMO 04.5: NEURAL NETWORKS & MULTI-LAYER PERCEPTRONS (MLPClassifier)")
    print("=" * 75)

    X, y = make_classification(
        n_samples=2000, n_features=20, n_informative=14, n_redundant=4,
        class_sep=0.85, random_state=42
    )
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )

    # 1. Compare Unscaled vs Scaled MLP
    unscaled_mlp = MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=150, random_state=42)
    scaled_mlp = make_pipeline(
        StandardScaler(),
        MLPClassifier(hidden_layer_sizes=(64, 32), alpha=0.1, early_stopping=True, max_iter=150, random_state=42)
    )
    X_train_skewed = X_train.copy()
    X_test_skewed = X_test.copy()
    X_train_skewed[:, 0] *= 5000.0
    X_test_skewed[:, 0] *= 5000.0

    unscaled_mlp.fit(X_train_skewed, y_train)
    scaled_mlp.fit(X_train_skewed, y_train)

    print(f"Unscaled MLP Test ROC-AUC: {roc_auc_score(y_test, unscaled_mlp.predict_proba(X_test_skewed)[:, 1]):.4f}")
    print(f"Scaled MLP Test ROC-AUC:   {roc_auc_score(y_test, scaled_mlp.predict_proba(X_test_skewed)[:, 1]):.4f}")

    # 2. Compare Optimizers & Activations
    configs = [
        ("MLP (ReLU + Adam + EarlyStop)", MLPClassifier(hidden_layer_sizes=(64, 32), activation="relu", solver="adam", alpha=0.05, early_stopping=True, random_state=42)),
        ("MLP (Tanh + Adam + L2=1.0)", MLPClassifier(hidden_layer_sizes=(64, 32), activation="tanh", solver="adam", alpha=1.0, early_stopping=True, random_state=42)),
        ("MLP (ReLU + SGD Nesterov)", MLPClassifier(hidden_layer_sizes=(64, 32), activation="relu", solver="sgd", learning_rate="adaptive", learning_rate_init=0.02, momentum=0.9, nesterovs_momentum=True, max_iter=200, random_state=42)),
        ("HistGradientBoosting Baseline", HistGradientBoostingClassifier(random_state=42)),
    ]

    rows = []
    for name, clf in configs:
        pipe = make_pipeline(StandardScaler(), clf)
        pipe.fit(X_train, y_train)
        proba = pipe.predict_proba(X_test)[:, 1]
        rows.append({
            "Architecture": name,
            "ROC_AUC": roc_auc_score(y_test, proba),
            "LogLoss": log_loss(y_test, proba),
            "Accuracy": accuracy_score(y_test, pipe.predict(X_test)),
        })

    df_res = pd.DataFrame(rows)
    print("\n--- Architecture & Optimizer Comparison ---")
    print(df_res.to_string(index=False))

if __name__ == "__main__":
    main()
