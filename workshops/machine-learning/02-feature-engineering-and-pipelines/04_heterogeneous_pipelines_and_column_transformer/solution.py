"""Lesson 02.4 Solution: Reference Heterogeneous ColumnTransformer +TransformedTargetRegressor."""
import numpy as np
import pandas as pd
from sklearn.compose import (
    ColumnTransformer,
    TransformedTargetRegressor,
    make_column_selector,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, RobustScaler, TargetEncoder

from demo import create_heterogeneous_enterprise_df


def build_heterogeneous_spend_pipeline() -> Pipeline:
    """Reference solution for Lesson 02.4 Exercise."""
    num_pipe = Pipeline(
        [
            ("impute", SimpleImputer(strategy="median", add_indicator=True)),
            ("scale", RobustScaler()),
        ]
    )

    cat_pipe = Pipeline(
        [
            ("impute", SimpleImputer(strategy="most_frequent")),
            (
                "ohe",
                OneHotEncoder(
                    handle_unknown="infrequent_if_exist",
                    min_frequency=50,
                    sparse_output=False,
                ),
            ),
        ]
    )

    high_card_pipe = Pipeline(
        [
            ("te", TargetEncoder(cv=5, smooth="auto")),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", num_pipe, make_column_selector(dtype_include=np.number)),
            ("cat", cat_pipe, ["cloud_region", "support_sla"]),
            ("high_card", high_card_pipe, ["partner_id"]),
        ],
        remainder="drop",
    )

    reg = TransformedTargetRegressor(
        regressor=RidgeCV(alphas=np.logspace(-2, 3, 20)),
        func=np.log1p,
        inverse_func=np.expm1,
    )

    pipe = Pipeline(
        [
            ("preprocessor", preprocessor),
            ("regressor", reg),
        ]
    )
    pipe.set_output(transform="pandas")
    return pipe


if __name__ == "__main__":
    # Drop rows with missing target annual_spend and remove annual_spend from X to prevent target leakage
    df = create_heterogeneous_enterprise_df().dropna(subset=["annual_spend"]).reset_index(drop=True)
    X = df.drop(columns=["expanded", "annual_spend"])
    y = df["annual_spend"].to_numpy()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42
    )
    assert "annual_spend" not in X_train.columns, "Target column annual_spend must not be in X!"

    pipe = build_heterogeneous_spend_pipeline()
    pipe.fit(X_train, y_train)
    X_trans = pipe.named_steps["preprocessor"].transform(X_test)
    assert isinstance(X_trans, pd.DataFrame)
    assert not any("annual_spend" in c for c in X_trans.columns)

    preds = pipe.predict(X_test)
    mae = mean_absolute_error(y_test, preds)
    r2 = r2_score(np.log1p(y_test), np.log1p(np.clip(preds, 0.0, None)))
    print(f"Solution Verified! Transformed Test DataFrame Shape: {X_trans.shape}")
    print(f"Columns: {list(X_trans.columns)}")
    print(f"Held-Out Test MAE: ${mae:,.2f} | Log-Spend R2: {r2:.4f}")
