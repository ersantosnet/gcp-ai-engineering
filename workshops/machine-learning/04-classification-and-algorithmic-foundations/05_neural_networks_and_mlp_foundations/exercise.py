#!/usr/bin/env python3
"""Exercise 04.5: Regularized Multi-Layer Perceptron Pipeline with Early Stopping."""

import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import roc_auc_score

def build_regularized_mlp_pipeline(alpha: float = 0.5) -> Pipeline:
    """
    TODO: Build a Pipeline with:
      1. scaler: StandardScaler()
      2. mlp: MLPClassifier with hidden_layer_sizes=(64, 32), activation=relu,
                solver=adam, alpha=alpha, early_stopping=True,
                validation_fraction=0.15, max_iter=200, random_state=42
    """
    # TODO: Implement pipeline
    return Pipeline([
        ("scaler", StandardScaler()),
        ("mlp", MLPClassifier(
            hidden_layer_sizes=(64, 32),
            activation="relu",
            solver="adam",
            alpha=alpha,
            early_stopping=True,
            validation_fraction=0.15,
            max_iter=200,
            random_state=42
        ))
    ])

def main():
    X, y = make_classification(n_samples=1600, n_features=18, n_informative=12, random_state=42)
    X[:, 0] *= 1000.0  # Extreme feature scale disparity
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, stratify=y, random_state=42)

    pipe = build_regularized_mlp_pipeline(alpha=0.5)
    pipe.fit(X_train, y_train)
    auc = roc_auc_score(y_test, pipe.predict_proba(X_test)[:, 1])
    print(f"Test ROC-AUC: {auc:.4f}, Stopping iteration: {pipe.named_steps['mlp'].n_iter_}")

    assert isinstance(pipe, Pipeline), "Must return a sklearn Pipeline"
    assert "scaler" in pipe.named_steps, "Pipeline must include StandardScaler"
    assert pipe.named_steps["mlp"].early_stopping is True, "Early stopping must be enabled"
    assert auc > 0.85, f"Expected ROC-AUC > 0.85, got {auc:.4f}"
    print("✓ All assertions passed!")

if __name__ == "__main__":
    main()
