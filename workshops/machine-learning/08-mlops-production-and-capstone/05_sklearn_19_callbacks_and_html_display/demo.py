#!/usr/bin/env python3
"""Lesson 08.5 Demo: Scikit-Learn HTML Estimator Inspector, Iteration Monitoring & Pandas Output."""

from __future__ import annotations

import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils import estimator_html_repr


def build_monitored_pipeline() -> Pipeline:
    num_pipe = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    preproc = ColumnTransformer(
        [
            ("num", num_pipe, ["spend_usd", "tenure_months", "support_calls"]),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["plan_tier"]),
        ]
    )
    pipe = Pipeline(
        [
            ("preprocess", preproc),
            (
                "classifier",
                HistGradientBoostingClassifier(
                    max_iter=40,
                    learning_rate=0.08,
                    early_stopping=True,
                    validation_fraction=0.15,
                    n_iter_no_change=8,
                    random_state=42,
                ),
            ),
        ]
    )
    pipe.set_output(transform="pandas")
    return pipe


def collect_iteration_telemetry(
    fitted_pipe: Pipeline,
    X_eval: pd.DataFrame,
    y_eval: np.ndarray,
) -> pd.DataFrame:
    """Collect per-iteration ROC-AUC and Log-Loss across staged boosting trees."""
    X_trans = fitted_pipe.named_steps["preprocess"].transform(X_eval)
    clf: HistGradientBoostingClassifier = fitted_pipe.named_steps["classifier"]
    records = []
    for step_idx, proba in enumerate(clf.staged_predict_proba(X_trans), start=1):
        records.append(
            {
                "iteration": step_idx,
                "val_log_loss": float(log_loss(y_eval, proba)),
                "val_roc_auc": float(roc_auc_score(y_eval, proba[:, 1])),
            }
        )
    return pd.DataFrame(records)


def main() -> None:
    rng = np.random.default_rng(42)
    n = 900
    df = pd.DataFrame(
        {
            "spend_usd": rng.lognormal(4.5, 0.7, size=n),
            "tenure_months": rng.integers(1, 60, size=n).astype(float),
            "support_calls": rng.poisson(2.2, size=n).astype(float),
            "plan_tier": rng.choice(["Starter", "Pro", "Enterprise"], size=n, p=[0.5, 0.3, 0.2]),
        }
    )
    logits = (
        -0.8
        - 0.04 * df["tenure_months"].to_numpy()
        + 0.38 * df["support_calls"].to_numpy()
        + np.where(df["plan_tier"] == "Starter", 0.7, -0.3)
        + rng.normal(0, 0.6, size=n)
    )
    y = (logits > 0.0).astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        df, y, test_size=0.25, stratify=y, random_state=42
    )

    with sklearn.config_context(display="diagram", transform_output="pandas"):
        pipe = build_monitored_pipeline()
        pipe.fit(X_train, y_train)
        html_artifact = estimator_html_repr(pipe)
        trace_df = collect_iteration_telemetry(pipe, X_test, y_test)

    assert "HistGradientBoostingClassifier" in html_artifact
    assert "ColumnTransformer" in html_artifact
    assert len(trace_df) >= 5
    assert trace_df["val_roc_auc"].iloc[-1] > 0.70

    print("=" * 84)
    print("Lesson 08.5: Scikit-Learn HTML Estimator Inspector & Iteration Telemetry")
    print("=" * 84)
    print(f"  Generated HTML estimator diagram : {len(html_artifact):,} bytes")
    print(f"  Boosting iterations tracked      : {len(trace_df)}")
    print(f"  Initial -> Final Val ROC-AUC     : {trace_df['val_roc_auc'].iloc[0]:.4f} -> {trace_df['val_roc_auc'].iloc[-1]:.4f}")
    print(f"  Initial -> Final Val Log-Loss    : {trace_df['val_log_loss'].iloc[0]:.4f} -> {trace_df['val_log_loss'].iloc[-1]:.4f}")
    print("[PASS] Lesson 08.5 Demo Verified Successfully!")


if __name__ == "__main__":
    main()
