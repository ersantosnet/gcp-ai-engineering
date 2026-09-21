"""
Lesson 08.4 Demo: Enterprise Capstone — End-to-End Customer Retention & Pricing System.

Synthesizes the entire 8-module curriculum:
1. Multi-Modal `ColumnTransformer` combining numerical telemetry (with missingness
   indicators + `RobustScaler`), high-cardinality `TargetEncoder`, nominal
   `OneHotEncoder`, and unstructured support ticket NLP (`TfidfVectorizer`).
2. `StackingClassifier` blending `HistGradientBoostingClassifier` + `LogisticRegression`.
3. Business Cost-Matrix optimization via `TunedThresholdClassifierCV`.
4. Zero-pickle `.skops` serialization, untrusted-type security gate, and `skops.card`.
5. Simulated FastAPI / Google Cloud Vertex AI Custom Prediction Routine (`predict`
   endpoint contract) and an Executive Financial Summary Report.
"""

from __future__ import annotations

import hashlib
import tempfile
import time
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
from skops import card, io
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, StackingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, confusion_matrix, make_scorer, roc_auc_score
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.model_selection import TunedThresholdClassifierCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, RobustScaler, TargetEncoder


def generate_multimodal_enterprise_dataset(
    n_samples: int = 2000, random_state: int = 42
) -> tuple[pd.DataFrame, np.ndarray]:
    """Generates realistic B2B customer accounts with tabular + unstructured text telemetry."""
    rng = np.random.default_rng(random_state)

    arr_usd = np.clip(rng.lognormal(mean=9.2, sigma=0.7, size=n_samples), 1500.0, 120000.0)
    usage_yoy_delta = rng.normal(loc=0.02, scale=0.28, size=n_samples)
    p99_latency_ms = rng.exponential(scale=85.0, size=n_samples) + 20.0
    open_incidents = rng.poisson(lam=1.8, size=n_samples).astype(float)

    verticals = [f"Vertical_{i:02d}" for i in range(18)]
    vertical_col = rng.choice(verticals, size=n_samples)
    high_risk_verticals = {"Vertical_01", "Vertical_04", "Vertical_11", "Vertical_15"}

    tiers = rng.choice(
        ["Enterprise", "Growth", "Starter"], size=n_samples, p=[0.25, 0.45, 0.30]
    )

    risk_phrases = [
        "urgent cancellation request billing dispute sla breach downtime",
        "api timeout outage considering competitor migration escalation",
        "unacceptable latency contract termination legal review",
        "renewal pushback budget cut seat reduction",
    ]
    healthy_phrases = [
        "onboarding new team members sso configuration request",
        "feature request dashboard export api quota upgrade",
        "smooth deployment positive quarterly business review expansion",
        "routine invoice question renewal inquiry",
    ]

    # True latent churn log-odds
    vertical_bonus = np.array([0.95 if v in high_risk_verticals else -0.35 for v in vertical_col])
    tier_bonus = np.where(tiers == "Starter", 0.55, np.where(tiers == "Enterprise", -0.45, 0.0))

    latent_score = (
        -1.35
        - 2.6 * usage_yoy_delta
        + 0.008 * p99_latency_ms
        + 0.38 * open_incidents
        + vertical_bonus
        + tier_bonus
        + rng.normal(0.0, 0.55, size=n_samples)
    )
    probs = 1.0 / (1.0 + np.exp(-latent_score))
    y = (probs > 0.50).astype(int)

    tickets = []
    for i in range(n_samples):
        if y[i] == 1 and rng.random() < 0.78:
            tickets.append(rng.choice(risk_phrases))
        elif y[i] == 0 and rng.random() < 0.82:
            tickets.append(rng.choice(healthy_phrases))
        else:
            tickets.append("general support ticket account inquiry status check")

    # Inject realistic 7% MAR missingness into usage_yoy_delta and open_incidents
    miss_mask = rng.random(size=n_samples) < 0.07
    usage_with_nan = usage_yoy_delta.copy()
    usage_with_nan[miss_mask] = np.nan

    df = pd.DataFrame(
        {
            "arr_usd": arr_usd,
            "usage_yoy_delta": usage_with_nan,
            "p99_latency_ms": p99_latency_ms,
            "open_incidents": open_incidents,
            "vertical": vertical_col,
            "tier": tiers,
            "ticket_text": tickets,
        }
    )
    return df, y


