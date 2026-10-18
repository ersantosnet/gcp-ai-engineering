"""
Lesson 08.4 Solution: Enterprise Capstone — Multi-Modal Retention, Threshold Optimization & `.skops`.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from skops import io
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, StackingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, make_scorer
from sklearn.model_selection import StratifiedKFold, TunedThresholdClassifierCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, RobustScaler, TargetEncoder


def net_profit_per_account(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Computes average net retention profit in USD per account."""
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    total_usd = (tp * 2400.0) + (fp * -400.0) + (fn * -4000.0) + (tn * 0.0)
    return float(total_usd / len(y_true))


def build_and_serialize_capstone(
    X_train: pd.DataFrame, y_train: np.ndarray, artifact_path: Path
) -> TunedThresholdClassifierCV:
    """Builds, fits, and serializes the multi-modal Capstone retention model."""
    num_pipe = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
            ("scaler", RobustScaler()),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", num_pipe, ["arr_usd", "usage_yoy_delta", "p99_latency_ms", "open_incidents"]),
            ("high_card", TargetEncoder(smooth="auto", cv=3), ["vertical"]),
            ("nom", OneHotEncoder(handle_unknown="infrequent_if_exist", sparse_output=False), ["tier"]),
            ("tfidf", TfidfVectorizer(max_features=24, ngram_range=(1, 2)), "ticket_text"),
        ]
    )

    stack = StackingClassifier(
        estimators=[
            ("hgb", HistGradientBoostingClassifier(max_iter=80, random_state=42)),
            ("lr", LogisticRegression(max_iter=300, random_state=42)),
        ],
        final_estimator=LogisticRegression(random_state=42),
        cv=3,
        n_jobs=1,
    )

    full_pipeline = Pipeline(
        [
            ("preprocess", preprocessor),
            ("stack", stack),
        ]
    )

    profit_scorer = make_scorer(net_profit_per_account, greater_is_better=True)
    tuned_model = TunedThresholdClassifierCV(
        estimator=full_pipeline,
        scoring=profit_scorer,
        cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=42),
        thresholds=np.linspace(0.05, 0.85, 41),
        n_jobs=1,
    )
    tuned_model.fit(X_train, y_train)

    io.dump(tuned_model, artifact_path)
    untrusted = io.get_untrusted_types(file=artifact_path)
    reloaded = io.load(artifact_path, trusted=untrusted)
    return reloaded


def make_capstone_dataset(seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray, np.ndarray]:
    """Generates a multi-modal B2B telemetry dataset without label leakage into ticket_text."""
    rng = np.random.default_rng(seed)
    n = 1200
    arr_usd = np.clip(rng.lognormal(9.1, 0.65, size=n), 1500.0, 100000.0)
    usage_yoy_delta = rng.normal(0.0, 0.35, size=n)
    p99_latency_ms = rng.exponential(80.0, size=n) + 20.0
    open_incidents = rng.poisson(1.8, size=n).astype(float)
    verticals = rng.choice([f"V_{i:02d}" for i in range(12)], size=n)
    tiers = rng.choice(["Enterprise", "Growth", "Starter"], size=n, p=[0.25, 0.45, 0.30])

    latent = (
        -1.6
        - 3.0 * usage_yoy_delta
        + 0.008 * p99_latency_ms
        + 0.40 * open_incidents
        + np.where(np.isin(verticals, ["V_01", "V_04", "V_09"]), 1.1, -0.4)
        + rng.normal(0.0, 0.55, size=n)
    )
    y_all = (latent > 0.0).astype(int)

    risk_phrases = [
        "urgent cancellation billing sla outage timeout",
        "api latency spike escalation competitor migration",
        "renewal pushback budget cut seat reduction",
    ]
    healthy_phrases = [
        "onboarding sso upgrade expansion",
        "feature request dashboard export api quota",
        "positive quarterly business review renewal",
    ]
    # Noisy text signal driven by latent score (never deterministic y_all)
    text_latent = latent + rng.normal(0.0, 0.9, size=n)
    ticket_text = [
        rng.choice(risk_phrases)
        if text_latent[i] > 0.2
        else (
            rng.choice(healthy_phrases)
            if text_latent[i] < -0.2
            else "general support ticket account inquiry status check"
        )
        for i in range(n)
    ]
    usage_yoy_delta[rng.random(n) < 0.06] = np.nan

    X_all = pd.DataFrame(
        {
            "arr_usd": arr_usd,
            "usage_yoy_delta": usage_yoy_delta,
            "p99_latency_ms": p99_latency_ms,
            "open_incidents": open_incidents,
            "vertical": verticals,
            "tier": tiers,
            "ticket_text": ticket_text,
        }
    )
    return train_test_split(X_all, y_all, test_size=0.25, stratify=y_all, random_state=seed)


def verify_solution(seed: int = 42) -> None:
    X_tr, X_te, y_tr, y_te = make_capstone_dataset(seed=seed)

    with tempfile.TemporaryDirectory() as tmpdir:
        skops_file = Path(tmpdir) / "capstone.skops"
        model = build_and_serialize_capstone(X_tr, y_tr, skops_file)
        assert skops_file.exists() and skops_file.stat().st_size > 0
        assert 0.05 < model.best_threshold_ < 0.50

        probs_te = model.predict_proba(X_te)[:, 1]
        preds_default = (probs_te >= 0.50).astype(int)
        preds_tuned = model.predict(X_te)

        profit_default = net_profit_per_account(y_te, preds_default)
        profit_tuned = net_profit_per_account(y_te, preds_tuned)
        assert profit_tuned > profit_default

        print("Lesson 08.4 Solution Verification:")
        print(f"  Optimal Threshold       : {model.best_threshold_:.4f}")
        print(f"  Net Profit @ 0.50       : ${profit_default:,.2f} / account")
        print(f"  Net Profit @ Tuned tau* : ${profit_tuned:,.2f} / account")
        print("All Lesson 08.4 Capstone assertions PASSED!")


if __name__ == "__main__":
    verify_solution()
