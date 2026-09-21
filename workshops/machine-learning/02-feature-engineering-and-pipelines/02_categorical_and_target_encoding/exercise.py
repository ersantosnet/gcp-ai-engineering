"""Lesson 02.2 Exercise: Multi-Strategy Categorical Preprocessor with TargetEncoder."""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler, TargetEncoder


def build_categorical_encoding_pipeline() -> Pipeline:
    """Build a Pipeline containing a `ColumnTransformer` ('preprocessor') and `LogisticRegression` ('classifier'):

    ColumnTransformer branches:
      1. `'merchant_te'`: `TargetEncoder(cv=5, smooth='auto', random_state=42)` on `['merchant_id']`
      2. `'tier_ord'`: `OrdinalEncoder(categories=[['bronze', 'silver', 'gold', 'platinum']], handle_unknown='use_encoded_value', unknown_value=-1)` on `['customer_tier']`
      3. `'channel_ohe'`: `OneHotEncoder(handle_unknown='infrequent_if_exist', min_frequency=40, sparse_output=False)` on `['channel']`
      4. `'num_scale'`: `StandardScaler()` on `['tx_amount']`
    """
    # TODO: Construct and return the Pipeline
    raise NotImplementedError("Complete build_categorical_encoding_pipeline in exercise.py")


if __name__ == "__main__":
    from demo import generate_high_cardinality_dataset

    df = generate_high_cardinality_dataset()
    tr, te = train_test_split(df, test_size=0.30, stratify=df["is_fraud"], random_state=42)
    X_tr, y_tr = tr.drop(columns=["is_fraud"]), tr["is_fraud"].to_numpy()
    X_te, y_te = te.drop(columns=["is_fraud"]), te["is_fraud"].to_numpy()

    # Inject a completely unseen channel and customer_tier in X_te to verify production resilience
    X_te = X_te.copy()
    X_te.iloc[0, X_te.columns.get_loc("channel")] = "unseen_metaverse_store"
    X_te.iloc[0, X_te.columns.get_loc("customer_tier")] = "unseen_vip_tier"

    pipe = build_categorical_encoding_pipeline()
    pipe.fit(X_tr, y_tr)
    test_preds = pipe.predict_proba(X_te)[:, 1]
    auc = roc_auc_score(y_te, test_preds)
    print(f"Test ROC-AUC (with unseen categories): {auc:.4f}")
    assert auc > 0.72, f"Expected Test ROC-AUC > 0.72, got {auc:.4f}"
    print("All Lesson 02.2 Exercise assertions passed!")
