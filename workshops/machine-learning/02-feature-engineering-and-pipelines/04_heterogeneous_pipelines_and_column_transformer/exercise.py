"""Lesson 02.4 Exercise: Build a Heterogeneous ColumnTransformer + TransformedTargetRegressor."""
import numpy as np
import pandas as pd
from sklearn.compose import (
    ColumnTransformer,
    TransformedTargetRegressor,
    make_column_selector,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, RobustScaler, TargetEncoder

from demo import create_heterogeneous_enterprise_df


def build_heterogeneous_spend_pipeline() -> Pipeline:
    """
    TODO: Build a Pipeline with .set_output(transform="pandas") containing:
      1. A ColumnTransformer ("preprocessor") with:
         - "num": SimpleImputer(strategy="median", add_indicator=True) -> RobustScaler()
                  applied to make_column_selector(dtype_include=np.number)
         - "cat": SimpleImputer(strategy="most_frequent") -> OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=50, sparse_output=False)
                  applied to ["cloud_region", "support_sla"]
         - "high_card": TargetEncoder(cv=5, smooth="auto")
                  applied to ["partner_id"]
      2. A TransformedTargetRegressor ("regressor") wrapping RidgeCV(alphas=np.logspace(-2, 3, 20))
         with func=np.log1p and inverse_func=np.expm1.
    """
    # YOUR CODE HERE
    raise NotImplementedError("Complete build_heterogeneous_spend_pipeline()")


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
    assert isinstance(X_trans, pd.DataFrame), "Expected Pandas DataFrame output!"
    assert not any("annual_spend" in c for c in X_trans.columns)
    preds = pipe.predict(X_test)
    assert preds.shape == y_test.shape
    print("Exercise 02.4 passed! Transformed columns:", list(X_trans.columns))