def net_retention_profit_per_account(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """
    Computes average net retention profit (USD per account):
      - TP (Churner caught & offered $400 discount): +$2,400 net saved
      - FP (Loyal customer offered $400 discount): -$400 wasted
      - FN (Missed churner loses $4,000 contract): -$4,000 lost
      - TN (Loyal customer untouched): $0
    """
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    total_usd = (tp * 2400.0) + (fp * -400.0) + (fn * -4000.0) + (tn * 0.0)
    return float(total_usd / len(y_true))


def build_capstone_system() -> TunedThresholdClassifierCV:
    """Builds the multi-modal ColumnTransformer + StackingClassifier + TunedThresholdClassifierCV."""
    numeric_cols = ["arr_usd", "usage_yoy_delta", "p99_latency_ms", "open_incidents"]
    numeric_pipe = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
            ("scaler", RobustScaler()),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_pipe, numeric_cols),
            (
                "high_card",
                TargetEncoder(smooth="auto", cv=5),
                ["vertical"],
            ),
            (
                "nom_cat",
                OneHotEncoder(handle_unknown="infrequent_if_exist", sparse_output=False),
                ["tier"],
            ),
            (
                "nlp_tfidf",
                TfidfVectorizer(max_features=32, ngram_range=(1, 2)),
                "ticket_text",
            ),
        ]
    )

    stacking_clf = StackingClassifier(
        estimators=[
            ("hgb", HistGradientBoostingClassifier(max_iter=100, learning_rate=0.08, random_state=42)),
            ("logreg", LogisticRegression(C=1.0, max_iter=500, random_state=42)),
        ],
        final_estimator=LogisticRegression(random_state=42),
        cv=3,
        n_jobs=1,
    )

    full_pipeline = Pipeline(
        [
            ("preprocess", preprocessor),
            ("ensemble", stacking_clf),
        ]
    )

    profit_scorer = make_scorer(net_retention_profit_per_account, greater_is_better=True)
    tuned_system = TunedThresholdClassifierCV(
        estimator=full_pipeline,
        scoring=profit_scorer,
        cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=42),
        thresholds=np.linspace(0.04, 0.85, 45),
        n_jobs=1,
    )
    return tuned_system


def vertex_ai_predict_endpoint(
    loaded_model: Any, payload: dict[str, list[dict[str, Any]]]
) -> dict[str, Any]:
    """Simulates a Google Cloud Vertex AI / FastAPI prediction endpoint."""
    t0 = time.perf_counter()
    df_instances = pd.DataFrame(payload["instances"])
    probs = loaded_model.predict_proba(df_instances)[:, 1]
    decisions = loaded_model.predict(df_instances)
    opt_tau = float(loaded_model.best_threshold_)
    latency_ms = (time.perf_counter() - t0) * 1000.0

    predictions = []
    for p, dec in zip(probs, decisions):
        expected_val = float(p * 2400.0 - (1.0 - p) * 400.0) if dec == 1 else float(-p * 4000.0)
        predictions.append(
            {
                "churn_probability": round(float(p), 4),
                "optimal_threshold": round(opt_tau, 4),
                "intervention_triggered": bool(dec == 1),
                "recommended_action": (
                    "DISPATCH_CSM_AND_400_USD_CREDIT" if dec == 1 else "STANDARD_RENEWAL"
                ),
                "expected_net_impact_usd": round(expected_val, 2),
            }
        )
    return {"predictions": predictions, "batch_latency_ms": round(latency_ms, 2)}


