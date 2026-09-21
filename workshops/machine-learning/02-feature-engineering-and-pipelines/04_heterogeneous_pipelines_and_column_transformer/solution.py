"""Lesson 02.4 Solution: Heterogeneous ColumnTransformer with Pandas Output Preservation."""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, make_column_selector
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, PowerTransformer, TargetEncoder


def create_pandas_preserving_pipeline() -> Pipeline:
    """Construct a Pipeline with ColumnTransformer and Ridge with set_output(transform='pandas')."""
    num_pipe = Pipeline([
        ("impute", SimpleImputer(strategy="median", add_indicator=True)),
        ("scale", PowerTransformer()),
    ])
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", num_pipe, make_column_selector(dtype_include=np.number)),
            (
                "cat_ohe",
                OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=30, sparse_output=False),
                ["cloud_region", "support_sla"],
            ),
            ("cat_te", TargetEncoder(cv=5, smooth="auto"), ["partner_id"]),
        ],
        remainder="drop",
    )
    pipe = Pipeline([
        ("preprocessor", preprocessor),
        ("regressor", Ridge(alpha=1.0)),
    ])
    pipe.set_output(transform="pandas")
    return pipe


if __name__ == "__main__":
    from demo import create_heterogeneous_enterprise_df

    df = create_heterogeneous_enterprise_df()
    X = df.drop(columns=["expanded"])
    y = df["annual_spend"].fillna(df["annual_spend"].median()).to_numpy()

    pipe = create_pandas_preserving_pipeline()
    transformed = pipe.named_steps["preprocessor"].fit_transform(X, y)

    assert isinstance(transformed, pd.DataFrame)
    assert transformed.isna().sum().sum() == 0
    assert any(col.startswith("num__") for col in transformed.columns)
    assert any(col.startswith("cat_te__") for col in transformed.columns)

    pipe.fit(X, y)
    preds = pipe.predict(X.iloc[:10])
    assert preds.shape == (10,)
    print("Transformed Columns:", list(transformed.columns))
    print("All Lesson 02.4 Solution assertions passed!")
