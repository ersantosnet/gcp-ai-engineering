"""Lesson 02.2 Demo: Infrequent OneHotEncoder, OrdinalEncoder & Cross-Fitted TargetEncoder."""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, TargetEncoder


def generate_high_cardinality_dataset(n: int = 3500, n_merchants: int = 450, random_state: int = 42) -> pd.DataFrame:
    """Synthesize payment fraud dataset with 450 high-cardinality merchant_ids (Zipf long tail)."""
    rng = np.random.default_rng(random_state)
    # Zipf-like merchant weights so many merchants have only 1-4 transactions
    weights = 1.0 / (np.arange(1, n_merchants + 1) ** 0.85)
    weights /= weights.sum()
    merchant_idx = rng.choice(n_merchants, size=n, p=weights)
    merchant_risk = rng.normal(0.0, 1.35, size=n_merchants)

    tiers = rng.choice(["bronze", "silver", "gold", "platinum"], size=n, p=[0.45, 0.30, 0.18, 0.07])
    tier_map = {"bronze": 0.4, "silver": 0.0, "gold": -0.4, "platinum": -0.9}
    channels = rng.choice(["web", "ios", "android", "pos_terminal", "legacy_kiosk", "api_partner"], size=n, p=[0.4, 0.25, 0.25, 0.08, 0.01, 0.01])
    amount = rng.lognormal(mean=4.2, sigma=0.9, size=n)

    logit = -1.8 + merchant_risk[merchant_idx] + np.array([tier_map[t] for t in tiers]) + 0.004 * amount
    is_fraud = rng.binomial(1, 1.0 / (1.0 + np.exp(-logit)))

    return pd.DataFrame({
        "merchant_id": [f"M_{i:04d}" for i in merchant_idx],
        "customer_tier": tiers,
        "channel": channels,
        "tx_amount": amount,
        "is_fraud": is_fraud,
    })


def main() -> None:
    print("=" * 78)
    print("LESSON 02.2: CATEGORICAL ENCODING & CROSS-FITTED TARGET ENCODER")
    print("=" * 78)
    df = generate_high_cardinality_dataset()
    train_df, test_df = train_test_split(df, test_size=0.30, stratify=df["is_fraud"], random_state=42)

    X_train = train_df.drop(columns=["is_fraud"]).copy()
    y_train = train_df["is_fraud"].to_numpy()
    X_test = test_df.drop(columns=["is_fraud"]).copy()
    y_test = test_df["is_fraud"].to_numpy()

    unseen_merchants = set(X_test["merchant_id"]) - set(X_train["merchant_id"])
    print(f"Unique Merchants in Train: {X_train['merchant_id'].nunique()} | Unseen in Test: {len(unseen_merchants)}\n")

    # 1. Naive Leaky GroupBy Mean Encoding (Anti-Pattern!)
    leaky_means = train_df.groupby("merchant_id")["is_fraud"].mean()
    global_mean = y_train.mean()
    X_train_leaky = pd.DataFrame({
        "merchant_te": X_train["merchant_id"].map(leaky_means).fillna(global_mean),
        "tx_amount": X_train["tx_amount"],
    })
    X_test_leaky = pd.DataFrame({
        "merchant_te": X_test["merchant_id"].map(leaky_means).fillna(global_mean),
        "tx_amount": X_test["tx_amount"],
    })
    clf_leaky = HistGradientBoostingClassifier(max_depth=5, random_state=42).fit(X_train_leaky, y_train)
    train_auc_leaky = roc_auc_score(y_train, clf_leaky.predict_proba(X_train_leaky)[:, 1])
    test_auc_leaky = roc_auc_score(y_test, clf_leaky.predict_proba(X_test_leaky)[:, 1])

    # 2. Scikit-Learn Cross-Fitted TargetEncoder + Infrequent OneHotEncoder + OrdinalEncoder
    preprocessor = ColumnTransformer([
        ("high_card_te", TargetEncoder(cv=5, smooth="auto"), ["merchant_id"]),
        ("ordinal_tier", OrdinalEncoder(categories=[["bronze", "silver", "gold", "platinum"]], handle_unknown="use_encoded_value", unknown_value=-1), ["customer_tier"]),
        ("nominal_ohe", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=50, sparse_output=False), ["channel"]),
        ("num", "passthrough", ["tx_amount"]),
    ])
    clean_pipe = make_pipeline(preprocessor, HistGradientBoostingClassifier(max_depth=5, random_state=42))
    clean_pipe.fit(X_train, y_train)
    train_auc_clean = roc_auc_score(y_train, clean_pipe.predict_proba(X_train)[:, 1])
    test_auc_clean = roc_auc_score(y_test, clean_pipe.predict_proba(X_test)[:, 1])

    summary = pd.DataFrame([
        {
            "Encoding Strategy": "Naive Pandas GroupBy Mean (LEAKY)",
            "Train ROC-AUC": f"{train_auc_leaky:.4f}",
            "Test ROC-AUC": f"{test_auc_leaky:.4f}",
            "Overfit Gap (Train-Test)": f"+{train_auc_leaky - test_auc_leaky:.4f}",
        },
        {
            "Encoding Strategy": "Sklearn Cross-Fitted TargetEncoder + OHE + Ordinal",
            "Train ROC-AUC": f"{train_auc_clean:.4f}",
            "Test ROC-AUC": f"{test_auc_clean:.4f}",
            "Overfit Gap (Train-Test)": f"+{train_auc_clean - test_auc_clean:.4f}",
        },
    ])
    print(summary.to_string(index=False))
    print(f"\nTakeaway: Cross-fitted TargetEncoder improved Test ROC-AUC by +{test_auc_clean - test_auc_leaky:.4f} while eliminating rare-merchant memorization!")


if __name__ == "__main__":
    main()