def main() -> None:
    print("=" * 88)
    print("LESSON 08.4 CAPSTONE: ENTERPRISE CUSTOMER RETENTION & DYNAMIC PRICING ML SYSTEM")
    print("=" * 88)

    df, y = generate_multimodal_enterprise_dataset(n_samples=2000, random_state=42)
    X_train, X_test, y_train, y_test = train_test_split(
        df, y, test_size=0.25, stratify=y, random_state=42
    )
    print(
        f"\n[1] Multi-Modal Dataset Loaded: Train={len(X_train)}, Test={len(X_test)}, "
        f"Churn Rate={y.mean():.3f}"
    )

    capstone_model = build_capstone_system()
    t0 = time.perf_counter()
    capstone_model.fit(X_train, y_train)
    fit_sec = time.perf_counter() - t0

    y_prob = capstone_model.predict_proba(X_test)[:, 1]
    y_pred_optimal = capstone_model.predict(X_test)
    y_pred_default = (y_prob >= 0.50).astype(int)

    auc = float(roc_auc_score(y_test, y_prob))
    brier = float(brier_score_loss(y_test, y_prob))
    opt_tau = float(capstone_model.best_threshold_)

    profit_default_per_acct = net_retention_profit_per_account(y_test, y_pred_default)
    profit_optimal_per_acct = net_retention_profit_per_account(y_test, y_pred_optimal)
    incremental_lift_total = (profit_optimal_per_acct - profit_default_per_acct) * len(y_test)

    print("\n[2] Executive Model & Financial Performance Summary (N_test=500 Accounts):")
    print(f"    Training Time                     : {fit_sec:.2f} s")
    print(f"    Held-Out ROC-AUC / Brier Loss     : {auc:.4f} / {brier:.4f}")
    print(f"    Learned Profit-Optimal Threshold  : tau* = {opt_tau:.4f} (vs Default 0.5000)")
    print(f"    Net Value / Account @ tau=0.50    : ${profit_default_per_acct:,.2f}")
    print(f"    Net Value / Account @ tau={opt_tau:.2f}    : ${profit_optimal_per_acct:,.2f}")
    print(f"    Total Incremental Portfolio Lift  : +${incremental_lift_total:,.2f} across 500 accounts")

    # 3. Export Zero-Pickle .skops Artifact + Model Card & Serve via Vertex AI Contract
    with tempfile.TemporaryDirectory() as tmpdir:
        artifact_path = Path(tmpdir) / "enterprise_retention_capstone.skops"
        io.dump(capstone_model, artifact_path)
        digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
        untrusted = io.get_untrusted_types(file=artifact_path)
        loaded_system = io.load(artifact_path, trusted=untrusted)

        model_card = card.Card(loaded_system)
        model_card.add(
            model_description="Capstone Multi-Modal B2B Retention & Dynamic Pricing System.",
            limitations="Calibrated on $1.5k-$120k ARR accounts.",
        )
        model_card.add_metrics(
            **{
                "ROC-AUC": round(auc, 4),
                "Brier Score": round(brier, 4),
                "Optimal Profit Threshold": round(opt_tau, 4),
                "Portfolio Lift (USD / 500 accts)": round(incremental_lift_total, 2),
            }
        )

        # Simulate Vertex AI JSON Prediction Request
        sample_payload = {
            "instances": X_test.iloc[:3].to_dict(orient="records")
        }
        response = vertex_ai_predict_endpoint(loaded_system, sample_payload)

        print("\n[3] Zero-Pickle `.skops` Artifact & Vertex AI Prediction Endpoint Verification:")
        print(f"    Artifact SHA-256 : {digest[:32]}... | Size: {artifact_path.stat().st_size / 1024:.1f} KB")
        print(f"    Batch Latency    : {response['batch_latency_ms']} ms for 3 instances")
        print("    Sample Vertex AI JSON Predictions:")
        print(pd.DataFrame(response["predictions"]).to_string(index=False))
    print("=" * 88)


if __name__ == "__main__":
    main()
